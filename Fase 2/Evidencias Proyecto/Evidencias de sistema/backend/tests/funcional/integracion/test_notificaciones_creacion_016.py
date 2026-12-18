"""T2 (Feature 016): escritura y lectura base de notificaciones.

Seam bajo prueba: las funciones publicas de `notificacion_service` sobre el
motor SQLite en memoria. T2 aun no cablea mutaciones ni endpoints (T3/T4): aqui
se acredita el nucleo que esas capas consumiran:

* `crear_evento` inserta una fila por destinatario de la mutacion, excluye al
  actor, deduplica y **no** confirma la transaccion;
* la audiencia de §5 para los nueve tipos, incluido el Bodeguero de la sede, el
  dueño solo si es Solicitante y la matriz de anulacion/rechazo por estado de
  origen;
* `crear_desbloqueos` fan-out por `(pedido, dueño)`;
* el listado con orden, paginacion, `total`/`no_leidas`, filtro por usuario y
  textos derivados;
* marcar una (idempotente, 404 oculto) y todas (contador real posterior);
* T4: el alta (`POST /tickets/`) crea `pedido_creado` en su transaccion;
* T7: las cinco mutaciones restantes (edicion, aprobacion, retiro, confirmacion
  y cambio de estado) crean sus filas antes del `commit`, con la audiencia y la
  exclusion del actor de §5/§9, sin filas en 409/422 y sin que el bus 028 altere
  el resultado.
* T14: con el bus simulado caido la mutacion confirma, la fila persiste y la
  campana la relee por el `GET` (la notificacion no depende del transporte).

`accion_pendiente` se calcula desde T10 con la matriz de §6: este modulo fija su
presencia en el DTO y el caso del alta (Solicitante dueño en `EnRevision`, sin
accion); la matriz completa vive en `test_accion_pendiente_016.py`.
"""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest
from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.models import HistorialTransicionTicket, Notificacion, Ticket, Usuario
from app.services import notificacion_service, ticket_service

from tests.funcional.integracion._soporte_ciclo_vida_013 import (
    payload_alta,
    sembrar_mundo_013,
    sembrar_ticket,
)
from tests.funcional.integracion._soporte_sede_011 import (
    asignar_sede_a_usuario,
    crear_sede,
    crear_stock_sede,
    identidad,
    leer_stock_sede,
    sesion,
)


# ---------------------------------------------------------------------------
# Mundo de prueba: INST01 con dos Administradores, un Solicitante dueño y dos
# Bodegueros de la sede del ticket, mas un Bodeguero de otra sede.
# ---------------------------------------------------------------------------


def _crear_usuario(
    motor,
    datos,
    *,
    rol_id: int,
    correo: str,
    nombre: str,
    apellido: str = "016",
    sede_id: int | None = None,
) -> int:
    """Usuario persistido del departamento de `datos` con el rol y sede dados."""
    with sesion(motor) as db:
        usuario = Usuario(
            nombre=nombre,
            apellido=apellido,
            correo=correo,
            departamento_id=datos["departamento_id"],
            rol_id=rol_id,
            sede_id=sede_id,
        )
        db.add(usuario)
        db.commit()
        db.refresh(usuario)
        return usuario.usuario_id


@pytest.fixture
def mundo(motor, dos_instituciones):
    """INST01 con la sede del ticket y los actores de la audiencia de §5."""
    datos = sembrar_mundo_013(motor, dos_instituciones, con_stock=False)
    usuarios = datos["usuarios_inst01"]
    asignar_sede_a_usuario(motor, usuarios["Bodeguero"], datos["sede_id"])

    admin_2 = _crear_usuario(
        motor,
        datos,
        rol_id=datos["rol_id"],
        correo="admin.dos.016@compustock.cl",
        nombre="Beatriz",
        apellido="Admin",
    )
    bodeguero_2 = _crear_usuario(
        motor,
        datos,
        rol_id=datos["rol_bodeguero_id"],
        correo="bodeguero.dos.016@compustock.cl",
        nombre="Bruno",
        apellido="Bodega",
        sede_id=datos["sede_id"],
    )
    sede_otra = crear_sede(
        motor, institucion_id=datos["inst_propia"], nombre="Sede Norte 016"
    )
    bodeguero_otra_sede = _crear_usuario(
        motor,
        datos,
        rol_id=datos["rol_bodeguero_id"],
        correo="bodeguero.norte.016@compustock.cl",
        nombre="Nora",
        apellido="Norte",
        sede_id=sede_otra,
    )

    return {
        **datos,
        "admin_2": admin_2,
        "bodeguero_2": bodeguero_2,
        "sede_otra": sede_otra,
        "bodeguero_otra_sede": bodeguero_otra_sede,
        "admins": {datos["usuario_id"], admin_2},
        "bodegueros_sede": {usuarios["Bodeguero"], bodeguero_2},
        "dueno": usuarios["Solicitante"],
    }


def _sembrar_ticket(
    motor,
    mundo,
    *,
    estado: str = "EnRevision",
    usuario_id: int | None = None,
    asunto: str = "Cuadernos 016",
    sede_id: int | None = None,
) -> int:
    """Ticket con un detalle en el estado pedido y la sede del mundo."""
    return sembrar_ticket(
        motor,
        mundo,
        usuario_id=usuario_id if usuario_id is not None else mundo["dueno"],
        estado_id=mundo["estados"][estado],
        sede_id=sede_id if sede_id is not None else mundo["sede_id"],
        asunto=asunto,
    )


def _destinatarios_de(
    motor,
    mundo,
    *,
    tipo: str,
    actor_id: int,
    estado: str = "EnRevision",
    usuario_id: int | None = None,
    estado_origen: str | None = None,
    detalle: str | None = None,
) -> set[int]:
    """Ejecuta `crear_evento` sobre un ticket sembrado y devuelve los destinatarios."""
    ticket_id = _sembrar_ticket(
        motor, mundo, estado=estado, usuario_id=usuario_id
    )
    with sesion(motor) as db:
        ticket = db.get(Ticket, ticket_id)
        filas = notificacion_service.crear_evento(
            db,
            tipo,
            ticket=ticket,
            actor_id=actor_id,
            estado_origen_id=(
                mundo["estados"][estado_origen] if estado_origen else None
            ),
            detalle=detalle,
        )
        destinatarios = {fila.usuario_id for fila in filas}
        assert all(fila.ticket_id == ticket_id for fila in filas)
        assert actor_id not in destinatarios
        db.rollback()
    return destinatarios


# ---------------------------------------------------------------------------
# Audiencia de §5 por tipo
# ---------------------------------------------------------------------------


def test_alta_avisa_a_los_administradores_y_no_al_bodeguero(motor, mundo):
    """§5: alta -> Administrador(es); el Solicitante actor queda excluido."""
    destinatarios = _destinatarios_de(
        motor,
        mundo,
        tipo=notificacion_service.TIPO_CREADO,
        actor_id=mundo["dueno"],
    )

    assert destinatarios == mundo["admins"]
    assert mundo["bodegueros_sede"].isdisjoint(destinatarios)


def test_alta_guarda_el_hecho_y_deja_el_detalle_nulo(motor, mundo):
    """D-3/§5: la fila guarda tipo, ticket, actor e institucion; no el texto."""
    ticket_id = _sembrar_ticket(motor, mundo)
    with sesion(motor) as db:
        ticket = db.get(Ticket, ticket_id)
        filas = notificacion_service.crear_evento(
            db,
            notificacion_service.TIPO_CREADO,
            ticket=ticket,
            actor_id=mundo["dueno"],
            detalle="no aplica a este tipo",
        )
        assert len(filas) == 2
        for fila in filas:
            assert fila.tipo == "pedido_creado"
            assert fila.detalle is None
            assert fila.institucion_id == mundo["inst_propia"]
            assert fila.actor_usuario_id == mundo["dueno"]
            assert fila.leida is False
            assert fila.fecha_lectura is None
        db.rollback()


def test_edicion_del_solicitante_avisa_a_los_administradores(motor, mundo):
    """AC-24/§5: edita el Solicitante -> Admin(es); Bodeguero no recibe."""
    destinatarios = _destinatarios_de(
        motor,
        mundo,
        tipo=notificacion_service.TIPO_EDITADO,
        actor_id=mundo["dueno"],
    )

    assert destinatarios == mundo["admins"]
    assert mundo["bodegueros_sede"].isdisjoint(destinatarios)


def test_edicion_del_administrador_avisa_al_dueno(motor, mundo):
    """AC-24/§5: edita el Administrador -> dueño; el actor y el Bodeguero no."""
    destinatarios = _destinatarios_de(
        motor,
        mundo,
        tipo=notificacion_service.TIPO_EDITADO,
        actor_id=mundo["usuario_id"],
    )

    assert destinatarios == {mundo["dueno"]}
    assert mundo["admin_2"] not in destinatarios
    assert mundo["bodegueros_sede"].isdisjoint(destinatarios)


def test_aprobacion_avisa_al_dueno_y_a_los_bodegueros_de_la_sede(motor, mundo):
    """§5: aprobacion -> dueño + Bodeguero(s) de la sede; nada de Administradores."""
    destinatarios = _destinatarios_de(
        motor,
        mundo,
        tipo=notificacion_service.TIPO_APROBADO,
        actor_id=mundo["usuario_id"],
        estado="EnCurso",
    )

    assert destinatarios == {mundo["dueno"]} | mundo["bodegueros_sede"]
    assert mundo["bodeguero_otra_sede"] not in destinatarios
    assert mundo["admin_2"] not in destinatarios


def test_retiro_avisa_al_dueno_y_a_los_administradores(motor, mundo):
    """§5: retiro -> dueño + Admin(s); el Bodeguero actor queda excluido."""
    actor = mundo["usuarios_inst01"]["Bodeguero"]
    destinatarios = _destinatarios_de(
        motor,
        mundo,
        tipo=notificacion_service.TIPO_RETIRADO,
        actor_id=actor,
        estado="Cerrado",
    )

    assert destinatarios == {mundo["dueno"]} | mundo["admins"]
    assert mundo["bodeguero_2"] not in destinatarios
    assert mundo["bodeguero_otra_sede"] not in destinatarios


def test_confirmacion_avisa_a_administradores_y_bodegueros(motor, mundo):
    """§5: confirmacion -> Admin(s) + Bodeguero(s); el Solicitante actor no recibe."""
    destinatarios = _destinatarios_de(
        motor,
        mundo,
        tipo=notificacion_service.TIPO_CONFIRMADO,
        actor_id=mundo["dueno"],
        estado="Cerrado",
    )

    assert destinatarios == mundo["admins"] | mundo["bodegueros_sede"]
    assert mundo["dueno"] not in destinatarios


@pytest.mark.parametrize("tipo", [
    notificacion_service.TIPO_ANULADO,
    notificacion_service.TIPO_RECHAZADO,
])
def test_anulacion_y_rechazo_en_revision_no_avisan_al_bodeguero(
    motor, mundo, tipo
):
    """AC-25/§5: en `EnRevision` -> dueño + Admin(s); Bodeguero no."""
    destinatarios = _destinatarios_de(
        motor,
        mundo,
        tipo=tipo,
        actor_id=mundo["usuario_id"],
        estado="EnRevision",
        estado_origen="EnRevision",
        detalle="Motivo de la operacion",
    )

    assert destinatarios == {mundo["dueno"], mundo["admin_2"]}
    assert mundo["bodegueros_sede"].isdisjoint(destinatarios)


def test_anulacion_en_cerrado_avisa_al_bodeguero_de_la_sede(motor, mundo):
    """AC-25/§5: `Cerrado` -> dueño + Admin(s) + Bodeguero(s) de la sede."""
    destinatarios = _destinatarios_de(
        motor,
        mundo,
        tipo=notificacion_service.TIPO_ANULADO,
        actor_id=mundo["usuario_id"],
        estado="Cerrado",
        estado_origen="Cerrado",
        detalle="Devolucion administrativa",
    )

    assert destinatarios == (
        {mundo["dueno"], mundo["admin_2"]} | mundo["bodegueros_sede"]
    )
    assert mundo["bodeguero_otra_sede"] not in destinatarios


def test_rechazo_en_encurso_avisa_al_bodeguero_de_la_sede(motor, mundo):
    """§5: `EnCurso` (regla implementada; hoy el endpoint responde 409)."""
    destinatarios = _destinatarios_de(
        motor,
        mundo,
        tipo=notificacion_service.TIPO_RECHAZADO,
        actor_id=mundo["usuario_id"],
        estado="EnCurso",
        estado_origen="EnCurso",
        detalle="Sin stock comprometido",
    )

    assert destinatarios == (
        {mundo["dueno"], mundo["admin_2"]} | mundo["bodegueros_sede"]
    )


def test_anulacion_por_el_dueno_avisa_solo_al_administrador(motor, mundo):
    """AC-25: el actor dueño se excluye y no hay auto-aviso."""
    destinatarios = _destinatarios_de(
        motor,
        mundo,
        tipo=notificacion_service.TIPO_ANULADO,
        actor_id=mundo["dueno"],
        estado="EnRevision",
        estado_origen="EnRevision",
        detalle="Ya no se necesita",
    )

    assert destinatarios == mundo["admins"]


def test_cambio_de_estado_avisa_al_dueno_bodegueros_y_admin_no_actor(motor, mundo):
    """§5: dueño + Bodeguero(s) de la sede + Admin(s) no actor."""
    destinatarios = _destinatarios_de(
        motor,
        mundo,
        tipo=notificacion_service.TIPO_CAMBIO_ESTADO,
        actor_id=mundo["usuario_id"],
        estado="EnCurso",
    )

    assert destinatarios == (
        {mundo["dueno"], mundo["admin_2"]} | mundo["bodegueros_sede"]
    )


def test_desbloqueo_avisa_solo_al_dueno(motor, mundo):
    """AC-10/§5: desbloqueo -> solo el dueño; ningun Bodeguero ni Admin."""
    destinatarios = _destinatarios_de(
        motor,
        mundo,
        tipo=notificacion_service.TIPO_DESBLOQUEADO,
        actor_id=mundo["usuarios_inst01"]["Bodeguero"],
        estado="EnCurso",
    )

    assert destinatarios == {mundo["dueno"]}
    assert mundo["bodegueros_sede"].isdisjoint(destinatarios)
    assert mundo["admins"].isdisjoint(destinatarios)


def test_un_ticket_legado_sin_dueno_solicitante_no_avisa_al_dueno(motor, mundo):
    """§5 regla 3: el dueño solo cuenta si su rol es Solicitante."""
    destinatarios = _destinatarios_de(
        motor,
        mundo,
        tipo=notificacion_service.TIPO_APROBADO,
        actor_id=mundo["admin_2"],
        estado="EnCurso",
        usuario_id=mundo["usuario_id"],
    )

    assert destinatarios == mundo["bodegueros_sede"]
    assert mundo["usuario_id"] not in destinatarios


# ---------------------------------------------------------------------------
# Deduplicacion, fan-out y transaccion
# ---------------------------------------------------------------------------


def test_crear_evento_deduplica_por_usuario(motor, mundo, monkeypatch):
    """§5 regla 5: una fila por mutacion y destinatario, aunque se repita."""
    ticket_id = _sembrar_ticket(motor, mundo)
    with sesion(motor) as db:
        ticket = db.get(Ticket, ticket_id)
        monkeypatch.setattr(
            notificacion_service,
            "_destinatarios_de",
            lambda *args, **kwargs: [
                mundo["bodeguero_2"],
                mundo["bodeguero_2"],
                mundo["admin_2"],
            ],
        )
        filas = notificacion_service.crear_evento(
            db,
            notificacion_service.TIPO_CREADO,
            ticket=ticket,
            actor_id=mundo["dueno"],
        )

        assert [fila.usuario_id for fila in filas] == sorted(
            {mundo["bodeguero_2"], mundo["admin_2"]}
        )
        db.rollback()


def test_crear_desbloqueos_crea_una_fila_por_pedido_y_dueno(motor, mundo):
    """§5 regla 6/AC-10: N pedidos del mismo dueño -> N filas, no un agregado."""
    primero = _sembrar_ticket(motor, mundo, estado="EnCurso")
    segundo = _sembrar_ticket(motor, mundo, estado="EnCurso")
    actor = mundo["usuarios_inst01"]["Bodeguero"]

    with sesion(motor) as db:
        tickets = [
            db.get(Ticket, primero),
            db.get(Ticket, segundo),
            db.get(Ticket, primero),  # repetido: no debe duplicar (pedido, dueño)
        ]
        filas = notificacion_service.crear_desbloqueos(db, tickets, actor)

        assert len(filas) == 2
        assert {(fila.ticket_id, fila.usuario_id) for fila in filas} == {
            (primero, mundo["dueno"]),
            (segundo, mundo["dueno"]),
        }
        assert all(fila.tipo == "pedido_desbloqueado" for fila in filas)
        assert all(fila.usuario_id == mundo["dueno"] for fila in filas)
        assert actor not in {fila.usuario_id for fila in filas}
        db.rollback()


def test_crear_evento_no_confirma_la_transaccion(motor, mundo, monkeypatch):
    """AC-8: el commit lo hace la mutacion que llama; aqui solo hay flush."""
    ticket_id = _sembrar_ticket(motor, mundo)

    def _commit_prohibido(*_args, **_kwargs):
        raise AssertionError("crear_evento no debe confirmar la transaccion")

    with sesion(motor) as db:
        ticket = db.get(Ticket, ticket_id)
        monkeypatch.setattr(db, "commit", _commit_prohibido)

        filas = notificacion_service.crear_evento(
            db,
            notificacion_service.TIPO_CREADO,
            ticket=ticket,
            actor_id=mundo["dueno"],
        )
        assert len(filas) == 2
        assert db.scalar(
            select(func.count())
            .select_from(Notificacion)
            .where(Notificacion.ticket_id == ticket_id)
        ) == 2
        db.rollback()

    with sesion(motor) as db:
        assert db.scalar(
            select(func.count())
            .select_from(Notificacion)
            .where(Notificacion.ticket_id == ticket_id)
        ) == 0


def test_un_flush_fallido_propaga_la_excepcion(motor, mundo, monkeypatch):
    """AC-8: una restriccion fallida aflora para que la mutacion revierta.

    Se fuerza un destinatario inexistente: la FK `usuario_id` falla en el
    `flush()` real del servicio (no en una validacion previa), de modo que la
    mutacion que lo invoca pueda revertir la transaccion completa.
    """
    ticket_id = _sembrar_ticket(motor, mundo)

    with sesion(motor) as db:
        ticket = db.get(Ticket, ticket_id)
        monkeypatch.setattr(
            notificacion_service,
            "_destinatarios_de",
            lambda *args, **kwargs: {999_999},
        )
        with pytest.raises(IntegrityError):
            notificacion_service.crear_evento(
                db,
                notificacion_service.TIPO_CREADO,
                ticket=ticket,
                actor_id=mundo["dueno"],
            )
        db.rollback()


@pytest.mark.parametrize(
    "tipo",
    [notificacion_service.TIPO_ANULADO, notificacion_service.TIPO_RECHAZADO],
)
def test_anulacion_y_rechazo_exigen_motivo_valido(motor, mundo, tipo):
    """§7.1/§9: `detalle` obligatorio (no vacio, <= 500) en anulacion y rechazo."""
    ticket_id = _sembrar_ticket(motor, mundo)
    with sesion(motor) as db:
        ticket = db.get(Ticket, ticket_id)
        for detalle in (None, "   ", "x" * 501):
            with pytest.raises(ValueError):
                notificacion_service.crear_evento(
                    db,
                    tipo,
                    ticket=ticket,
                    actor_id=mundo["usuario_id"],
                    estado_origen_id=mundo["estados"]["EnRevision"],
                    detalle=detalle,
                )
        db.rollback()


def test_un_tipo_fuera_del_catalogo_es_un_error_del_servicio(motor, mundo):
    """§5: el catalogo es cerrado; un tipo inventado no se inserta."""
    ticket_id = _sembrar_ticket(motor, mundo)
    with sesion(motor) as db:
        ticket = db.get(Ticket, ticket_id)
        with pytest.raises(ValueError):
            notificacion_service.crear_evento(
                db,
                "pedido_cobertura",
                ticket=ticket,
                actor_id=mundo["usuario_id"],
            )
        db.rollback()


# ---------------------------------------------------------------------------
# Listado: orden, paginacion, filtro y contadores
# ---------------------------------------------------------------------------


def _sembrar_notificacion(
    motor,
    mundo,
    *,
    usuario_id: int,
    ticket_id: int,
    tipo: str = "pedido_creado",
    actor_id: int | None = None,
    leida: bool = False,
    fecha_creacion: datetime | None = None,
    detalle: str | None = None,
) -> int:
    """Fila directa para fijar el orden y el estado de lectura del listado."""
    momento = fecha_creacion or datetime(2020, 1, 1, 12, 0, 0)
    with sesion(motor) as db:
        fila = Notificacion(
            institucion_id=mundo["inst_propia"],
            usuario_id=usuario_id,
            ticket_id=ticket_id,
            tipo=tipo,
            actor_usuario_id=(
                actor_id if actor_id is not None else mundo["dueno"]
            ),
            detalle=detalle,
            leida=leida,
            fecha_creacion=momento,
        )
        if leida:
            fila.fecha_lectura = momento
        db.add(fila)
        db.commit()
        db.refresh(fila)
        return fila.notificacion_id


def _identidad_de(mundo, rol: str, usuario_id: int):
    return identidad(rol, mundo["departamento_id"], usuario_id)


def test_listado_ordena_pagina_y_filtra_por_usuario(motor, mundo):
    """AC-3/AC-22: orden `fecha_creacion DESC, id DESC`, limites y filtro."""
    ticket_id = _sembrar_ticket(motor, mundo)
    base = datetime(2020, 1, 1, 12, 0, 0)
    primero = _sembrar_notificacion(
        motor,
        mundo,
        usuario_id=mundo["dueno"],
        ticket_id=ticket_id,
        leida=True,
        fecha_creacion=base,
    )
    segundo = _sembrar_notificacion(
        motor,
        mundo,
        usuario_id=mundo["dueno"],
        ticket_id=ticket_id,
        fecha_creacion=base + timedelta(seconds=1),
    )
    tercero = _sembrar_notificacion(
        motor,
        mundo,
        usuario_id=mundo["dueno"],
        ticket_id=ticket_id,
        fecha_creacion=base + timedelta(seconds=1),
    )
    del_admin = _sembrar_notificacion(
        motor,
        mundo,
        usuario_id=mundo["admin_2"],
        ticket_id=ticket_id,
        fecha_creacion=base + timedelta(seconds=2),
    )

    with sesion(motor) as db:
        pagina = notificacion_service.listar_notificaciones(
            db,
            _identidad_de(mundo, "Solicitante", mundo["dueno"]),
            limite=2,
            desplazamiento=0,
        )
        assert pagina.total == 3
        assert pagina.no_leidas == 2
        assert [n.notificacion_id for n in pagina.notificaciones] == [
            tercero,
            segundo,
        ]
        assert all(n.accion_pendiente is None for n in pagina.notificaciones)

        siguiente = notificacion_service.listar_notificaciones(
            db,
            _identidad_de(mundo, "Solicitante", mundo["dueno"]),
            limite=2,
            desplazamiento=2,
        )
        assert [n.notificacion_id for n in siguiente.notificaciones] == [primero]

        ajeno = notificacion_service.listar_notificaciones(
            db,
            _identidad_de(mundo, "Administrador", mundo["admin_2"]),
        )
        assert ajeno.total == 1
        assert ajeno.no_leidas == 1
        assert [n.notificacion_id for n in ajeno.notificaciones] == [del_admin]


def test_listado_deriva_el_texto_del_hecho_guardado(motor, mundo):
    """D-3: titulo/mensaje se componen al leer con ticket, actor y estado."""
    ticket_id = _sembrar_ticket(motor, mundo, asunto="Resmas A4")
    _sembrar_notificacion(
        motor,
        mundo,
        usuario_id=mundo["dueno"],
        ticket_id=ticket_id,
        tipo="pedido_creado",
        actor_id=mundo["dueno"],
    )

    with sesion(motor) as db:
        pagina = notificacion_service.listar_notificaciones(
            db, _identidad_de(mundo, "Solicitante", mundo["dueno"])
        )
        item = pagina.notificaciones[0]
        assert item.titulo == "Nuevo pedido por aprobar"
        assert item.mensaje == (
            f"El Solicitante Solicitante Inst01 creó el pedido #{ticket_id} "
            "«Resmas A4»."
        )
        assert item.tipo == "pedido_creado"
        assert item.ticket_id == ticket_id
        assert item.leida is False
        assert item.fecha_lectura is None


# ---------------------------------------------------------------------------
# Marcado de lectura
# ---------------------------------------------------------------------------


def test_marcar_leida_sella_la_fecha_y_es_idempotente(motor, mundo):
    """AC-4: sella `fecha_lectura`; repetirlo la conserva y no reescribe."""
    ticket_id = _sembrar_ticket(motor, mundo)
    propia = _sembrar_notificacion(
        motor, mundo, usuario_id=mundo["dueno"], ticket_id=ticket_id
    )
    _sembrar_notificacion(
        motor, mundo, usuario_id=mundo["dueno"], ticket_id=ticket_id
    )
    ident = _identidad_de(mundo, "Solicitante", mundo["dueno"])

    with sesion(motor) as db:
        respuesta = notificacion_service.marcar_leida(db, propia, ident)
        assert respuesta.notificacion.notificacion_id == propia
        assert respuesta.notificacion.leida is True
        assert respuesta.notificacion.fecha_lectura is not None
        assert respuesta.no_leidas == 1

        sello = respuesta.notificacion.fecha_lectura
        segunda = notificacion_service.marcar_leida(db, propia, ident)
        assert segunda.notificacion.fecha_lectura == sello
        assert segunda.no_leidas == 1


def test_marcar_leida_ajena_o_inexistente_responde_404_identico(motor, mundo):
    """AC-4/AC-7: el id ajeno y el inexistente no se distinguen."""
    ticket_id = _sembrar_ticket(motor, mundo)
    ajena = _sembrar_notificacion(
        motor, mundo, usuario_id=mundo["admin_2"], ticket_id=ticket_id
    )
    ident = _identidad_de(mundo, "Solicitante", mundo["dueno"])

    with sesion(motor) as db:
        with pytest.raises(HTTPException) as error_ajena:
            notificacion_service.marcar_leida(db, ajena, ident)
        with pytest.raises(HTTPException) as error_inexistente:
            notificacion_service.marcar_leida(db, 999_999, ident)

        assert error_ajena.value.status_code == 404
        assert error_inexistente.value.status_code == 404
        assert error_ajena.value.detail == error_inexistente.value.detail
        assert (
            error_ajena.value.detail
            == notificacion_service.DETALLE_NOTIFICACION_NO_ENCONTRADA
        )


def test_marcar_todas_solo_toca_al_usuario_y_devuelve_el_contador(motor, mundo):
    """AC-5/AC-7: actualiza solo las propias y es idempotente."""
    ticket_id = _sembrar_ticket(motor, mundo)
    for _ in range(2):
        _sembrar_notificacion(
            motor, mundo, usuario_id=mundo["dueno"], ticket_id=ticket_id
        )
    _sembrar_notificacion(
        motor, mundo, usuario_id=mundo["admin_2"], ticket_id=ticket_id
    )
    ident = _identidad_de(mundo, "Solicitante", mundo["dueno"])

    with sesion(motor) as db:
        respuesta = notificacion_service.marcar_todas(db, ident)
        assert respuesta.actualizadas == 2
        assert respuesta.no_leidas == 0
        assert notificacion_service.contar_no_leidas(db, mundo["dueno"]) == 0
        assert notificacion_service.contar_no_leidas(db, mundo["admin_2"]) == 1

        segunda = notificacion_service.marcar_todas(db, ident)
        assert segunda.actualizadas == 0
        assert segunda.no_leidas == 0


def test_marcar_todas_lee_el_contador_real_despues_del_commit(
    motor, mundo, monkeypatch
):
    """TD-13/AC-5: el contador se lee despues del commit y no se fija en 0."""
    ticket_id = _sembrar_ticket(motor, mundo)
    _sembrar_notificacion(
        motor, mundo, usuario_id=mundo["dueno"], ticket_id=ticket_id
    )
    llamadas: list[int] = []

    def _contar_concurrente(db, usuario_id: int) -> int:
        llamadas.append(usuario_id)
        return 1

    monkeypatch.setattr(
        notificacion_service, "contar_no_leidas", _contar_concurrente
    )
    with sesion(motor) as db:
        respuesta = notificacion_service.marcar_todas(
            db, _identidad_de(mundo, "Solicitante", mundo["dueno"])
        )

    assert respuesta.actualizadas == 1
    assert respuesta.no_leidas == 1
    assert llamadas == [mundo["dueno"]]


# ---------------------------------------------------------------------------
# Alta (T4): `POST /tickets/` crea `pedido_creado` en la misma transaccion
# ---------------------------------------------------------------------------

RUTA_ALTA = "/api/v1/tickets/"
RUTA_CAMPANA = "/api/v1/notificaciones/"


def _contar(motor, entidad) -> int:
    """Filas de una entidad en el motor de prueba."""
    with sesion(motor) as db:
        return db.execute(select(func.count()).select_from(entidad)).scalar_one()


def _actuar_como(
    identidad_actual,
    mundo,
    *,
    rol: str,
    usuario_id: int | None = None,
    sede_id: int | None = None,
):
    """Fija la identidad de la sesion sin recrear el `TestClient`.

    Las identidades de alta son **persistidas**: la fila de historial y la de
    notificacion llevan FK `usuario_id`, y SQLite corre con FKs activadas.
    `sede_id` solo hace falta para el Bodeguero del retiro, cuyo ambito
    operativo (`sede_del_alcance_por_rol`) exige su sede.
    """
    if usuario_id is None:
        usuario_id = mundo["dueno"]
    identidad_actual["actual"] = identidad(
        rol,
        mundo["departamento_id"],
        usuario_id=usuario_id,
        sede_id=sede_id,
    )
    return identidad_actual["actual"]


def _notificaciones_del_ticket(motor, ticket_id: int) -> list[Notificacion]:
    with sesion(motor) as db:
        return list(
            db.execute(
                select(Notificacion)
                .where(Notificacion.ticket_id == ticket_id)
                .order_by(Notificacion.usuario_id)
            )
            .scalars()
            .all()
        )


def test_el_alta_crea_pedido_creado_para_los_administradores(
    cliente, motor, mundo, identidad_actual
):
    """AC-8/AC-9/AC-10: dos Admin(s) reciben; el actor y los Bodegueros no."""
    asunto = "Cuadernos del alta 016"
    _actuar_como(identidad_actual, mundo, rol="Solicitante")

    respuesta = cliente.post(
        RUTA_ALTA,
        json=payload_alta(
            mundo, mundo["estados"]["EnRevision"], asunto=asunto
        ),
    )

    assert respuesta.status_code == 201, respuesta.text
    ticket_id = respuesta.json()["ticket_id"]

    filas = _notificaciones_del_ticket(motor, ticket_id)
    destinatarios = {fila.usuario_id for fila in filas}
    assert len(filas) == 2
    assert destinatarios == mundo["admins"]
    assert all(fila.tipo == "pedido_creado" for fila in filas)
    assert all(fila.actor_usuario_id == mundo["dueno"] for fila in filas)
    assert all(fila.institucion_id == mundo["inst_propia"] for fila in filas)
    assert all(fila.leida is False and fila.fecha_lectura is None for fila in filas)
    assert mundo["dueno"] not in destinatarios, "el actor no se auto-notifica"
    assert (
        mundo["bodegueros_sede"] | {mundo["bodeguero_otra_sede"]}
    ).isdisjoint(destinatarios), "el Bodeguero no recibe `pedido_creado`"


def test_el_alta_deja_el_detalle_nulo_y_conserva_el_201(
    cliente, motor, mundo, identidad_actual
):
    """AC-8/§9: `detalle` nulo en `pedido_creado`; el `201` no cambia."""
    _actuar_como(identidad_actual, mundo, rol="Solicitante")

    respuesta = cliente.post(
        RUTA_ALTA,
        json=payload_alta(mundo, mundo["estados"]["EnRevision"]),
    )

    assert respuesta.status_code == 201, respuesta.text
    cuerpo = respuesta.json()
    assert cuerpo["usuario_id"] == mundo["dueno"]
    assert cuerpo["estado_id"] == mundo["estados"]["EnRevision"]
    assert cuerpo["sede_id"] == mundo["sede_id"]
    assert cuerpo["etiqueta_proceso"], "el 201 sigue devolviendo el read model"
    assert {
        "explicacion_proceso",
        "stock_disponible",
        "entrega_confirmada",
        "gestionado_por_bodeguero",
        "gestionado_por_administrador",
    } <= set(cuerpo)

    filas = _notificaciones_del_ticket(motor, cuerpo["ticket_id"])
    assert filas and all(fila.detalle is None for fila in filas)


def test_un_fallo_antes_del_commit_no_deja_ticket_ni_aviso(
    cliente_sin_excepcion, motor, mundo, identidad_actual, monkeypatch
):
    """AC-8/D-4: la notificacion vive en la transaccion del alta.

    Se fuerza el fallo **despues** de insertar las filas reales y **antes** del
    `commit`, de modo que la prueba acredita que ambas escrituras revierten
    juntas: no queda ticket huerfano ni aviso sin pedido.
    """
    _actuar_como(identidad_actual, mundo, rol="Solicitante")
    tickets_antes = _contar(motor, Ticket)
    avisos_antes = _contar(motor, Notificacion)
    real = notificacion_service.crear_evento
    insertadas: list[int] = []

    def _crear_y_fallar(db, tipo, **kwargs):
        filas = real(db, tipo, **kwargs)
        insertadas.append(len(filas))
        raise RuntimeError("fallo forzado antes del commit")

    monkeypatch.setattr(
        ticket_service.notificacion_service, "crear_evento", _crear_y_fallar
    )

    respuesta = cliente_sin_excepcion.post(
        RUTA_ALTA,
        json=payload_alta(mundo, mundo["estados"]["EnRevision"]),
    )

    assert respuesta.status_code == 500, respuesta.text
    assert insertadas == [2], "las filas llegaron a insertarse antes del fallo"
    assert _contar(motor, Ticket) == tickets_antes
    assert _contar(motor, Notificacion) == avisos_antes


def test_la_campana_del_administrador_ve_el_pedido_creado(
    cliente, motor, mundo, identidad_actual
):
    """AC-9/AC-10/T3: el `GET` del Admin devuelve la fila con contadores reales."""
    asunto = "Resmas del alta 016"
    _actuar_como(identidad_actual, mundo, rol="Solicitante")
    alta = cliente.post(
        RUTA_ALTA,
        json=payload_alta(
            mundo, mundo["estados"]["EnRevision"], asunto=asunto
        ),
    )
    assert alta.status_code == 201, alta.text
    ticket_id = alta.json()["ticket_id"]

    with sesion(motor) as db:
        actor = db.get(Usuario, mundo["dueno"])
        actor_nombre = f"{actor.nombre} {actor.apellido}"

    _actuar_como(
        identidad_actual, mundo, rol="Administrador", usuario_id=mundo["usuario_id"]
    )
    campana = cliente.get(RUTA_CAMPANA)

    assert campana.status_code == 200, campana.text
    cuerpo = campana.json()
    assert cuerpo["total"] == 1
    assert cuerpo["no_leidas"] == 1
    assert len(cuerpo["notificaciones"]) == 1

    item = cuerpo["notificaciones"][0]
    assert item["tipo"] == "pedido_creado"
    assert item["ticket_id"] == ticket_id
    assert item["leida"] is False
    assert item["fecha_lectura"] is None
    assert item["titulo"] == "Nuevo pedido por aprobar"
    assert item["mensaje"] == (
        f"El Solicitante {actor_nombre} creó el pedido #{ticket_id} «{asunto}»."
    )
    assert item["accion_pendiente"] == "aprobar"


# ---------------------------------------------------------------------------
# Ciclo de vida restante (T7): edicion, aprobacion, retiro, confirmacion y
# cambio de estado
# ---------------------------------------------------------------------------

RUTA_EDICION = "/api/v1/tickets/{ticket_id}"
RUTA_APROBACION = "/api/v1/tickets/{ticket_id}/aprobacion"
RUTA_RETIRO = "/api/v1/tickets/{ticket_id}/retiro"
RUTA_CONFIRMACION = "/api/v1/tickets/{ticket_id}/confirmacion-entrega"
RUTA_ESTADO = "/api/v1/tickets/{ticket_id}/estado"


def _payload_edicion(mundo, *, asunto: str = "Cuadernos editados 016") -> dict:
    """Payload valido de `PUT /tickets/{id}` sobre el mundo de la 016."""
    return {
        "asunto": asunto,
        "descripcion": "Edicion para las pruebas de la 016.",
        "prioridad_id": mundo["prioridad_id"],
        "detalles": [
            {"producto_id": mundo["producto_id"], "cantidad_solicitada": 4}
        ],
    }


def _sembrar_stock(motor, mundo, *, cantidad: int = 10, sede_id: int | None = None):
    """Saldo de la sede del mundo para que el retiro tenga stock."""
    return crear_stock_sede(
        motor,
        sede_id=sede_id if sede_id is not None else mundo["sede_id"],
        producto_id=mundo["producto_id"],
        stock_actual=cantidad,
        institucion_id=mundo["inst_propia"],
    )


def _estado_de_ticket(motor, ticket_id: int) -> int:
    with sesion(motor) as db:
        return db.get(Ticket, ticket_id).estado_id


def _efecto_de_la_mutacion(motor, mundo, ticket_id: int) -> tuple:
    """Instantanea de lo que cada mutacion de T7 podria cambiar.

    Se compara antes y despues de un fallo forzado: si la notificacion viviera
    fuera de la transaccion, la mutacion ya estaria confirmada y la instantanea
    habria cambiado.
    """
    with sesion(motor) as db:
        ticket = db.get(Ticket, ticket_id)
        historial = db.scalar(
            select(func.count())
            .select_from(HistorialTransicionTicket)
            .where(HistorialTransicionTicket.ticket_id == ticket_id)
        )
        return (
            ticket.estado_id,
            ticket.asunto,
            ticket.fecha_cierre,
            historial,
            leer_stock_sede(motor, mundo["sede_id"], mundo["producto_id"]),
        )


def _actuar_como_escenario(identidad_actual, mundo, escenario):
    """Fija la identidad que el escenario declara para su mutacion."""
    rol, usuario_id, sede_id = escenario["actor"](mundo)
    return _actuar_como(
        identidad_actual,
        mundo,
        rol=rol,
        usuario_id=usuario_id,
        sede_id=sede_id,
    )


#: Las cinco mutaciones de T7 con su preparacion, actor y peticion HTTP. La
#: `preparar` recibe el estado inicial para que la misma tabla sirva al camino
#: valido y a los rechazos por estado.
ESCENARIOS_T7: dict[str, dict] = {
    "edicion": {
        "estado": "EnRevision",
        "preparar": lambda motor, mundo, estado: _sembrar_ticket(
            motor, mundo, estado=estado
        ),
        "actor": lambda mundo: ("Administrador", mundo["usuario_id"], None),
        "ejecutar": lambda cliente, mundo, ticket_id: cliente.put(
            RUTA_EDICION.format(ticket_id=ticket_id),
            json=_payload_edicion(mundo),
        ),
    },
    "aprobacion": {
        "estado": "EnRevision",
        "preparar": lambda motor, mundo, estado: _sembrar_ticket(
            motor, mundo, estado=estado
        ),
        "actor": lambda mundo: ("Administrador", mundo["usuario_id"], None),
        "ejecutar": lambda cliente, mundo, ticket_id: cliente.post(
            RUTA_APROBACION.format(ticket_id=ticket_id)
        ),
    },
    "retiro": {
        "estado": "EnCurso",
        "preparar": lambda motor, mundo, estado: (
            _sembrar_stock(motor, mundo),
            _sembrar_ticket(motor, mundo, estado=estado),
        )[1],
        "actor": lambda mundo: (
            "Bodeguero",
            mundo["usuarios_inst01"]["Bodeguero"],
            mundo["sede_id"],
        ),
        "ejecutar": lambda cliente, mundo, ticket_id: cliente.post(
            RUTA_RETIRO.format(ticket_id=ticket_id),
            json={"usuario_id": mundo["usuarios_inst01"]["Bodeguero"]},
        ),
    },
    "confirmacion": {
        "estado": "Cerrado",
        "preparar": lambda motor, mundo, estado: _sembrar_ticket(
            motor, mundo, estado=estado
        ),
        "actor": lambda mundo: ("Solicitante", mundo["dueno"], None),
        "ejecutar": lambda cliente, mundo, ticket_id: cliente.post(
            RUTA_CONFIRMACION.format(ticket_id=ticket_id)
        ),
    },
    "cambio_estado": {
        "estado": "EnRevision",
        "preparar": lambda motor, mundo, estado: _sembrar_ticket(
            motor, mundo, estado=estado
        ),
        "actor": lambda mundo: ("Administrador", mundo["usuario_id"], None),
        "ejecutar": lambda cliente, mundo, ticket_id: cliente.patch(
            RUTA_ESTADO.format(ticket_id=ticket_id),
            json={"estado_id": mundo["estados"]["EnCurso"]},
        ),
    },
}

#: Estado de origen y variante que el servicio rechaza con 409. `None` usa la
#: misma peticion del camino valido; `cierre` pide el destino `Cerrado`, que
#: solo alcanza el retiro.
ESCENARIOS_409: dict[str, tuple[str, str | None]] = {
    "edicion": ("EnCurso", None),
    "aprobacion": ("EnCurso", None),
    "retiro": ("EnRevision", None),
    "confirmacion": ("EnCurso", None),
    "cambio_estado": ("EnRevision", "cierre"),
}


def test_edicion_del_administrador_crea_pedido_editado_para_el_dueno(
    cliente, motor, mundo, identidad_actual
):
    """AC-24/§9: edita el Administrador -> el Solicitante dueño recibe."""
    ticket_id = _sembrar_ticket(motor, mundo)
    _actuar_como(
        identidad_actual, mundo, rol="Administrador", usuario_id=mundo["usuario_id"]
    )

    respuesta = cliente.put(
        RUTA_EDICION.format(ticket_id=ticket_id), json=_payload_edicion(mundo)
    )

    assert respuesta.status_code == 200, respuesta.text
    filas = _notificaciones_del_ticket(motor, ticket_id)
    assert len(filas) == 1
    fila = filas[0]
    assert fila.usuario_id == mundo["dueno"]
    assert fila.tipo == "pedido_editado"
    assert fila.actor_usuario_id == mundo["usuario_id"]
    assert fila.institucion_id == mundo["inst_propia"]
    assert fila.detalle is None
    assert fila.leida is False and fila.fecha_lectura is None
    assert (
        mundo["admins"] | mundo["bodegueros_sede"]
    ).isdisjoint({fila.usuario_id}), (
        "el actor y el Bodeguero no reciben aviso de edicion"
    )


def test_edicion_del_solicitante_crea_pedido_editado_para_los_administradores(
    cliente, motor, mundo, identidad_actual
):
    """AC-24/§9: edita el Solicitante -> Admin(es); ni el actor ni el Bodeguero."""
    ticket_id = _sembrar_ticket(motor, mundo)
    _actuar_como(identidad_actual, mundo, rol="Solicitante")

    respuesta = cliente.put(
        RUTA_EDICION.format(ticket_id=ticket_id), json=_payload_edicion(mundo)
    )

    assert respuesta.status_code == 200, respuesta.text
    filas = _notificaciones_del_ticket(motor, ticket_id)
    destinatarios = {fila.usuario_id for fila in filas}
    assert destinatarios == mundo["admins"]
    assert all(fila.tipo == "pedido_editado" for fila in filas)
    assert all(fila.actor_usuario_id == mundo["dueno"] for fila in filas)
    assert all(fila.detalle is None for fila in filas)
    assert mundo["dueno"] not in destinatarios, "el actor no se auto-notifica"
    assert mundo["bodegueros_sede"].isdisjoint(destinatarios)


def test_dos_ediciones_legitimas_generan_filas_nuevas(
    cliente, motor, mundo, identidad_actual
):
    """AC-10/AC-24: una fila por mutacion y destinatario, sin unicidad global."""
    ticket_id = _sembrar_ticket(motor, mundo)
    _actuar_como(
        identidad_actual, mundo, rol="Administrador", usuario_id=mundo["usuario_id"]
    )
    for asunto in ("Primera edicion 016", "Segunda edicion 016"):
        respuesta = cliente.put(
            RUTA_EDICION.format(ticket_id=ticket_id),
            json=_payload_edicion(mundo, asunto=asunto),
        )
        assert respuesta.status_code == 200, respuesta.text

    _actuar_como(identidad_actual, mundo, rol="Solicitante")
    tercera = cliente.put(
        RUTA_EDICION.format(ticket_id=ticket_id),
        json=_payload_edicion(mundo, asunto="Tercera edicion 016"),
    )
    assert tercera.status_code == 200, tercera.text

    filas = _notificaciones_del_ticket(motor, ticket_id)
    del_dueno = [fila for fila in filas if fila.usuario_id == mundo["dueno"]]
    de_los_admins = [fila for fila in filas if fila.usuario_id in mundo["admins"]]
    assert len(del_dueno) == 2, "las dos ediciones del Administrador no se deduplican"
    assert {fila.usuario_id for fila in de_los_admins} == mundo["admins"]
    assert len(de_los_admins) == 2
    assert len(filas) == 4
    assert all(fila.tipo == "pedido_editado" for fila in filas)


def test_la_aprobacion_avisa_al_dueno_y_a_los_bodegueros_de_la_sede(
    cliente, motor, mundo, identidad_actual
):
    """§9: aprobacion -> dueño + Bodeguero(s) de la sede; Admin actor excluido."""
    ticket_id = _sembrar_ticket(motor, mundo)
    _actuar_como(
        identidad_actual, mundo, rol="Administrador", usuario_id=mundo["usuario_id"]
    )

    respuesta = cliente.post(RUTA_APROBACION.format(ticket_id=ticket_id))

    assert respuesta.status_code == 200, respuesta.text
    filas = _notificaciones_del_ticket(motor, ticket_id)
    destinatarios = {fila.usuario_id for fila in filas}
    assert destinatarios == {mundo["dueno"]} | mundo["bodegueros_sede"]
    assert all(fila.tipo == "pedido_aprobado" for fila in filas)
    assert all(fila.actor_usuario_id == mundo["usuario_id"] for fila in filas)
    assert all(fila.detalle is None for fila in filas)
    assert mundo["bodeguero_otra_sede"] not in destinatarios
    assert mundo["admin_2"] not in destinatarios
    assert mundo["usuario_id"] not in destinatarios, "el Admin actor se excluye"


def test_la_aprobacion_sin_bodeguero_en_la_sede_no_crea_fila_de_bodeguero(
    cliente, motor, mundo, identidad_actual
):
    """§5 regla 2: sin Bodeguero en la sede no hay aviso operativo."""
    sede_sin_bodeguero = crear_sede(
        motor,
        institucion_id=mundo["inst_propia"],
        nombre="Sede sin bodeguero 016",
    )
    ticket_id = _sembrar_ticket(motor, mundo, sede_id=sede_sin_bodeguero)
    _actuar_como(
        identidad_actual, mundo, rol="Administrador", usuario_id=mundo["usuario_id"]
    )

    respuesta = cliente.post(RUTA_APROBACION.format(ticket_id=ticket_id))

    assert respuesta.status_code == 200, respuesta.text
    filas = _notificaciones_del_ticket(motor, ticket_id)
    assert {fila.usuario_id for fila in filas} == {mundo["dueno"]}
    assert mundo["bodegueros_sede"].isdisjoint(
        {fila.usuario_id for fila in filas}
    )


def test_el_retiro_avisa_al_dueno_y_a_los_administradores(
    cliente, motor, mundo, identidad_actual
):
    """§9: retiro -> dueño + Admin(s); el Bodeguero actor queda excluido."""
    _sembrar_stock(motor, mundo)
    ticket_id = _sembrar_ticket(motor, mundo, estado="EnCurso")
    actor = mundo["usuarios_inst01"]["Bodeguero"]
    _actuar_como(
        identidad_actual,
        mundo,
        rol="Bodeguero",
        usuario_id=actor,
        sede_id=mundo["sede_id"],
    )

    respuesta = cliente.post(
        RUTA_RETIRO.format(ticket_id=ticket_id), json={"usuario_id": actor}
    )

    assert respuesta.status_code == 200, respuesta.text
    filas = _notificaciones_del_ticket(motor, ticket_id)
    destinatarios = {fila.usuario_id for fila in filas}
    assert destinatarios == {mundo["dueno"]} | mundo["admins"]
    assert all(fila.tipo == "pedido_retirado" for fila in filas)
    assert all(fila.actor_usuario_id == actor for fila in filas)
    assert all(fila.detalle is None for fila in filas)
    assert actor not in destinatarios, "el Bodeguero actor no se auto-notifica"
    assert mundo["bodeguero_2"] not in destinatarios
    assert mundo["bodeguero_otra_sede"] not in destinatarios


def test_la_confirmacion_avisa_a_administradores_y_bodegueros(
    cliente, motor, mundo, identidad_actual
):
    """§9: confirmacion -> Admin(s) + Bodeguero(s); el Solicitante actor no recibe."""
    ticket_id = _sembrar_ticket(motor, mundo, estado="Cerrado")
    _actuar_como(identidad_actual, mundo, rol="Solicitante")

    respuesta = cliente.post(RUTA_CONFIRMACION.format(ticket_id=ticket_id))

    assert respuesta.status_code == 200, respuesta.text
    filas = _notificaciones_del_ticket(motor, ticket_id)
    destinatarios = {fila.usuario_id for fila in filas}
    assert destinatarios == mundo["admins"] | mundo["bodegueros_sede"]
    assert all(fila.tipo == "pedido_confirmado" for fila in filas)
    assert all(fila.actor_usuario_id == mundo["dueno"] for fila in filas)
    assert all(fila.detalle is None for fila in filas)
    assert mundo["dueno"] not in destinatarios, "el actor no se auto-notifica"
    assert mundo["bodeguero_otra_sede"] not in destinatarios


def test_el_cambio_de_estado_avisa_al_dueno_bodegueros_y_admin_no_actor(
    cliente, motor, mundo, identidad_actual
):
    """§9: dueño + Bodeguero(s) + Admin(s) no actor; el Admin actor se excluye."""
    ticket_id = _sembrar_ticket(motor, mundo)
    _actuar_como(
        identidad_actual, mundo, rol="Administrador", usuario_id=mundo["usuario_id"]
    )

    respuesta = cliente.patch(
        RUTA_ESTADO.format(ticket_id=ticket_id),
        json={"estado_id": mundo["estados"]["EnCurso"]},
    )

    assert respuesta.status_code == 200, respuesta.text
    filas = _notificaciones_del_ticket(motor, ticket_id)
    destinatarios = {fila.usuario_id for fila in filas}
    assert destinatarios == (
        {mundo["dueno"]} | mundo["bodegueros_sede"] | {mundo["admin_2"]}
    )
    assert all(fila.tipo == "pedido_cambio_estado" for fila in filas)
    assert all(fila.actor_usuario_id == mundo["usuario_id"] for fila in filas)
    assert all(fila.detalle is None for fila in filas)
    assert mundo["usuario_id"] not in destinatarios, "el Admin actor se excluye"
    assert mundo["bodeguero_otra_sede"] not in destinatarios


@pytest.mark.parametrize("nombre", list(ESCENARIOS_T7))
def test_cada_mutacion_inserta_sus_avisos_antes_del_commit(
    cliente_sin_excepcion, motor, mundo, identidad_actual, monkeypatch, nombre
):
    """AC-8/D-4: el aviso vive en la transaccion de la mutacion.

    Se fuerza el fallo **despues** de insertar las filas reales y **antes** del
    `commit`: si la notificacion se creara despues del `commit`, la mutacion ya
    estaria confirmada y la prueba lo veria. Al revertir juntas, no queda ni
    aviso huerfano ni cambio persistido.
    """
    escenario = ESCENARIOS_T7[nombre]
    ticket_id = escenario["preparar"](motor, mundo, escenario["estado"])
    _actuar_como_escenario(identidad_actual, mundo, escenario)
    efecto_antes = _efecto_de_la_mutacion(motor, mundo, ticket_id)
    real = notificacion_service.crear_evento
    insertadas: list[int] = []

    def _crear_y_fallar(db, tipo, **kwargs):
        filas = real(db, tipo, **kwargs)
        insertadas.append(len(filas))
        raise RuntimeError("fallo forzado antes del commit")

    monkeypatch.setattr(notificacion_service, "crear_evento", _crear_y_fallar)

    respuesta = escenario["ejecutar"](cliente_sin_excepcion, mundo, ticket_id)

    assert respuesta.status_code == 500, respuesta.text
    assert insertadas and insertadas[0] >= 1, "las filas llegaron a insertarse"
    assert _notificaciones_del_ticket(motor, ticket_id) == []
    assert _efecto_de_la_mutacion(motor, mundo, ticket_id) == efecto_antes


@pytest.mark.parametrize("nombre", list(ESCENARIOS_409))
def test_una_mutacion_rechazada_con_409_no_deja_avisos(
    cliente, motor, mundo, identidad_actual, nombre
):
    """AC-8/§9: un 409 no crea filas y no toca el ticket."""
    escenario = ESCENARIOS_T7[nombre]
    estado_inicial, variante = ESCENARIOS_409[nombre]
    ticket_id = escenario["preparar"](motor, mundo, estado_inicial)
    _actuar_como_escenario(identidad_actual, mundo, escenario)

    if variante == "cierre":
        respuesta = cliente.patch(
            RUTA_ESTADO.format(ticket_id=ticket_id),
            json={"estado_id": mundo["estados"]["Cerrado"]},
        )
    else:
        respuesta = escenario["ejecutar"](cliente, mundo, ticket_id)

    assert respuesta.status_code == 409, respuesta.text
    assert _notificaciones_del_ticket(motor, ticket_id) == []
    assert _estado_de_ticket(motor, ticket_id) == mundo["estados"][estado_inicial]


#: Peticiones con forma invalida: FastAPI responde 422 antes del servicio, de
#: modo que la mutacion no llega a escribir ni el cambio ni sus avisos.
ESCENARIOS_422: dict[str, dict] = {
    "edicion": {
        "estado": "EnRevision",
        "ejecutar": lambda cliente, mundo, ticket_id: cliente.put(
            RUTA_EDICION.format(ticket_id=ticket_id),
            json={**_payload_edicion(mundo), "asunto": "ab"},
        ),
    },
    "retiro": {
        "estado": "EnCurso",
        "ejecutar": lambda cliente, mundo, ticket_id: cliente.post(
            RUTA_RETIRO.format(ticket_id=ticket_id), json={"usuario_id": 0}
        ),
    },
    "cambio_estado": {
        "estado": "EnRevision",
        "ejecutar": lambda cliente, mundo, ticket_id: cliente.patch(
            RUTA_ESTADO.format(ticket_id=ticket_id), json={"estado_id": 0}
        ),
    },
}


@pytest.mark.parametrize("nombre", list(ESCENARIOS_422))
def test_una_mutacion_con_payload_invalido_no_deja_avisos(
    cliente, motor, mundo, identidad_actual, nombre
):
    """AC-8/§9: un 422 no crea filas."""
    escenario = ESCENARIOS_T7[nombre]
    caso = ESCENARIOS_422[nombre]
    ticket_id = escenario["preparar"](motor, mundo, caso["estado"])
    _actuar_como_escenario(identidad_actual, mundo, escenario)

    respuesta = caso["ejecutar"](cliente, mundo, ticket_id)

    assert respuesta.status_code == 422, respuesta.text
    assert _notificaciones_del_ticket(motor, ticket_id) == []


@pytest.mark.parametrize("caido", [False, True])
def test_el_bus_falso_no_altera_la_mutacion_ni_sus_avisos(
    cliente, motor, mundo, identidad_actual, caido
):
    """AC-8/AC-11: la publicacion 028 va despues y es fail-open.

    El resultado de la mutacion y sus filas son los mismos con el bus sano y
    con el bus simulado caido: la notificacion no depende del transporte.
    """
    from tests.funcional.integracion._soporte_eventos_028 import instalar_bus

    ticket_id = _sembrar_ticket(motor, mundo)
    _actuar_como(
        identidad_actual, mundo, rol="Administrador", usuario_id=mundo["usuario_id"]
    )
    error = ConnectionError("bus simulado caido") if caido else None

    with instalar_bus(error_al_publicar=error) as bus:
        respuesta = cliente.post(RUTA_APROBACION.format(ticket_id=ticket_id))

    assert respuesta.status_code == 200, respuesta.text
    assert respuesta.json()["estado_id"] == mundo["estados"]["EnCurso"]
    filas = _notificaciones_del_ticket(motor, ticket_id)
    assert {fila.usuario_id for fila in filas} == (
        {mundo["dueno"]} | mundo["bodegueros_sede"]
    )
    assert all(fila.tipo == "pedido_aprobado" for fila in filas)
    assert len(bus.publicados) == (0 if caido else 1)


def test_con_el_bus_caido_la_campana_relee_el_aviso_confirmado(
    cliente, motor, mundo, identidad_actual
):
    """AC-11: el aviso confirmado se ve al releer aunque el bus este caido.

    El caso que falta al test anterior: no basta con que la fila exista; la
    campana la devuelve por el `GET` (reabrir o volver a foco) sin que el bus
    haya entregado nada. Es el mismo camino que usa el panel al montarse.
    """
    from tests.funcional.integracion._soporte_eventos_028 import instalar_bus

    ticket_id = _sembrar_ticket(motor, mundo)
    _actuar_como(
        identidad_actual, mundo, rol="Administrador", usuario_id=mundo["usuario_id"]
    )
    error = ConnectionError("bus simulado caido")

    with instalar_bus(error_al_publicar=error) as bus:
        respuesta = cliente.post(RUTA_APROBACION.format(ticket_id=ticket_id))

    assert respuesta.status_code == 200, respuesta.text
    assert respuesta.json()["estado_id"] == mundo["estados"]["EnCurso"]
    assert bus.publicados == [], "el bus caido no publica ningun sobre"
    assert {fila.usuario_id for fila in _notificaciones_del_ticket(motor, ticket_id)} == (
        {mundo["dueno"]} | mundo["bodegueros_sede"]
    )

    _actuar_como(identidad_actual, mundo, rol="Solicitante")
    campana = cliente.get(RUTA_CAMPANA)

    assert campana.status_code == 200, campana.text
    cuerpo = campana.json()
    assert cuerpo["total"] == 1
    assert cuerpo["no_leidas"] == 1
    aviso = cuerpo["notificaciones"][0]
    assert aviso["tipo"] == "pedido_aprobado"
    assert aviso["ticket_id"] == ticket_id
    assert aviso["leida"] is False
    assert aviso["fecha_lectura"] is None
    assert aviso["mensaje"] == f"El pedido #{ticket_id} «Cuadernos 016» fue aprobado."


