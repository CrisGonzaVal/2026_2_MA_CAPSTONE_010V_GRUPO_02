"""Endpoints de notificaciones in-app (Feature 016, T3).

Router delgado de la lectura personal y el marcado de lectura: no contiene
consultas ni reglas de negocio, que viven en
`app.services.notificacion_service` (AGENTS.md §6).

Contrato de la spec §8:

* `GET /notificaciones/` pagina los avisos **del usuario autenticado** con
  `no_leidas` y `total` reales y orden `fecha_creacion DESC,
  notificacion_id DESC`. `limite` va de 1 a 50 (default 20) y
  `desplazamiento` es >= 0; `usuario_id` e `institucion_id` no existen y, si
  llegan, se ignoran.
* `PATCH /notificaciones/{notificacion_id}` solo acepta `{"leida": true}`; el
  id ajeno o inexistente responde el mismo **404** sin revelar existencia y el
  marcado es idempotente (conserva `fecha_lectura`).
* `PATCH /notificaciones/leidas` no lleva cuerpo y devuelve el contador real
  posterior (puede ser > 0 por concurrencia); se declara **antes** de la ruta
  con parametro para que `/leidas` no se interprete como un id.

Las tres operaciones se conceden a Administrador, Bodeguero y Solicitante por
la matriz central y se gatean con la capacidad existente `tickets`; el
Superadmin recibe **403**. La institucion y el usuario salen **solo** de la
identidad y de la sesion de negocio (`get_db_negocio`), nunca del cliente.
"""

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api import dependencies
from app.core.capacidades import CapacidadesAccion
from app.schemas.notificacion_schema import (
    MarcarLeidaRespuesta,
    MarcarLeidaSolicitud,
    MarcarTodasRespuesta,
    NotificacionesRespuesta,
)
from app.services import notificacion_service
from app.services.auth_service import IdentidadAutenticada

router = APIRouter(prefix="/notificaciones", tags=["Notificaciones"])

#: Rutas del contrato (spec §8.4). Se usan tal cual en `MATRIZ_PERMISOS` y en
#: el mapa de capacidades; cualquier cambio aqui exige actualizar ambos.
RUTA_LISTADO = "/api/v1/notificaciones/"
RUTA_UNA = "/api/v1/notificaciones/{notificacion_id}"
RUTA_LEIDAS = "/api/v1/notificaciones/leidas"


def _respuesta_validacion(descripcion: str) -> dict[int, dict[str, str]]:
    """Documenta el **422** de la query o del cuerpo invalido de la operacion."""
    return {
        status.HTTP_422_UNPROCESSABLE_CONTENT: {"description": descripcion}
    }


@router.get(
    "/",
    response_model=NotificacionesRespuesta,
    status_code=status.HTTP_200_OK,
    summary="Listar las notificaciones del usuario autenticado",
    description=(
        "Devuelve la campana personal del usuario autenticado: `no_leidas` "
        "(total de no leidas, no solo de la pagina), `total` y la pagina de "
        "`notificaciones` ordenada por `fecha_creacion DESC, "
        "notificacion_id DESC`.\n\n"
        "**Alcance (servidor).** El listado se acota al `usuario_id` y a la "
        "institucion de la identidad; `usuario_id`, `institucion_id`, "
        "`solo_no_leidas` y `dominios` no existen como parametros y, si llegan, "
        "se ignoran. Un aviso ajeno no aparece.\n\n"
        "**Roles.** Administrador, Bodeguero y Solicitante; el **Superadmin** "
        "no tiene campana y recibe **403**. Con la capacidad `tickets` apagada "
        "la operacion responde **403**; `kanban` apagada no oculta la campana y "
        "solo deja `accion_pendiente` en `None`.\n\n"
        "**Paginacion.** `limite` 1-50 (default 20) y `desplazamiento` >= 0 "
        "(default 0); fuera de rango responden **422**.\n\n"
        "**Errores.** **401** sin sesion valida, **403** por matriz o capacidad "
        "y **422** por query invalida; la lectura no tiene **404**."
    ),
    responses={
        **dependencies.respuestas_de_autorizacion(),
        **_respuesta_validacion(
            "`limite` fuera de 1-50 o `desplazamiento` negativo."
        ),
    },
    dependencies=[
        Depends(dependencies.requiere_capacidad("GET", RUTA_LISTADO))
    ],
)
def listar_notificaciones(
    limite: int = Query(
        default=20,
        ge=1,
        le=50,
        description="Tamano de la pagina (1-50); por defecto 20.",
    ),
    desplazamiento: int = Query(
        default=0,
        ge=0,
        description="Filas a omitir desde el inicio de la lista; por defecto 0.",
    ),
    identidad: IdentidadAutenticada = Depends(
        dependencies.requiere_operacion("GET", RUTA_LISTADO)
    ),
    db: Session = Depends(dependencies.get_db_negocio),
    capacidades: CapacidadesAccion = Depends(
        dependencies.get_capacidades_accion
    ),
) -> NotificacionesRespuesta:
    return notificacion_service.listar_notificaciones(
        db,
        identidad,
        limite=limite,
        desplazamiento=desplazamiento,
        capacidades=capacidades,
    )


# `/leidas` se declara **antes** de `/{notificacion_id}`: el parametro entero
# no debe capturar la ruta fija (spec §8.3, orden de rutas).
@router.patch(
    "/leidas",
    response_model=MarcarTodasRespuesta,
    status_code=status.HTTP_200_OK,
    summary="Marcar todas las notificaciones del usuario como leidas",
    description=(
        "Marca **todas** las notificaciones no leidas del usuario "
        "autenticado en una sola operacion. No lleva cuerpo: los ids, filtros "
        "o un cuerpo inesperado no se interpretan como actualizacion.\n\n"
        "**Respuesta.** `actualizadas` es el numero de filas que cambiaron a "
        "leidas y `no_leidas` es el **contador real posterior** a la "
        "operacion: normalmente 0, pero puede ser mayor si llego una "
        "notificacion concurrente; no se fija en 0. Idempotente: sin no "
        "leidas, `actualizadas=0` y `no_leidas` es el contador actual.\n\n"
        "**Roles.** Administrador, Bodeguero y Solicitante; el **Superadmin** "
        "recibe **403**. Con la capacidad `tickets` apagada responde **403**. "
        "Errores: **401** sin sesion y **403** por matriz o capacidad; no "
        "tiene **404** ni **422** de cuerpo."
    ),
    responses=dependencies.respuestas_de_autorizacion(),
    dependencies=[
        Depends(dependencies.requiere_capacidad("PATCH", RUTA_LEIDAS))
    ],
)
def marcar_todas_las_notificaciones(
    identidad: IdentidadAutenticada = Depends(
        dependencies.requiere_operacion("PATCH", RUTA_LEIDAS)
    ),
    db: Session = Depends(dependencies.get_db_negocio),
) -> MarcarTodasRespuesta:
    return notificacion_service.marcar_todas(db, identidad)


@router.patch(
    "/{notificacion_id}",
    response_model=MarcarLeidaRespuesta,
    status_code=status.HTTP_200_OK,
    summary="Marcar una notificacion como leida",
    description=(
        "Marca como leida **una** notificacion propia. El cuerpo es "
        "`{\"leida\": true}` (con `extra=\"forbid\"`): solo existe «marcar "
        "leida», de modo que `false`, otro valor o un campo extra responden "
        "**422** sin mutar la fila.\n\n"
        "**Respuesta.** La `notificacion` actualizada (con "
        "`fecha_lectura`) y `no_leidas`, el contador real del usuario. Si ya "
        "estaba leida responde **200** y conserva `fecha_lectura` "
        "(idempotente).\n\n"
        "**Ocultamiento.** Un id inexistente o de otro usuario o institucion "
        "responde el **404** identico de «Notificacion no encontrada», sin "
        "revelar su existencia.\n\n"
        "**Roles.** Administrador, Bodeguero y Solicitante; el **Superadmin** "
        "recibe **403**. Con la capacidad `tickets` apagada responde **403**. "
        "Errores: **401**, **403**, **404** y **422**."
    ),
    responses={
        **dependencies.respuestas_de_autorizacion(),
        **dependencies.respuesta_recurso_oculto(),
        **_respuesta_validacion(
            "Cuerpo invalido: solo se admite `{\"leida\": true}`; `false` y "
            "los campos extra responden 422."
        ),
    },
    dependencies=[
        Depends(dependencies.requiere_capacidad("PATCH", RUTA_UNA))
    ],
)
def marcar_notificacion_leida(
    notificacion_id: int,
    datos: MarcarLeidaSolicitud,
    identidad: IdentidadAutenticada = Depends(
        dependencies.requiere_operacion("PATCH", RUTA_UNA)
    ),
    db: Session = Depends(dependencies.get_db_negocio),
) -> MarcarLeidaRespuesta:
    return notificacion_service.marcar_leida(db, notificacion_id, identidad)
