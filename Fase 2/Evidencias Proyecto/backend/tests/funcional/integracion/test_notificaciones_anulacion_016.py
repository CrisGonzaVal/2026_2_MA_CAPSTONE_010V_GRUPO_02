"""T8 (Feature 016): anulación, rechazo y devolución de stock que desbloquea.

Acredita la matriz de §4.2/§5 de la spec y el `pedido_desbloqueado` de la
devolución de un `Cerrado -> Anulado` (AC-9, AC-10, AC-25, AC-26):

* `EnRevision`: el dueño y el Administrador(es) reciben `pedido_anulado` /
  `pedido_rechazado`; el **Bodeguero nunca** aparece como destinatario y el
  actor queda excluido (anula el dueño -> solo Admin; anula el Admin -> solo
  dueño; rechaza el Bodeguero -> dueño + Admin).
* `Cerrado`: la anulación administrativa avisa al dueño, al Administrador(es) y
  al Bodeguero(s) de la sede, con el motivo en `detalle` y sin el actor.
* `EnCurso` (anulación y rechazo) y el rechazo sobre `Cerrado` responden **409
  sin filas**.
* La devolución de stock que cubre **otros** pedidos `EnCurso` crea
  `pedido_desbloqueado` para sus dueños en la **misma transacción**; si no
  cubre a nadie, no crea filas; y la lógica de stock y auditoría no cambia
  (mismas `ENTRADA`, historial y saldos que antes de la 016).

El seam de mutación es la interfaz HTTP (`TestClient`) con el padrón de la
013/020; la lectura es por ORM para contar filas por tipo, destinatario y actor.
"""

from __future__ import annotations

import pytest
from sqlalchemy import select

from app.models import Notificacion, Rol, Usuario
from app.services import notificacion_service

from tests.funcional.integracion._soporte_retiro_013 import (
    FECHA_CIERRE,
    anular,
    cliente_rol,
    entradas_devolucion,
    estado_de_ticket,
    fijar_stock,
    historial_persistido,
    marcar_confirmado,
    rechazar,
    sembrar_mundo_retiro,
    sembrar_ticket_retiro,
    stock_de,
)
from tests.funcional.integracion._soporte_sede_011 import crear_sede, sesion

RUTA_CAMPANA = "/api/v1/notificaciones/"

#: Motivos literales de las pruebas: viajan en `detalle` (spec §5 regla 4).
MOTIVO_ANULACION = "El pedido ya no se necesita en la sede"
MOTIVO_RECHAZO = "Sin stock comprometido para la sede"


# ---------------------------------------------------------------------------
# Mundo de prueba: dos Administradores, un Solicitante dueño, un segundo
# Solicitante, dos Bodegueros de la sede y un Bodeguero de otra sede.
# ---------------------------------------------------------------------------


def _crear_usuario(
    motor,
    mundo,
    *,
    rol_id: int,
    correo: str,
    nombre: str,
    apellido: str = "016",
    sede_id: int | None = None,
) -> int:
    """Usuario persistido del departamento del mundo con rol y sede dados."""
    with sesion(motor) as db:
        usuario = Usuario(
            nombre=nombre,
            apellido=apellido,
            correo=correo,
            departamento_id=mundo["departamento_id"],
            rol_id=rol_id,
            sede_id=sede_id,
        )
        db.add(usuario)
        db.commit()
        db.refresh(usuario)
        return usuario.usuario_id


@pytest.fixture
def mundo(motor, dos_instituciones):
    """Padrón de anulación/rechazo con todos los actores de la audiencia."""
    datos = sembrar_mundo_retiro(motor, dos_instituciones, con_stock=False)
    with sesion(motor) as db:
        rol_solicitante_id = db.execute(
            select(Rol.rol_id).where(Rol.nombre_rol == "Solicitante")
        ).scalar_one()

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
    solicitante_2 = _crear_usuario(
        motor,
        datos,
        rol_id=rol_solicitante_id,
        correo="solicitante.dos.016@compustock.cl",
        nombre="Sofia",
        apellido="Solicitante",
    )

    return {
        **datos,
        "admin_2": admin_2,
        "bodeguero_2": bodeguero_2,
        "bodeguero_otra_sede": bodeguero_otra_sede,
        "sede_otra": sede_otra,
        "solicitante_2": solicitante_2,
        "admins": {datos["usuario_id"], admin_2},
        "bodegueros_sede": {datos["usuarios_inst01"]["Bodeguero"], bodeguero_2},
        "dueno": datos["usuarios_inst01"]["Solicitante"],
    }


# ---------------------------------------------------------------------------
# Observación de lo persistido
# ---------------------------------------------------------------------------


def _filas(motor, ticket_id: int) -> list[Notificacion]:
    """Filas de notificación del ticket, en orden de inserción."""
    with sesion(motor) as db:
        return list(
            db.execute(
                select(Notificacion)
                .where(Notificacion.ticket_id == ticket_id)
                .order_by(Notificacion.notificacion_id)
            )
            .scalars()
            .all()
        )


def _por_tipo(motor, ticket_id: int, tipo: str) -> list[Notificacion]:
    return [fila for fila in _filas(motor, ticket_id) if fila.tipo == tipo]


def _destinatarios(filas: list[Notificacion]) -> set[int]:
    return {fila.usuario_id for fila in filas}


def _sembrar_en_revision(motor, mundo, *, usuario_id: int | None = None) -> int:
    return sembrar_ticket_retiro(
        motor,
        mundo,
        estado="EnRevision",
        detalles=[(mundo["producto_id"], 3, 0)],
        usuario_id=usuario_id,
    )


def _sembrar_cerrado(
    motor, mundo, *, usuario_id: int | None = None, entregada: int = 3
) -> int:
    return sembrar_ticket_retiro(
        motor,
        mundo,
        estado="Cerrado",
        detalles=[(mundo["producto_id"], entregada, entregada)],
        fecha_cierre=FECHA_CIERRE,
        usuario_id=usuario_id,
    )


def _sembrar_en_curso(
    motor, mundo, *, usuario_id: int, cantidad: int = 2
) -> int:
    return sembrar_ticket_retiro(
        motor,
        mundo,
        estado="EnCurso",
        usuario_id=usuario_id,
        detalles=[(mundo["producto_id"], cantidad, 0)],
    )


# ---------------------------------------------------------------------------
# AC-25: matriz de EnRevision (dueño + Admin, nunca Bodeguero, actor excluido)
# ---------------------------------------------------------------------------


def test_la_anulacion_del_dueno_en_revision_avisa_solo_a_los_administradores(
    motor, mundo
):
    """AC-25/§5: anula el dueño -> solo Admin; el Bodeguero nunca recibe."""
    ticket_id = _sembrar_en_revision(motor, mundo, usuario_id=mundo["dueno"])

    with cliente_rol(motor, mundo, "Solicitante") as cliente:
        respuesta = anular(cliente, ticket_id, MOTIVO_ANULACION)

    assert respuesta.status_code == 200, respuesta.text
    filas = _filas(motor, ticket_id)
    destinatarios = _destinatarios(filas)

    assert destinatarios == mundo["admins"]
    assert all(fila.tipo == "pedido_anulado" for fila in filas)
    assert all(fila.actor_usuario_id == mundo["dueno"] for fila in filas)
    assert all(fila.detalle == MOTIVO_ANULACION for fila in filas)
    assert mundo["dueno"] not in destinatarios, "el actor no se auto-notifica"
    assert (
        mundo["bodegueros_sede"] | {mundo["bodeguero_otra_sede"]}
    ).isdisjoint(destinatarios), "en `EnRevision` el Bodeguero nunca recibe"
    assert estado_de_ticket(motor, ticket_id) == mundo["estados"]["Anulado"]


def test_la_anulacion_del_administrador_en_revision_avisa_al_dueno_y_al_otro_admin(
    motor, mundo
):
    """AC-25/§5: anula el Admin -> dueño + Admin(es); el actor se excluye.

    La tarea describe «solo el dueño» asumiendo un único Administrador; con dos
    en la institución el segundo sigue siendo destinatario de §5
    («Administrador(es)») y solo el actor queda excluido, como ya fija T7.
    """
    ticket_id = _sembrar_en_revision(motor, mundo, usuario_id=mundo["dueno"])

    with cliente_rol(motor, mundo, "Administrador") as cliente:
        respuesta = anular(cliente, ticket_id, MOTIVO_ANULACION)

    assert respuesta.status_code == 200, respuesta.text
    filas = _filas(motor, ticket_id)

    assert _destinatarios(filas) == {mundo["dueno"], mundo["admin_2"]}
    assert all(fila.tipo == "pedido_anulado" for fila in filas)
    assert all(fila.actor_usuario_id == mundo["usuario_id"] for fila in filas)
    assert all(fila.detalle == MOTIVO_ANULACION for fila in filas)
    assert mundo["usuario_id"] not in _destinatarios(filas), (
        "el Admin actor se excluye"
    )
    assert mundo["bodegueros_sede"].isdisjoint(_destinatarios(filas))


def test_el_rechazo_del_bodeguero_en_revision_avisa_al_dueno_y_a_los_admins(
    motor, mundo
):
    """AC-25/§5: rechaza el Bodeguero -> dueño + Admin; el actor no recibe."""
    ticket_id = _sembrar_en_revision(motor, mundo, usuario_id=mundo["dueno"])
    actor = mundo["usuarios_inst01"]["Bodeguero"]

    with cliente_rol(motor, mundo, "Bodeguero") as cliente:
        respuesta = rechazar(cliente, ticket_id, MOTIVO_RECHAZO)

    assert respuesta.status_code == 200, respuesta.text
    filas = _filas(motor, ticket_id)
    destinatarios = _destinatarios(filas)

    assert destinatarios == {mundo["dueno"]} | mundo["admins"]
    assert all(fila.tipo == "pedido_rechazado" for fila in filas)
    assert all(fila.actor_usuario_id == actor for fila in filas)
    assert all(fila.detalle == MOTIVO_RECHAZO for fila in filas)
    assert actor not in destinatarios, "el Bodeguero actor no se auto-notifica"
    assert (
        mundo["bodegueros_sede"] | {mundo["bodeguero_otra_sede"]}
    ).isdisjoint(destinatarios), "el Bodeguero no es destinatario en `EnRevision`"


def test_el_rechazo_del_administrador_en_revision_avisa_al_dueno_y_al_otro_admin(
    motor, mundo
):
    """AC-25/§5: rechaza el Admin -> dueño + Admin(s) no actor; Bodeguero no."""
    ticket_id = _sembrar_en_revision(motor, mundo, usuario_id=mundo["dueno"])

    with cliente_rol(motor, mundo, "Administrador") as cliente:
        respuesta = rechazar(cliente, ticket_id, MOTIVO_RECHAZO)

    assert respuesta.status_code == 200, respuesta.text
    filas = _filas(motor, ticket_id)

    assert _destinatarios(filas) == {mundo["dueno"], mundo["admin_2"]}
    assert all(fila.tipo == "pedido_rechazado" for fila in filas)
    assert all(fila.actor_usuario_id == mundo["usuario_id"] for fila in filas)
    assert all(fila.detalle == MOTIVO_RECHAZO for fila in filas)
    assert mundo["usuario_id"] not in _destinatarios(filas)
    assert mundo["bodegueros_sede"].isdisjoint(_destinatarios(filas))


# ---------------------------------------------------------------------------
# AC-25: matriz de Cerrado (dueño + Admin + Bodeguero de la sede)
# ---------------------------------------------------------------------------


def test_la_anulacion_administrativa_del_cerrado_avisa_al_dueno_admin_y_bodegueros(
    motor, mundo
):
    """AC-25/§5: `Cerrado` -> dueño + Admin(s) + Bodeguero(s) de la sede."""
    ticket_id = _sembrar_cerrado(motor, mundo, usuario_id=mundo["dueno"])

    with cliente_rol(motor, mundo, "Administrador") as cliente:
        respuesta = anular(cliente, ticket_id, MOTIVO_ANULACION)

    assert respuesta.status_code == 200, respuesta.text
    filas = _filas(motor, ticket_id)
    destinatarios = _destinatarios(filas)

    assert destinatarios == (
        {mundo["dueno"], mundo["admin_2"]} | mundo["bodegueros_sede"]
    )
    assert all(fila.tipo == "pedido_anulado" for fila in filas)
    assert all(fila.actor_usuario_id == mundo["usuario_id"] for fila in filas)
    assert all(fila.detalle == MOTIVO_ANULACION for fila in filas)
    assert mundo["usuario_id"] not in destinatarios, "el Admin actor se excluye"
    assert mundo["bodeguero_otra_sede"] not in destinatarios


def test_la_anulacion_del_cerrado_conserva_el_motivo_en_la_campana(
    motor, mundo
):
    """§5 regla 4: el `detalle` con el motivo se compone en el mensaje leído."""
    ticket_id = _sembrar_cerrado(motor, mundo, usuario_id=mundo["dueno"])

    with cliente_rol(motor, mundo, "Administrador") as cliente:
        assert anular(cliente, ticket_id, MOTIVO_ANULACION).status_code == 200

    with cliente_rol(motor, mundo, "Solicitante") as cliente:
        campana = cliente.get(RUTA_CAMPANA)

    assert campana.status_code == 200, campana.text
    cuerpo = campana.json()
    assert cuerpo["total"] == 1
    item = cuerpo["notificaciones"][0]
    assert item["tipo"] == "pedido_anulado"
    assert item["ticket_id"] == ticket_id
    assert item["titulo"] == "Pedido anulado"
    assert MOTIVO_ANULACION in item["mensaje"]
    assert item["accion_pendiente"] is None, "T10 aún no calcula la acción"


# ---------------------------------------------------------------------------
# AC-8/AC-25: los 409 no dejan filas
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "operacion,rol",
    [("anulacion", "Administrador"), ("rechazo", "Bodeguero")],
)
def test_en_curso_responde_409_sin_filas(motor, mundo, operacion, rol):
    """§5/plan §4.2: `EnCurso` hoy responde 409 y no crea avisos."""
    ticket_id = sembrar_ticket_retiro(
        motor,
        mundo,
        estado="EnCurso",
        detalles=[(mundo["producto_id"], 3, 0)],
    )

    with cliente_rol(motor, mundo, rol) as cliente:
        if operacion == "anulacion":
            respuesta = anular(cliente, ticket_id, MOTIVO_ANULACION)
        else:
            respuesta = rechazar(cliente, ticket_id, MOTIVO_RECHAZO)

    assert respuesta.status_code == 409, respuesta.text
    assert _filas(motor, ticket_id) == []
    assert estado_de_ticket(motor, ticket_id) == mundo["estados"]["EnCurso"]


def test_el_rechazo_sobre_un_cerrado_responde_409_sin_filas(motor, mundo):
    """D-40.1/AC-25: `/rechazo` sobre `Cerrado` es 409, sin notificación."""
    ticket_id = _sembrar_cerrado(motor, mundo, usuario_id=mundo["dueno"])

    with cliente_rol(motor, mundo, "Bodeguero") as cliente:
        respuesta = rechazar(cliente, ticket_id, MOTIVO_RECHAZO)

    assert respuesta.status_code == 409, respuesta.text
    assert _filas(motor, ticket_id) == []
    assert estado_de_ticket(motor, ticket_id) == mundo["estados"]["Cerrado"]
    assert entradas_devolucion(motor, ticket_id) == []


def test_un_retiro_confirmado_no_se_anula_ni_deja_filas(motor, mundo):
    """D-34: la confirmación previa responde 409 sin tocar el aviso ni el stock."""
    ticket_id = _sembrar_cerrado(motor, mundo, usuario_id=mundo["dueno"])
    marcar_confirmado(motor, mundo, ticket_id)

    with cliente_rol(motor, mundo, "Administrador") as cliente:
        respuesta = anular(cliente, ticket_id, MOTIVO_ANULACION)

    assert respuesta.status_code == 409, respuesta.text
    assert _filas(motor, ticket_id) == []
    assert estado_de_ticket(motor, ticket_id) == mundo["estados"]["Cerrado"]
    assert entradas_devolucion(motor, ticket_id) == []


# ---------------------------------------------------------------------------
# AC-26: devolución de stock que desbloquea otros `EnCurso`
# ---------------------------------------------------------------------------


def test_la_devolucion_que_cubre_otro_pedido_crea_pedido_desbloqueado(
    motor, mundo
):
    """AC-26/§9.11: los `EnCurso` que pasan a cubiertos avisan a su dueño.

    El pedido anulado no recibe `pedido_desbloqueado` y ningún Bodeguero ni
    Administrador es destinatario de ese tipo; el aviso se crea en la misma
    transacción de la devolución y la `ENTRADA`/historial no cambian.
    """
    ticket_id = _sembrar_cerrado(motor, mundo, usuario_id=mundo["dueno"], entregada=3)
    otro_id = _sembrar_en_curso(
        motor, mundo, usuario_id=mundo["solicitante_2"], cantidad=2
    )
    assert stock_de(motor, mundo["sede_id"], mundo["producto_id"]) is None

    with cliente_rol(motor, mundo, "Administrador") as cliente:
        respuesta = anular(cliente, ticket_id, MOTIVO_ANULACION)

    assert respuesta.status_code == 200, respuesta.text

    # `pedido_anulado`: dueño del pedido + Admin no actor + Bodegueros de la sede.
    anulado = _por_tipo(motor, ticket_id, "pedido_anulado")
    assert _destinatarios(anulado) == (
        {mundo["dueno"], mundo["admin_2"]} | mundo["bodegueros_sede"]
    )
    assert all(fila.detalle == MOTIVO_ANULACION for fila in anulado)

    # `pedido_desbloqueado`: solo el dueño del OTRO pedido, con el actor real.
    desbloqueado = _por_tipo(motor, otro_id, "pedido_desbloqueado")
    assert len(desbloqueado) == 1
    assert desbloqueado[0].usuario_id == mundo["solicitante_2"]
    assert desbloqueado[0].actor_usuario_id == mundo["usuario_id"]
    assert desbloqueado[0].detalle is None
    assert desbloqueado[0].institucion_id == mundo["inst_propia"]
    assert _por_tipo(motor, ticket_id, "pedido_desbloqueado") == [], (
        "el pedido anulado no se auto-notifica como desbloqueado"
    )
    assert (
        mundo["bodegueros_sede"] | mundo["admins"] | {mundo["bodeguero_otra_sede"]}
    ).isdisjoint({fila.usuario_id for fila in desbloqueado})

    # La devolución no cambia: saldo, una ENTRADA y el cierre administrativo.
    assert stock_de(motor, mundo["sede_id"], mundo["producto_id"]) == 3
    entradas = entradas_devolucion(motor, ticket_id)
    assert len(entradas) == 1
    assert entradas[0]["cantidad"] == 3
    cierre = [
        fila
        for fila in historial_persistido(motor, ticket_id)
        if fila["estado_origen_id"] == mundo["estados"]["Cerrado"]
        and fila["estado_destino_id"] == mundo["estados"]["Anulado"]
    ]
    assert len(cierre) == 1
    assert cierre[0]["motivo"] == MOTIVO_ANULACION
    assert estado_de_ticket(motor, ticket_id) == mundo["estados"]["Anulado"]


def test_la_devolucion_sin_cobertura_no_crea_pedido_desbloqueado(motor, mundo):
    """AC-26: si la devolución no cubre a nadie, no se crea ninguna fila."""
    fijar_stock(
        motor,
        sede_id=mundo["sede_id"],
        producto_id=mundo["producto_id"],
        stock_actual=0,
    )
    ticket_id = _sembrar_cerrado(motor, mundo, usuario_id=mundo["dueno"], entregada=1)
    otro_id = _sembrar_en_curso(
        motor, mundo, usuario_id=mundo["solicitante_2"], cantidad=2
    )

    with cliente_rol(motor, mundo, "Administrador") as cliente:
        respuesta = anular(cliente, ticket_id, MOTIVO_ANULACION)

    assert respuesta.status_code == 200, respuesta.text
    assert _por_tipo(motor, otro_id, "pedido_desbloqueado") == []
    assert _por_tipo(motor, ticket_id, "pedido_desbloqueado") == []
    # El aviso de la anulación sí existe; el stock y la auditoría no cambian.
    assert _por_tipo(motor, ticket_id, "pedido_anulado")
    assert stock_de(motor, mundo["sede_id"], mundo["producto_id"]) == 1
    entradas = entradas_devolucion(motor, ticket_id)
    assert len(entradas) == 1 and entradas[0]["cantidad"] == 1
    assert estado_de_ticket(motor, ticket_id) == mundo["estados"]["Anulado"]


def test_el_desbloqueo_de_la_devolucion_vive_en_la_misma_transaccion(
    motor, mundo, monkeypatch
):
    """AC-8/AC-26: el fallo del desbloqueo revierte anulación, stock y avisos.

    Se fuerza el fallo **después** de insertar el `pedido_desbloqueado` real y
    **antes** del `commit` único: si el aviso viviera fuera de la transacción,
    la anulación ya estaría confirmada y la prueba lo vería.
    """
    ticket_id = _sembrar_cerrado(motor, mundo, usuario_id=mundo["dueno"], entregada=3)
    otro_id = _sembrar_en_curso(
        motor, mundo, usuario_id=mundo["solicitante_2"], cantidad=2
    )
    real = notificacion_service.crear_desbloqueos
    insertadas: list[int] = []

    def _crear_y_fallar(db, tickets, actor_id):
        filas = real(db, tickets, actor_id)
        insertadas.append(len(filas))
        raise RuntimeError("fallo forzado antes del commit")

    monkeypatch.setattr(
        notificacion_service, "crear_desbloqueos", _crear_y_fallar
    )

    with cliente_rol(motor, mundo, "Administrador") as cliente:
        respuesta = anular(cliente, ticket_id, MOTIVO_ANULACION)

    assert respuesta.status_code == 500, respuesta.text
    assert insertadas and insertadas[0] >= 1, "las filas llegaron a insertarse"
    assert _filas(motor, ticket_id) == []
    assert _por_tipo(motor, otro_id, "pedido_desbloqueado") == []
    assert estado_de_ticket(motor, ticket_id) == mundo["estados"]["Cerrado"]
    assert stock_de(motor, mundo["sede_id"], mundo["producto_id"]) is None
    assert entradas_devolucion(motor, ticket_id) == []
