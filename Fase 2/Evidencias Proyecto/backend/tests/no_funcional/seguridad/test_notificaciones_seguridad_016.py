"""Seguridad base de las notificaciones in-app (Feature 016, T3/T14).

Fija el gobierno de las tres operaciones antes de completar el resto de la
feature (T14 amplia el aislamiento y la concurrencia sobre PostgreSQL real):

* `MATRIZ_PERMISOS` declara las tres operaciones para **Administrador**,
  **Bodeguero** y **Solicitante**, sin fila para Superadmin; la matriz pasa a
  **76** filas en T3 y a **77** con la operacion de acciones pendientes de T16
  (enmienda AC-27).
* Las tres se asocian a la capacidad existente **`tickets`**; el conjunto
  cerrado de **7** capacidades no cambia.
* No existe operacion de borrado ni archivo: las rutas publicadas bajo
  `/api/v1/notificaciones` son solo `GET /`, `PATCH /{id}` y `PATCH /leidas`,
  tanto en `/openapi.json` como en el **router montado en memoria** (T14).
* Sin sesion, las tres responden **401**; el Superadmin, **403** por matriz.
  El aislamiento por usuario y por tenant y la concurrencia de «marcar todas»
  se acreditan con PostgreSQL real en
  `tests/funcional/sistema/test_notificaciones_postgres_016.py` (T14).
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.core import capacidades, permisos
from app.main import app
from app.models import CAPACIDADES

from tests.funcional.integracion._soporte_sede_011 import identidad

RUTA_LISTADO = "/api/v1/notificaciones/"
RUTA_UNA = "/api/v1/notificaciones/{notificacion_id}"
RUTA_LEIDAS = "/api/v1/notificaciones/leidas"

CLAVES = (
    ("GET", RUTA_LISTADO),
    ("PATCH", RUTA_UNA),
    ("PATCH", RUTA_LEIDAS),
)
ROLES_INSTITUCIONALES = frozenset({"Administrador", "Bodeguero", "Solicitante"})

_METODOS_OPENAPI = {"get", "post", "put", "patch", "delete", "options", "head"}


# ---------------------------------------------------------------------------
# Matriz central y capacidad
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("clave", CLAVES, ids=str)
def test_matriz_concede_la_operacion_a_los_tres_roles_institucionales(clave):
    """AC-6/§8.4: sin Superadmin y con exactamente los tres roles."""
    assert clave in permisos.MATRIZ_PERMISOS
    assert permisos.MATRIZ_PERMISOS[clave] == ROLES_INSTITUCIONALES
    assert "Superadmin" not in permisos.MATRIZ_PERMISOS[clave]


def test_la_matriz_pasa_a_77_operaciones():
    """§8.4/AC-27: tres filas aditivas sobre las 73 vigentes y la de T16."""
    assert len(permisos.MATRIZ_PERMISOS) == 77


@pytest.mark.parametrize("clave", CLAVES, ids=str)
def test_las_tres_operaciones_se_gatean_por_la_capacidad_tickets(clave):
    """AC-6/§8.4: la campana depende de `tickets`, no de una capacidad nueva."""
    assert capacidades.capacidad_de_operacion(*clave) == "tickets"


def test_el_conjunto_cerrado_de_capacidades_sigue_en_siete():
    """§8.4: la 016 no amplia el catalogo de capacidades de la 012."""
    assert len(CAPACIDADES) == 7
    assert "tickets" in CAPACIDADES


# ---------------------------------------------------------------------------
# Superficie: sin borrado ni archivo (AC-22 base)
# ---------------------------------------------------------------------------


def test_no_existe_endpoint_de_borrado_ni_archivo():
    """AC-22/§8: la retencion es conservar; solo hay listar y marcar."""
    esquema = app.openapi()
    rutas = {
        ruta
        for ruta in esquema["paths"]
        if ruta.startswith("/api/v1/notificaciones")
    }
    assert rutas == {RUTA_LISTADO, RUTA_UNA, RUTA_LEIDAS}
    for ruta in rutas:
        metodos = set(esquema["paths"][ruta])
        assert metodos <= {"get", "patch"}, (ruta, metodos)
    assert not {
        (metodo, ruta)
        for metodo, ruta in permisos.MATRIZ_PERMISOS
        if ruta.startswith("/api/v1/notificaciones") and metodo == "DELETE"
    }
    assert not any(
        "archivo" in ruta or "borrar" in ruta for ruta in rutas
    )


def test_el_router_montado_solo_declara_listar_y_marcar():
    """T14/AC-22: la superficie real no admite `DELETE` ni altas.

    Complementa la lectura de `/openapi.json` con el router ya construido en
    memoria: aunque una ruta se excluyera de la documentacion, no puede existir
    un borrado, un alta ni una edicion de notificaciones.
    """
    from app.api.v1.endpoints import notificaciones as modulo

    superficie = {
        (ruta.path, metodo)
        for ruta in modulo.router.routes
        for metodo in (getattr(ruta, "methods", None) or ())
    }
    assert superficie == {
        ("/notificaciones/", "GET"),
        ("/notificaciones/leidas", "PATCH"),
        ("/notificaciones/{notificacion_id}", "PATCH"),
    }


# ---------------------------------------------------------------------------
# Denegacion
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "metodo,ruta,cuerpo",
    [
        ("get", RUTA_LISTADO, None),
        ("patch", RUTA_UNA.format(notificacion_id=1), {"leida": True}),
        ("patch", RUTA_LEIDAS, None),
    ],
)
def test_sin_sesion_responde_401(metodo, ruta, cuerpo):
    """§8.1-§8.3: una sesion ausente nunca se degrada a identidad anonima."""
    with TestClient(app) as cliente_sin_identidad:
        respuesta = cliente_sin_identidad.request(metodo, ruta, json=cuerpo)

    assert respuesta.status_code == 401, respuesta.text
    assert "detail" in respuesta.json()


@pytest.mark.parametrize(
    "metodo,ruta,cuerpo",
    [
        ("get", RUTA_LISTADO, None),
        ("patch", RUTA_UNA.format(notificacion_id=1), {"leida": True}),
        ("patch", RUTA_LEIDAS, None),
    ],
)
def test_superadmin_recibe_403_por_matriz(
    cliente, identidad_actual, metodo, ruta, cuerpo
):
    """AC-6/§8.4: el portal `/control` no tiene campana ni lectura personal."""
    identidad_actual["actual"] = identidad(
        "Superadmin", None, usuario_id=1, correo="superadmin.016@compustock.cl"
    )

    respuesta = cliente.request(metodo, ruta, json=cuerpo)

    assert respuesta.status_code == 403, respuesta.text
    assert "detail" in respuesta.json()
