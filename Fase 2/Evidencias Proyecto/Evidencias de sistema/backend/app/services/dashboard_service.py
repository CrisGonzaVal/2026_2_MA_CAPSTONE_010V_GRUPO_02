"""Read model consolidado del dashboard analitico (Feature 009).

`obtener_dashboard_analitico()` reune, en una sola lectura, los cuatro KPI, el log
de alertas (filas de inventario actualmente criticas) y la actividad reciente de
movimientos, todo acotado al ambito institucional del actor. La logica de negocio
vive aqui, no en el router (`AGENTS.md` §6; `stack.md` §2).

Decisiones de la spec que este modulo implementa:

* **D-1** — Criticidad por fila de stock por sede (`stock_actual <= stock_minimo`)
  sobre la granularidad `(sede, producto)` de la Feature 011 (spec D-6/AC-11),
  reutilizando el predicado puro `inventario_service.es_stock_critico`; NO se usa
  `listar_existencias(solo_criticos=True)`, que evalua el mismo nombre con el
  criterio del **agregado** por producto y no corresponde a esta feature.
* **D-2** — El log de alertas es una vista **derivada**: no se persiste ninguna
  fila de alerta; cada lectura refleja el estado actual del stock por sede.
* **D-3** — El ambito lo resuelve el servidor con
  `ambito_service.alcance_institucional`; `None` es Superadmin global. Un rol
  limitado sin institucion resoluble responde **403** (nunca se degrada a global)
  y ningun parametro del cliente amplia el alcance.
* **D-4** — Los cuatro KPI: unidades en stock (escalar global unico para
  Superadmin), tickets activos por nombre literal de estado, departamentos por PK
  y alertas por fila critica (igual a `len(alertas)`).
* **D-5** — Actividad desde la auditoria inmutable de movimientos, orden
  `fecha_movimiento DESC, movimiento_id DESC`, limite fijo, y solo para
  Superadmin, Administrador y Bodeguero. El Solicitante no dispara la consulta.

Enmienda 009 §10 (D-8…D-12): el dashboard acota el **Bodeguero** a su sede
(`usuario.sede_id`) en los cinco bloques y el **Solicitante** a los tickets del
departamento actual del autor y al stock/alertas de la sede de su departamento
(`departamento.sede_id`), con `total_departamentos=1`. El **Administrador**
conserva la institucion. Sin sede, el Bodeguero recibe un DTO vacio (**200**);
el Solicitante sin departamento recibe **403** y con departamento sin sede,
**409**. El ambito se deriva solo de la identidad y la sesion del tenant: ningun
parametro del cliente lo amplia y la clausula «solo los propios tickets» del
Solicitante queda superada por D-9.

Feature 011 (spec D-6/AC-11): los KPI conservan exactamente las formulas de la
Feature 009 pero su **fuente** pasa de `inventario` departamental a `stock_sede`:
unidades = suma de saldos por sede; alertas = filas `(sede, producto)` criticas.
La Feature 026 retiro `inventario`: la actividad tiene un unico origen
(`stock_sede_id`) y ya no mezcla campos departamentales.

Sin SQL raw: todo son consultas tipadas SQLAlchemy ORM/Core. Cada seccion se arma
con **una** consulta (agregados en SQL, o una proyeccion con joins explicitos), de
modo que no hay N+1 ni descarga de colecciones de tickets a Python.
"""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from fastapi import HTTPException, status

from app.core import permisos
from app.models import (
    Categoria,
    Departamento,
    EstadoTicket,
    Institucion,
    MovimientoInventario,
    Producto,
    Sede,
    StockSede,
    Ticket,
    Usuario,
)
from app.schemas.dashboard_schema import (
    AlertaStockRespuesta,
    DashboardAnaliticoRespuesta,
    DashboardKpiRespuesta,
    MovimientoDashboardRespuesta,
)
from app.services import ambito_service
from app.services import global_service
from app.services.auth_service import IdentidadAutenticada
from app.services.inventario_service import es_stock_critico
#: Nombres literales de los estados que NO cuentan como tickets activos. La
#: comparacion es sensible a mayusculas y sin normalizacion (009 D-4 #2, que la
#: 013 conserva; AC-22/D-12): solo los nombres exactos "Cerrado" y "Anulado" se
#: excluyen; "cerrado", "CERRADO" o "anulado" (minusculas) si cuentan. Sin ids
#: fijos: la exclusion se resuelve por nombre en cualquier catalogo.
NOMBRES_ESTADOS_NO_ACTIVOS = ("Cerrado", "Anulado")

#: Filas de la actividad reciente. Limite fijo del contrato de consulta (D-5,
#: AC-6): no es paginacion ni historial editable.
LIMITE_ACTIVIDAD = 10

_SOLICITANTE = permisos.RolConocido.SOLICITANTE.value
_BODEGUERO = permisos.RolConocido.BODEGUERO.value


def _es_solicitante(identidad: IdentidadAutenticada | None) -> bool:
    """`True` solo para el rol `Solicitante` (un rol ausente/desconocido no)."""
    return permisos.nombre_rol_de(identidad) == _SOLICITANTE


def _es_bodeguero(identidad: IdentidadAutenticada | None) -> bool:
    """`True` solo para el rol `Bodeguero` (un rol ausente/desconocido no)."""
    return permisos.nombre_rol_de(identidad) == _BODEGUERO


@dataclass(frozen=True)
class _AlcanceDashboard:
    """Filtros de sede/departamento derivados de la identidad (enmienda §10).

    `None` en `sede_id`/`departamento_id` significa «sin recorte» (Administrador
    y Superadmin global). `departamentos_fijos` fija el KPI del Solicitante en 1
    (D-10). `sin_datos` cortocircuita al DTO vacio del Bodeguero sin sede
    (D-12/AC-24) antes de consultar stock, tickets o departamentos.
    """

    sede_id: int | None = None
    departamento_id: int | None = None
    departamentos_fijos: int | None = None
    sin_datos: bool = False


def _resolver_alcance_por_rol(
    db: Session, identidad: IdentidadAutenticada | None
) -> _AlcanceDashboard:
    """Traduce el rol exacto a los filtros de los cinco bloques (D-8…D-12).

    * **Bodeguero:** su `usuario.sede_id`; sin sede, DTO vacio sin consultas.
    * **Solicitante:** el departamento actual del autor para los tickets y su
      `departamento.sede_id` para unidades y alertas; sin departamento **403**
      (007 D-31) y con departamento sin sede **409** (D-12).
    * **Administrador** (y Superadmin global): institucion, sin filtros.

    La institucion ya se resolvio con `alcance_institucional`, de modo que este
    alcance siempre la interseca; nunca la sustituye.
    """
    rol = permisos.nombre_rol_de(identidad)
    usuario = getattr(identidad, "usuario", None)

    if rol == _BODEGUERO:
        sede_id = getattr(usuario, "sede_id", None)
        return _AlcanceDashboard(sede_id=sede_id, sin_datos=sede_id is None)

    if rol == _SOLICITANTE:
        departamento_id = getattr(usuario, "departamento_id", None)
        departamento = (
            db.get(Departamento, departamento_id)
            if departamento_id is not None
            else None
        )
        if departamento is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="No se pudo resolver la institucion del usuario",
            )
        if departamento.sede_id is None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    "El departamento del solicitante no tiene una sede asignada"
                ),
            )
        return _AlcanceDashboard(
            sede_id=departamento.sede_id,
            departamento_id=departamento.departamento_id,
            departamentos_fijos=1,
        )

    return _AlcanceDashboard()


def _dashboard_vacio() -> DashboardAnaliticoRespuesta:
    """DTO en ceros y listas vacias para el Bodeguero sin sede (D-12/AC-24).

    Se arma sin consultas: no se traduce a `sede_id IS NULL`, no se cae a la
    institucion y no se responde 403/409. La actividad sigue disponible con la
    lista vacia.
    """
    return DashboardAnaliticoRespuesta(
        kpi=DashboardKpiRespuesta(
            unidades_en_stock=0,
            tickets_activos=0,
            total_departamentos=0,
            total_alertas=0,
        ),
        alertas=[],
        actividad_disponible=True,
        actividad_movimientos=[],
    )


def _sumar_unidades_en_stock(
    db: Session, institucion_id: str | None, sede_id: int | None = None
) -> int:
    """KPI «Unidades en Stock»: suma de los saldos por sede del ambito (D-4 #1).

    Feature 011 (spec D-6/AC-2): la unica fuente de saldo es `stock_sede`, asi que
    el KPI nunca lee `inventario` legado. Para Superadmin (`institucion_id is
    None`) es un **unico escalar global** (suma de todas las sedes); para el resto,
    la suma de las sedes de su institucion. Enmienda §10 (D-8/D-9): con `sede_id`
    la suma se acota a esa sede (Bodeguero y sede del departamento del
    Solicitante), en interseccion con la institucion. Sin filas devuelve `0`
    (`coalesce`).
    """
    consulta = select(func.coalesce(func.sum(StockSede.stock_actual), 0))
    consulta = ambito_service.filtrar_por_institucion(
        consulta, StockSede.institucion_id, institucion_id
    )
    if sede_id is not None:
        consulta = consulta.where(StockSede.sede_id == sede_id)
    return db.execute(consulta).scalar_one()


def _contar_tickets_activos(
    db: Session,
    identidad: IdentidadAutenticada | None,
    institucion_id: str | None,
    sede_id: int | None = None,
    departamento_id: int | None = None,
) -> int:
    """KPI «Tickets activos»: tickets cuyo estado no es `Cerrado` ni `Anulado`.

    El conteo es agregado en SQL (nunca se descargan los tickets a Python). La
    exclusion es por **nombre exacto** de los dos estados terminales
    (`NOMBRES_ESTADOS_NO_ACTIVOS`), sin ids fijos y sin insensibilidad al
    casing, conservando la semantica documentada en la 009 (Feature 013,
    spec D-12/AC-22).

    El alcance por rol es el de la enmienda §10:

    * **Superadmin:** global (sin filtro).
    * **Administrador:** los de su institucion via
      `ticket → usuario → departamento`, incluidos los `ticket.sede_id` nulos.
    * **Bodeguero (D-8):** `ticket.sede_id == sede_id`, la instantanea de la
      011, en **interseccion** con la institucion; los `sede_id` nulos nunca
      coinciden y sin sede no se cuenta nada.
    * **Solicitante (D-9):** autor con el mismo `Usuario.departamento_id`
      actual, no «solo los mios»; incluye colegas y otros roles del
      departamento.
    """
    consulta = (
        select(func.count())
        .select_from(Ticket)
        .join(EstadoTicket, Ticket.estado_id == EstadoTicket.estado_id)
        .where(EstadoTicket.nombre.notin_(NOMBRES_ESTADOS_NO_ACTIVOS))
    )

    if _es_solicitante(identidad):
        consulta = consulta.join(
            Usuario, Ticket.usuario_id == Usuario.usuario_id
        ).where(Usuario.departamento_id == departamento_id)
    elif _es_bodeguero(identidad):
        if sede_id is None:
            return 0
        consulta = (
            consulta.join(Usuario, Ticket.usuario_id == Usuario.usuario_id)
            .join(
                Departamento,
                Usuario.departamento_id == Departamento.departamento_id,
            )
            .where(
                Departamento.institucion_id == institucion_id,
                Ticket.sede_id == sede_id,
            )
        )
    elif institucion_id is not None:
        consulta = (
            consulta.join(Usuario, Ticket.usuario_id == Usuario.usuario_id)
            .join(
                Departamento,
                Usuario.departamento_id == Departamento.departamento_id,
            )
            .where(Departamento.institucion_id == institucion_id)
        )

    return db.execute(consulta).scalar_one()


def _contar_departamentos(
    db: Session,
    institucion_id: str | None,
    sede_id: int | None = None,
    fijo: int | None = None,
) -> int:
    """KPI «Departamentos»: registros por PK dentro del ambito (D-4 #3).

    Cuenta `departamento` directamente, incluidos los que no tienen filas de
    inventario, sin filtro de `activo`. Superadmin cuenta el total global y los
    homonimos de instituciones distintas por separado (cada PK una vez).
    Enmienda §10: el Bodeguero cuenta los departamentos de su sede (D-8) y el
    Solicitante recibe `fijo=1` (su propio departamento, D-10), sin consultar.
    """
    if fijo is not None:
        return fijo
    consulta = select(func.count(Departamento.departamento_id))
    consulta = ambito_service.filtrar_por_institucion(
        consulta, Departamento.institucion_id, institucion_id
    )
    if sede_id is not None:
        consulta = consulta.where(Departamento.sede_id == sede_id)
    return db.execute(consulta).scalar_one()


def _listar_alertas(
    db: Session, institucion_id: str | None, sede_id: int | None = None
) -> list[AlertaStockRespuesta]:
    """Log de alertas: una fila por stock de sede critico segun D-1 (AC-11).

    Feature 011 (spec D-6/AC-11): una sola consulta cruza
    `stock_sede → producto + sede + institucion`; la alerta se evalua y se atribuye
    **por sede**, no por inventario departamental. El predicado `es_stock_critico`
    decide por **fila** en Python, para que KPI y listado compartan exactamente la
    misma regla; la proyeccion ya trae `stock_minimo` de cada producto.

    Feature 014 (AC-10): quedan fuera del log -y por tanto de `total_alertas`,
    que es `len(alertas)`- los productos retirados y los productos cuya
    categoria esta retirada. El resto de KPI conserva su formula.

    Enmienda §10 (D-8/D-9): `sede_id` acota la proyeccion a la sede del
    Bodeguero o a la de departamento del Solicitante, siempre en interseccion
    con la institucion.
    """
    consulta = (
        select(
            StockSede.sede_id,
            Sede.nombre.label("sede_nombre"),
            StockSede.producto_id,
            Producto.nombre.label("producto_nombre"),
            StockSede.stock_actual,
            Producto.stock_minimo,
            StockSede.institucion_id,
            Institucion.nombre.label("institucion_nombre"),
        )
        .join(Producto, StockSede.producto_id == Producto.producto_id)
        .join(Categoria, Producto.categoria_id == Categoria.categoria_id)
        .join(Sede, StockSede.sede_id == Sede.sede_id)
        .outerjoin(
            Institucion, StockSede.institucion_id == Institucion.institucion_id
        )
        .where(Producto.activo.is_(True), Categoria.activo.is_(True))
        .order_by(StockSede.stock_sede_id)
    )
    consulta = ambito_service.filtrar_por_institucion(
        consulta, StockSede.institucion_id, institucion_id
    )
    if sede_id is not None:
        consulta = consulta.where(StockSede.sede_id == sede_id)

    return [
        AlertaStockRespuesta(**fila)
        for fila in db.execute(consulta).mappings()
        if es_stock_critico(fila["stock_actual"], fila["stock_minimo"])
    ]


def _actividad_movimientos():
    """Select unico de la actividad reciente (Feature 026).

    Todo movimiento enlaza `stock_sede_id -> stock_sede -> producto + sede`, con
    la institucion de la fila de saldo. Ya no existe la poblacion legada por
    `inventario_id` ni campos departamentales.
    """
    return (
        select(
            MovimientoInventario.movimiento_id,
            MovimientoInventario.tipo_movimiento,
            MovimientoInventario.cantidad,
            MovimientoInventario.fecha_movimiento,
            StockSede.producto_id,
            Producto.nombre.label("producto_nombre"),
            Sede.sede_id.label("sede_id"),
            Sede.nombre.label("sede_nombre"),
            StockSede.institucion_id,
            Institucion.nombre.label("institucion_nombre"),
        )
        .join(
            StockSede,
            MovimientoInventario.stock_sede_id == StockSede.stock_sede_id,
        )
        .join(Producto, StockSede.producto_id == Producto.producto_id)
        .join(Sede, StockSede.sede_id == Sede.sede_id)
        .outerjoin(
            Institucion, StockSede.institucion_id == Institucion.institucion_id
        )
    )


def _listar_actividad(
    db: Session, institucion_id: str | None, sede_id: int | None = None
) -> list[MovimientoDashboardRespuesta]:
    """Actividad reciente: ultimos `LIMITE_ACTIVIDAD` movimientos (D-5).

    Feature 026: una sola consulta sobre `MovimientoInventario` unida a
    `StockSede`, `Producto`, `Sede` e `Institucion`. Se ordena
    `fecha_movimiento DESC, movimiento_id DESC` (desempate determinista ante
    fechas iguales) y se limita a `LIMITE_ACTIVIDAD`. Cada fila lleva la
    atribucion institucional de su saldo. Enmienda §10 (D-11): `sede_id` acota
    la actividad a los movimientos cuyo saldo pertenece a esa sede. Solo se
    invoca para roles autorizados; el Solicitante no dispara esta consulta.
    """
    actividad = _actividad_movimientos().subquery("actividad")
    consulta = select(actividad)
    consulta = ambito_service.filtrar_por_institucion(
        consulta, actividad.c.institucion_id, institucion_id
    )
    if sede_id is not None:
        consulta = consulta.where(actividad.c.sede_id == sede_id)
    consulta = consulta.order_by(
        actividad.c.fecha_movimiento.desc(),
        actividad.c.movimiento_id.desc(),
    ).limit(LIMITE_ACTIVIDAD)

    return [
        MovimientoDashboardRespuesta(**fila)
        for fila in db.execute(consulta).mappings()
    ]


def _es_postgres(db: Session) -> bool:
    """`True` si la sesion corre sobre PostgreSQL (namespaces reales)."""
    return db.get_bind().dialect.name == "postgresql"


def _dashboard_global(
    db: Session, identidad: IdentidadAutenticada | None, tenants: list
) -> DashboardAnaliticoRespuesta:
    """Consolida el dashboard del Superadmin sobre TODOS los tenants (D-9/AC-14).

    Recorre los tenants registrados en control **dentro de una unica transaccion
    de lectura** (`global_service.lectura_global`, `REPEATABLE READ`) y reutiliza
    las mismas reglas por tenant (`_listar_alertas`, `_sumar_unidades_en_stock`,
    `_contar_tickets_activos`, `_contar_departamentos`, `_listar_actividad`), de
    modo que los KPI son la suma de cada tenant y cada fila conserva su
    atribucion institucional (`institucion_id`/`institucion_nombre`).

    La actividad se acota por tenant y luego se reordena globalmente
    (`fecha DESC, movimiento_id DESC`) y se limita a `LIMITE_ACTIVIDAD`, para
    respetar el contrato de 10 filas mas recientes del agregado (un movimiento
    del top-10 global siempre pertenece al top-10 de su tenant).

    Un tenant no versionado o inaccesible levanta `ErrorLecturaGlobal`, que se
    normaliza a **503** revirtiendo la transaccion: nunca se entrega un agregado
    parcial (AC-12/AC-14). No agrega escrituras de negocio al Superadmin.
    """
    total_unidades = 0
    total_tickets = 0
    total_departamentos = 0
    alertas: list[AlertaStockRespuesta] = []
    actividad: list[MovimientoDashboardRespuesta] = []
    puede_ver_actividad = not _es_solicitante(identidad)

    try:
        with global_service.lectura_global(db) as lector:
            for tenant in tenants:
                with lector.sesion(tenant) as sesion:
                    alertas.extend(
                        _listar_alertas(sesion, tenant.institucion_id)
                    )
                    total_unidades += _sumar_unidades_en_stock(
                        sesion, tenant.institucion_id
                    )
                    total_tickets += _contar_tickets_activos(
                        sesion, identidad, tenant.institucion_id
                    )
                    total_departamentos += _contar_departamentos(
                        sesion, tenant.institucion_id
                    )
                    if puede_ver_actividad:
                        actividad.extend(
                            _listar_actividad(sesion, tenant.institucion_id)
                        )
    except global_service.ErrorLecturaGlobal as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "No fue posible completar la lectura global: una institucion requerida "
                "no esta disponible o no esta en la version objetivo."
            ),
        ) from exc

    if puede_ver_actividad:
        actividad = sorted(
            actividad,
            key=lambda movimiento: (
                movimiento.fecha_movimiento,
                movimiento.movimiento_id,
            ),
            reverse=True,
        )[:LIMITE_ACTIVIDAD]

    return DashboardAnaliticoRespuesta(
        kpi=DashboardKpiRespuesta(
            unidades_en_stock=total_unidades,
            tickets_activos=total_tickets,
            total_departamentos=total_departamentos,
            total_alertas=len(alertas),
        ),
        alertas=alertas,
        actividad_disponible=puede_ver_actividad,
        actividad_movimientos=actividad,
    )


def obtener_dashboard_analitico(
    db: Session, identidad: IdentidadAutenticada | None = None
) -> DashboardAnaliticoRespuesta:
    """DTO consolidado de `GET /api/v1/dashboard/` (plan §1, AC-1..AC-12).

    Resuelve el ambito una sola vez (`alcance_institucional`; **403** si un rol
    limitado no es resoluble) y, despues, el alcance por rol de la enmienda §10
    (`_resolver_alcance_por_rol`): el Bodeguero se acota a su sede en los cinco
    bloques y el Solicitante a su departamento para tickets y a la sede de ese
    departamento para stock y alertas. El Administrador conserva la institucion.

    La actividad se consulta solo para los roles autorizados: el Solicitante
    recibe `actividad_disponible=False` y lista vacia **sin** consultar
    movimientos ni ampliar su permiso denegado sobre
    `GET /inventario/movimientos`. Un Bodeguero sin sede recibe el DTO vacio
    (**200**) sin consultar stock, tickets ni departamentos.

    Feature 010 (D-9/AC-14): el Superadmin global sobre PostgreSQL agrega sobre
    los tenants registrados en una sola transaccion de lectura; si no hay tenants
    registrados (instalacion limpia) o el motor es SQLite, opera sobre la sesion
    recibida, preservando el contrato previo.
    """
    institucion_id = ambito_service.alcance_institucional(db, identidad)

    if institucion_id is None and _es_postgres(db):
        tenants = global_service.tenants_registrados(db)
        if tenants:
            return _dashboard_global(db, identidad, tenants)

    alcance = _resolver_alcance_por_rol(db, identidad)
    if alcance.sin_datos:
        return _dashboard_vacio()

    alertas = _listar_alertas(db, institucion_id, sede_id=alcance.sede_id)
    kpi = DashboardKpiRespuesta(
        unidades_en_stock=_sumar_unidades_en_stock(
            db, institucion_id, sede_id=alcance.sede_id
        ),
        tickets_activos=_contar_tickets_activos(
            db,
            identidad,
            institucion_id,
            sede_id=alcance.sede_id,
            departamento_id=alcance.departamento_id,
        ),
        total_departamentos=_contar_departamentos(
            db,
            institucion_id,
            sede_id=alcance.sede_id,
            fijo=alcance.departamentos_fijos,
        ),
        total_alertas=len(alertas),
    )

    puede_ver_actividad = not _es_solicitante(identidad)
    actividad_movimientos = (
        _listar_actividad(db, institucion_id, sede_id=alcance.sede_id)
        if puede_ver_actividad
        else []
    )

    return DashboardAnaliticoRespuesta(
        kpi=kpi,
        alertas=alertas,
        actividad_disponible=puede_ver_actividad,
        actividad_movimientos=actividad_movimientos,
    )
