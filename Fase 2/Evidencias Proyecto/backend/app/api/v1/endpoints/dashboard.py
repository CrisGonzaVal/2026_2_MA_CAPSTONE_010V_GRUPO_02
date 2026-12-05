"""Endpoint del dashboard analitico consolidado (Feature 009).

Router delgado: valida la identidad y la sesion, delega la composicion en
`app.services.dashboard_service` y devuelve el DTO consolidado. No contiene
consultas ni logica de negocio (`AGENTS.md` §6; `stack.md` §2).
"""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api import dependencies
from app.schemas.dashboard_schema import DashboardAnaliticoRespuesta
from app.services import dashboard_service
from app.services.auth_service import IdentidadAutenticada

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get(
    "/",
    response_model=DashboardAnaliticoRespuesta,
    status_code=status.HTTP_200_OK,
    summary="Consultar el dashboard analitico consolidado",
    description=(
        "Devuelve en **una sola lectura** los cuatro KPI (unidades en stock, "
        "tickets activos, departamentos y alertas de stock), el log de alertas y "
        "la actividad reciente de movimientos, acotados al ambito del actor. La "
        "consolidacion evita una cascada de peticiones y garantiza que los KPI y "
        "las alertas sean temporalmente coherentes.\n\n"
        "**Ambito (servidor).** No se acepta `sede_id`, `departamento_id` ni "
        "`institucion_id` del cliente: el alcance se resuelve desde la identidad "
        "y la sesion del tenant y nunca cae a global. El **Administrador** ve su "
        "institucion completa (todas sus sedes). El **Bodeguero** ve su sede "
        "(`usuario.sede_id`): stock, alertas y departamentos de la sede y tickets "
        "con `ticket.sede_id` igual a la suya; un Bodeguero sin sede recibe "
        "**200** con ceros y listas vacias (aviso informativo en el cliente), "
        "nunca **409** ni un ambito global. El **Solicitante** ve los tickets "
        "activos de su departamento (autores con su mismo "
        "`Usuario.departamento_id` actual), las unidades y alertas de la sede de "
        "su departamento y `total_departamentos=1`; sin departamento responde "
        "**403** y con departamento sin sede, **409** en la lectura de "
        "stock/alertas. El **Superadmin no tiene esta lectura** y recibe **403** "
        "sin datos (Feature 017, D-9/AC-15; no se reabre): su superficie es "
        "`/control/*` y la gestion de Administradores. Un ambito no resoluble "
        "para un rol limitado responde **403** en vez de degradar a global.\n\n"
        "**Alertas.** El log es una vista **derivada**: una fila de stock por "
        "sede es critica si `stock_actual <= stock_minimo` evaluado **por pareja "
        "sede-producto** (granularidad operativa de la Feature 011; no sobre el "
        "agregado del producto) y se atribuye a la sede y a la institucion. "
        "`total_alertas` es exactamente la cantidad de filas del listado. No se "
        "persiste ninguna entidad de alerta.\n\n"
        "**Actividad.** Solo para Administrador (institucion) y Bodeguero (su "
        "sede): movimientos reales ordenados `fecha_movimiento` descendente y, "
        "ante empates, `movimiento_id` descendente, limitados a las **10** filas mas "
        "recientes. La actividad es una proyeccion unica por `stock_sede_id`: "
        "desde la Feature 026 el origen legado (`inventario_id`) ya no existe. "
        "El **Solicitante** recibe "
        "`actividad_disponible=false` con la lista vacia sin consultar "
        "movimientos; este booleano de presentacion **no** amplia su permiso "
        "denegado sobre `GET /api/v1/inventario/movimientos`."
    ),
    responses={
        **dependencies.respuestas_de_autorizacion(),
        status.HTTP_403_FORBIDDEN: {
            "description": (
                "Identidad autenticada sin el rol requerido (incluye al "
                "Superadmin desde la Feature 017) o ambito no resoluble: un rol "
                "limitado sin institucion o un Solicitante sin departamento "
                "reciben 403 en vez de un alcance global."
            )
        },
        status.HTTP_409_CONFLICT: {
            "description": (
                "Solicitante con departamento sin sede asignada (D-12): la "
                "lectura de stock y alertas no puede resolver el ambito y "
                "responde sin datos parciales ni fallback."
            ),
            "content": {
                "application/json": {
                    "example": {
                        "detail": (
                            "El departamento del solicitante no tiene una sede "
                            "asignada"
                        )
                    }
                }
            },
        },
    },
    dependencies=[
        Depends(dependencies.requiere_capacidad("GET", "/api/v1/dashboard/"))
    ],
)
def obtener_dashboard_analitico(
    identidad: IdentidadAutenticada = Depends(
        dependencies.requiere_operacion("GET", "/api/v1/dashboard/")
    ),
    db: Session = Depends(dependencies.get_db_negocio),
) -> DashboardAnaliticoRespuesta:
    return dashboard_service.obtener_dashboard_analitico(db, identidad)
