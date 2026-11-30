"""T3 (Feature 016): contrato HTTP de las notificaciones in-app.

Seam bajo prueba: la interfaz HTTP (`TestClient`). T3 expone las tres
operaciones de §8 de la spec sin cablear aun las mutaciones (T4/T7/T8/T9) ni la
campana (T5/T6/T10). Se acredita:

* `GET /api/v1/notificaciones/` con `no_leidas`, `total`, orden
  `fecha_creacion DESC, notificacion_id DESC`, paginacion 1-50/20 y aislamiento
  por la identidad (los parametros `usuario_id`/`institucion_id` del cliente se
  ignoran);
* `PATCH /api/v1/notificaciones/{id}` con `{"leida": true}`, sello de
  `fecha_lectura`, idempotencia, 404 oculto identico para id ajeno/inexistente y
  422 para `false` o campos extra;
* `PATCH /api/v1/notificaciones/leidas` sin cuerpo, con `actualizadas` y el
  contador real posterior (puede ser > 0); idempotente y no capturado por el
  parametro de path;
* 401 sin sesion, 403 del Superadmin por matriz y 403 con la capacidad
  `tickets` apagada; `kanban` apagada no oculta la campana;
* `/openapi.json` publica 79 entradas (77 v1) y documenta las tres operaciones
  con su contrato por operacion (el total incorpora la operacion aditiva de
  acciones pendientes de T16, enmienda AC-27).

`accion_pendiente` es calculada por T10/T16: el campo ya viaja en el DTO y aqui
se fija como seam para no cambiar el contrato.
"""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.models import Notificacion
from app.services import notificacion_service

from tests.funcional.integracion._soporte_ciclo_vida_013 import (
    sembrar_contexto_capacidades,
    sembrar_mundo_013,
    sembrar_ticket,
)
from tests.funcional.integracion._soporte_sede_011 import (
    asignar_sede_a_usuario,
    identidad,
    sesion,
)

RUTA_LISTADO = "/api/v1/notificaciones/"
RUTA_UNA = "/api/v1/notificaciones/{notificacion_id}"
RUTA_LEIDAS = "/api/v1/notificaciones/leidas"

#: Correo de la identidad de contexto: solo participa en el gating de
#: capacidad de la institucion (no se persiste como usuario).
CORREO_016 = "notificaciones.016@compustock.cl"

_METODOS_OPENAPI = {"get", "post", "put", "patch", "delete"}
_PREFIJO_V1 = "/api/v1"

BASE = datetime(2020, 1, 1, 12, 0, 0)


# ---------------------------------------------------------------------------
# Mundo: INST01 con su sede y los tres roles institucionales; INST02 como
# institucion ajena.
# ---------------------------------------------------------------------------


@pytest.fixture
def mundo(motor, dos_instituciones):
    """Mundo de la 013 (catalogo y sede) sin stock: T3 solo lee avisos."""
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


@pytest.fixture
def ticket_id(motor, mundo):
    """Pedido de INST01 para colgar los avisos del mundo."""
    return sembrar_ticket(
        motor,
        mundo,
        usuario_id=mundo["dueno"],
        estado_id=mundo["estados"]["EnRevision"],
        sede_id=mundo["sede_id"],
        asunto="Cuadernos 016",
    )


def _identidad_de(mundo, rol: str, usuario_id: int, *, correo: str = CORREO_016):
    """Identidad autenticada suelta con ids reales y el rol pedido."""
    return identidad(
        rol,
        mundo["departamento_id"],
        usuario_id=usuario_id,
        correo=correo,
    )


def _actuar_como(
    identidad_actual,
    mundo,
    *,
    rol: str = "Solicitante",
    usuario_id: int | None = None,
    correo: str = CORREO_016,
):
    """Fija la identidad de la sesion de prueba sin recrear el `TestClient`."""
    if usuario_id is None:
        usuario_id = mundo["dueno"]
    identidad_actual["actual"] = _identidad_de(
        mundo, rol, usuario_id, correo=correo
    )
    return identidad_actual["actual"]


# ---------------------------------------------------------------------------
# Siembra directa de avisos (T3 aun no cablea las mutaciones)
# ---------------------------------------------------------------------------


def _sembrar(
    motor,
    mundo,
    *,
    usuario_id: int,
    ticket_id: int,
    tipo: str = "pedido_creado",
    actor_id: int | None = None,
    leida: bool = False,
    fecha_creacion: datetime = BASE,
    institucion_id: str | None = None,
) -> int:
    """Inserta un aviso por ORM y devuelve su identificador."""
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
            leida=leida,
            fecha_creacion=fecha_creacion,
            fecha_lectura=fecha_creacion if leida else None,
        )
        db.add(fila)
        db.commit()
        db.refresh(fila)
        return fila.notificacion_id


def _leer_fila(motor, notificacion_id: int) -> Notificacion:
    with sesion(motor) as db:
        fila = db.get(Notificacion, notificacion_id)
        assert fila is not None
        return fila


def _contar_no_leidas(motor, usuario_id: int) -> int:
    with sesion(motor) as db:
        return notificacion_service.contar_no_leidas(db, usuario_id)


def _ticket_ajeno(motor, mundo) -> int:
    """Pedido de INST02 con producto y sede de su institucion."""
    return sembrar_ticket(
        motor,
        mundo,
        usuario_id=mundo["usuarios_inst02"]["Solicitante"],
        estado_id=mundo["estados"]["EnRevision"],
        institucion_id=mundo["inst_ajena"],
        sede_id=mundo["sede_ajena_id"],
        producto_id=mundo["producto_homonimo_ajeno_id"],
        asunto="Pedido de la institucion ajena 016",
    )


# ---------------------------------------------------------------------------
# GET /notificaciones/: orden, paginacion y contadores
# ---------------------------------------------------------------------------


def test_get_ordena_pagina_y_expone_contadores(
    motor, cliente, mundo, ticket_id, identidad_actual
):
    """AC-3/AC-22: orden descendente con desempate por id y contadores reales."""
    _actuar_como(identidad_actual, mundo)
    primero = _sembrar(
        motor,
        mundo,
        usuario_id=mundo["dueno"],
        ticket_id=ticket_id,
        leida=True,
        fecha_creacion=BASE,
    )
    segundo = _sembrar(
        motor,
        mundo,
        usuario_id=mundo["dueno"],
        ticket_id=ticket_id,
        fecha_creacion=BASE + timedelta(seconds=1),
    )
    tercero = _sembrar(
        motor,
        mundo,
        usuario_id=mundo["dueno"],
        ticket_id=ticket_id,
        fecha_creacion=BASE + timedelta(seconds=1),
    )

    respuesta = cliente.get(f"{RUTA_LISTADO}?limite=2&desplazamiento=0")

    assert respuesta.status_code == 200, respuesta.text
    cuerpo = respuesta.json()
    assert cuerpo["total"] == 3
    assert cuerpo["no_leidas"] == 2
    assert [n["notificacion_id"] for n in cuerpo["notificaciones"]] == [
        tercero,
        segundo,
    ]
    item = cuerpo["notificaciones"][0]
    assert {
        "notificacion_id",
        "tipo",
        "titulo",
        "mensaje",
        "ticket_id",
        "leida",
        "fecha_creacion",
        "fecha_lectura",
        "accion_pendiente",
    } <= set(item)
    assert item["tipo"] == "pedido_creado"
    assert item["ticket_id"] == ticket_id
    assert item["titulo"]
    assert item["mensaje"]
    assert item["accion_pendiente"] is None  # el dueño no tiene accion en este estado

    segunda_pagina = cliente.get(f"{RUTA_LISTADO}?limite=2&desplazamiento=2")
    assert segunda_pagina.status_code == 200, segunda_pagina.text
    assert [
        n["notificacion_id"] for n in segunda_pagina.json()["notificaciones"]
    ] == [primero]


def test_get_usa_limite_20_por_defecto_y_admite_hasta_50(
    motor, cliente, mundo, ticket_id, identidad_actual
):
    """AC-22: default 20, `limite=1` y `limite=50` validos."""
    _actuar_como(identidad_actual, mundo)
    for indice in range(21):
        _sembrar(
            motor,
            mundo,
            usuario_id=mundo["dueno"],
            ticket_id=ticket_id,
            fecha_creacion=BASE + timedelta(seconds=indice),
        )

    por_defecto = cliente.get(RUTA_LISTADO)
    assert por_defecto.status_code == 200, por_defecto.text
    assert len(por_defecto.json()["notificaciones"]) == 20
    assert por_defecto.json()["total"] == 21

    uno = cliente.get(f"{RUTA_LISTADO}?limite=1")
    assert uno.status_code == 200, uno.text
    assert len(uno.json()["notificaciones"]) == 1

    cincuenta = cliente.get(f"{RUTA_LISTADO}?limite=50")
    assert cincuenta.status_code == 200, cincuenta.text
    assert len(cincuenta.json()["notificaciones"]) == 21


@pytest.mark.parametrize(
    "consulta",
    [
        "limite=0",
        "limite=51",
        "limite=-1",
        "desplazamiento=-1",
        "limite=abc",
    ],
)
def test_get_query_invalida_responde_422(
    cliente, mundo, identidad_actual, consulta
):
    """§8.1: `limite` 1-50 y `desplazamiento` >= 0; fuera de rango, 422."""
    _actuar_como(identidad_actual, mundo)

    respuesta = cliente.get(f"{RUTA_LISTADO}?{consulta}")

    assert respuesta.status_code == 422, respuesta.text
    assert "detail" in respuesta.json()


def test_get_se_acota_al_usuario_de_la_identidad_e_ignora_parametros(
    motor, cliente, mundo, ticket_id, identidad_actual
):
    """AC-7: `?usuario_id`/`?institucion_id` no amplian el alcance personal."""
    propia = _sembrar(
        motor, mundo, usuario_id=mundo["dueno"], ticket_id=ticket_id
    )
    del_admin = _sembrar(
        motor, mundo, usuario_id=mundo["admin"], ticket_id=ticket_id
    )
    ticket_ajeno = _ticket_ajeno(motor, mundo)
    _sembrar(
        motor,
        mundo,
        usuario_id=mundo["usuarios_inst02"]["Solicitante"],
        ticket_id=ticket_ajeno,
        institucion_id=mundo["inst_ajena"],
        actor_id=mundo["usuarios_inst02"]["Administrador"],
    )

    _actuar_como(identidad_actual, mundo)
    propia_respuesta = cliente.get(RUTA_LISTADO)
    con_parametros = cliente.get(
        f"{RUTA_LISTADO}?usuario_id={mundo['admin']}"
        f"&institucion_id={mundo['inst_ajena']}"
    )

    assert propia_respuesta.status_code == 200, propia_respuesta.text
    assert con_parametros.status_code == 200, con_parametros.text
    assert [n["notificacion_id"] for n in propia_respuesta.json()["notificaciones"]] == [
        propia
    ]
    assert con_parametros.json() == propia_respuesta.json()

    _actuar_como(
        identidad_actual, mundo, rol="Administrador", usuario_id=mundo["admin"]
    )
    del_admin_respuesta = cliente.get(RUTA_LISTADO)
    assert [
        n["notificacion_id"] for n in del_admin_respuesta.json()["notificaciones"]
    ] == [del_admin]


# ---------------------------------------------------------------------------
# PATCH /notificaciones/{id}
# ---------------------------------------------------------------------------


def test_patch_una_marca_lee_sella_la_fecha_y_es_idempotente(
    motor, cliente, mundo, ticket_id, identidad_actual
):
    """AC-4: 200, sella `fecha_lectura` y repetirlo conserva el sello."""
    propia = _sembrar(
        motor, mundo, usuario_id=mundo["dueno"], ticket_id=ticket_id
    )
    pendiente = _sembrar(
        motor, mundo, usuario_id=mundo["dueno"], ticket_id=ticket_id
    )
    _actuar_como(identidad_actual, mundo)

    respuesta = cliente.patch(
        RUTA_UNA.format(notificacion_id=propia), json={"leida": True}
    )

    assert respuesta.status_code == 200, respuesta.text
    cuerpo = respuesta.json()
    assert cuerpo["notificacion"]["notificacion_id"] == propia
    assert cuerpo["notificacion"]["leida"] is True
    assert cuerpo["notificacion"]["fecha_lectura"] is not None
    assert cuerpo["no_leidas"] == 1
    sello = cuerpo["notificacion"]["fecha_lectura"]

    persistida = _leer_fila(motor, propia)
    assert persistida.leida is True
    assert persistida.fecha_lectura is not None

    segunda = cliente.patch(
        RUTA_UNA.format(notificacion_id=propia), json={"leida": True}
    )
    assert segunda.status_code == 200, segunda.text
    assert segunda.json()["notificacion"]["fecha_lectura"] == sello
    assert segunda.json()["no_leidas"] == 1

    # La otra notificacion propia conserva su estado de no leida.
    assert _leer_fila(motor, pendiente).leida is False
    assert _contar_no_leidas(motor, mundo["dueno"]) == 1


def test_patch_ajena_o_inexistente_responde_404_identico(
    motor, cliente, mundo, ticket_id, identidad_actual
):
    """AC-4/AC-7: id ajeno, de otro tenant e inexistente dan el mismo 404."""
    ajena = _sembrar(
        motor, mundo, usuario_id=mundo["admin"], ticket_id=ticket_id
    )
    ticket_ajeno = _ticket_ajeno(motor, mundo)
    ajena_de_otro_tenant = _sembrar(
        motor,
        mundo,
        usuario_id=mundo["usuarios_inst02"]["Solicitante"],
        ticket_id=ticket_ajeno,
        institucion_id=mundo["inst_ajena"],
        actor_id=mundo["usuarios_inst02"]["Administrador"],
    )
    _actuar_como(identidad_actual, mundo)

    respuestas = [
        cliente.patch(
            RUTA_UNA.format(notificacion_id=identificador),
            json={"leida": True},
        )
        for identificador in (ajena, ajena_de_otro_tenant, 999_999)
    ]

    for respuesta in respuestas:
        assert respuesta.status_code == 404, respuesta.text
        assert respuesta.json()["detail"] == (
            notificacion_service.DETALLE_NOTIFICACION_NO_ENCONTRADA
        )
    assert len({respuesta.json()["detail"] for respuesta in respuestas}) == 1

    assert _leer_fila(motor, ajena).leida is False
    assert _leer_fila(motor, ajena_de_otro_tenant).leida is False


@pytest.mark.parametrize(
    "cuerpo",
    [
        {"leida": False},
        {"leida": True, "extra": 1},
        {"notificacion_id": 1},
        {},
    ],
)
def test_patch_cuerpo_invalido_responde_422_sin_mutar(
    motor, cliente, mundo, ticket_id, identidad_actual, cuerpo
):
    """§8.2: solo `leida=true`; `false` y campos extra responden 422."""
    propia = _sembrar(
        motor, mundo, usuario_id=mundo["dueno"], ticket_id=ticket_id
    )
    _actuar_como(identidad_actual, mundo)

    respuesta = cliente.patch(
        RUTA_UNA.format(notificacion_id=propia), json=cuerpo
    )

    assert respuesta.status_code == 422, respuesta.text
    assert _leer_fila(motor, propia).leida is False
    assert _leer_fila(motor, propia).fecha_lectura is None


def test_patch_sin_cuerpo_responde_422(
    motor, cliente, mundo, ticket_id, identidad_actual
):
    """§8.2: el cuerpo es obligatorio para marcar una notificacion."""
    propia = _sembrar(
        motor, mundo, usuario_id=mundo["dueno"], ticket_id=ticket_id
    )
    _actuar_como(identidad_actual, mundo)

    respuesta = cliente.patch(RUTA_UNA.format(notificacion_id=propia))

    assert respuesta.status_code == 422, respuesta.text
    assert _leer_fila(motor, propia).leida is False


# ---------------------------------------------------------------------------
# PATCH /notificaciones/leidas
# ---------------------------------------------------------------------------


def test_patch_leidas_marca_todas_y_devuelve_el_contador_real(
    motor, cliente, mundo, ticket_id, identidad_actual
):
    """AC-5/AC-7: sin cuerpo, solo las propias, idempotente y contador real."""
    for _ in range(2):
        _sembrar(
            motor, mundo, usuario_id=mundo["dueno"], ticket_id=ticket_id
        )
    ya_leida = _sembrar(
        motor,
        mundo,
        usuario_id=mundo["dueno"],
        ticket_id=ticket_id,
        leida=True,
    )
    ajena = _sembrar(
        motor, mundo, usuario_id=mundo["admin"], ticket_id=ticket_id
    )
    _actuar_como(identidad_actual, mundo)

    respuesta = cliente.patch(RUTA_LEIDAS)

    assert respuesta.status_code == 200, respuesta.text
    cuerpo = respuesta.json()
    assert cuerpo["actualizadas"] == 2
    assert cuerpo["no_leidas"] == 0
    assert _contar_no_leidas(motor, mundo["dueno"]) == 0
    assert _leer_fila(motor, ya_leida).fecha_lectura is not None
    assert _leer_fila(motor, ajena).leida is False
    assert _contar_no_leidas(motor, mundo["admin"]) == 1

    segunda = cliente.patch(RUTA_LEIDAS)
    assert segunda.status_code == 200, segunda.text
    assert segunda.json() == {"actualizadas": 0, "no_leidas": 0}

    listado = cliente.get(RUTA_LISTADO)
    assert listado.json()["no_leidas"] == 0


def test_patch_leidas_no_se_captura_por_el_id_y_ignora_el_cuerpo(
    motor, cliente, mundo, ticket_id, identidad_actual
):
    """§8.3: `/leidas` es una ruta fija; un cuerpo inesperado no desmarca."""
    propia = _sembrar(
        motor, mundo, usuario_id=mundo["dueno"], ticket_id=ticket_id
    )
    _actuar_como(identidad_actual, mundo)

    respuesta = cliente.patch(
        RUTA_LEIDAS,
        json={"leida": False, "usuario_id": mundo["admin"]},
    )

    assert respuesta.status_code == 200, respuesta.text
    assert respuesta.json() == {"actualizadas": 1, "no_leidas": 0}
    assert _leer_fila(motor, propia).leida is True


def test_patch_leidas_expone_el_contador_real_posterior(
    motor, cliente, mundo, ticket_id, identidad_actual, monkeypatch
):
    """AC-5/B2: el contador posterior no se fija en 0; se lee del servidor."""
    _sembrar(motor, mundo, usuario_id=mundo["dueno"], ticket_id=ticket_id)
    _actuar_como(identidad_actual, mundo)
    consultas: list[int] = []

    def _contar_concurrente(db, usuario_id: int) -> int:
        consultas.append(usuario_id)
        return 1

    monkeypatch.setattr(
        notificacion_service, "contar_no_leidas", _contar_concurrente
    )

    respuesta = cliente.patch(RUTA_LEIDAS)

    assert respuesta.status_code == 200, respuesta.text
    assert respuesta.json() == {"actualizadas": 1, "no_leidas": 1}
    assert consultas == [mundo["dueno"]]


# ---------------------------------------------------------------------------
# Autenticacion, autorizacion y capacidad
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "metodo,ruta,cuerpo",
    [
        ("get", RUTA_LISTADO, None),
        ("patch", RUTA_LEIDAS, None),
        ("patch", RUTA_UNA.format(notificacion_id=1), {"leida": True}),
    ],
)
def test_sin_sesion_las_tres_operaciones_responden_401(metodo, ruta, cuerpo):
    """§8.1-§8.3: sin Bearer valido no se autentica ninguna operacion."""
    with TestClient(app) as cliente_sin_identidad:
        respuesta = cliente_sin_identidad.request(metodo, ruta, json=cuerpo)

    assert respuesta.status_code == 401, respuesta.text
    assert "detail" in respuesta.json()


def test_superadmin_recibe_403_en_las_tres_operaciones(
    motor, cliente, mundo, ticket_id, identidad_actual
):
    """AC-6/§8.4: el Superadmin no tiene fila en la matriz; no muta nada."""
    propia = _sembrar(
        motor, mundo, usuario_id=mundo["dueno"], ticket_id=ticket_id
    )
    _actuar_como(
        identidad_actual, mundo, rol="Superadmin", usuario_id=mundo["admin"]
    )

    respuestas = [
        cliente.get(RUTA_LISTADO),
        cliente.patch(RUTA_LEIDAS),
        cliente.patch(
            RUTA_UNA.format(notificacion_id=propia), json={"leida": True}
        ),
    ]

    for respuesta in respuestas:
        assert respuesta.status_code == 403, respuesta.text
        assert "detail" in respuesta.json()
    assert _leer_fila(motor, propia).leida is False


def test_capacidad_tickets_apagada_responde_403_sin_mutar(
    motor, cliente, mundo, ticket_id, identidad_actual
):
    """AC-6/m15: con `tickets` apagada, la API responde 403 y no muta."""
    propia = _sembrar(
        motor, mundo, usuario_id=mundo["dueno"], ticket_id=ticket_id
    )
    sembrar_contexto_capacidades(
        motor, mundo, frozenset({"tickets"}), correo=CORREO_016
    )
    _actuar_como(identidad_actual, mundo, correo=CORREO_016)

    respuestas = [
        cliente.get(RUTA_LISTADO),
        cliente.patch(RUTA_LEIDAS),
        cliente.patch(
            RUTA_UNA.format(notificacion_id=propia), json={"leida": True}
        ),
    ]

    for respuesta in respuestas:
        assert respuesta.status_code == 403, respuesta.text
        assert "detail" in respuesta.json()
    assert _leer_fila(motor, propia).leida is False


def test_capacidad_kanban_apagada_no_oculta_la_campana(
    motor, cliente, mundo, ticket_id, identidad_actual
):
    """AC-6/§8.4: `kanban` apagada no oculta la campana; solo `accion_pendiente`."""
    propia = _sembrar(
        motor, mundo, usuario_id=mundo["dueno"], ticket_id=ticket_id
    )
    sembrar_contexto_capacidades(
        motor, mundo, frozenset({"kanban"}), correo=CORREO_016
    )
    _actuar_como(identidad_actual, mundo, correo=CORREO_016)

    respuesta = cliente.get(RUTA_LISTADO)

    assert respuesta.status_code == 200, respuesta.text
    assert [n["notificacion_id"] for n in respuesta.json()["notificaciones"]] == [
        propia
    ]
    assert respuesta.json()["notificaciones"][0]["accion_pendiente"] is None


# ---------------------------------------------------------------------------
# OpenAPI: 79/77 y contrato por operacion
# ---------------------------------------------------------------------------


def _operaciones(esquema: dict):
    for ruta, metodos in esquema["paths"].items():
        for metodo in metodos:
            if metodo.lower() in _METODOS_OPENAPI:
                yield ruta, metodo.lower(), metodos[metodo]


def test_openapi_publica_79_entradas_y_77_v1(cliente):
    """§8.4/AC-27: 77 v1 + `GET /` + `/health` = 79 entradas."""
    esquema = cliente.get("/openapi.json").json()
    operaciones = list(_operaciones(esquema))

    assert len(operaciones) == 79
    v1 = [ruta for ruta, _, _ in operaciones if ruta.startswith(_PREFIJO_V1)]
    assert len(v1) == 77
    assert sorted(
        ruta for ruta, _, _ in operaciones if not ruta.startswith(_PREFIJO_V1)
    ) == ["/", "/health"]

    for ruta, metodo in (
        (RUTA_LISTADO, "get"),
        (RUTA_UNA, "patch"),
        (RUTA_LEIDAS, "patch"),
    ):
        assert metodo in esquema["paths"].get(ruta, {}), (metodo, ruta)


def test_openapi_del_get_documenta_su_contrato(cliente):
    """§8.1/§8.4: 200/401/403/422 (sin 404), `response_model` y query."""
    esquema = cliente.get("/openapi.json").json()
    operacion = esquema["paths"][RUTA_LISTADO]["get"]

    respuestas = set(operacion["responses"])
    assert {"200", "401", "403", "422"} <= respuestas
    assert "404" not in respuestas
    referencia = operacion["responses"]["200"]["content"]["application/json"][
        "schema"
    ]["$ref"]
    assert referencia.endswith("NotificacionesRespuesta"), referencia

    parametros = {
        parametro["name"]: parametro
        for parametro in operacion.get("parameters", [])
        if parametro["in"] == "query"
    }
    assert set(parametros) == {"limite", "desplazamiento"}
    assert parametros["limite"]["required"] is False
    assert parametros["limite"]["schema"]["default"] == 20
    assert parametros["limite"]["schema"]["minimum"] == 1
    assert parametros["limite"]["schema"]["maximum"] == 50
    assert parametros["desplazamiento"]["required"] is False
    assert parametros["desplazamiento"]["schema"]["default"] == 0
    assert parametros["desplazamiento"]["schema"]["minimum"] == 0


def test_openapi_del_patch_una_documenta_su_contrato(cliente):
    """§8.2/§8.4: 200/401/403/404/422 y DTOs de solicitud y respuesta."""
    esquema = cliente.get("/openapi.json").json()
    operacion = esquema["paths"][RUTA_UNA]["patch"]

    assert {"200", "401", "403", "404", "422"} <= set(operacion["responses"])
    solicitud = operacion["requestBody"]["content"]["application/json"]["schema"][
        "$ref"
    ]
    assert solicitud.endswith("MarcarLeidaSolicitud"), solicitud
    respuesta = operacion["responses"]["200"]["content"]["application/json"][
        "schema"
    ]["$ref"]
    assert respuesta.endswith("MarcarLeidaRespuesta"), respuesta


def test_openapi_del_patch_leidas_documenta_su_contrato(cliente):
    """§8.3/§8.4: 200/401/403, sin cuerpo, sin 404 ni 422 de cuerpo."""
    esquema = cliente.get("/openapi.json").json()
    operacion = esquema["paths"][RUTA_LEIDAS]["patch"]

    respuestas = set(operacion["responses"])
    assert {"200", "401", "403"} <= respuestas
    assert "404" not in respuestas
    assert "422" not in respuestas
    assert "requestBody" not in operacion
    referencia = operacion["responses"]["200"]["content"]["application/json"][
        "schema"
    ]["$ref"]
    assert referencia.endswith("MarcarTodasRespuesta"), referencia


def test_openapi_de_las_tres_rutas_nombra_roles_y_el_403_del_superadmin(cliente):
    """AC-6/§8.4: las tres operaciones publican sus roles y el 403 global."""
    esquema = cliente.get("/openapi.json").json()

    for ruta, metodo in (
        (RUTA_LISTADO, "get"),
        (RUTA_UNA, "patch"),
        (RUTA_LEIDAS, "patch"),
    ):
        descripcion = esquema["paths"][ruta][metodo]["description"]
        for rol in ("Administrador", "Bodeguero", "Solicitante"):
            assert rol in descripcion, (ruta, rol)
        assert "Superadmin" in descripcion, ruta
        assert "403" in descripcion, ruta
        assert "Notificaciones" in esquema["paths"][ruta][metodo]["tags"]
