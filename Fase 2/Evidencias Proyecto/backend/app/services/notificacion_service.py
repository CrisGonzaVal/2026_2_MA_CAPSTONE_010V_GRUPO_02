"""Servicio de notificaciones in-app (Feature 016).

Este modulo concentra el **catalogo cerrado** de avisos y la audiencia de la
spec §5 (D-5), la escritura transaccional de la §9 y la lectura personal de la
§8. No conoce HTTP: los endpoints de T3 y las mutaciones de T4/T7/T8/T9 lo
consumen.

Reglas que implementa:

* `crear_evento` inserta una fila por destinatario de **esa** mutacion,
  excluye al actor, deduplica por `usuario_id` y hace `flush()`; **nunca**
  `commit` (el commit pertenece a la mutacion que lo llama, D-4/AC-8).
* El dueño solo cuenta si su rol vigente es Solicitante; el Bodeguero solo si
  su `sede_id` coincide con la del ticket; el actor nunca recibe.
* `detalle` es obligatorio (no vacio y <= 500) en anulacion y rechazo; el
  resto de los tipos lo deja nulo (§7.1).
* El texto no se persiste: `_texto_de` compone titulo y mensaje con el ticket,
  el actor, el estado y el motivo (D-3/TD-7).
* Listar y marcar se acotan por el `usuario_id` de la identidad; un id ajeno o
  inexistente responde el mismo 404 (D-8/AC-4/AC-7).
* «Marcar todas» devuelve el contador **real posterior**, leido despues del
  commit, para no fijar un 0 optimista (TD-13/AC-5).

`accion_pendiente` se calcula con la **misma matriz** del read model del pedido
(§6, D-6): `ticket_service.calcular_acciones_para_tickets` carga el proceso en
lote y la campana lo aplica a cada aviso. Con `kanban` apagada el campo queda en
`None` y el aviso informativo sigue visible; con `tickets` apagada la API ya
responde 403 por capacidad (T3).
"""

from __future__ import annotations

from typing import Iterable, List, Set

from fastapi import HTTPException, status
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session, joinedload

from app.core import permisos
from app.core.capacidades import CapacidadesAccion
from app.models import (
    TIPOS_NOTIFICACION,
    Departamento,
    EstadoTicket,
    Notificacion,
    Rol,
    Ticket,
    Usuario,
)
from app.schemas.notificacion_schema import (
    MarcarLeidaRespuesta,
    MarcarTodasRespuesta,
    NotificacionRespuesta,
    NotificacionesRespuesta,
)
from app.services.auth_service import IdentidadAutenticada

#: Alias de los nueve tipos del catalogo (spec §5). Se derivan del modelo para
#: que el `CHECK` del DDL, el ORM y el servicio no puedan divergir.
TIPO_CREADO = "pedido_creado"
TIPO_EDITADO = "pedido_editado"
TIPO_APROBADO = "pedido_aprobado"
TIPO_RETIRADO = "pedido_retirado"
TIPO_CONFIRMADO = "pedido_confirmado"
TIPO_ANULADO = "pedido_anulado"
TIPO_RECHAZADO = "pedido_rechazado"
TIPO_CAMBIO_ESTADO = "pedido_cambio_estado"
TIPO_DESBLOQUEADO = "pedido_desbloqueado"

#: Tipos que guardan el motivo en `detalle` (obligatorio, §7.1/§9).
TIPOS_CON_MOTIVO: frozenset[str] = frozenset({TIPO_ANULADO, TIPO_RECHAZADO})

#: Escala de `notificacion.detalle` (§7.1).
LONGITUD_MAXIMA_DETALLE = 500

#: Detalle unico del 404 de notificacion: oculta por igual el id inexistente y
#: el ajeno (D-8). T3 lo usa tal cual en el endpoint.
DETALLE_NOTIFICACION_NO_ENCONTRADA = "Notificación no encontrada"

_ROL_ADMINISTRADOR = permisos.RolConocido.ADMINISTRADOR.value.casefold()
_ROL_BODEGUERO = permisos.RolConocido.BODEGUERO.value.casefold()
_ROL_SOLICITANTE = permisos.RolConocido.SOLICITANTE.value.casefold()

#: Nombres canonicos del estado de origen de una anulacion o un rechazo
#: (spec §5, matriz de §9). `EnCurso` y `Cerrado` incluyen al Bodeguero de la
#: sede; `EnRevision` nunca lo incluye.
_NOMBRE_ESTADO_EN_REVISION = "enrevision"
_NOMBRE_ESTADO_EN_CURSO = "encurso"
_NOMBRE_ESTADO_CERRADO = "cerrado"


# ---------------------------------------------------------------------------
# Helpers de rol e identidad de destinatarios
# ---------------------------------------------------------------------------


def _rol_de(usuario: Usuario | None) -> str | None:
    """Nombre del rol vigente en minusculas, o `None` si no se resuelve."""
    rol = getattr(usuario, "rol", None)
    nombre = getattr(rol, "nombre_rol", None)
    if not isinstance(nombre, str):
        return None
    return nombre.strip().casefold() or None


def _nombre_completo(usuario: Usuario | None) -> str:
    """Nombre y apellido del actor tal como aparecen en el mensaje."""
    if usuario is None:
        return "Usuario"
    nombre = (getattr(usuario, "nombre", "") or "").strip()
    apellido = (getattr(usuario, "apellido", "") or "").strip()
    completo = f"{nombre} {apellido}".strip()
    return completo or "Usuario"


def _cargar_usuario_con_rol(db: Session, usuario_id: int) -> Usuario | None:
    """Usuario con su rol precargado; `None` si no existe."""
    return (
        db.execute(
            select(Usuario)
            .options(joinedload(Usuario.rol))
            .where(Usuario.usuario_id == usuario_id)
        )
        .scalars()
        .first()
    )


def _admins_de_institucion(db: Session, institucion_id: str | None) -> Set[int]:
    """Administradores de la institucion del ticket (alta, edicion, etc.)."""
    if not institucion_id:
        return set()
    filas = (
        db.execute(
            select(Usuario.usuario_id)
            .join(Rol, Rol.rol_id == Usuario.rol_id)
            .join(
                Departamento,
                Departamento.departamento_id == Usuario.departamento_id,
            )
            .where(Departamento.institucion_id == institucion_id)
            .where(
                func.lower(func.trim(Rol.nombre_rol)) == _ROL_ADMINISTRADOR
            )
            .order_by(Usuario.usuario_id)
        )
        .scalars()
        .all()
    )
    return set(filas)


def _bodegueros_de_sede(
    db: Session, institucion_id: str | None, sede_id: int | None
) -> Set[int]:
    """Bodegueros operativos de la sede del ticket; nunca los de otra sede."""
    if not institucion_id or sede_id is None:
        return set()
    filas = (
        db.execute(
            select(Usuario.usuario_id)
            .join(Rol, Rol.rol_id == Usuario.rol_id)
            .join(
                Departamento,
                Departamento.departamento_id == Usuario.departamento_id,
            )
            .where(Departamento.institucion_id == institucion_id)
            .where(Usuario.sede_id == sede_id)
            .where(func.lower(func.trim(Rol.nombre_rol)) == _ROL_BODEGUERO)
            .order_by(Usuario.usuario_id)
        )
        .scalars()
        .all()
    )
    return set(filas)


def _dueno(db: Session, ticket: Ticket) -> int | None:
    """Dueño Solicitante del ticket, o `None` si su rol no es Solicitante.

    Un ticket legado creado por un Administrador o un Bodeguero no genera aviso
    al dueño (§5 regla 3); conserva los avisos de los roles operativos.
    """
    usuario = _cargar_usuario_con_rol(db, ticket.usuario_id)
    if usuario is None or _rol_de(usuario) != _ROL_SOLICITANTE:
        return None
    return usuario.usuario_id


def _conjunto_dueno(db: Session, ticket: Ticket) -> Set[int]:
    dueno = _dueno(db, ticket)
    return {dueno} if dueno is not None else set()


def _nombre_estado_por_id(
    db: Session, estado_id: int | None
) -> str | None:
    """Nombre canonico normalizado de un estado, o `None` si no se resuelve."""
    if estado_id is None:
        return None
    estado = db.get(EstadoTicket, estado_id)
    nombre = getattr(estado, "nombre", None)
    if not isinstance(nombre, str):
        return None
    return nombre.strip().casefold() or None


# ---------------------------------------------------------------------------
# Audiencia cerrada por tipo (spec §5 y §9)
# ---------------------------------------------------------------------------


def _destinatarios_de(
    db: Session,
    tipo: str,
    ticket: Ticket,
    actor: Usuario,
    estado_origen_id: int | None,
) -> Set[int]:
    """Conjunto de destinatarios de **esta** mutacion, sin excluir al actor.

    La audiencia se resuelve con el ticket ya persistido: institucion del aviso,
    dueño Solicitante y Bodegueros de la sede. El actor se excluye despues, en
    `_insertar_filas`, y el conjunto se deduplica por `usuario_id`.
    """
    institucion_id = ticket.institucion_id
    rol_actor = _rol_de(actor)

    if tipo == TIPO_CREADO:
        return _admins_de_institucion(db, institucion_id)

    if tipo == TIPO_EDITADO:
        # AC-24: edita el Solicitante -> Admin(es); edita el Admin -> dueño.
        # El Bodeguero no recibe aviso de edicion y el actor se excluye luego.
        if rol_actor == _ROL_SOLICITANTE:
            return _admins_de_institucion(db, institucion_id)
        if rol_actor == _ROL_ADMINISTRADOR:
            return _conjunto_dueno(db, ticket)
        return set()

    if tipo == TIPO_APROBADO:
        return _conjunto_dueno(db, ticket) | _bodegueros_de_sede(
            db, institucion_id, ticket.sede_id
        )

    if tipo == TIPO_RETIRADO:
        return _conjunto_dueno(db, ticket) | _admins_de_institucion(
            db, institucion_id
        )

    if tipo == TIPO_CONFIRMADO:
        return _admins_de_institucion(
            db, institucion_id
        ) | _bodegueros_de_sede(db, institucion_id, ticket.sede_id)

    if tipo in TIPOS_CON_MOTIVO:
        # AC-25: `EnRevision` -> dueño + Admin(s), nunca Bodeguero;
        # `EnCurso`/`Cerrado` -> dueño + Admin(s) + Bodeguero(s) de la sede.
        estado_origen = _nombre_estado_por_id(db, estado_origen_id)
        if estado_origen is None:
            raise ValueError(
                "La anulación y el rechazo requieren un estado de origen "
                "válido para resolver la audiencia"
            )
        destinatarios = _conjunto_dueno(db, ticket) | _admins_de_institucion(
            db, institucion_id
        )
        if estado_origen == _NOMBRE_ESTADO_EN_REVISION:
            return destinatarios
        if estado_origen in {_NOMBRE_ESTADO_EN_CURSO, _NOMBRE_ESTADO_CERRADO}:
            return destinatarios | _bodegueros_de_sede(
                db, institucion_id, ticket.sede_id
            )
        raise ValueError(
            f"Estado de origen no soportado para anulación/rechazo: "
            f"{estado_origen!r}"
        )

    if tipo == TIPO_CAMBIO_ESTADO:
        return (
            _conjunto_dueno(db, ticket)
            | _bodegueros_de_sede(db, institucion_id, ticket.sede_id)
            | _admins_de_institucion(db, institucion_id)
        )

    if tipo == TIPO_DESBLOQUEADO:
        # D-5/AC-10: solo el dueño; ni el Bodeguero actor ni otros Bodegueros.
        return _conjunto_dueno(db, ticket)

    raise ValueError(f"Tipo de notificación sin audiencia definida: {tipo!r}")


# ---------------------------------------------------------------------------
# Escritura transaccional
# ---------------------------------------------------------------------------


def _validar_detalle(tipo: str, detalle: str | None) -> str | None:
    """Normaliza el motivo: obligatorio en anulacion/rechazo, nulo en el resto."""
    if tipo not in TIPOS_CON_MOTIVO:
        return None
    if detalle is None:
        raise ValueError(
            f"El tipo {tipo!r} exige un detalle con el motivo"
        )
    texto = str(detalle).strip()
    if not texto:
        raise ValueError(
            f"El tipo {tipo!r} exige un detalle no vacío con el motivo"
        )
    if len(texto) > LONGITUD_MAXIMA_DETALLE:
        raise ValueError(
            f"El detalle de {tipo!r} supera los {LONGITUD_MAXIMA_DETALLE} "
            "caracteres"
        )
    return texto


def _insertar_filas(
    db: Session,
    tipo: str,
    ticket: Ticket,
    actor_id: int,
    destinatarios: Iterable[int],
    detalle: str | None,
) -> List[Notificacion]:
    """Inserta una fila por destinatario, excluye al actor y deduplica.

    No confirma: solo `flush()` para aflorar las restricciones dentro de la
    transaccion de la mutacion.
    """
    filas: List[Notificacion] = []
    for usuario_id in sorted({int(valor) for valor in destinatarios}):
        if usuario_id == actor_id:
            continue
        fila = Notificacion(
            institucion_id=ticket.institucion_id,
            usuario_id=usuario_id,
            ticket_id=ticket.ticket_id,
            tipo=tipo,
            actor_usuario_id=actor_id,
            detalle=detalle,
        )
        db.add(fila)
        filas.append(fila)
    if filas:
        db.flush()
    return filas


def crear_evento(
    db: Session,
    tipo: str,
    *,
    ticket: Ticket,
    actor_id: int,
    estado_origen_id: int | None = None,
    detalle: str | None = None,
) -> List[Notificacion]:
    """Crea las notificaciones de una mutacion **antes** del `commit`.

    Valida el tipo y el motivo, resuelve la audiencia con el ticket persistido,
    excluye al actor, deduplica por usuario e inserta. Un `flush` fallido se
    propaga para que la mutacion completa revierta (D-4/AC-8). Devuelve las
    filas insertadas (vacio si no hay destinatarios).
    """
    if tipo not in TIPOS_NOTIFICACION:
        raise ValueError(
            f"Tipo de notificación fuera del catálogo cerrado: {tipo!r}"
        )
    detalle_validado = _validar_detalle(tipo, detalle)
    if ticket is None:
        raise ValueError("crear_evento requiere un ticket persistido")
    if actor_id is None:
        raise ValueError("crear_evento requiere el actor de la mutación")
    if tipo in TIPOS_CON_MOTIVO and estado_origen_id is None:
        raise ValueError(
            f"El tipo {tipo!r} requiere el estado de origen de la mutación"
        )

    actor = _cargar_usuario_con_rol(db, actor_id)
    if actor is None:
        raise ValueError(
            f"El actor {actor_id!r} no existe; no se puede componer el aviso"
        )

    destinatarios = _destinatarios_de(
        db, tipo, ticket, actor, estado_origen_id
    )
    return _insertar_filas(
        db, tipo, ticket, actor_id, destinatarios, detalle_validado
    )


def crear_desbloqueos(
    db: Session, tickets: Iterable[Ticket], actor_id: int
) -> List[Notificacion]:
    """Fan-out `pedido_desbloqueado` por `(pedido, dueño)`.

    Se usa en la recepcion de OC, la entrada manual de stock y la devolucion de
    stock de la anulacion. Solo los dueños reciben; el Bodeguero actor y los
    demas Bodegueros no (§5 regla 6/AC-10). Un ticket repetido en la misma
    llamada no duplica su fila.
    """
    vistos: set[int] = set()
    filas: List[Notificacion] = []
    for ticket in tickets or ():
        if ticket is None or ticket.ticket_id in vistos:
            continue
        vistos.add(ticket.ticket_id)
        filas.extend(
            crear_evento(
                db,
                TIPO_DESBLOQUEADO,
                ticket=ticket,
                actor_id=actor_id,
            )
        )
    return filas


# ---------------------------------------------------------------------------
# Texto derivado (D-3/TD-7 y catálogo de §5)
# ---------------------------------------------------------------------------


def _nombre_estado_de_ticket(ticket: Ticket | None) -> str:
    estado = getattr(ticket, "estado", None)
    nombre = getattr(estado, "nombre", None)
    return nombre.strip() if isinstance(nombre, str) else ""


def _texto_de(
    notificacion: Notificacion, rol_destinatario: str | None
) -> tuple[str, str]:
    """Compone `(titulo, mensaje)` del hecho guardado, sin copiarlo en la fila.

    `pedido_aprobado` y `pedido_retirado` cambian el titulo segun el rol del
    destinatario (TD-7): el Bodeguero y el dueño ven la accion que les toca; el
    Administrador ve el aviso informativo. El resto usa el texto de §5.
    """
    tipo = getattr(notificacion, "tipo", "")
    ticket = getattr(notificacion, "ticket", None)
    actor = getattr(notificacion, "actor", None)
    numero = getattr(ticket, "ticket_id", "")
    asunto = (getattr(ticket, "asunto", "") or "").strip()
    actor_nombre = _nombre_completo(actor)
    rol = (rol_destinatario or "").strip().casefold()

    if tipo == TIPO_CREADO:
        return (
            "Nuevo pedido por aprobar",
            f"El Solicitante {actor_nombre} creó el pedido #{numero} "
            f"«{asunto}».",
        )
    if tipo == TIPO_EDITADO:
        return (
            "Pedido editado",
            f"{actor_nombre} editó el pedido #{numero} «{asunto}».",
        )
    if tipo == TIPO_APROBADO:
        titulo = (
            "Pendiente de retiro"
            if rol == _ROL_BODEGUERO
            else "Pedido aprobado"
        )
        return (
            titulo,
            f"El pedido #{numero} «{asunto}» fue aprobado.",
        )
    if tipo == TIPO_RETIRADO:
        titulo = (
            "Pendiente de confirmar entrega"
            if rol == _ROL_SOLICITANTE
            else "Pedido retirado"
        )
        return (
            titulo,
            f"El Bodeguero {actor_nombre} retiró el pedido #{numero} "
            f"«{asunto}».",
        )
    if tipo == TIPO_CONFIRMADO:
        return (
            "Entrega confirmada",
            f"El Solicitante {actor_nombre} confirmó la entrega del pedido "
            f"#{numero} «{asunto}».",
        )
    if tipo == TIPO_ANULADO:
        motivo = (getattr(notificacion, "detalle", None) or "").strip()
        sufijo = f": {motivo}" if motivo else ""
        return (
            "Pedido anulado",
            f"{actor_nombre} anuló el pedido #{numero} «{asunto}»{sufijo}.",
        )
    if tipo == TIPO_RECHAZADO:
        motivo = (getattr(notificacion, "detalle", None) or "").strip()
        sufijo = f": {motivo}" if motivo else ""
        return (
            "Pedido rechazado",
            f"{actor_nombre} rechazó el pedido #{numero} «{asunto}»{sufijo}.",
        )
    if tipo == TIPO_CAMBIO_ESTADO:
        return (
            "Pedido actualizado",
            f"El pedido #{numero} «{asunto}» pasó a "
            f"{_nombre_estado_de_ticket(ticket)}.",
        )
    if tipo == TIPO_DESBLOQUEADO:
        return (
            "Stock disponible",
            f"El pedido #{numero} «{asunto}» ya tiene stock disponible.",
        )
    # El CHECK del DDL impide otros tipos; se degrada sin romper la campana.
    return (str(tipo), "")


# ---------------------------------------------------------------------------
# Lectura personal
# ---------------------------------------------------------------------------


def contar_no_leidas(db: Session, usuario_id: int) -> int:
    """No leídas del usuario, contadas en el servidor (fuente del badge)."""
    total = db.scalar(
        select(func.count())
        .select_from(Notificacion)
        .where(
            Notificacion.usuario_id == usuario_id,
            Notificacion.leida.is_(False),
        )
    )
    return int(total or 0)


def _contar_todas(db: Session, usuario_id: int) -> int:
    total = db.scalar(
        select(func.count())
        .select_from(Notificacion)
        .where(Notificacion.usuario_id == usuario_id)
    )
    return int(total or 0)


def _respuesta_de(
    notificacion: Notificacion,
    rol_destinatario: str | None,
    accion_pendiente: str | None = None,
) -> NotificacionRespuesta:
    """DTO del item con el texto derivado y el seam de `accion_pendiente`."""
    titulo, mensaje = _texto_de(notificacion, rol_destinatario)
    return NotificacionRespuesta(
        notificacion_id=notificacion.notificacion_id,
        tipo=notificacion.tipo,
        titulo=titulo,
        mensaje=mensaje,
        ticket_id=notificacion.ticket_id,
        leida=notificacion.leida,
        fecha_creacion=notificacion.fecha_creacion,
        fecha_lectura=notificacion.fecha_lectura,
        accion_pendiente=accion_pendiente,
    )


def _consulta_pagina(usuario_id: int):
    """Consulta de la pagina con los joins necesarios y sin N+1.

    El ticket, su estado y el actor se cargan en la misma consulta: el texto
    derivado y el proximo calculo de accion no vuelven a la base por fila.
    """
    return (
        select(Notificacion)
        .options(
            joinedload(Notificacion.ticket).joinedload(Ticket.estado),
            joinedload(Notificacion.actor),
        )
        .where(Notificacion.usuario_id == usuario_id)
        .order_by(
            Notificacion.fecha_creacion.desc(),
            Notificacion.notificacion_id.desc(),
        )
    )


def _acciones_pendientes(
    db: Session,
    notificaciones: Iterable[Notificacion],
    identidad: IdentidadAutenticada,
    capacidades: CapacidadesAccion | None,
) -> dict[int, str | None]:
    """`accion_pendiente` por `ticket_id` para todos los avisos de una lectura.

    Import local de `ticket_service` (TD-6): ese modulo importa este servicio en
    su cabecera y la carga diferida evita el ciclo. La llamada es **en lote**,
    con una sola carga del read model de proceso por pagina, no una por aviso.
    """
    from app.services import ticket_service

    tickets: dict[int, Ticket] = {}
    for notificacion in notificaciones:
        ticket = getattr(notificacion, "ticket", None)
        if ticket is not None:
            tickets.setdefault(ticket.ticket_id, ticket)
    if not tickets:
        return {}
    return ticket_service.calcular_acciones_para_tickets(
        db, list(tickets.values()), identidad, capacidades
    )


def listar_notificaciones(
    db: Session,
    identidad: IdentidadAutenticada,
    limite: int = 20,
    desplazamiento: int = 0,
    capacidades: CapacidadesAccion | None = None,
) -> NotificacionesRespuesta:
    """Pagina personal del usuario autenticado (spec §8.1/AC-3/AC-22).

    El filtro por `usuario_id` sale de la identidad, nunca de la query del
    cliente. `total` y `no_leidas` son del usuario completo, no de la pagina.
    `capacidades` se inyecta desde el endpoint (`CapacidadesAccion`) para
    calcular `accion_pendiente` con la misma matriz del read model del pedido;
    por defecto ambas capacidades estan encendidas (plan 016, TD-14).
    """
    if identidad is None or identidad.usuario is None:
        raise ValueError("listar_notificaciones requiere una identidad autenticada")

    usuario_id = identidad.usuario.usuario_id
    rol_destinatario = permisos.nombre_rol_de(identidad)

    filas = (
        db.execute(
            _consulta_pagina(usuario_id)
            .limit(limite)
            .offset(desplazamiento)
        )
        .scalars()
        .all()
    )
    acciones = _acciones_pendientes(db, filas, identidad, capacidades)

    return NotificacionesRespuesta(
        no_leidas=contar_no_leidas(db, usuario_id),
        total=_contar_todas(db, usuario_id),
        notificaciones=[
            _respuesta_de(
                fila, rol_destinatario, acciones.get(fila.ticket_id)
            )
            for fila in filas
        ],
    )


def marcar_leida(
    db: Session, notificacion_id: int, identidad: IdentidadAutenticada
) -> MarcarLeidaRespuesta:
    """Marca una notificacion propia; idempotente y con 404 oculto (D-8).

    El bloqueo se toma sobre la fila de notificacion (sin joins, para que
    PostgreSQL no rechace `FOR UPDATE` sobre el lado nullable de un `LEFT JOIN`)
    y despues se carga el read model completo. Si ya estaba leida no se
    reescribe `fecha_lectura` (AC-4).
    """
    if identidad is None or identidad.usuario is None:
        raise ValueError("marcar_leida requiere una identidad autenticada")

    usuario_id = identidad.usuario.usuario_id
    bloqueada = db.execute(
        select(Notificacion.notificacion_id)
        .where(
            Notificacion.notificacion_id == notificacion_id,
            Notificacion.usuario_id == usuario_id,
        )
        .with_for_update()
    ).scalar_one_or_none()
    if bloqueada is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=DETALLE_NOTIFICACION_NO_ENCONTRADA,
        )

    fila = (
        db.execute(
            _consulta_pagina(usuario_id).where(
                Notificacion.notificacion_id == bloqueada
            )
        )
        .scalars()
        .one()
    )
    if not fila.leida:
        fila.leida = True
        fila.fecha_lectura = func.current_timestamp()
    db.commit()

    # El commit expira el objeto; se relee con `populate_existing` para que el
    # DTO lleve la `fecha_lectura` que realmente quedo en la base.
    actualizada = (
        db.execute(
            _consulta_pagina(usuario_id)
            .where(Notificacion.notificacion_id == bloqueada)
            .execution_options(populate_existing=True)
        )
        .scalars()
        .one()
    )
    return MarcarLeidaRespuesta(
        notificacion=_respuesta_de(
            actualizada, permisos.nombre_rol_de(identidad)
        ),
        no_leidas=contar_no_leidas(db, usuario_id),
    )


def marcar_todas(
    db: Session, identidad: IdentidadAutenticada
) -> MarcarTodasRespuesta:
    """Marca todas las no leidas del usuario y devuelve el contador real (D-8).

    El `UPDATE` se acota por `usuario_id` y `leida = false`; `rowcount` es
    `actualizadas`. El contador se lee **despues** del commit (TD-13), de modo
    que una notificacion concurrente ya confirmada puede dejarlo > 0.
    """
    if identidad is None or identidad.usuario is None:
        raise ValueError("marcar_todas requiere una identidad autenticada")

    usuario_id = identidad.usuario.usuario_id
    resultado = db.execute(
        update(Notificacion)
        .where(
            Notificacion.usuario_id == usuario_id,
            Notificacion.leida.is_(False),
        )
        .values(leida=True, fecha_lectura=func.current_timestamp())
        .execution_options(synchronize_session=False)
    )
    actualizadas = resultado.rowcount or 0
    db.commit()
    return MarcarTodasRespuesta(
        actualizadas=actualizadas,
        no_leidas=contar_no_leidas(db, usuario_id),
    )
