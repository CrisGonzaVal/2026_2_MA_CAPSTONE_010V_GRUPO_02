"""T2 (Feature 007): autorizacion de las **operaciones reales** y contrato HTTP/OpenAPI.

Seam bajo prueba: la **interfaz HTTP del `app` real** (`TestClient`), no una app
sonda. T1 verifico la dependencia y la matriz aisladas; aqui se comprueba que
esas operaciones (entonces **22**: las 20 de 007/008 mas el `GET` consolidado
del dashboard de la Feature 009 y el `POST` de aprovisionamiento de la Feature
010) estan efectivamente cableadas en los endpoints.

Estrategia anti-tautologica: la matriz de referencia se escribe a mano (no se lee
de `permisos.MATRIZ_PERMISOS`) y se contrasta contra las rutas que publica el
propio `app`. Con una peticion **valida** (el mismo payload), cambiar solo el rol
de la identidad debe mover el estatus entre 2xx y 403; asi la prueba distingue
"autorizacion" de "error de forma" y no depende de la base mas que para sembrar
el catalogo.

La matriz D-3 mantiene dos matices que esta suite fija:
  * `GET /tickets/` da permiso al Solicitante (el filtrado a sus propios tickets
    es T4, no ahora).
  * `GET /tickets/catalogos` es lectura de negocio: desde la Feature 017
    (D-9/AC-15/T10) el Superadmin recibe 403; los tres roles institucionales
    conservan el permiso.
"""

from __future__ import annotations

from contextlib import contextmanager

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.api import dependencies
from app.core import permisos
from app.main import app
from app.models import (
    Departamento,
    DetalleTicket,
    EstadoTicket,
    MapaUsuarioEsquema,
    Rol,
    Sede,
    StockSede,
    Ticket,
    Usuario,
)
from app.services.auth_service import IdentidadAutenticada

# ---------------------------------------------------------------------------
# Fuente de verdad independiente: la matriz D-3 transcrita a mano (54 filas:
# la transcripcion de la 007 y sus ampliaciones 008/009/010/011/012/013/017,
# mas la aprobacion y la confirmacion de entrega de la ampliacion 25/Nov/2026
# de la 013, con la enmienda 26/Nov/2026 que restringe el retiro y el registro
# manual de movimientos al Bodeguero, y sin las tres operaciones que la
# enmienda 27/Nov/2026 de la 012 retira). Las operaciones de
# 014/018/019/020/021/028 se transcriben en sus propios modulos; la igualdad viva
# rutas-MATRIZ_PERMISOS se contrasta abajo con las 77 operaciones vigentes.
# ---------------------------------------------------------------------------

_TODOS = {"Superadmin", "Administrador", "Bodeguero", "Solicitante"}
_ADMINISTRATIVOS = {"Superadmin", "Administrador"}
_INVENTARIO_Y_TICKETS = {"Superadmin", "Administrador", "Bodeguero"}
# Ajuste Feature 008 (D-3/AC-10): la escritura de catalogo, stock/movimientos y
# tickets es institucional; Superadmin conserva solo sus lecturas.
_ESCRITURA_CATALOGO = {"Administrador"}
#: Enmienda 26/Nov/2026 (D-30/AC-64): el retiro queda solo para el Bodeguero.
_RETIRO = {"Bodeguero"}
#: Enmienda 26/Nov/2026 de la Feature 007 (D-11/AC-29/AC-33): la transcripcion
#: historica del alta era de tres roles (`_ESCRITURA_TICKETS`); el contrato
#: vigente la restringe a solo Solicitante. Administrador y Bodeguero reciben 403.
_ALTA_SOLICITANTE = {"Solicitante"}
#: Feature 017 (D-9/AC-15): lectura de negocio de los roles institucionales.
_LECTURA_NEGOCIO = {"Administrador", "Bodeguero", "Solicitante"}
#: Historial de movimientos sin Superadmin ni Solicitante (017 / 011).
_MOVIMIENTOS = {"Administrador", "Bodeguero"}
#: Alta de institucion (Feature 010, D-7): solo Superadmin.
_ALTA_INSTITUCION = {"Superadmin"}
#: Gestion organizacional (Feature 011, D-4/D-5): solo Administrador institucional.
_ORGANIZACION = {"Administrador"}
#: Ciclo de vida del ticket (Feature 013, AC-17): anulacion y edicion las opera
#: el dueño Solicitante con el Administrador; el rechazo, el Bodeguero con el
#: Administrador. Superadmin queda fuera de toda escritura (D-8).
_CICLO_VIDA_DUENO = {"Administrador", "Solicitante"}
_CICLO_VIDA_BODEGA = {"Administrador", "Bodeguero"}
#: Ampliacion 25/Nov/2026 (spec §9.3/§9.10, AC-45/AC-49): la aprobacion del
#: pedido y el `PATCH /estado` de legado son exclusivos del Administrador; el
#: Bodeguero conserva retiro, rechazo y recepcion de compras.
_SOLO_ADMINISTRADOR = {"Administrador"}
#: Enmienda 26/Nov/2026 de la 013 (D-31/AC-64): el registro manual de
#: movimientos es una operacion de bodega; el Administrador recibe 403.
_MOVIMIENTOS_MANUALES = {"Bodeguero"}

MATRIZ_D3: dict[tuple[str, str], set[str]] = {
    ("GET", "/api/v1/auth/me"): _TODOS,
    ("GET", "/api/v1/usuarios/"): _ORGANIZACION,
    ("POST", "/api/v1/usuarios/"): _ORGANIZACION,
    ("GET", "/api/v1/usuarios/roles"): _ORGANIZACION,
    ("GET", "/api/v1/usuarios/departamentos"): _ORGANIZACION,
    ("GET", "/api/v1/usuarios/instituciones"): _ORGANIZACION,
    ("GET", "/api/v1/inventario/categorias"): _LECTURA_NEGOCIO,
    ("GET", "/api/v1/inventario/categorias/{categoria_id}"): _LECTURA_NEGOCIO,
    ("GET", "/api/v1/inventario/productos"): _LECTURA_NEGOCIO,
    ("GET", "/api/v1/inventario/productos/{producto_id}"): _LECTURA_NEGOCIO,
    ("POST", "/api/v1/inventario/productos"): _ESCRITURA_CATALOGO,
    ("GET", "/api/v1/inventario/existencias"): _LECTURA_NEGOCIO,
    ("GET", "/api/v1/inventario/stock"): _LECTURA_NEGOCIO,
    ("GET", "/api/v1/inventario/movimientos"): _MOVIMIENTOS,
    # Enmienda 26/Nov/2026 de la 013 (D-31/AC-64): el registro manual de
    # movimientos queda solo para el Bodeguero; el Administrador recibe 403.
    ("POST", "/api/v1/inventario/movimientos"): _MOVIMIENTOS_MANUALES,
    ("GET", "/api/v1/tickets/catalogos"): _LECTURA_NEGOCIO,
    ("GET", "/api/v1/tickets/"): _LECTURA_NEGOCIO,
    # Enmienda 26/Nov/2026 de la 007 (D-11): el alta es exclusiva del
    # Solicitante; los casos permitidos/denegados se regeneran desde esta fila.
    ("POST", "/api/v1/tickets/"): _ALTA_SOLICITANTE,
    ("POST", "/api/v1/tickets/{ticket_id}/retiro"): _RETIRO,
    # Ampliacion 25/Nov/2026 (§9.10, AC-49): el `PATCH` de legado queda solo
    # para el Administrador; el Bodeguero recibe 403 por matriz.
    ("PATCH", "/api/v1/tickets/{ticket_id}/estado"): _SOLO_ADMINISTRADOR,
    # Feature 009 (D-3/AC-13/AC-14): el dashboard consolidado es lectura para los
    # cuatro roles. No altera la entrada de `GET /inventario/movimientos`, que
    # sigue reservada a `_INVENTARIO_Y_TICKETS` (Solicitante excluido).
    ("GET", "/api/v1/dashboard/"): _LECTURA_NEGOCIO,
    # Feature 010 (D-7/AC-7…AC-9): alta de institucion, solo Superadmin.
    ("POST", "/api/v1/control/instituciones/"): _ALTA_INSTITUCION,
    # Feature 011 (D-4/D-5/AC-5): asignaciones organizacionales, solo Administrador.
    ("GET", "/api/v1/organizacion/sedes"): _ORGANIZACION,
    ("PUT", "/api/v1/organizacion/departamentos/{departamento_id}/sede"): _ORGANIZACION,
    ("PUT", "/api/v1/organizacion/usuarios/{usuario_id}/sede"): _ORGANIZACION,
    # Enmienda 27/Nov/2026 de la 012 (AC-35): las tres operaciones retiradas
    # salen de la matriz con la tabla; sedes, departamentos y usuarios siguen.
    # Feature 012 (T6, D-1/D-2/D-5/D-6/AC-1…AC-5): gestion administrativa de
    # control SaaS, exclusiva del Superadmin. Operaciones nuevas y aditivas.
    ("GET", "/api/v1/control/instituciones/"): _ALTA_INSTITUCION,
    ("GET", "/api/v1/control/instituciones/{institucion_id}"): _ALTA_INSTITUCION,
    ("PUT", "/api/v1/control/instituciones/{institucion_id}"): _ALTA_INSTITUCION,
    (
        "PATCH",
        "/api/v1/control/instituciones/{institucion_id}/estado",
    ): _ALTA_INSTITUCION,
    ("GET", "/api/v1/control/dashboard"): _ALTA_INSTITUCION,
    (
        "GET",
        "/api/v1/control/instituciones/{institucion_id}/capacidades",
    ): _ALTA_INSTITUCION,
    (
        "PUT",
        "/api/v1/control/instituciones/{institucion_id}/capacidades/{funcion}",
    ): _ALTA_INSTITUCION,
    # Feature 012 (T7, D-3/D-4/AC-6…AC-13): CRUD organizacional del Administrador
    # institucional (sedes, departamentos y usuarios locales).
    ("POST", "/api/v1/organizacion/sedes"): _ORGANIZACION,
    ("PUT", "/api/v1/organizacion/sedes/{sede_id}"): _ORGANIZACION,
    ("PATCH", "/api/v1/organizacion/sedes/{sede_id}/estado"): _ORGANIZACION,
    ("GET", "/api/v1/organizacion/departamentos"): _ORGANIZACION,
    ("POST", "/api/v1/organizacion/departamentos"): _ORGANIZACION,
    ("PUT", "/api/v1/organizacion/departamentos/{departamento_id}"): _ORGANIZACION,
    (
        "PATCH",
        "/api/v1/organizacion/departamentos/{departamento_id}/estado",
    ): _ORGANIZACION,
    ("PUT", "/api/v1/usuarios/{usuario_id}"): _ORGANIZACION,
    ("PATCH", "/api/v1/usuarios/{usuario_id}/estado"): _ORGANIZACION,
    # Feature 013 (AC-17, plan §2): ciclo de vida del ticket. Cinco operaciones
    # aditivas (matriz 44 -> 49) con los roles exactos del AC-17.
    ("POST", "/api/v1/tickets/{ticket_id}/anulacion"): _CICLO_VIDA_DUENO,
    ("POST", "/api/v1/tickets/{ticket_id}/rechazo"): _CICLO_VIDA_BODEGA,
    ("PUT", "/api/v1/tickets/{ticket_id}"): _CICLO_VIDA_DUENO,
    ("GET", "/api/v1/tickets/{ticket_id}"): _LECTURA_NEGOCIO,
    ("GET", "/api/v1/tickets/{ticket_id}/historial"): _LECTURA_NEGOCIO,
    # Ampliacion 25/Nov/2026 (spec §9.3/§9.4, AC-45): una operacion nueva y
    # aditiva, exclusiva del Administrador (matriz 73 -> 74).
    ("POST", "/api/v1/tickets/{ticket_id}/aprobacion"): _SOLO_ADMINISTRADOR,
    # Ampliacion 25/Nov/2026 (spec §9.9, D-26, AC-43/AC-44): la confirmacion de
    # entrega es del Solicitante, y el servicio exige ademas que sea el dueño
    # (matriz 74 -> 75).
    ("POST", "/api/v1/tickets/{ticket_id}/confirmacion-entrega"): {"Solicitante"},
    # Feature 017 (D-10): cinco operaciones exclusivas de Superadmin.
    (
        "GET",
        "/api/v1/control/instituciones/{institucion_id}/usuarios/",
    ): _ALTA_INSTITUCION,
    (
        "POST",
        "/api/v1/control/instituciones/{institucion_id}/usuarios/",
    ): _ALTA_INSTITUCION,
    (
        "PUT",
        "/api/v1/control/instituciones/{institucion_id}/usuarios/{usuario_id}",
    ): _ALTA_INSTITUCION,
    (
        "PATCH",
        "/api/v1/control/instituciones/{institucion_id}/usuarios/{usuario_id}/estado",
    ): _ALTA_INSTITUCION,
    (
        "POST",
        "/api/v1/control/instituciones/{institucion_id}/usuarios/{usuario_id}/invitacion/reenvio",
    ): _ALTA_INSTITUCION,
    # Feature 017 (D-4/D-10/AC-9): reenvio ordinario exclusivo del Administrador.
    (
        "POST",
        "/api/v1/usuarios/{usuario_id}/invitacion/reenvio",
    ): _ORGANIZACION,
}

_ROLES = ("Superadmin", "Administrador", "Bodeguero", "Solicitante")

_METODOS_HTTP = frozenset(
    {"get", "post", "put", "patch", "delete", "options", "head", "trace"}
)

#: Operaciones cuyo exito contractual no es `200 OK`: alta `201` y retiro `204`.
_CODIGOS_EXITO: dict[tuple[str, str], int] = {
    ("POST", "/api/v1/usuarios/"): 201,
    ("POST", "/api/v1/inventario/productos"): 201,
    ("POST", "/api/v1/inventario/movimientos"): 201,
    ("POST", "/api/v1/tickets/"): 201,
    ("POST", "/api/v1/control/instituciones/"): 201,
    # Feature 017 (D-10): el alta de Administrador en control responde 201.
    (
        "POST",
        "/api/v1/control/instituciones/{institucion_id}/usuarios/",
    ): 201,
    # Feature 012 (T7): el alta de sede y de departamento responde 201.
    ("POST", "/api/v1/organizacion/sedes"): 201,
    ("POST", "/api/v1/organizacion/departamentos"): 201,
}


def _codigo_exito(metodo: str, ruta: str) -> int:
    """Codigo de exito contractual de una operacion (200 salvo alta/retiro)."""
    return _CODIGOS_EXITO.get((metodo, ruta), 200)

#: Rol representativo permitido por operacion (el primero de la matriz D-3 en el
#: orden de `_ROLES`), para la prueba de aceptacion de al menos un rol valido.
CASOS_DENEGADOS = [
    (metodo, ruta, rol)
    for (metodo, ruta), permitidos in MATRIZ_D3.items()
    for rol in _ROLES
    if rol not in permitidos
]

CASOS_PERMITIDOS = [
    (metodo, ruta, rol)
    for (metodo, ruta), permitidos in MATRIZ_D3.items()
    for rol in _ROLES
    if rol in permitidos
]


# ---------------------------------------------------------------------------
# Helpers: identidad por rol, cliente real, payload valido por operacion
# ---------------------------------------------------------------------------


def _identidad_con_rol(
    rol: str | None, usuario_id: int = 1, sede_id: int | None = None
) -> IdentidadAutenticada:
    """Identidad autenticada con el rol dado; `None` simula rol ausente.

    El usuario no se persiste: la autorizacion solo lee `usuario.rol.nombre_rol`.
    Para `GET /auth/me` el endpoint relee el usuario por `usuario_id` en la base,
    de modo que la identidad se construye con el id de un usuario persistido.

    Feature 011 (T8): la lectura de existencias acota al Bodeguero por su
    `usuario.sede_id`; `sede_id` puebla esa columna para que la operacion siga
    siendo un 200 autorizado y no un 409 por precondicion organizacional ausente.
    """
    usuario = Usuario(
        usuario_id=usuario_id,
        nombre="Sonda",
        apellido="Autorizacion",
        correo="sonda@compustock.cl",
        departamento_id=1,
        rol_id=1,
    )
    if rol is not None:
        usuario.rol = Rol(nombre_rol=rol)
    if sede_id is not None:
        usuario.sede_id = sede_id
    return IdentidadAutenticada(usuario=usuario, sub="sub-sonda")


@contextmanager
def _cliente(
    motor, rol: str | None = None, *, usuario_id: int = 1, sede_id: int | None = None
):
    """`TestClient` del `app` real con `get_db` en SQLite y la identidad por rol.

    Con `rol=None` y `autenticar=False` no se overridea `get_current_user`, de
    modo que la sesion ausente/invalida ejerce el 401 real.
    """
    Fabrica = sessionmaker(autocommit=False, autoflush=False, bind=motor)

    def _db_de_prueba():
        db = Fabrica()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[dependencies.get_db] = _db_de_prueba
    # Feature 010: el alta verifica el correo contra Clerk. La costura se
    # overridea para no invocar Clerk real (plan §3); ninguna otra operacion la usa.
    app.dependency_overrides[dependencies.obtener_verificador_correo_clerk] = (
        lambda: (lambda _correo: True)
    )
    from tests.funcional.integracion.soporte_frontera_017 import instalar_frontera_clerk

    instalar_frontera_clerk(identidad_existente=True)
    if rol is not _SIN_AUTENTICAR:
        app.dependency_overrides[dependencies.get_current_user] = (
            lambda: _identidad_con_rol(rol, usuario_id, sede_id)
        )
    try:
        with TestClient(app) as cliente:
            yield cliente
    finally:
        app.dependency_overrides.clear()


#: Centinela para distinguir "sin autenticar" de "rol ausente" (`None`).
_SIN_AUTENTICAR = object()


def _ruta_concreta(metodo: str, ruta: str, datos: dict) -> str:
    """Resuelve los `{param}` de path al recurso sembrado que corresponde."""
    if ruta == "/api/v1/tickets/{ticket_id}/retiro":
        return ruta.replace("{ticket_id}", str(datos["ticket_retiro_id"]))
    if ruta == "/api/v1/tickets/{ticket_id}/estado":
        return ruta.replace("{ticket_id}", str(datos["ticket_estado_id"]))
    # Feature 013 (T9): las cinco operaciones del ciclo de vida usan un ticket
    # propio en `EnRevision` (admite anulacion/rechazo con 200 y edicion valida).
    if ruta in (
        "/api/v1/tickets/{ticket_id}",
        "/api/v1/tickets/{ticket_id}/anulacion",
        "/api/v1/tickets/{ticket_id}/rechazo",
        "/api/v1/tickets/{ticket_id}/historial",
        # Ampliacion 25/Nov/2026: el ticket en `EnRevision` tambien es un origen
        # elegible para la aprobacion (200).
        "/api/v1/tickets/{ticket_id}/aprobacion",
    ):
        return ruta.replace("{ticket_id}", str(datos["ticket_ciclo_id"]))
    # Ampliacion 25/Nov/2026 (T22): la confirmacion de entrega se mide sobre un
    # pedido `Cerrado` propio del usuario de la sesion (200 para el Solicitante).
    if ruta == "/api/v1/tickets/{ticket_id}/confirmacion-entrega":
        return ruta.replace("{ticket_id}", str(datos["ticket_confirmacion_id"]))
    if ruta == "/api/v1/inventario/productos/{producto_id}":
        return ruta.replace("{producto_id}", str(datos["producto_id"]))
    if ruta == "/api/v1/inventario/categorias/{categoria_id}":
        return ruta.replace("{categoria_id}", str(datos["categoria_id"]))
    # Feature 011 (T7): recursos sembrados de la gestion organizacional.
    if ruta == "/api/v1/organizacion/departamentos/{departamento_id}/sede":
        return ruta.replace("{departamento_id}", str(datos["departamento_id"]))
    if ruta == "/api/v1/organizacion/usuarios/{usuario_id}/sede":
        return ruta.replace("{usuario_id}", str(datos["usuario_bodeguero_id"]))
    # Feature 012 (T6): recursos del control SaaS (institucion sembrada y funcion).
    if ruta == "/api/v1/control/instituciones/{institucion_id}":
        return ruta.replace("{institucion_id}", datos["institucion_id"])
    if ruta == "/api/v1/control/instituciones/{institucion_id}/estado":
        return ruta.replace("{institucion_id}", datos["institucion_id"])
    if ruta == "/api/v1/control/instituciones/{institucion_id}/capacidades":
        return ruta.replace("{institucion_id}", datos["institucion_id"])
    if (
        ruta
        == "/api/v1/control/instituciones/{institucion_id}/capacidades/{funcion}"
    ):
        return ruta.replace("{institucion_id}", datos["institucion_id"]).replace(
            "{funcion}", "catalogo"
        )
    # Feature 012 (T7): recursos del CRUD organizacional.
    if ruta == "/api/v1/organizacion/sedes/{sede_id}":
        return ruta.replace("{sede_id}", str(datos["sede_id"]))
    if ruta == "/api/v1/organizacion/sedes/{sede_id}/estado":
        return ruta.replace("{sede_id}", str(datos["sede_id"]))
    if ruta == "/api/v1/organizacion/departamentos/{departamento_id}":
        return ruta.replace("{departamento_id}", str(datos["departamento_id"]))
    if ruta == "/api/v1/organizacion/departamentos/{departamento_id}/estado":
        return ruta.replace("{departamento_id}", str(datos["departamento_id"]))
    if ruta in (
        "/api/v1/usuarios/{usuario_id}",
        "/api/v1/usuarios/{usuario_id}/estado",
    ):
        return ruta.replace("{usuario_id}", str(datos["usuario_bodeguero_id"]))
    if ruta == "/api/v1/usuarios/{usuario_id}/invitacion/reenvio":
        return ruta.replace("{usuario_id}", str(datos["usuario_reenvio_id"]))
    # Feature 017 (D-10): gobierno de Administradores por institucion.
    if ruta in (
        "/api/v1/control/instituciones/{institucion_id}/usuarios/",
    ):
        return ruta.replace("{institucion_id}", datos["institucion_id"])
    if ruta in (
        "/api/v1/control/instituciones/{institucion_id}/usuarios/{usuario_id}",
        "/api/v1/control/instituciones/{institucion_id}/usuarios/{usuario_id}/estado",
        "/api/v1/control/instituciones/{institucion_id}/usuarios/{usuario_id}/invitacion/reenvio",
    ):
        return ruta.replace(
            "{institucion_id}", datos["institucion_id"]
        ).replace("{usuario_id}", str(datos["usuario_id"]))
    return ruta


def _cuerpo(metodo: str, ruta: str, datos: dict):
    """Payload valido para la operacion (o `None` en las lecturas GET)."""
    if metodo == "GET":
        return None
    if (metodo, ruta) == ("POST", "/api/v1/usuarios/"):
        return {
            "nombre": "Nuevo",
            "apellido": "Usuario",
            "correo": "nuevo.autorizacion@compustock.cl",
            "departamento_id": datos["departamento_id"],
            # Rol asignable por el rol autorizado mas restrictivo (Administrador,
            # D-6/AC-10); Superadmin tambien lo admite. La prueba aislada de la
            # restriccion de rol vive en test_rol_asignable_usuarios.py (T5).
            "rol_id": datos["rol_bodeguero_id"],
        }
    if (metodo, ruta) == ("POST", "/api/v1/inventario/productos"):
        return {
            "nombre": "Producto autorizado",
            "descripcion": None,
            "unidad_medida": "UNIDAD",
            "stock_minimo": 1,
            "categoria_id": datos["categoria_id"],
        }
    if (metodo, ruta) == ("POST", "/api/v1/inventario/movimientos"):
        return {
            "tipo_movimiento": "ENTRADA",
            "cantidad": 5,
            "observacion": "Movimiento autorizado",
            "stock_sede_id": datos["stock_sede_id"],
        }
    if (metodo, ruta) == ("POST", "/api/v1/tickets/"):
        return {
            "usuario_id": datos["usuario_id"],
            "prioridad_id": datos["prioridad_id"],
            "estado_id": datos["estado_en_revision_id"],
            "asunto": "Ticket autorizado",
            "descripcion": "Alta valida para probar la autorizacion.",
            "detalles": [
                {"producto_id": datos["producto_id"], "cantidad_solicitada": 1}
            ],
        }
    if (metodo, ruta) == ("POST", "/api/v1/tickets/{ticket_id}/retiro"):
        return {"usuario_id": datos["usuario_id"]}
    if (metodo, ruta) == ("PATCH", "/api/v1/tickets/{ticket_id}/estado"):
        return {"estado_id": datos["estado_en_curso_id"]}
    # Ampliacion 25/Nov/2026 (§9.4): la aprobacion no tiene payload; un cuerpo
    # ausente es valido y no hay 422 por cuerpo.
    if (metodo, ruta) == ("POST", "/api/v1/tickets/{ticket_id}/aprobacion"):
        return None
    # Ampliacion 25/Nov/2026 (§9.9): la confirmacion de entrega tampoco tiene
    # payload; el cuerpo ausente es valido.
    if (metodo, ruta) == (
        "POST",
        "/api/v1/tickets/{ticket_id}/confirmacion-entrega",
    ):
        return None
    # Feature 013 (T9): payloads del ciclo de vida.
    if (metodo, ruta) in (
        ("POST", "/api/v1/tickets/{ticket_id}/anulacion"),
        ("POST", "/api/v1/tickets/{ticket_id}/rechazo"),
    ):
        return {"motivo": "Motivo valido de autorizacion"}
    if (metodo, ruta) == ("PUT", "/api/v1/tickets/{ticket_id}"):
        return {
            "asunto": "Ticket editado en la autorizacion",
            "descripcion": "Edicion valida para probar la autorizacion.",
            "prioridad_id": datos["prioridad_id"],
            "detalles": [
                {"producto_id": datos["producto_id"], "cantidad_solicitada": 2}
            ],
        }
    # Feature 011 (T7): payloads de la gestion organizacional.
    if ruta in (
        "/api/v1/organizacion/departamentos/{departamento_id}/sede",
        "/api/v1/organizacion/usuarios/{usuario_id}/sede",
    ):
        return {"sede_id": datos["sede_id"]}
    if metodo == "DELETE":
        return None
    # Feature 012 (T6): payloads de la gestion administrativa de control.
    if (metodo, ruta) == ("PUT", "/api/v1/control/instituciones/{institucion_id}"):
        return {"nombre": "Institucion renombrada"}
    if (
        metodo,
        ruta,
    ) == ("PATCH", "/api/v1/control/instituciones/{institucion_id}/estado"):
        return {"activo": False}
    if ruta == "/api/v1/control/instituciones/{institucion_id}/capacidades/{funcion}":
        return {"habilitada": False}
    if (metodo, ruta) == ("POST", "/api/v1/control/instituciones/"):
        return {
            "institucion_id": "INSTCTRL",
            "nombre": "Institucion Control",
            "correo_administrador": "admin.control@compustock.cl",
            "nombre_administrador": "Ada",
            "apellido_administrador": "Control",
            "departamento_nombre_administrativo": "Administracion",
        }
    # Feature 012 (T7): payloads del CRUD organizacional.
    if (metodo, ruta) == ("POST", "/api/v1/organizacion/sedes"):
        return {"nombre": "Sede nueva autorizada"}
    if (metodo, ruta) == ("PUT", "/api/v1/organizacion/sedes/{sede_id}"):
        return {"nombre": "Sede renombrada"}
    if (metodo, ruta) == ("PATCH", "/api/v1/organizacion/sedes/{sede_id}/estado"):
        return {"activo": True}
    if (metodo, ruta) == ("POST", "/api/v1/organizacion/departamentos"):
        return {"nombre_dep": "Departamento autorizado"}
    if (metodo, ruta) == ("PUT", "/api/v1/organizacion/departamentos/{departamento_id}"):
        return {"nombre_dep": "Departamento renombrado"}
    if (
        metodo,
        ruta,
    ) == ("PATCH", "/api/v1/organizacion/departamentos/{departamento_id}/estado"):
        return {"activo": True}
    if (metodo, ruta) == ("PUT", "/api/v1/usuarios/{usuario_id}"):
        return {
            "nombre": "Usuario editado",
            "apellido": "Autorizacion",
            "departamento_id": datos["departamento_id"],
            "rol_id": datos["rol_bodeguero_id"],
            "motivo": {"codigo": "correccion_datos", "texto": "Correccion"},
        }
    if (metodo, ruta) == ("PATCH", "/api/v1/usuarios/{usuario_id}/estado"):
        return {
            "activo": True,
            "motivo": {"codigo": "seguridad_acceso", "texto": "Reactivacion"},
        }
    # Feature 017 (D-10): payloads del gobierno de Administradores.
    if (metodo, ruta) == (
        "POST",
        "/api/v1/control/instituciones/{institucion_id}/usuarios/",
    ):
        return {
            "nombre": "Admin",
            "apellido": "Control",
            "correo": "nuevo.admin.control017@compustock.cl",
            "departamento_id": datos["departamento_id"],
            "rol_id": datos["rol_id"],
        }
    if (metodo, ruta) == (
        "PUT",
        "/api/v1/control/instituciones/{institucion_id}/usuarios/{usuario_id}",
    ):
        return {
            "nombre": "Administrador editado",
            "apellido": "Autorizacion",
            "departamento_id": datos["departamento_id"],
            "rol_id": datos["rol_id"],
            "motivo": {"codigo": "correccion_datos", "texto": "Correccion"},
        }
    if (metodo, ruta) == (
        "PATCH",
        "/api/v1/control/instituciones/{institucion_id}/usuarios/{usuario_id}/estado",
    ):
        return {
            "activo": True,
            "motivo": {"codigo": "seguridad_acceso", "texto": "Reactivacion"},
        }
    if (metodo, ruta) == (
        "POST",
        "/api/v1/control/instituciones/{institucion_id}/usuarios/{usuario_id}/invitacion/reenvio",
    ):
        return None
    if (metodo, ruta) == (
        "POST",
        "/api/v1/usuarios/{usuario_id}/invitacion/reenvio",
    ):
        return None
    raise AssertionError(f"sin payload definido para {metodo} {ruta}")


# ---------------------------------------------------------------------------
# Sembrado: catalogo canonico de estados y dos tickets para retiro/estado
# ---------------------------------------------------------------------------


@pytest.fixture
def datos_autorizacion(motor, datos_base):
    """`datos_base` + el catalogo canonico de la 013 y tickets de trabajo.

    `ticket_estado_id` esta en `EnRevision` para que `PATCH /estado` avance un
    paso contiguo a `EnCurso` (200); `ticket_retiro_id` ya esta en `EnCurso`
    con una linea del producto que tiene inventario, para un retiro 200; y
    `ticket_ciclo_id` esta en `EnRevision` (propio del usuario base) para que
    anulacion, rechazo y edicion de la 013 respondan 200 (Feature 013, T9). El
    catalogo incluye `Anulado` al final, como lo siembra la 013.
    """
    db = sessionmaker(bind=motor)()
    try:
        db.query(EstadoTicket).delete()
        db.flush()
        ids: dict[str, int] = {}
        for nombre in ("EnRevision", "EnCurso", "Cerrado", "Anulado"):
            estado = EstadoTicket(nombre=nombre, descripcion=f"Estado {nombre}")
            db.add(estado)
            db.flush()
            ids[nombre] = estado.estado_id

        # Rol asignable por el Administrador (D-6/AC-10): el payload generico de
        # `POST /usuarios/` debe seguir siendo valido para el rol autorizado mas
        # restrictivo, para que esta suite siga midiendo autorizacion, no la
        # regla de negocio del rol asignable (cubierta por T5).
        rol_bodeguero = Rol(
            nombre_rol="Bodeguero", descripcion="Rol asignable por Administrador"
        )
        db.add(rol_bodeguero)
        db.flush()

        # Feature 011 (T9): el retiro usa la instantanea de sede del ticket y
        # rebaja `stock_sede`; se siembra una sede de INST01 con stock para el
        # producto de los tickets de trabajo.
        sede = Sede(
            nombre="Sede Autorizacion", institucion_id=datos_base["institucion_id"]
        )
        db.add(sede)
        db.flush()
        stock_sede = StockSede(
            sede_id=sede.sede_id,
            producto_id=datos_base["producto_id"],
            stock_actual=50,
            institucion_id=datos_base["institucion_id"],
        )
        db.add(stock_sede)

        def _ticket(estado_id: int, asunto: str) -> Ticket:
            ticket = Ticket(
                usuario_id=datos_base["usuario_id"],
                prioridad_id=datos_base["prioridad_id"],
                estado_id=estado_id,
                asunto=asunto,
                descripcion="Sembrado para pruebas de autorizacion.",
                institucion_id=datos_base["institucion_id"],
                sede_id=sede.sede_id,
            )
            db.add(ticket)
            db.flush()
            db.add(
                DetalleTicket(
                    ticket_id=ticket.ticket_id,
                    producto_id=datos_base["producto_id"],
                    cantidad_solicitada=1,
                    cantidad_entregada=0,
                    institucion_id=datos_base["institucion_id"],
                )
            )
            return ticket

        ticket_estado = _ticket(ids["EnRevision"], "Cambio de estado autorizado")
        ticket_retiro = _ticket(ids["EnCurso"], "Retiro autorizado")
        # Feature 013 (T9): ticket propio en `EnRevision` para anulacion,
        # rechazo y edicion (todas admiten 200 desde ese estado).
        ticket_ciclo = _ticket(ids["EnRevision"], "Ciclo de vida autorizado")
        # Ampliacion 25/Nov/2026 (T22): ticket propio ya `Cerrado` para medir la
        # confirmacion de entrega (200 para el Solicitante dueño sin confirmar).
        ticket_confirmacion = _ticket(
            ids["Cerrado"], "Confirmacion de entrega autorizada"
        )

        # Feature 011 (T7): recursos para medir la autorizacion organizacional.
        # Una sede de INST01 y un Bodeguero (destino valido de la asignacion de
        # sede). La enmienda 27/Nov/2026 de la 012 retira las asociaciones que se
        # sembraban aqui, de modo que ya no se crea ninguna.
        # Feature 011 (T8): la lectura de existencias del Solicitante usa la sede
        # de su departamento; se le asigna la sede sembrada para que la operacion
        # autorizada siga siendo un 200 y no un 409 por precondicion ausente.
        departamento_base = db.get(Departamento, datos_base["departamento_id"])
        departamento_base.sede_id = sede.sede_id

        usuario_bodeguero = Usuario(
            nombre="Bodega",
            apellido="Autorizacion",
            correo="bodega.autorizacion@compustock.cl",
            departamento_id=datos_base["departamento_id"],
            rol_id=rol_bodeguero.rol_id,
        )
        db.add(usuario_bodeguero)
        db.flush()
        # Feature 017 (D-10): el Administrador base queda con una invitacion
        # pendiente persistida para que el reenvio autorizado pueda responder 200.
        db.add(
            MapaUsuarioEsquema(
                correo=datos_base["correo_usado"],
                institucion_id=datos_base["institucion_id"],
                nombre_esquema="tenant_autorizacion",
                activo=True,
                estado_invitacion="pendiente",
                invitacion_id="inv_seed_017",
            )
        )
        # Feature 017 (T11): el reenvio ordinario se mide sobre un Bodeguero
        # activo del tenant; se siembra su asociacion pendiente.
        db.add(
            MapaUsuarioEsquema(
                correo="bodega.autorizacion@compustock.cl",
                institucion_id=datos_base["institucion_id"],
                nombre_esquema="tenant_autorizacion",
                activo=True,
                estado_invitacion="pendiente",
                invitacion_id="inv_seed_reenvio",
            )
        )
        db.commit()

        return {
            **datos_base,
            "estado_en_revision_id": ids["EnRevision"],
            "estado_en_curso_id": ids["EnCurso"],
            "estado_cerrado_id": ids["Cerrado"],
            "estado_anulado_id": ids["Anulado"],
            "ticket_estado_id": ticket_estado.ticket_id,
            "ticket_retiro_id": ticket_retiro.ticket_id,
            "ticket_ciclo_id": ticket_ciclo.ticket_id,
            "ticket_confirmacion_id": ticket_confirmacion.ticket_id,
            "rol_bodeguero_id": rol_bodeguero.rol_id,
            "sede_id": sede.sede_id,
            "stock_sede_id": stock_sede.stock_sede_id,
            "usuario_bodeguero_id": usuario_bodeguero.usuario_id,
            "usuario_reenvio_id": usuario_bodeguero.usuario_id,
        }
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Inventario de rutas contrastado con la matriz D-3
# ---------------------------------------------------------------------------


def test_inventario_de_rutas_igual_a_la_matriz_d3():
    """El `app` publica las operaciones de negocio de la matriz, sin huérfanas.

    `MATRIZ_D3` es la transcripcion de la fase 007/013/017: sus operaciones deben
    seguir existiendo y autorizadas. El contrato vivo y la matriz viva se siguen
    comparando por igualdad, de modo que ninguna ruta quede sin autorizacion
    declarada ni la matriz invente una operacion que el contrato no expone. Las
    features posteriores solo agregan (la 014 suma cinco operaciones).
    """
    esquema = app.openapi()
    operaciones_reales = {
        (metodo.upper(), ruta)
        for ruta, item in esquema["paths"].items()
        if ruta.startswith("/api/v1")
        for metodo in item
        if metodo in _METODOS_HTTP
    }
    assert set(MATRIZ_D3) <= operaciones_reales
    assert set(MATRIZ_D3) <= set(permisos.MATRIZ_PERMISOS)
    assert operaciones_reales == set(permisos.MATRIZ_PERMISOS)


def test_openapi_descripciones_de_lectura_por_sede_y_departamento_ac_42():
    """AC-42: contrato 77/79 y descripciones del alcance por sede/departamento.

    La enmienda 03/Dic/2026 no crea rutas, parametros, DTO ni codigos: las
    descripciones de lista, detalle, historial, catalogo, rechazo y badge
    documentan el recorte por rol; `GET /tickets/` conserva solo `estado_id` y
    los payloads de alta/edicion no aceptan `sede_id`, `departamento_id` ni
    `institucion_id` del cliente.
    """
    esquema = app.openapi()
    paths = esquema["paths"]
    operaciones = [
        (metodo.upper(), ruta)
        for ruta, item in paths.items()
        for metodo in item
        if metodo in _METODOS_HTTP
    ]
    assert len(paths) == 67
    assert len(operaciones) == 79
    assert len([1 for _, ruta in operaciones if ruta.startswith("/api/v1/")]) == 77
    assert sorted(
        ruta for _, ruta in operaciones if not ruta.startswith("/api/v1/")
    ) == ["/", "/health"]

    parametros = paths["/api/v1/tickets/"]["get"].get("parameters", [])
    assert [parametro["name"] for parametro in parametros] == ["estado_id"], (
        "GET /tickets/ solo admite estado_id; la sede y el departamento "
        "salen de la identidad"
    )

    def descripcion(ruta: str, metodo: str) -> str:
        return paths[ruta][metodo]["description"].lower()

    lista = descripcion("/api/v1/tickets/", "get")
    for termino in (
        "bodeguero",
        "sede",
        "administrador",
        "solicitante",
        "departamento",
        "403",
    ):
        assert termino in lista, (termino, lista)

    detalle = descripcion("/api/v1/tickets/{ticket_id}", "get")
    for termino in (
        "bodeguero",
        "sede",
        "solicitante",
        "departamento",
        "solo del due",
        "404",
    ):
        assert termino in detalle, (termino, detalle)

    historial = descripcion("/api/v1/tickets/{ticket_id}/historial", "get")
    for termino in ("sede", "departamento", "404"):
        assert termino in historial, (termino, historial)

    catalogo = descripcion("/api/v1/tickets/catalogos", "get")
    for termino in ("solicitante", "departamento", "institucional"):
        assert termino in catalogo, (termino, catalogo)

    rechazo = descripcion("/api/v1/tickets/{ticket_id}/rechazo", "post")
    for termino in ("bodeguero", "su sede", "sin mutar", "404"):
        assert termino in rechazo, (termino, rechazo)

    badge = descripcion("/api/v1/tickets/acciones-pendientes", "get")
    for termino in ("bodeguero", "sede", "solicitante", "departamento", "403"):
        assert termino in badge, (termino, badge)

    for nombre in ("TicketCrear", "TicketEditar"):
        propiedades = set(esquema["components"]["schemas"][nombre]["properties"])
        assert not {"sede_id", "departamento_id", "institucion_id"} & propiedades, (
            f"{nombre} no puede aceptar el ambito desde el cliente"
        )


def test_operacion_dashboard_declarada_solo_para_los_roles_institucionales():
    """Feature 017 (D-9/AC-15): dashboard para los tres roles institucionales.

    Contraste de la fuente de verdad independiente: la operacion existe sin
    Superadmin, y el historial no amplia su permiso al Solicitante.
    """
    assert MATRIZ_D3[("GET", "/api/v1/dashboard/")] == _LECTURA_NEGOCIO
    assert "Solicitante" not in MATRIZ_D3[("GET", "/api/v1/inventario/movimientos")]


# ---------------------------------------------------------------------------
# Allow / deny por rol y operacion sobre el app real
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("metodo,ruta,rol", CASOS_DENEGADOS)
def test_rol_sin_permiso_recibe_403(
    motor, datos_autorizacion, metodo, ruta, rol
):
    """Una identidad autenticada sin permiso recibe 403 exacto, no 401."""
    with _cliente(motor, rol, usuario_id=datos_autorizacion["usuario_id"]) as cliente:
        respuesta = cliente.request(
            metodo,
            _ruta_concreta(metodo, ruta, datos_autorizacion),
            json=_cuerpo(metodo, ruta, datos_autorizacion),
        )
    assert respuesta.status_code == 403, (metodo, ruta, rol, respuesta.text)


@pytest.mark.parametrize("metodo,ruta,rol", CASOS_PERMITIDOS)
def test_rol_con_permiso_recibe_exito(
    motor, datos_autorizacion, metodo, ruta, rol
):
    """Un rol permitido obtiene el 2xx contractual con un payload valido."""
    esperado = _codigo_exito(metodo, ruta)
    with _cliente(
        motor,
        rol,
        usuario_id=datos_autorizacion["usuario_id"],
        sede_id=datos_autorizacion["sede_id"],
    ) as cliente:
        respuesta = cliente.request(
            metodo,
            _ruta_concreta(metodo, ruta, datos_autorizacion),
            json=_cuerpo(metodo, ruta, datos_autorizacion),
        )
    assert respuesta.status_code == esperado, (metodo, ruta, rol, respuesta.text)


def test_denegacion_no_muta_datos(motor, datos_autorizacion):
    """Una denegacion 403 no crea filas: la lista de tickets queda intacta."""
    with _cliente(motor, "Solicitante") as cliente:
        antes = cliente.get("/api/v1/tickets/").json()
        denegado = cliente.post(
            f"/api/v1/tickets/{datos_autorizacion['ticket_retiro_id']}/retiro",
            json=_cuerpo(
                "POST",
                "/api/v1/tickets/{ticket_id}/retiro",
                datos_autorizacion,
            ),
        )
        despues = cliente.get("/api/v1/tickets/").json()

    assert denegado.status_code == 403, denegado.text
    assert despues == antes


# ---------------------------------------------------------------------------
# Rol ausente/desconocido: nunca concede
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("rol", ["Admin", "Superusuario", "admin", ""])
def test_rol_desconocido_recibe_403(motor, datos_autorizacion, rol):
    """`Admin` no es alias de `Administrador`: es un rol desconocido."""
    with _cliente(motor, rol, usuario_id=datos_autorizacion["usuario_id"]) as cliente:
        respuesta = cliente.get("/api/v1/tickets/catalogos")
    assert respuesta.status_code == 403, respuesta.text


def test_rol_ausente_recibe_403(motor, datos_autorizacion):
    with _cliente(motor, None, usuario_id=datos_autorizacion["usuario_id"]) as cliente:
        respuesta = cliente.get("/api/v1/tickets/catalogos")
    assert respuesta.status_code == 403, respuesta.text


# ---------------------------------------------------------------------------
# Sesion ausente/invalida conserva 401; salud y documentacion siguen publicas
# ---------------------------------------------------------------------------


def test_sin_bearer_responde_401(motor, datos_autorizacion):
    with _cliente(motor, _SIN_AUTENTICAR) as cliente:
        respuesta = cliente.get("/api/v1/tickets/")
    assert respuesta.status_code == 401, respuesta.text


def test_bearer_invalido_responde_401(motor, datos_autorizacion):
    with _cliente(motor, _SIN_AUTENTICAR) as cliente:
        respuesta = cliente.get(
            "/api/v1/tickets/", headers={"Authorization": "Bearer no-es-un-jwt"}
        )
    assert respuesta.status_code == 401, respuesta.text


@pytest.mark.parametrize("ruta", ["/", "/health", "/docs", "/openapi.json"])
def test_rutas_publicas_no_exigen_sesion(motor, ruta):
    with _cliente(motor, _SIN_AUTENTICAR) as cliente:
        respuesta = cliente.get(ruta)
    assert respuesta.status_code == 200, (ruta, respuesta.text)


# ---------------------------------------------------------------------------
# Contrato OpenAPI: seguridad, 401/403 y contratos de exito preservados
# ---------------------------------------------------------------------------


def _ref_de_respuesta(operacion: dict, codigo: str) -> str | None:
    contenido = operacion["responses"][codigo].get("content", {})
    esquema = contenido.get("application/json", {}).get("schema", {})
    if "$ref" in esquema:
        return esquema["$ref"].rsplit("/", 1)[-1]
    items = esquema.get("items", {})
    if "$ref" in items:
        return items["$ref"].rsplit("/", 1)[-1]
    return None


def test_openapi_toda_operacion_exige_bearer():
    esquema = app.openapi()
    for metodo, ruta in MATRIZ_D3:
        assert ruta in esquema["paths"], (metodo, ruta, "ruta no publicada")
        operacion = esquema["paths"][ruta][metodo.lower()]
        assert operacion.get("security"), (metodo, ruta)


def test_openapi_declara_401_y_403_en_cada_operacion():
    """Cada operacion de la matriz documenta los dos codigos de autorizacion."""
    esquema = app.openapi()
    for metodo, ruta in MATRIZ_D3:
        assert ruta in esquema["paths"], (metodo, ruta, "ruta no publicada")
        operacion = esquema["paths"][ruta][metodo.lower()]
        assert "401" in operacion["responses"], (metodo, ruta)
        assert "403" in operacion["responses"], (metodo, ruta)
        assert operacion["responses"]["401"].get("description"), (metodo, ruta)
        assert operacion["responses"]["403"].get("description"), (metodo, ruta)


def test_openapi_declara_el_codigo_de_exito_de_cada_operacion():
    esquema = app.openapi()
    for metodo, ruta in MATRIZ_D3:
        assert ruta in esquema["paths"], (metodo, ruta, "ruta no publicada")
        operacion = esquema["paths"][ruta][metodo.lower()]
        codigo = str(_codigo_exito(metodo, ruta))
        assert codigo in operacion["responses"], (metodo, ruta)


#: DTO de exito que cada operacion con `response_model` referencia.
REFERENCIAS_ESPERADAS = {
    ("GET", "/api/v1/auth/me"): "IdentidadAutenticadaRespuesta",
    ("GET", "/api/v1/usuarios/"): "UsuarioRespuesta",
    ("POST", "/api/v1/usuarios/"): "UsuarioInvitacionRespuesta",
    ("GET", "/api/v1/inventario/categorias"): "CategoriaRespuesta",
    ("GET", "/api/v1/inventario/categorias/{categoria_id}"): "CategoriaRespuesta",
    ("GET", "/api/v1/inventario/productos"): "ProductoRespuesta",
    ("GET", "/api/v1/inventario/productos/{producto_id}"): "ProductoRespuesta",
    ("POST", "/api/v1/inventario/productos"): "ProductoRespuesta",
    ("GET", "/api/v1/inventario/existencias"): "ProductoExistenciaRespuesta",
    ("GET", "/api/v1/inventario/stock"): "StockSedeRespuesta",
    ("GET", "/api/v1/inventario/movimientos"): "MovimientoInventarioRespuesta",
    ("GET", "/api/v1/tickets/catalogos"): "CatalogosTicketRespuesta",
    ("GET", "/api/v1/tickets/"): "TicketRespuesta",
    ("POST", "/api/v1/tickets/"): "TicketRespuesta",
    ("POST", "/api/v1/tickets/{ticket_id}/retiro"): "TicketRespuesta",
    ("PATCH", "/api/v1/tickets/{ticket_id}/estado"): "TicketRespuesta",
    ("GET", "/api/v1/dashboard/"): "DashboardAnaliticoRespuesta",
    ("POST", "/api/v1/control/instituciones/"): "InstitucionAltaControlRespuesta",
    # Feature 011 (T7): DTOs de la gestion organizacional.
    ("GET", "/api/v1/organizacion/sedes"): "SedeRespuesta",
    (
        "PUT",
        "/api/v1/organizacion/departamentos/{departamento_id}/sede",
    ): "AsignacionSedeDepartamentoRespuesta",
    ("PUT", "/api/v1/organizacion/usuarios/{usuario_id}/sede"): "AsignacionSedeUsuarioRespuesta",
    # Feature 012 (T7): DTOs del CRUD organizacional.
    ("POST", "/api/v1/organizacion/sedes"): "SedeRespuesta",
    ("PUT", "/api/v1/organizacion/sedes/{sede_id}"): "SedeRespuesta",
    ("PATCH", "/api/v1/organizacion/sedes/{sede_id}/estado"): "SedeEstadoRespuesta",
    ("GET", "/api/v1/organizacion/departamentos"): "DepartamentoRespuesta",
    ("POST", "/api/v1/organizacion/departamentos"): "DepartamentoRespuesta",
    ("PUT", "/api/v1/organizacion/departamentos/{departamento_id}"): "DepartamentoRespuesta",
    (
        "PATCH",
        "/api/v1/organizacion/departamentos/{departamento_id}/estado",
    ): "DepartamentoEstadoRespuesta",
    ("PUT", "/api/v1/usuarios/{usuario_id}"): "UsuarioRespuesta",
    ("PATCH", "/api/v1/usuarios/{usuario_id}/estado"): "UsuarioEstadoRespuesta",
    # Feature 013 (T9): DTOs del ciclo de vida del ticket.
    ("POST", "/api/v1/tickets/{ticket_id}/anulacion"): "TicketRespuesta",
    ("POST", "/api/v1/tickets/{ticket_id}/rechazo"): "TicketRespuesta",
    ("PUT", "/api/v1/tickets/{ticket_id}"): "TicketRespuesta",
    ("GET", "/api/v1/tickets/{ticket_id}"): "TicketDetalleRespuesta",
    ("GET", "/api/v1/tickets/{ticket_id}/historial"): "HistorialTransicionRespuesta",
    # Ampliacion 25/Nov/2026 (spec §9.4): la aprobacion promete la etiqueta.
    ("POST", "/api/v1/tickets/{ticket_id}/aprobacion"): "TicketRespuesta",
    # Ampliacion 25/Nov/2026 (spec §9.9): la confirmacion devuelve el ticket con
    # `entrega_confirmada = true`.
    (
        "POST",
        "/api/v1/tickets/{ticket_id}/confirmacion-entrega",
    ): "TicketRespuesta",
    # Feature 017 (D-10): DTOs del gobierno de Administradores.
    (
        "GET",
        "/api/v1/control/instituciones/{institucion_id}/usuarios/",
    ): "AdministradorListadoControlRespuesta",
    (
        "POST",
        "/api/v1/control/instituciones/{institucion_id}/usuarios/",
    ): "UsuarioInvitacionRespuesta",
    (
        "PUT",
        "/api/v1/control/instituciones/{institucion_id}/usuarios/{usuario_id}",
    ): "UsuarioRespuesta",
    (
        "PATCH",
        "/api/v1/control/instituciones/{institucion_id}/usuarios/{usuario_id}/estado",
    ): "UsuarioRespuesta",
    (
        "POST",
        "/api/v1/control/instituciones/{institucion_id}/usuarios/{usuario_id}/invitacion/reenvio",
    ): "UsuarioInvitacionRespuesta",
}


def test_openapi_conserva_los_contratos_de_exito():
    """La autorizacion no altera el `response_model` de exito de ninguna operacion."""
    esquema = app.openapi()
    for (metodo, ruta), nombre in REFERENCIAS_ESPERADAS.items():
        assert ruta in esquema["paths"], (metodo, ruta, "ruta no publicada")
        operacion = esquema["paths"][ruta][metodo.lower()]
        codigo = str(_codigo_exito(metodo, ruta))
        assert _ref_de_respuesta(operacion, codigo) == nombre, (metodo, ruta)
