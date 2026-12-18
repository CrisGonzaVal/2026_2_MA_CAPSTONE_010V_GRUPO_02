"""Router agregado de v1 (Feature 006).

La dependencia `get_current_user` se aplica **al router agregado de negocio**,
de modo que todas las rutas incluidas (`/auth/me`, `/usuarios/*`,
`/inventario/*`, `/tickets/*`) exigen un Bearer valido sin tocar la logica de
los endpoints operativos. Salud y documentacion viven en `app` (`/health`,
`/docs`, `/redoc`, `/openapi.json`), fuera de este router, y por tanto quedan
sin proteccion.
"""

from fastapi import APIRouter, Depends

from app.api import dependencies
from app.api.v1.endpoints import (
    auth,
    compras,
    control,
    dashboard,
    eventos,
    inventario,
    notificaciones,
    organizacion,
    tickets,
    usuarios,
)

api_router = APIRouter(dependencies=[Depends(dependencies.get_current_user)])

api_router.include_router(auth.router)
api_router.include_router(usuarios.router)
api_router.include_router(inventario.router)
api_router.include_router(tickets.router)
# Feature 009: lectura analitica consolidada (KPI, alertas y actividad).
api_router.include_router(dashboard.router)
# Feature 010: aprovisionamiento de instituciones (portal de control).
api_router.include_router(control.router)
# Feature 011: asignaciones organizacionales minimas (sede de departamento y de
# Bodeguero; la tabla puente auxiliar se retiro con la enmienda 012 de 27/Nov/2026).
api_router.include_router(organizacion.router)
# Feature 020: reabastecimiento externo y compras (proveedores, OC y recepcion).
api_router.include_router(compras.router)
# Feature 028: canal de actualizacion en tiempo real (SSE) por institucion.
api_router.include_router(eventos.router)
# Feature 016: notificaciones in-app personales (listado y marcado de lectura).
api_router.include_router(notificaciones.router)
