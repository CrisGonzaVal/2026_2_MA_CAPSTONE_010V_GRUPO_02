"""T16 (Feature 016, enmienda AC-27): contador de acciones pendientes.

Seam bajo prueba: la interfaz HTTP real (`GET /api/v1/tickets/acciones-pendientes`)
y el servicio `ticket_service.contar_acciones_pendientes`. Se acredita:

* Administrador `EnRevision` + `kanban` -> cuenta; `kanban` apagada -> 0.
* Bodeguero `EnCurso` + stock + su sede -> cuenta; sin stock (`esperar_stock`) y
  otra sede -> no cuenta.
* Solicitante dueño `Cerrado` sin confirmar + `tickets` -> cuenta; confirmado,
  no dueño o `tickets` apagada -> no cuenta / 403.
* El contador cuenta **tickets**, no notificaciones: el cuerpo es `{total}` sin
  ids ni asuntos, no hay 404/422 y los parametros de alcance se ignoran.
* 401 sin sesion, 403 del Superadmin y 403 con la capacidad `tickets` apagada;
  con `kanban` apagada el endpoint sigue en 200 con el conteo del Solicitante.
* La ruta estatica se declara antes de `GET /tickets/{ticket_id}`.
* El conteo no hace N+1; la matriz queda en 77 y `/openapi.json` en 79/77.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event

from app.core import capacidades, permisos
from app.main import app
from app.models import CAPACIDADES, Notificacion, Usuario
from app.services import ticket_service

from tests.funcional.integracion._soporte_ciclo_vida_013 import (
    sembrar_contexto_capacidades,
    sembrar_mundo_013,
    sembrar_ticket,
)
from tests.funcional.integracion._soporte_retiro_013 import sembrar_ticket_retiro
from tests.funcional.integracion._soporte_sede_011 import (
    asignar_sede_a_usuario,
    crear_sede,
    crear_stock_sede,
    identidad,
    sesion,
)

RUTA_ACCIONES = "/api/v1/tickets/acciones-pendientes"
RUTA_DETALLE = "/api/v1/tickets/{ticket_id}"

#: Correo de la identidad de contexto para el gating de capacidad: solo
#: participa en `funcion_institucion` (no se persiste como usuario).
CORREO_ACCIONES = "acciones.pendientes.016@compustock.cl"

_ROLES_ACCIONES = frozenset({"Administrador", "Bodeguero", "Solicitante"})
_METODOS_OPENAPI = {"get", "post", "put", "patch", "delete", "options", "head"}
_PREFIJO_V1 = "/api/v1"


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
    correo: str = CORREO_ACCIONES,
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
    correo: str = CORREO_ACCIONES,
):
    """Fija la identidad de la sesion de prueba sin recrear el `TestClient`."""
    identidad_actual["actual"] = _identidad_de(
        mundo, rol, usuario_id, sede_id=sede_id, correo=correo
    )
    return identidad_actual["actual"]


def _sembrar_aviso(
    motor,
    mundo,
    *,
    usuario_id: int,
    ticket_id: int,
    tipo: str = "pedido_creado",
    actor_id: int | None = None,
) -> int:
    """Inserta un aviso por ORM con las FKs que exige el esquema."""
    with sesion(motor) as db:
        fila = Notificacion(
            institucion_id=mundo["inst_propia"],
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


def _total(cliente) -> int:
    """`total` de la respuesta, verificando antes el 200."""
    respuesta = cliente.get(RUTA_ACCIONES)
    assert respuesta.status_code == 200, respuesta.text
    cuerpo = respuesta.json()
    assert set(cuerpo) == {"total"}, cuerpo
    return cuerpo["total"]


# ---------------------------------------------------------------------------
# Administrador: EnRevision -> cuenta con kanban; sin kanban -> 0
# ---------------------------------------------------------------------------


def test_admin_en_revision_cuenta_el_ticket(motor, cliente, mundo, identidad_actual):
    """AC-27: Administrador, `EnRevision`, su institucion y `kanban` -> cuenta."""
    sembrar_ticket(
        motor,
        mundo,
        usuario_id=mundo["dueno"],
        estado_id=mundo["estados"]["EnRevision"],
        sede_id=mundo["sede_id"],
    )
    _actuar_como(identidad_actual, mundo, "Administrador", mundo["admin"])

    assert _total(cliente) == 1


def test_admin_sin_kanban_no_cuenta_el_ticket(
    motor, cliente, mundo, identidad_actual
):
    """AC-27: `kanban` apagada retira `aprobar`; el endpoint sigue en 200."""
    sembrar_ticket(
        motor,
        mundo,
        usuario_id=mundo["dueno"],
        estado_id=mundo["estados"]["EnRevision"],
        sede_id=mundo["sede_id"],
    )
    sembrar_contexto_capacidades(
        motor, mundo, frozenset({"kanban"}), correo=CORREO_ACCIONES
    )
    _actuar_como(
        identidad_actual,
        mundo,
        "Administrador",
        mundo["admin"],
        correo=CORREO_ACCIONES,
    )

    respuesta = cliente.get(RUTA_ACCIONES)

    assert respuesta.status_code == 200, respuesta.text
    assert respuesta.json() == {"total": 0}


def test_admin_no_cuenta_tickets_de_otra_institucion(
    motor, cliente, mundo, identidad_actual
):
    """AC-27: el alcance es el de `GET /tickets/`; no cruza instituciones."""
    sembrar_ticket(
        motor,
        mundo,
        usuario_id=mundo["usuarios_inst02"]["Solicitante"],
        estado_id=mundo["estados"]["EnRevision"],
        institucion_id=mundo["inst_ajena"],
        sede_id=mundo["sede_ajena_id"],
        producto_id=mundo["producto_homonimo_ajeno_id"],
        asunto="Pedido de la institucion ajena 016",
    )
    _actuar_como(identidad_actual, mundo, "Administrador", mundo["admin"])

    assert _total(cliente) == 0


# ---------------------------------------------------------------------------
# Bodeguero: EnCurso + stock + su sede -> cuenta; sin stock / otra sede -> no
# ---------------------------------------------------------------------------


def test_bodeguero_en_curso_con_stock_cuenta_el_retiro(
    motor, cliente, mundo, identidad_actual
):
    """AC-27: `EnCurso` con `stock_disponible` en su sede y `kanban` -> cuenta."""
    sembrar_ticket(
        motor,
        mundo,
        usuario_id=mundo["dueno"],
        estado_id=mundo["estados"]["EnCurso"],
        sede_id=mundo["sede_id"],
    )
    _actuar_como(
        identidad_actual,
        mundo,
        "Bodeguero",
        mundo["bodeguero"],
        sede_id=mundo["sede_id"],
    )

    assert _total(cliente) == 1


def test_bodeguero_sin_stock_no_cuenta_esperar_stock(
    motor, cliente, mundo_sin_stock, identidad_actual
):
    """AC-27: `esperar_stock` es un estado neutro, no una accion contable."""
    mundo = mundo_sin_stock
    sembrar_ticket(
        motor,
        mundo,
        usuario_id=mundo["dueno"],
        estado_id=mundo["estados"]["EnCurso"],
        sede_id=mundo["sede_id"],
    )
    _actuar_como(
        identidad_actual,
        mundo,
        "Bodeguero",
        mundo["bodeguero"],
        sede_id=mundo["sede_id"],
    )

    assert _total(cliente) == 0


def test_bodeguero_no_cuenta_el_pedido_de_otra_sede(
    motor, cliente, mundo, identidad_actual
):
    """AC-27: el conteo de Bodeguero se limita a su `usuario.sede_id`."""
    otra_sede = crear_sede(
        motor, institucion_id=mundo["inst_propia"], nombre="Sede Alterna 016"
    )
    crear_stock_sede(
        motor,
        sede_id=otra_sede,
        producto_id=mundo["producto_id"],
        stock_actual=50,
        institucion_id=mundo["inst_propia"],
    )
    sembrar_ticket(
        motor,
        mundo,
        usuario_id=mundo["dueno"],
        estado_id=mundo["estados"]["EnCurso"],
        sede_id=otra_sede,
    )
    _actuar_como(
        identidad_actual,
        mundo,
        "Bodeguero",
        mundo["bodeguero"],
        sede_id=mundo["sede_id"],
    )

    assert _total(cliente) == 0


def test_bodeguero_sin_kanban_no_cuenta_el_retiro(
    motor, cliente, mundo, identidad_actual
):
    """AC-27: `kanban` apagada deja `None` tambien para el retiro."""
    sembrar_ticket(
        motor,
        mundo,
        usuario_id=mundo["dueno"],
        estado_id=mundo["estados"]["EnCurso"],
        sede_id=mundo["sede_id"],
    )
    sembrar_contexto_capacidades(
        motor, mundo, frozenset({"kanban"}), correo=CORREO_ACCIONES
    )
    _actuar_como(
        identidad_actual,
        mundo,
        "Bodeguero",
        mundo["bodeguero"],
        sede_id=mundo["sede_id"],
        correo=CORREO_ACCIONES,
    )

    assert _total(cliente) == 0


# ---------------------------------------------------------------------------
# Solicitante: Cerrado sin confirmar + tickets -> cuenta
# ---------------------------------------------------------------------------


def test_solicitante_dueno_en_cerrado_sin_confirmar_cuenta(
    motor, cliente, mundo, identidad_actual
):
    """AC-27: dueño + `Cerrado` sin confirmar + `tickets` -> cuenta."""
    sembrar_ticket(
        motor,
        mundo,
        usuario_id=mundo["dueno"],
        estado_id=mundo["estados"]["Cerrado"],
        sede_id=mundo["sede_id"],
    )
    _actuar_como(identidad_actual, mundo, "Solicitante", mundo["dueno"])

    assert _total(cliente) == 1


def test_solicitante_con_entrega_confirmada_no_cuenta(
    motor, cliente, mundo, identidad_actual
):
    """AC-27: la accion desaparece cuando el dueño ya confirmo la entrega."""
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
    _actuar_como(identidad_actual, mundo, "Solicitante", mundo["dueno"])

    assert _total(cliente) == 0


def test_solicitante_no_dueno_no_cuenta(
    motor, cliente, mundo, identidad_actual
):
    """AC-27: el Solicitante solo cuenta sus propios pedidos."""
    sembrar_ticket(
        motor,
        mundo,
        usuario_id=mundo["dueno"],
        estado_id=mundo["estados"]["Cerrado"],
        sede_id=mundo["sede_id"],
    )
    _actuar_como(identidad_actual, mundo, "Solicitante", mundo["admin"])

    assert _total(cliente) == 0


def test_con_kanban_apagada_el_solicitante_sigue_contando(
    motor, cliente, mundo, identidad_actual
):
    """AC-27: `kanban` apagada solo anula las acciones de Admin/Bodeguero."""
    sembrar_ticket(
        motor,
        mundo,
        usuario_id=mundo["dueno"],
        estado_id=mundo["estados"]["Cerrado"],
        sede_id=mundo["sede_id"],
    )
    sembrar_contexto_capacidades(
        motor, mundo, frozenset({"kanban"}), correo=CORREO_ACCIONES
    )
    _actuar_como(
        identidad_actual,
        mundo,
        "Solicitante",
        mundo["dueno"],
        correo=CORREO_ACCIONES,
    )

    respuesta = cliente.get(RUTA_ACCIONES)

    assert respuesta.status_code == 200, respuesta.text
    assert respuesta.json() == {"total": 1}


# ---------------------------------------------------------------------------
# Enmienda 03/Dic/2026: regresion del badge por sede y departamento
# (AC-41/AC-49). El prefiltro de lectura cambia, el conteo final no.
# ---------------------------------------------------------------------------


def test_badge_solicitante_solo_sus_confirmaciones_ac_49(
    motor, cliente, mundo, identidad_actual
):
    """AC-49: el badge sigue contando solo las confirmaciones del dueño.

    El colega del mismo departamento aparece en la lectura por departamento,
    pero su `Cerrado` sin confirmar no suma al contador personal.
    """
    sembrar_ticket(
        motor,
        mundo,
        usuario_id=mundo["dueno"],
        estado_id=mundo["estados"]["Cerrado"],
        sede_id=mundo["sede_id"],
        asunto="Confirmacion propia",
    )
    with sesion(motor) as db:
        dueno = db.get(Usuario, mundo["dueno"])
        colega = Usuario(
            nombre="Colega",
            apellido="Departamento",
            correo="colega.badge016@compustock.cl",
            departamento_id=mundo["departamento_id"],
            rol_id=dueno.rol_id,
        )
        db.add(colega)
        db.commit()
        db.refresh(colega)
        colega_id = colega.usuario_id
    sembrar_ticket(
        motor,
        mundo,
        usuario_id=colega_id,
        estado_id=mundo["estados"]["Cerrado"],
        sede_id=mundo["sede_id"],
        asunto="Confirmacion del colega",
    )
    _actuar_como(identidad_actual, mundo, "Solicitante", mundo["dueno"])

    assert _total(cliente) == 1


def test_bodeguero_sin_sede_no_cuenta_con_institucion_resoluble_ac_41(
    motor, cliente, mundo, identidad_actual
):
    """AC-41: sin sede y con institucion resoluble, el contador es `{total: 0}`."""
    sembrar_ticket(
        motor,
        mundo,
        usuario_id=mundo["dueno"],
        estado_id=mundo["estados"]["EnCurso"],
        sede_id=mundo["sede_id"],
    )
    _actuar_como(
        identidad_actual,
        mundo,
        "Bodeguero",
        mundo["bodeguero"],
        sede_id=None,
    )

    assert _total(cliente) == 0


def test_bodeguero_no_cuenta_un_ticket_sin_sede_ac_41(
    motor, cliente, mundo, identidad_actual
):
    """AC-41: un `EnCurso` con `sede_id` nulo no es de la sede de nadie."""
    sembrar_ticket_retiro(motor, mundo, estado="EnCurso", sede_id=None)
    _actuar_como(
        identidad_actual,
        mundo,
        "Bodeguero",
        mundo["bodeguero"],
        sede_id=mundo["sede_id"],
    )

    assert _total(cliente) == 0


def test_bodeguero_sin_institucion_403_ac_41(
    motor, cliente, mundo, identidad_actual
):
    """AC-41: sin institucion resoluble el badge conserva el 403 de D-4."""
    sembrar_ticket(
        motor,
        mundo,
        usuario_id=mundo["dueno"],
        estado_id=mundo["estados"]["EnCurso"],
        sede_id=mundo["sede_id"],
    )
    identidad_actual["actual"] = identidad(
        "Bodeguero",
        987654,
        usuario_id=mundo["bodeguero"],
        sede_id=mundo["sede_id"],
        correo=CORREO_ACCIONES,
    )

    respuesta = cliente.get(RUTA_ACCIONES)

    assert respuesta.status_code == 403, respuesta.text


def test_solicitante_sin_departamento_403_en_badge_ac_49(
    motor, cliente, mundo, identidad_actual
):
    """AC-49/D-31: sin departamento el badge responde 403, no `{total: 0}`."""
    sembrar_ticket(
        motor,
        mundo,
        usuario_id=mundo["dueno"],
        estado_id=mundo["estados"]["Cerrado"],
        sede_id=mundo["sede_id"],
    )
    identidad_actual["actual"] = identidad(
        "Solicitante",
        None,
        usuario_id=mundo["dueno"],
        correo=CORREO_ACCIONES,
    )

    respuesta = cliente.get(RUTA_ACCIONES)

    assert respuesta.status_code == 403, respuesta.text


# ---------------------------------------------------------------------------
# Cuenta tickets, no avisos; cuerpo `{total}`; alcance y sin 404/422
# ---------------------------------------------------------------------------


def test_no_cuenta_notificaciones_ni_expone_ids_ni_asuntos(
    motor, cliente, mundo, identidad_actual
):
    """AC-27/D-16: el contador es de tickets; el cuerpo solo lleva `total`."""
    ticket_id = sembrar_ticket(
        motor,
        mundo,
        usuario_id=mundo["dueno"],
        estado_id=mundo["estados"]["EnRevision"],
        sede_id=mundo["sede_id"],
    )
    for _ in range(4):
        _sembrar_aviso(
            motor, mundo, usuario_id=mundo["admin"], ticket_id=ticket_id
        )
    _actuar_como(identidad_actual, mundo, "Administrador", mundo["admin"])

    respuesta = cliente.get(RUTA_ACCIONES)

    assert respuesta.status_code == 200, respuesta.text
    assert respuesta.json() == {"total": 1}
    assert "ticket_id" not in respuesta.json()
    assert "asunto" not in respuesta.json()


def test_los_parametros_de_alcance_se_ignoran(
    motor, cliente, mundo, identidad_actual
):
    """§8.5: no acepta filtros; el alcance sale de la identidad autenticada."""
    sembrar_ticket(
        motor,
        mundo,
        usuario_id=mundo["dueno"],
        estado_id=mundo["estados"]["EnRevision"],
        sede_id=mundo["sede_id"],
    )
    sembrar_ticket(
        motor,
        mundo,
        usuario_id=mundo["usuarios_inst02"]["Solicitante"],
        estado_id=mundo["estados"]["EnRevision"],
        institucion_id=mundo["inst_ajena"],
        sede_id=mundo["sede_ajena_id"],
        producto_id=mundo["producto_homonimo_ajeno_id"],
        asunto="Pedido ajeno que no se cuenta",
    )
    _actuar_como(identidad_actual, mundo, "Administrador", mundo["admin"])

    respuesta = cliente.get(
        RUTA_ACCIONES,
        params={
            "usuario_id": mundo["dueno"],
            "institucion_id": mundo["inst_ajena"],
            "estado_id": mundo["estados"]["EnRevision"],
            "sede_id": mundo["sede_ajena_id"],
        },
    )

    assert respuesta.status_code == 200, respuesta.text
    assert respuesta.json() == {"total": 1}


# ---------------------------------------------------------------------------
# Autenticacion, autorizacion y capacidad
# ---------------------------------------------------------------------------


def test_sin_sesion_responde_401():
    """§8.5: sin Bearer valido no hay lectura del contador."""
    with TestClient(app) as cliente_sin_identidad:
        respuesta = cliente_sin_identidad.get(RUTA_ACCIONES)

    assert respuesta.status_code == 401, respuesta.text
    assert "detail" in respuesta.json()


def test_superadmin_recibe_403(motor, cliente, mundo, identidad_actual):
    """§8.5: el Superadmin no tiene fila en la matriz."""
    sembrar_ticket(
        motor,
        mundo,
        usuario_id=mundo["dueno"],
        estado_id=mundo["estados"]["EnRevision"],
        sede_id=mundo["sede_id"],
    )
    _actuar_como(identidad_actual, mundo, "Superadmin", mundo["admin"])

    respuesta = cliente.get(RUTA_ACCIONES)

    assert respuesta.status_code == 403, respuesta.text
    assert "detail" in respuesta.json()


def test_capacidad_tickets_apagada_responde_403(
    motor, cliente, mundo, identidad_actual
):
    """§8.5: la operacion depende de `tickets`; apagada responde 403."""
    sembrar_ticket(
        motor,
        mundo,
        usuario_id=mundo["dueno"],
        estado_id=mundo["estados"]["Cerrado"],
        sede_id=mundo["sede_id"],
    )
    sembrar_contexto_capacidades(
        motor, mundo, frozenset({"tickets"}), correo=CORREO_ACCIONES
    )
    _actuar_como(
        identidad_actual,
        mundo,
        "Solicitante",
        mundo["dueno"],
        correo=CORREO_ACCIONES,
    )

    respuesta = cliente.get(RUTA_ACCIONES)

    assert respuesta.status_code == 403, respuesta.text
    assert "detail" in respuesta.json()


# ---------------------------------------------------------------------------
# Ruta estatica, no N+1 y contrato de gobierno
# ---------------------------------------------------------------------------


def test_la_ruta_estatica_se_declara_antes_del_parametro(
    motor, cliente, mundo, identidad_actual
):
    """§8.5: `acciones-pendientes` no puede ser capturado por `{ticket_id}`."""
    from app.api.v1.endpoints import tickets as modulo

    rutas = [ruta.path for ruta in modulo.router.routes]
    assert "/tickets/acciones-pendientes" in rutas
    assert rutas.index("/tickets/acciones-pendientes") < rutas.index(
        "/tickets/{ticket_id}"
    )

    sembrar_ticket(
        motor,
        mundo,
        usuario_id=mundo["dueno"],
        estado_id=mundo["estados"]["EnRevision"],
        sede_id=mundo["sede_id"],
    )
    _actuar_como(identidad_actual, mundo, "Administrador", mundo["admin"])

    respuesta = cliente.get(RUTA_ACCIONES)

    # Si `{ticket_id}` capturara la ruta, el parametro entero fallaria con 422.
    assert respuesta.status_code == 200, respuesta.text
    assert respuesta.json() == {"total": 1}


def test_el_conteo_no_hace_consultas_por_ticket(
    motor, cliente, mundo, identidad_actual
):
    """AC-27: una consulta de candidatos + proceso en lote; sin N+1."""
    sembrar_ticket(
        motor,
        mundo,
        usuario_id=mundo["dueno"],
        estado_id=mundo["estados"]["EnRevision"],
        sede_id=mundo["sede_id"],
    )
    _actuar_como(identidad_actual, mundo, "Administrador", mundo["admin"])
    contador = {"n": 0}

    def contar(*_args, **_kwargs):
        contador["n"] += 1

    event.listen(motor, "before_cursor_execute", contar)
    try:
        contador["n"] = 0
        assert _total(cliente) == 1
        con_uno = contador["n"]

        for _ in range(2):
            sembrar_ticket(
                motor,
                mundo,
                usuario_id=mundo["dueno"],
                estado_id=mundo["estados"]["EnRevision"],
                sede_id=mundo["sede_id"],
            )
        contador["n"] = 0
        assert _total(cliente) == 3
    finally:
        event.remove(motor, "before_cursor_execute", contar)

    assert con_uno == contador["n"], (
        "el conteo no puede emitir una consulta por ticket (N+1): "
        f"{con_uno} queries con 1 ticket y {contador['n']} con 3"
    )


def test_la_matriz_declara_la_operacion_para_los_tres_roles():
    """§8.5: una fila aditiva con los tres roles institucionales; matriz 77."""
    clave = ("GET", RUTA_ACCIONES)
    assert clave in permisos.MATRIZ_PERMISOS
    assert permisos.MATRIZ_PERMISOS[clave] == _ROLES_ACCIONES
    assert "Superadmin" not in permisos.MATRIZ_PERMISOS[clave]
    assert len(permisos.MATRIZ_PERMISOS) == 77


def test_la_operacion_se_gatea_por_la_capacidad_tickets():
    """§8.5: capacidad existente `tickets`; el conjunto cerrado sigue en siete."""
    assert capacidades.capacidad_de_operacion("GET", RUTA_ACCIONES) == "tickets"
    assert len(CAPACIDADES) == 7


def _operaciones(esquema: dict):
    for ruta, metodos in esquema["paths"].items():
        for metodo in metodos:
            if metodo.lower() in _METODOS_OPENAPI:
                yield ruta, metodo.lower()


def test_openapi_publica_79_entradas_77_v1_y_el_contrato(cliente):
    """§8.5: 77 v1 + `GET /` + `/health` = 79 entradas; sin 404 ni 422."""
    esquema = cliente.get("/openapi.json").json()
    operaciones = list(_operaciones(esquema))

    assert len(operaciones) == 79
    v1 = [ruta for ruta, _ in operaciones if ruta.startswith(_PREFIJO_V1)]
    assert len(v1) == 77
    assert sorted(
        ruta for ruta, _ in operaciones if not ruta.startswith(_PREFIJO_V1)
    ) == ["/", "/health"]

    operacion = esquema["paths"][RUTA_ACCIONES]["get"]
    assert {
        "200",
        "401",
        "403",
    } <= set(operacion["responses"])
    assert "404" not in operacion["responses"]
    assert "422" not in operacion["responses"]
    assert "total" in operacion["description"]

    referencia = operacion["responses"]["200"]["content"]["application/json"][
        "schema"
    ]["$ref"]
    assert referencia.endswith("/AccionesPendientesRespuesta")

    propiedades = esquema["components"]["schemas"][
        "AccionesPendientesRespuesta"
    ]["properties"]
    assert set(propiedades) == {"total"}, propiedades
    assert "ids" not in propiedades
    assert "asuntos" not in propiedades
