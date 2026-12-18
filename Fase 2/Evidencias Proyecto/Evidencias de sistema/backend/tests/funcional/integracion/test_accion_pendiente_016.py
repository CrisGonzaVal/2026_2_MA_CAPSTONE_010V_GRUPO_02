"""T10 (Feature 016): matriz de `accion_pendiente` en el read model del pedido.

Seam bajo prueba: el servicio `ticket_service` (matriz pura y cálculo en lote) y
la interfaz HTTP real (`GET /tickets/`, `GET /tickets/{id}`, `POST /tickets/` y
`GET /notificaciones/`). Se acredita la matriz exacta de §6 de la spec:

* Administrador + `EnRevision` + `kanban` -> `aprobar`; `kanban` apagada y
  ticket de otra institución -> `None`.
* Bodeguero + `EnCurso` + stock + la sede del pedido -> `retirar`; sin stock ->
  `esperar_stock`; otra sede o `kanban` apagada -> `None`.
* Solicitante dueño + `Cerrado` sin confirmar + `tickets` -> `confirmar_entrega`;
  `tickets` apagada, no dueño o ya confirmado -> `None`.

Además, el `201`, el listado, el detalle y la campana exponen el campo con la
misma regla, y el cálculo es de solo lectura: no cambia estado, stock ni la
confirmación de entrega (§6 regla 2).
"""

from __future__ import annotations

import pytest
from sqlalchemy import event

from app.core.capacidades import CapacidadesAccion
from app.main import app
from app.models import (
    DetalleTicket,
    HistorialTransicionTicket,
    Notificacion,
    StockSede,
    Ticket,
)
from app.schemas.ticket_schema import DetalleTicketCrear, TicketCrear
from app.services import ticket_service

from tests.funcional.integracion._soporte_ciclo_vida_013 import (
    sembrar_contexto_capacidades,
    sembrar_mundo_013,
    sembrar_ticket,
)
from tests.funcional.integracion._soporte_sede_011 import (
    asignar_sede_a_usuario,
    crear_sede,
    identidad,
    sesion,
)

RUTA_TICKETS = "/api/v1/tickets/"
RUTA_DETALLE = "/api/v1/tickets/{ticket_id}"
RUTA_CAMPANA = "/api/v1/notificaciones/"

#: Correo de la identidad de contexto para el gating de capacidad: solo
#: participa en `funcion_institucion` (no se persiste como usuario).
CORREO_ACCION = "accion.pendiente.016@compustock.cl"


# ---------------------------------------------------------------------------
# Mundo de dos instituciones con catalogo, sede y stock (o sin el)
# ---------------------------------------------------------------------------


@pytest.fixture
def mundo(motor, dos_instituciones):
    """INST01 con el catalogo de la 013, su sede y 50 unidades de stock."""
    datos = sembrar_mundo_013(motor, dos_instituciones, con_stock=True)
    asignar_sede_a_usuario(
        motor, datos["usuarios_inst01"]["Bodeguero"], datos["sede_id"]
    )
    return {
        **datos,
        "dueno": datos["usuarios_inst01"]["Solicitante"],
        "admin": datos["usuario_id"],
        "bodeguero": datos["usuarios_inst01"]["Bodeguero"],
    }


@pytest.fixture
def mundo_sin_stock(motor, dos_instituciones):
    """Mismo mundo sin existencias, para el neutro `esperar_stock`."""
    datos = sembrar_mundo_013(motor, dos_instituciones, con_stock=False)
    asignar_sede_a_usuario(
        motor, datos["usuarios_inst01"]["Bodeguero"], datos["sede_id"]
    )
    return {
        **datos,
        "dueno": datos["usuarios_inst01"]["Solicitante"],
        "admin": datos["usuario_id"],
        "bodeguero": datos["usuarios_inst01"]["Bodeguero"],
    }


def _identidad_de(
    mundo,
    rol: str,
    usuario_id: int | None = None,
    *,
    sede_id: int | None = None,
    correo: str = CORREO_ACCION,
):
    """Identidad autenticada suelta con ids reales y el rol pedido."""
    if usuario_id is None:
        usuario_id = mundo["dueno"]
    return identidad(
        rol,
        mundo["departamento_id"],
        usuario_id=usuario_id,
        sede_id=sede_id,
        correo=correo,
    )


def _actuar_como(
    identidad_actual,
    mundo,
    rol: str,
    usuario_id: int | None = None,
    *,
    sede_id: int | None = None,
    correo: str = CORREO_ACCION,
):
    """Fija la identidad de la sesión de prueba sin recrear el `TestClient`."""
    identidad_actual["actual"] = _identidad_de(
        mundo, rol, usuario_id, sede_id=sede_id, correo=correo
    )
    return identidad_actual["actual"]


def _accion_de(
    motor,
    mundo,
    rol: str,
    ticket_id: int,
    *,
    usuario_id: int | None = None,
    sede_id: int | None = None,
    capacidades: CapacidadesAccion | None = None,
) -> str | None:
    """`accion_pendiente` calculada por el servicio para un pedido."""
    with sesion(motor) as db:
        ticket = db.get(Ticket, ticket_id)
        assert ticket is not None
        acciones = ticket_service.calcular_acciones_para_tickets(
            db,
            [ticket],
            _identidad_de(mundo, rol, usuario_id, sede_id=sede_id),
            capacidades,
        )
        return acciones[ticket_id]


def _sembrar_aviso(
    motor,
    mundo,
    *,
    usuario_id: int,
    ticket_id: int,
    tipo: str = "pedido_creado",
    actor_id: int | None = None,
    institucion_id: str | None = None,
) -> int:
    """Inserta un aviso por ORM con las FKs que exige el esquema."""
    with sesion(motor) as db:
        fila = Notificacion(
            institucion_id=institucion_id or mundo["inst_propia"],
            usuario_id=usuario_id,
            ticket_id=ticket_id,
            tipo=tipo,
            actor_usuario_id=(
                actor_id if actor_id is not None else mundo["admin"]
            ),
            detalle=None,
            leida=False,
        )
        db.add(fila)
        db.commit()
        db.refresh(fila)
        return fila.notificacion_id


def _foto_del_pedido(motor, ticket_id: int) -> dict:
    """Estado, stock y confirmación observables antes/después de una lectura."""
    with sesion(motor) as db:
        ticket = db.get(Ticket, ticket_id)
        detalle = (
            db.query(DetalleTicket)
            .filter(DetalleTicket.ticket_id == ticket_id)
            .one()
        )
        stock = (
            db.query(StockSede)
            .filter(
                StockSede.sede_id == ticket.sede_id,
                StockSede.producto_id == detalle.producto_id,
            )
            .one()
        )
        confirmaciones = (
            db.query(HistorialTransicionTicket)
            .filter(
                HistorialTransicionTicket.ticket_id == ticket_id,
                HistorialTransicionTicket.motivo
                == ticket_service.MOTIVO_CONFIRMACION_ENTREGA,
            )
            .count()
        )
        return {
            "estado_id": ticket.estado_id,
            "fecha_cierre": ticket.fecha_cierre,
            "cantidad_entregada": detalle.cantidad_entregada,
            "stock_actual": stock.stock_actual,
            "confirmaciones": confirmaciones,
        }


def _payload_alta(mundo, *, asunto: str = "Alta 016 accion pendiente") -> dict:
    return {
        "prioridad_id": mundo["prioridad_id"],
        "estado_id": mundo["estados"]["EnRevision"],
        "asunto": asunto,
        "descripcion": "Alta para la matriz de accion_pendiente.",
        "detalles": [
            {"producto_id": mundo["producto_id"], "cantidad_solicitada": 1}
        ],
    }


# ---------------------------------------------------------------------------
# Administrador: EnRevision -> aprobar (con kanban), None en el resto
# ---------------------------------------------------------------------------


def test_admin_en_revision_con_kanban_tiene_aprobar(motor, mundo):
    """§6: Administrador, `EnRevision`, su institución y `kanban` -> aprobar."""
    ticket_id = sembrar_ticket(
        motor,
        mundo,
        usuario_id=mundo["dueno"],
        estado_id=mundo["estados"]["EnRevision"],
        sede_id=mundo["sede_id"],
    )

    assert (
        _accion_de(
            motor, mundo, "Administrador", ticket_id, usuario_id=mundo["admin"]
        )
        == "aprobar"
    )


def test_admin_sin_kanban_no_tiene_accion(motor, mundo):
    """D-6/§6 regla 9: `kanban` apagada retira la acción, no el ticket."""
    ticket_id = sembrar_ticket(
        motor,
        mundo,
        usuario_id=mundo["dueno"],
        estado_id=mundo["estados"]["EnRevision"],
        sede_id=mundo["sede_id"],
    )

    assert (
        _accion_de(
            motor,
            mundo,
            "Administrador",
            ticket_id,
            usuario_id=mundo["admin"],
            capacidades=CapacidadesAccion(kanban=False),
        )
        is None
    )


def test_admin_no_actua_sobre_un_ticket_de_otra_institucion(motor, mundo):
    """§6: un ticket ajeno no le ofrece la aprobación al Administrador."""
    ajeno = sembrar_ticket(
        motor,
        mundo,
        usuario_id=mundo["usuarios_inst02"]["Solicitante"],
        estado_id=mundo["estados"]["EnRevision"],
        institucion_id=mundo["inst_ajena"],
        sede_id=mundo["sede_ajena_id"],
        producto_id=mundo["producto_homonimo_ajeno_id"],
        asunto="Pedido de la institución ajena 016",
    )

    assert (
        _accion_de(
            motor, mundo, "Administrador", ajeno, usuario_id=mundo["admin"]
        )
        is None
    )


# ---------------------------------------------------------------------------
# Bodeguero: EnCurso -> retirar/esperar_stock solo en su sede
# ---------------------------------------------------------------------------


def test_bodeguero_en_curso_con_stock_tiene_retirar(motor, mundo):
    """§6: `EnCurso` con stock en la sede del pedido -> retirar."""
    ticket_id = sembrar_ticket(
        motor,
        mundo,
        usuario_id=mundo["dueno"],
        estado_id=mundo["estados"]["EnCurso"],
        sede_id=mundo["sede_id"],
    )

    assert (
        _accion_de(
            motor,
            mundo,
            "Bodeguero",
            ticket_id,
            usuario_id=mundo["bodeguero"],
            sede_id=mundo["sede_id"],
        )
        == "retirar"
    )


def test_bodeguero_en_curso_sin_stock_tiene_esperar_stock(
    motor, mundo_sin_stock
):
    """§6: sin stock, misma sede y `kanban` -> `esperar_stock` (no es acción)."""
    mundo = mundo_sin_stock
    ticket_id = sembrar_ticket(
        motor,
        mundo,
        usuario_id=mundo["dueno"],
        estado_id=mundo["estados"]["EnCurso"],
        sede_id=mundo["sede_id"],
    )

    assert (
        _accion_de(
            motor,
            mundo,
            "Bodeguero",
            ticket_id,
            usuario_id=mundo["bodeguero"],
            sede_id=mundo["sede_id"],
        )
        == "esperar_stock"
    )


def test_bodeguero_de_otra_sede_no_tiene_accion(motor, mundo):
    """§6 regla 3: el pedido de otra sede no es su acción."""
    ticket_id = sembrar_ticket(
        motor,
        mundo,
        usuario_id=mundo["dueno"],
        estado_id=mundo["estados"]["EnCurso"],
        sede_id=mundo["sede_id"],
    )
    otra_sede = crear_sede(
        motor, institucion_id=mundo["inst_propia"], nombre="Sede Alterna 016"
    )

    assert (
        _accion_de(
            motor,
            mundo,
            "Bodeguero",
            ticket_id,
            usuario_id=mundo["bodeguero"],
            sede_id=otra_sede,
        )
        is None
    )


def test_bodeguero_sin_kanban_no_tiene_accion_ni_espera(motor, mundo):
    """D-6: `kanban` apagada deja `None` también para `esperar_stock`."""
    ticket_id = sembrar_ticket(
        motor,
        mundo,
        usuario_id=mundo["dueno"],
        estado_id=mundo["estados"]["EnCurso"],
        sede_id=mundo["sede_id"],
    )

    assert (
        _accion_de(
            motor,
            mundo,
            "Bodeguero",
            ticket_id,
            usuario_id=mundo["bodeguero"],
            sede_id=mundo["sede_id"],
            capacidades=CapacidadesAccion(kanban=False),
        )
        is None
    )


# ---------------------------------------------------------------------------
# Solicitante: Cerrado sin confirmar -> confirmar_entrega
# ---------------------------------------------------------------------------


def test_solicitante_dueno_en_cerrado_sin_confirmar_confirma(motor, mundo):
    """§6: dueño + `Cerrado` sin confirmar + `tickets` -> confirmar_entrega."""
    ticket_id = sembrar_ticket(
        motor,
        mundo,
        usuario_id=mundo["dueno"],
        estado_id=mundo["estados"]["Cerrado"],
        sede_id=mundo["sede_id"],
    )

    assert (
        _accion_de(
            motor, mundo, "Solicitante", ticket_id, usuario_id=mundo["dueno"]
        )
        == "confirmar_entrega"
    )


def test_solicitante_sin_tickets_no_tiene_accion(motor, mundo):
    """D-6: `tickets` apagada retira la confirmación (la API ya responde 403)."""
    ticket_id = sembrar_ticket(
        motor,
        mundo,
        usuario_id=mundo["dueno"],
        estado_id=mundo["estados"]["Cerrado"],
        sede_id=mundo["sede_id"],
    )

    assert (
        _accion_de(
            motor,
            mundo,
            "Solicitante",
            ticket_id,
            usuario_id=mundo["dueno"],
            capacidades=CapacidadesAccion(tickets=False),
        )
        is None
    )


def test_solicitante_no_dueno_no_tiene_accion(motor, mundo):
    """§6 regla 4: otro Solicitante no confirma una entrega ajena."""
    ticket_id = sembrar_ticket(
        motor,
        mundo,
        usuario_id=mundo["dueno"],
        estado_id=mundo["estados"]["Cerrado"],
        sede_id=mundo["sede_id"],
    )

    assert (
        _accion_de(
            motor, mundo, "Solicitante", ticket_id, usuario_id=mundo["admin"]
        )
        is None
    )


def test_solicitante_con_entrega_confirmada_no_tiene_accion(motor, mundo):
    """§6: la acción desaparece cuando el dueño ya confirmó la entrega."""
    ticket_id = sembrar_ticket(
        motor,
        mundo,
        usuario_id=mundo["dueno"],
        estado_id=mundo["estados"]["Cerrado"],
        sede_id=mundo["sede_id"],
    )
    with sesion(motor) as db:
        ticket_service.confirmar_entrega_ticket(
            db,
            ticket_id,
            _identidad_de(mundo, "Solicitante", mundo["dueno"]),
        )

    assert (
        _accion_de(
            motor, mundo, "Solicitante", ticket_id, usuario_id=mundo["dueno"]
        )
        is None
    )


# ---------------------------------------------------------------------------
# Exposición: listado, detalle y 201
# ---------------------------------------------------------------------------


def test_listado_y_detalle_exponen_la_accion_sin_mutar(
    motor, cliente, mundo, identidad_actual
):
    """AC-12: listado y detalle exponen `aprobar` sin tocar estado/stock/confirmación."""
    ticket_id = sembrar_ticket(
        motor,
        mundo,
        usuario_id=mundo["dueno"],
        estado_id=mundo["estados"]["EnRevision"],
        sede_id=mundo["sede_id"],
    )
    antes = _foto_del_pedido(motor, ticket_id)
    _actuar_como(identidad_actual, mundo, "Administrador", mundo["admin"])

    listado = cliente.get(RUTA_TICKETS)
    detalle = cliente.get(RUTA_DETALLE.format(ticket_id=ticket_id))

    assert listado.status_code == 200, listado.text
    del_listado = next(
        fila for fila in listado.json() if fila["ticket_id"] == ticket_id
    )
    assert del_listado["accion_pendiente"] == "aprobar"

    assert detalle.status_code == 200, detalle.text
    assert detalle.json()["accion_pendiente"] == "aprobar"

    assert _foto_del_pedido(motor, ticket_id) == antes


def test_el_201_expone_el_campo_y_no_altera_el_contrato(
    cliente, mundo, identidad_actual
):
    """AC-12: el `201` del alta lleva el campo aditivo; para el dueño es `None`."""
    _actuar_como(identidad_actual, mundo, "Solicitante", mundo["dueno"])

    alta = cliente.post(RUTA_TICKETS, json=_payload_alta(mundo))

    assert alta.status_code == 201, alta.text
    cuerpo = alta.json()
    assert "accion_pendiente" in cuerpo
    # El alta nace en `EnRevision` y el actor es el dueño Solicitante: no hay
    # acción de confirmación (que solo aplica a `Cerrado`).
    assert cuerpo["accion_pendiente"] is None
    assert cuerpo["etiqueta_proceso"]
    assert cuerpo["stock_disponible"] is False
    assert cuerpo["entrega_confirmada"] is False


@pytest.mark.parametrize(
    "capacidades,esperado",
    [
        (None, "aprobar"),
        (CapacidadesAccion(kanban=False), None),
    ],
)
def test_el_read_model_del_201_calcula_la_accion(
    motor, mundo, capacidades, esperado
):
    """AC-12: el `201` calcula la matriz con las capacidades inyectadas.

    El único rol que puede crear por HTTP es el Solicitante, para quien la
    matriz nunca da una acción en `EnRevision`. Se invoca el servicio directo
    (rol-agnóstico por diseño) con una identidad Administradora para acreditar
    que el `201` sí calcula y respeta `kanban`.
    """
    datos = TicketCrear(
        prioridad_id=mundo["prioridad_id"],
        estado_id=mundo["estados"]["EnRevision"],
        asunto="Alta 201 con acción",
        descripcion="Alta del read model del 201.",
        detalles=[
            DetalleTicketCrear(
                producto_id=mundo["producto_id"], cantidad_solicitada=1
            )
        ],
    )
    with sesion(motor) as db:
        respuesta = ticket_service.crear_ticket(
            db,
            datos,
            _identidad_de(mundo, "Administrador", mundo["admin"]),
            capacidades,
        )

    assert respuesta.accion_pendiente == esperado


# ---------------------------------------------------------------------------
# Campana: el mismo cálculo por ítem
# ---------------------------------------------------------------------------


def test_la_campana_calcula_la_accion_por_item(
    motor, cliente, mundo, identidad_actual
):
    """§5 regla 8/AC-12: cada aviso lleva la acción vigente de su ticket."""
    en_revision = sembrar_ticket(
        motor,
        mundo,
        usuario_id=mundo["dueno"],
        estado_id=mundo["estados"]["EnRevision"],
        sede_id=mundo["sede_id"],
    )
    en_curso = sembrar_ticket(
        motor,
        mundo,
        usuario_id=mundo["dueno"],
        estado_id=mundo["estados"]["EnCurso"],
        sede_id=mundo["sede_id"],
    )
    _sembrar_aviso(
        motor, mundo, usuario_id=mundo["admin"], ticket_id=en_revision
    )
    _sembrar_aviso(
        motor,
        mundo,
        usuario_id=mundo["admin"],
        ticket_id=en_curso,
        tipo="pedido_editado",
    )
    _actuar_como(identidad_actual, mundo, "Administrador", mundo["admin"])

    campana = cliente.get(RUTA_CAMPANA)

    assert campana.status_code == 200, campana.text
    acciones = {
        item["ticket_id"]: item["accion_pendiente"]
        for item in campana.json()["notificaciones"]
    }
    assert acciones == {en_revision: "aprobar", en_curso: None}


def test_la_campana_con_kanban_apagada_sigue_y_solo_la_accion_es_none(
    motor, cliente, mundo, identidad_actual
):
    """AC-6: `kanban` apagada no oculta la campana; retira la acción."""
    ticket_id = sembrar_ticket(
        motor,
        mundo,
        usuario_id=mundo["dueno"],
        estado_id=mundo["estados"]["EnRevision"],
        sede_id=mundo["sede_id"],
    )
    _sembrar_aviso(
        motor, mundo, usuario_id=mundo["admin"], ticket_id=ticket_id
    )
    sembrar_contexto_capacidades(
        motor, mundo, frozenset({"kanban"}), correo=CORREO_ACCION
    )
    _actuar_como(
        identidad_actual,
        mundo,
        "Administrador",
        mundo["admin"],
        correo=CORREO_ACCION,
    )

    campana = cliente.get(RUTA_CAMPANA)

    assert campana.status_code == 200, campana.text
    items = campana.json()["notificaciones"]
    assert len(items) == 1
    assert items[0]["ticket_id"] == ticket_id
    assert items[0]["accion_pendiente"] is None


def test_la_campana_del_bodeguero_retira_con_stock(
    motor, cliente, mundo, identidad_actual
):
    """§6: el aviso del Bodeguero de la sede en `EnCurso` con stock -> retirar."""
    ticket_id = sembrar_ticket(
        motor,
        mundo,
        usuario_id=mundo["dueno"],
        estado_id=mundo["estados"]["EnCurso"],
        sede_id=mundo["sede_id"],
    )
    _sembrar_aviso(
        motor,
        mundo,
        usuario_id=mundo["bodeguero"],
        ticket_id=ticket_id,
        tipo="pedido_aprobado",
    )
    _actuar_como(
        identidad_actual,
        mundo,
        "Bodeguero",
        mundo["bodeguero"],
        sede_id=mundo["sede_id"],
    )

    campana = cliente.get(RUTA_CAMPANA)

    assert campana.status_code == 200, campana.text
    assert campana.json()["notificaciones"][0]["accion_pendiente"] == "retirar"


def test_la_campana_del_solicitante_confirma_la_entrega(
    motor, cliente, mundo, identidad_actual
):
    """§6: el aviso del dueño sobre un `Cerrado` sin confirmar -> confirmar_entrega."""
    ticket_id = sembrar_ticket(
        motor,
        mundo,
        usuario_id=mundo["dueno"],
        estado_id=mundo["estados"]["Cerrado"],
        sede_id=mundo["sede_id"],
    )
    _sembrar_aviso(
        motor,
        mundo,
        usuario_id=mundo["dueno"],
        ticket_id=ticket_id,
        tipo="pedido_retirado",
        actor_id=mundo["bodeguero"],
    )
    _actuar_como(identidad_actual, mundo, "Solicitante", mundo["dueno"])

    campana = cliente.get(RUTA_CAMPANA)

    assert campana.status_code == 200, campana.text
    assert (
        campana.json()["notificaciones"][0]["accion_pendiente"]
        == "confirmar_entrega"
    )


def test_la_campana_no_hace_consultas_por_aviso(
    motor, cliente, mundo, identidad_actual
):
    """TD-6: el número de consultas de la campana no crece con los avisos.

    Se compara 1 aviso contra 3, todos sobre pedidos `EnCurso` de la misma sede
    para ejercitar también la simulación de stock y el read model de proceso.
    Lo que protege la prueba es que el cálculo en lote no consulte por ítem.
    """
    primero = sembrar_ticket(
        motor,
        mundo,
        usuario_id=mundo["dueno"],
        estado_id=mundo["estados"]["EnCurso"],
        sede_id=mundo["sede_id"],
    )
    _sembrar_aviso(
        motor, mundo, usuario_id=mundo["admin"], ticket_id=primero
    )
    _actuar_como(identidad_actual, mundo, "Administrador", mundo["admin"])
    contador = {"n": 0}

    def contar(*_args, **_kwargs):
        contador["n"] += 1

    event.listen(motor, "before_cursor_execute", contar)
    try:
        contador["n"] = 0
        assert cliente.get(RUTA_CAMPANA).status_code == 200
        con_uno = contador["n"]

        for _ in range(2):
            otro = sembrar_ticket(
                motor,
                mundo,
                usuario_id=mundo["dueno"],
                estado_id=mundo["estados"]["EnCurso"],
                sede_id=mundo["sede_id"],
            )
            _sembrar_aviso(
                motor, mundo, usuario_id=mundo["admin"], ticket_id=otro
            )
        contador["n"] = 0
        campana = cliente.get(RUTA_CAMPANA)
    finally:
        event.remove(motor, "before_cursor_execute", contar)

    assert campana.status_code == 200, campana.text
    assert len(campana.json()["notificaciones"]) == 3
    assert con_uno == contador["n"], (
        "la campana no puede emitir una consulta por aviso (N+1): "
        f"{con_uno} queries con 1 aviso y {contador['n']} con 3"
    )


# ---------------------------------------------------------------------------
# Contrato OpenAPI
# ---------------------------------------------------------------------------


def test_openapi_expone_accion_pendiente_en_los_tres_dtos():
    """AC-12: el campo aditivo aparece en el read model del pedido y la campana."""
    esquema = app.openapi()
    for nombre in (
        "TicketRespuesta",
        "TicketDetalleRespuesta",
        "NotificacionRespuesta",
    ):
        propiedades = esquema["components"]["schemas"][nombre]["properties"]
        assert "accion_pendiente" in propiedades, nombre
