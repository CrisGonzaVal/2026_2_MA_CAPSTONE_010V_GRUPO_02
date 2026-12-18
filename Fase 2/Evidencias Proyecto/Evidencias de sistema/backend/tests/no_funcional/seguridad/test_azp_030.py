"""AC-9 (Feature 030): origen del token configurable y regla unica de origenes.

Cubre el default local, un dominio declarado por entorno, el rechazo 401 de un
`azp` ajeno y el fail-fast de `AZP_PERMITIDOS`/`ALLOWED_ORIGINS` con la misma
regla de formato. No cambia el mecanismo de autenticacion: Clerk sigue siendo la
unica autoridad y un origen no autorizado se traduce a 401.

Los tokens se firman con el par RSA efimero y el JWKS de `test_auth.py`; no se
usan credenciales reales ni se inventa un JWT de Clerk.
"""

from __future__ import annotations

import json
import time
from uuid import uuid4

import httpx
import jwt
import pytest
from pydantic import ValidationError

from app.api import dependencies
from app.core.config import Settings, settings, validar_lista_origenes
from tests.no_funcional.seguridad.test_auth import (
    FuenteJWKSSimulada,
    _cliente_con_overrides,
    _generar_par,
    cuerpo_clerk,
)

RUTA_ME = "/api/v1/auth/me"

AZP_LOCAL = "http://localhost:4200"
AZP_AJENO = "http://otro.example"
DOMINIO_DEMO = "https://app.example"

#: Valores que deben impedir el arranque (H-28): vacio, comodin, host sin
#: esquema, barra final, path, esquema ajeno y host vacio.
ORIGENES_INVALIDOS = [
    "",
    "*",
    "http://*",
    "dominio.com",
    "https://dominio/",
    "https://dominio/app",
    "ftp://dominio",
    "http://:4200",
]


def _token(par, emisor: str, azp: str) -> str:
    """Firma un token de sesion con el par efimero del test."""
    ahora = int(time.time())
    return jwt.encode(
        {
            "sub": "user_ana",
            "iss": emisor,
            "iat": ahora,
            "nbf": ahora - 5,
            "exp": ahora + 3600,
            "azp": azp,
        },
        par.privada,
        algorithm="RS256",
        headers={"kid": par.kid},
    )


def _auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def entorno_azp(motor, datos_base, monkeypatch):
    """Cliente HTTP con JWKS y Clerk simulados, sin salir a la red."""
    par = _generar_par("kid-azp-030")
    emisor = f"https://clerk.test/{uuid4().hex}"
    monkeypatch.setattr(settings, "CLERK_ISSUER", emisor)
    monkeypatch.setattr(settings, "CLERK_SECRET_KEY", "sk_test_valor_falso")

    fuente = FuenteJWKSSimulada(json.loads(json.dumps(par.jwks)))
    transporte = httpx.MockTransport(
        lambda _peticion: httpx.Response(
            200, json=cuerpo_clerk(datos_base["correo_usado"])
        )
    )
    overrides = {
        dependencies.obtener_fuente_jwks: lambda: fuente,
        dependencies.obtener_transporte_clerk: lambda: transporte,
    }

    with _cliente_con_overrides(motor, overrides) as cliente_http:
        yield cliente_http, par, emisor


def test_el_default_de_azp_son_los_origenes_locales():
    configuracion = Settings(_env_file=None)

    assert configuracion.azp_permitidos == frozenset(
        {"http://localhost:4200", "http://localhost:8080"}
    )


def test_el_default_acepta_el_azp_local(entorno_azp):
    cliente_http, par, emisor = entorno_azp

    respuesta = cliente_http.get(
        RUTA_ME, headers=_auth(_token(par, emisor, AZP_LOCAL))
    )

    assert respuesta.status_code == 200, respuesta.text


def test_el_default_rechaza_un_azp_ajeno(entorno_azp):
    cliente_http, par, emisor = entorno_azp

    ajeno = cliente_http.get(
        RUTA_ME, headers=_auth(_token(par, emisor, "http://localhost:9999"))
    )
    local = cliente_http.get(
        RUTA_ME, headers=_auth(_token(par, emisor, AZP_LOCAL))
    )

    assert ajeno.status_code == 401, ajeno.text
    assert local.status_code == 200, local.text


def test_un_dominio_configurado_es_aceptado(entorno_azp, monkeypatch):
    monkeypatch.setattr(settings, "AZP_PERMITIDOS", DOMINIO_DEMO)
    cliente_http, par, emisor = entorno_azp

    respuesta = cliente_http.get(
        RUTA_ME, headers=_auth(_token(par, emisor, DOMINIO_DEMO))
    )

    assert respuesta.status_code == 200, respuesta.text


def test_un_dominio_configurado_deja_fuera_a_los_ajenos(entorno_azp, monkeypatch):
    monkeypatch.setattr(settings, "AZP_PERMITIDOS", DOMINIO_DEMO)
    cliente_http, par, emisor = entorno_azp

    ajeno = cliente_http.get(
        RUTA_ME, headers=_auth(_token(par, emisor, AZP_AJENO))
    )
    local_anterior = cliente_http.get(
        RUTA_ME, headers=_auth(_token(par, emisor, AZP_LOCAL))
    )
    configurado = cliente_http.get(
        RUTA_ME, headers=_auth(_token(par, emisor, DOMINIO_DEMO))
    )

    assert ajeno.status_code == 401, ajeno.text
    assert local_anterior.status_code == 401, local_anterior.text
    assert configurado.status_code == 200, configurado.text


@pytest.mark.parametrize("campo", ["ALLOWED_ORIGINS", "AZP_PERMITIDOS"])
@pytest.mark.parametrize("valor", ORIGENES_INVALIDOS)
def test_un_origen_invalido_impide_construir_la_configuracion(campo, valor):
    with pytest.raises(ValidationError) as error:
        Settings(**{campo: valor})

    assert campo in str(error.value)
    assert "origen" in str(error.value).lower()


@pytest.mark.parametrize("valor", ORIGENES_INVALIDOS)
def test_el_validador_compartido_rechaza_el_mismo_formato(valor):
    with pytest.raises(ValueError) as error:
        validar_lista_origenes(valor, "ORIGENES_PRUEBA")

    assert "ORIGENES_PRUEBA" in str(error.value)


def test_el_validador_compartido_normaliza_espacios_y_entradas_vacias():
    assert validar_lista_origenes(
        " http://a.example , , https://b.example:8443 ", "PRUEBA"
    ) == ["http://a.example", "https://b.example:8443"]
