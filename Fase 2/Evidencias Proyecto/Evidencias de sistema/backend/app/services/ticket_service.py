from dataclasses import dataclass
from datetime import datetime
from typing import List, Literal, Optional

from fastapi import HTTPException, status
from sqlalchemy import and_, case, delete, false, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.models import (
    Categoria,
    Departamento,
    DetalleTicket,
    EstadoTicket,
    HistorialTransicionTicket,
    MovimientoInventario,
    OrdenCompra,
    OrdenCompraTicket,
    Prioridad,
    Producto,
    Rol,
    StockSede,
    Ticket,
    Usuario,
)
from app.core import permisos
from app.core.capacidades import CapacidadesAccion
from app.schemas.ticket_schema import (
    AsignacionTicketRespuesta,
    CadenaProductoTicketRespuesta,
    CatalogosTicketRespuesta,
    EstadoTicketRespuesta,
    GestorProcesoRespuesta,
    HistorialTransicionRespuesta,
    PrioridadRespuesta,
    ProductoCatalogoRespuesta,
    SolicitanteRespuesta,
    TicketCrear,
    TicketDetalleRespuesta,
    TicketRetiro,
    TicketEditar,
    TicketRespuesta,
)
from app.services import (
    ambito_service,
    compra_service,
    evento_service,
    notificacion_service,
)
from app.services.auth_service import IdentidadAutenticada
from app.services.inventario_service import (
    TIPO_ENTRADA,
    TIPO_SALIDA,
    es_stock_critico,
    sede_del_alcance_por_rol,
)
from app.services.ticket_proceso import (
    MOTIVO_APROBACION,
    MOTIVO_CONFIRMACION_ENTREGA,
    derivar_etiqueta,
    rango_estado_orden,
)

#: Nombres canonicos de los estados que gobiernan el despacho y el ciclo de
#: vida. Se buscan por nombre (case-insensitive) y nunca por id fijo (D-1,
#: plan §3.2). `Cerrado` y `Anulado` son los dos terminales de la 013,
#: resueltos por nombre canonico y nunca por su posicion en el catalogo
#: (spec D-4, enmienda AC-26).
NOMBRE_ESTADO_EN_CURSO = "encurso"
NOMBRE_ESTADO_CERRADO = "cerrado"
NOMBRE_ESTADO_ANULADO = "anulado"
#: `EnRevision` es el unico estado inicial y el unico estado editable del flujo
#: vigente (enmienda 26/Nov/2026, D-27/D-28). `Pendiente` deja de existir.
NOMBRE_ESTADO_EN_REVISION = "enrevision"

#: Longitud maxima del motivo de anulacion/rechazo (D-6): la escala del
#: `VARCHAR(500)` del historial y de `ticket.descripcion`. Se valida en el
#: servicio, nunca en Pydantic (plan decision 3), para no adelantar el 422 al
#: 404/409 del orden AC-7.
LONGITUD_MAXIMA_MOTIVO = 500

#: Motivos de diagnostico de la senal de tiempo real de las mutaciones de
#: pedidos (Feature 028, spec §6.1). El sobre los valida contra el conjunto
#: cerrado de `app.core.eventos.MOTIVOS`; se fijan aqui para no repetir
#: literales dentro de cada mutacion. El retiro usa `retiro` y la anulacion
#: administrativa que devuelve stock mantiene `anulacion` (Anexo A, filas 4 y 7).
MOTIVO_EVENTO_ALTA = "alta"
MOTIVO_EVENTO_EDICION = "edicion"
MOTIVO_EVENTO_APROBACION = "aprobacion"
MOTIVO_EVENTO_RETIRO = "retiro"
MOTIVO_EVENTO_CONFIRMACION_ENTREGA = "confirmacion_entrega"
MOTIVO_EVENTO_ANULACION = "anulacion"
MOTIVO_EVENTO_RECHAZO = "rechazo"
MOTIVO_EVENTO_CAMBIO_ESTADO = "cambio_estado"

#: Observacion literal de auditoria de cada salida de retiro (D-29/AC-57). El
#: formato solo lleva ids enteros y etiquetas fijas, por lo que cabe en el
#: `VARCHAR(250)` de `movimiento_inventario.observacion`.
PLANTILLA_OBSERVACION_RETIRO = (
    "Salida por retiro del ticket #{ticket_id}; "
    "detalle_id={detalle_ticket_id}; "
    "producto_id={producto_id}"
)

#: Observacion literal de cada entrada de devolucion de la anulacion del retiro
#: (D-32/AC-58). Igual que la salida, solo lleva ids enteros y etiquetas fijas.
PLANTILLA_OBSERVACION_DEVOLUCION = (
    "Devolución por anulación del retiro del ticket #{ticket_id}; "
    "detalle_id={detalle_ticket_id}; "
    "producto_id={producto_id}"
)

#: Rol cuya propiedad se resuelve por `ticket.usuario_id` y no por institucion.
_SOLICITANTE = permisos.RolConocido.SOLICITANTE.value
_ROL_BODEGUERO = permisos.RolConocido.BODEGUERO.value

#: Feature 016 (D-6/§6): valores cerrados de `accion_pendiente`. `esperar_stock`
#: es un estado neutro, no una accion que mute el pedido.
ACCION_APROBAR = "aprobar"
ACCION_RETIRAR = "retirar"
ACCION_ESPERAR_STOCK = "esperar_stock"
ACCION_CONFIRMAR_ENTREGA = "confirmar_entrega"
ACCIONES_VALIDAS = frozenset(
    {
        ACCION_APROBAR,
        ACCION_RETIRAR,
        ACCION_ESPERAR_STOCK,
        ACCION_CONFIRMAR_ENTREGA,
    }
)

#: Feature 021 (D-7): estados terminales del pedido. Su cadena queda con
#: `faltante = 0`; el resto se calcula con la simulacion parcial de stock.
_ESTADOS_TERMINALES = {"Cerrado", "Anulado"}
#: Estados de OC que suman al `comprado` de la cadena (incluye lo recibido).
_ESTADOS_ORDEN_COMPRADO = {"Emitida", "Facturada", "Recibida"}
#: Estado de OC cuyas unidades ya llegaron fisicamente (`recibido`).
_ESTADO_ORDEN_RECIBIDA = "Recibida"

#: Feature 013 (ampliacion §9.8): roles cuyo ultimo actor se expone en el read
#: model de proceso (D-23). Se comparan en minusculas porque el rol vigente se
#: resuelve por nombre y el catalogo no impone capitalizacion.
_ROL_GESTOR_BODEGUERO = "Bodeguero"
_ROL_GESTOR_ADMINISTRADOR = "Administrador"
#: Rol que puede anular administrativamente un retiro (D-33/AC-58). La matriz
#: concede `/anulacion` al Solicitante dueño, pero la rama `Cerrado` es
#: exclusiva del Administrador y el servicio la comprueba por nombre de rol.
_ROL_ADMINISTRADOR = "Administrador"
_ROLES_GESTORES = {
    _ROL_GESTOR_BODEGUERO.casefold(),
    _ROL_GESTOR_ADMINISTRADOR.casefold(),
}

#: Nombre canonico de la OC activa segun su rango de avance (AC-38). La salida
#: no depende del casing del catalogo de OC ni del orden de las filas.
_NOMBRE_ESTADO_ORDEN_POR_RANGO = {1: "Emitida", 2: "Facturada", 3: "Recibida"}


def _es_solicitante(identidad: IdentidadAutenticada | None) -> bool:
    """`True` solo para el rol `Solicitante` (un rol ausente/desconocido no)."""
    return permisos.nombre_rol_de(identidad) == _SOLICITANTE


def _es_bodeguero(identidad: IdentidadAutenticada | None) -> bool:
    """`True` solo para el rol `Bodeguero` (un rol ausente/desconocido no).

    El alcance de sede se activa con el literal exacto de la matriz: `Admin` no
    es alias y ningun otro rol hereda la rama (D-19/D-20).
    """
    return permisos.nombre_rol_de(identidad) == _ROL_BODEGUERO


#: Detalle unico del 404 de ticket (spec D-8): oculta por igual el inexistente
#: y el ajeno al alcance del rol. Es el mismo literal que esperan las pruebas
#: de la 013 y que `global_service.leer_global_unico` devuelve al no resolver
#: el recurso en ningun tenant.
DETALLE_TICKET_NO_ENCONTRADO = "Ticket no encontrado"


def _ticket_no_encontrado() -> HTTPException:
    """404 unico de ticket: oculta por igual el inexistente y el ajeno (D-5)."""
    return HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=DETALLE_TICKET_NO_ENCONTRADO,
    )


def _institucion_de_usuario(db: Session, usuario: Usuario | None) -> str | None:
    """Institucion de un usuario via `departamento_id -> departamento`, o `None`.

    Delegado a `ambito_service` (Feature 008): la resolucion del ambito vive en
    un solo sitio y no se duplica aqui.
    """
    return ambito_service.institucion_de_usuario(db, usuario)


def _institucion_de_ticket(db: Session, ticket: Ticket) -> str | None:
    """Institucion del solicitante de un ticket (su `usuario_id`)."""
    return ambito_service.institucion_de_ticket(db, ticket)


def _institucion_efectiva(
    db: Session, identidad: IdentidadAutenticada | None
) -> str | None:
    """Institucion efectiva del actor para operar tickets; `None` si es global.

    Con `identidad` presente y rol limitado resuelve su institucion (403 si no
    es resoluble, `alcance_institucional`); con Superadmin devuelve `None`. La
    `identidad` ausente (llamada directa al servicio en pruebas) no restringe,
    preservando el contrato previo.
    """
    if identidad is None:
        return None
    return ambito_service.alcance_institucional(db, identidad)


def _acotar_consulta_tickets(
    db: Session,
    consulta,
    identidad: IdentidadAutenticada | None,
    *,
    institucion_id: str | None = None,
):
    """Aplica el alcance de lectura a la consulta de tickets (D-3, AC-6, AC-8).

    Enmienda 03/Dic/2026 (D-19…D-26, AC-35…AC-50): Superadmin no se filtra; el
    **Solicitante** se acota al departamento **actual del autor** (`join` a
    `usuario` + `Usuario.departamento_id`), no a sus propios `usuario_id`; el
    **Bodeguero** se acota a `Ticket.sede_id == usuario.sede_id` dentro de su
    institucion; el **Administrador** conserva todos los tickets de su
    institucion (via join a `usuario -> departamento`), cualesquiera sean la
    sede y el `sede_id` nulo. Una institucion no resoluble responde 403
    (`ambito_service.alcance_institucional`).

    El fail-closed es una guardia interna: sin `usuario.sede_id` (Bodeguero) o
    sin `departamento_id` (Solicitante) devuelve un predicado imposible, nunca
    `IS NULL` ni un fallback institucional. En el Solicitante la operacion ya
    responde 403 antes por `_institucion_para_acciones`; en el Bodeguero la
    lista y el badge quedan vacios con institucion resoluble.

    `institucion_id` permite reutilizar la resolucion que el listado ya hizo una
    sola vez para la matriz de `accion_pendiente` (Feature 016, T10), sin una
    segunda consulta fija. La sede y el departamento salen siempre de la
    identidad autenticada; no se aceptan como parametro del cliente.
    """
    if identidad is None or ambito_service.es_alcance_global(identidad):
        return consulta
    if _es_solicitante(identidad):
        departamento_id = identidad.usuario.departamento_id
        if departamento_id is None:
            # Guardia interna fail-closed (D-31): la operacion ya responde 403 en
            # `_institucion_para_acciones`; aqui nunca se construye un `IS NULL`.
            return consulta.where(false())
        return consulta.join(
            Usuario, Ticket.usuario_id == Usuario.usuario_id
        ).where(Usuario.departamento_id == departamento_id)
    if _es_bodeguero(identidad):
        # La institucion se resuelve antes de la sede para conservar el 403 de
        # D-4 cuando no es resoluble; con institucion y sin sede, conjunto vacio.
        if institucion_id is None:
            institucion_id = ambito_service.alcance_institucional(db, identidad)
        sede_id = identidad.usuario.sede_id
        if sede_id is None:
            return consulta.where(false())
        return (
            consulta.join(Usuario, Ticket.usuario_id == Usuario.usuario_id)
            .join(Departamento, Usuario.departamento_id == Departamento.departamento_id)
            .where(Departamento.institucion_id == institucion_id)
            .where(Ticket.sede_id == sede_id)
        )
    if institucion_id is None:
        institucion_id = ambito_service.alcance_institucional(db, identidad)
    return (
        consulta.join(Usuario, Ticket.usuario_id == Usuario.usuario_id)
        .join(Departamento, Usuario.departamento_id == Departamento.departamento_id)
        .where(Departamento.institucion_id == institucion_id)
    )


def _verificar_alcance_de_ticket(
    db: Session,
    ticket: Ticket,
    identidad: IdentidadAutenticada | None,
    modo: Literal["lectura", "escritura"] = "escritura",
) -> None:
    """Comprueba que el ticket este dentro del alcance del rol antes de operar.

    Se invoca despues de resolver la existencia del ticket: un ticket de otra
    institucion, de otra sede para el Bodeguero o ajeno al Solicitante responde
    **404** igual que uno inexistente, sin revelar su existencia (D-5, AC-6). Si
    la institucion de un rol limitado no se resuelve, `alcance_institucional`
    responde 403 (D-4). Superadmin no se restringe.

    Enmienda 03/Dic/2026 (D-19/D-22/D-26/D-27/D-31): `modo` es explicito y
    **escritura por defecto**, de modo que solo detalle e historial amplian la
    lectura del Solicitante y una llamada nueva no lo hace por accidente.

    * Bodeguero: sin `usuario.sede_id` -> **404**; con sede e institucion no
      resoluble -> **403**; ticket de otra institucion -> **404**; `ticket.sede_id`
      nulo o distinto de su sede -> **404**.
    * Solicitante: sin institucion resoluble -> **403** antes de la propiedad,
      del estado y de cualquier mutacion (D-31). En `lectura` el ticket se
      permite si el departamento actual del autor coincide con el del lector
      (colega de departamento -> 200); autor sin departamento u otro
      departamento -> **404**. En `escritura` solo el dueño conserva acceso; un
      ticket de un colega -> **404** sin mutar.
    * Administrador: conserva su institucion; el modo es inerte.
    """
    if identidad is None or ambito_service.es_alcance_global(identidad):
        return
    if _es_solicitante(identidad):
        # D-31/D-4: el 403 de un Solicitante sin institucion resoluble precede a
        # la propiedad, al estado y a cualquier mutacion. `alcance_institucional`
        # es la fuente unica del detalle que comparten lista, badge, catalogo,
        # detalle y historial; ademas evita un commit seguido de 403.
        ambito_service.alcance_institucional(db, identidad)
        if modo == "lectura":
            autor = db.get(Usuario, ticket.usuario_id)
            if autor is None or autor.departamento_id is None:
                raise _ticket_no_encontrado()
            if autor.departamento_id != identidad.usuario.departamento_id:
                raise _ticket_no_encontrado()
            return
        if ticket.usuario_id != identidad.usuario.usuario_id:
            raise _ticket_no_encontrado()
        return
    if _es_bodeguero(identidad):
        # D-20: la sede operativa es `usuario.sede_id`; su ausencia es
        # fail-closed (404) y nunca coincide con un ticket sin sede.
        if identidad.usuario.sede_id is None:
            raise _ticket_no_encontrado()
        institucion_id = ambito_service.alcance_institucional(db, identidad)
        if _institucion_de_ticket(db, ticket) != institucion_id:
            raise _ticket_no_encontrado()
        if ticket.sede_id is None or ticket.sede_id != identidad.usuario.sede_id:
            raise _ticket_no_encontrado()
        return
    institucion_id = ambito_service.alcance_institucional(db, identidad)
    if _institucion_de_ticket(db, ticket) != institucion_id:
        raise _ticket_no_encontrado()


def _acotar_consulta_solicitantes(
    db: Session, consulta, identidad: IdentidadAutenticada | None
):
    """Aplica el alcance al catalogo de solicitantes de `GET /tickets/catalogos`.

    Enmienda 03/Dic/2026 (D-28/AC-48): el **Solicitante** recibe a todos los
    usuarios de su departamento, cualquiera sea su rol, no solo su identidad;
    Administrador y Bodeguero conservan el catalogo institucional; Superadmin,
    a todos (D-3, AC-9). Sin departamento, la guardia interna devuelve vacio
    -nunca un `IS NULL`- y el endpoint ya respondio **403** antes por
    `_institucion_efectiva` (D-31).
    """
    if identidad is None or ambito_service.es_alcance_global(identidad):
        return consulta
    if _es_solicitante(identidad):
        departamento_id = identidad.usuario.departamento_id
        if departamento_id is None:
            # Guardia interna fail-closed (D-31): el endpoint ya responde 403 en
            # `_institucion_efectiva`; aqui nunca se construye un `IS NULL`.
            return consulta.where(false())
        return consulta.where(Usuario.departamento_id == departamento_id)
    institucion_id = ambito_service.alcance_institucional(db, identidad)
    return consulta.where(Departamento.institucion_id == institucion_id)


def obtener_catalogos(
    db: Session, identidad: IdentidadAutenticada | None = None
) -> CatalogosTicketRespuesta:
    """Read model de los cuatro catalogos que necesita el modal de alta.

    Cada lista se arma con la tecnica que le corresponde y no con una sola
    consulta para todo: los cuatro conjuntos no comparten clave y un `UNION`
    obligaria a castear filas de 3 columnas a 5.

    `es_critico` sale de `es_stock_critico()`, la MISMA funcion que aplica
    `GET /inventario/existencias`. Importar una funcion pura de otro service no
    duplica logica de negocio ni cruza features (esta es la capa de servicios):
    si la regla del stock critico cambia, cambia en un solo sitio.

    Feature 008 (D-1/AC-6): el catalogo deja de ser global. Un rol limitado solo
    recibe los productos de su institucion y su `stock_total` suma unicamente las
    existencias de las sedes de esa misma institucion; el stock de otra
    institucion no influye. Superadmin (alcance global) ve el catalogo completo,
    cada producto atribuido con su `institucion_id` (AC-8).

    Feature 011 (spec D-2/D-6, M2): el agregado sale **exclusivamente** de
    `StockSede` (nunca del `inventario` departamental legado). `stock_total` es la
    suma de los saldos de las sedes del tenant y `es_critico` se evalua **por
    sede** -coherente con `/inventario/existencias`-: un producto es critico si
    alguna sede esta en o bajo el minimo.
    """
    institucion_id = _institucion_efectiva(db, identidad)

    prioridades = db.execute(
        select(Prioridad).order_by(Prioridad.prioridad_id)
    ).scalars().all()
    estados = db.execute(
        select(EstadoTicket).order_by(EstadoTicket.estado_id)
    ).scalars().all()

    # Read model de producto + categoria + stock agregado por sede. El `group_by`
    # lista TODAS las columnas del `SELECT` porque PostgreSQL 16 lo exige y SQLite
    # es mas laxo: un `group_by` incompleto passaria la suite en memoria y
    # reventaria en el contenedor.
    #
    # `outerjoin` + `coalesce`: un producto sin filas en `stock_sede` tiene que
    # salir en 0 y no en `None`, porque `stock_total` es `NOT NULL` en el DTO.
    # `sedes_criticas`/`sedes_total` soportan la criticidad por sede (D-6): la
    # marca sale de la sede, no del promedio institucional.
    condicion_stock = StockSede.producto_id == Producto.producto_id
    if institucion_id is not None:
        # El `outerjoin` de stock solo acepta existencias de la institucion del
        # actor; el stock ajeno no entra al agregado.
        condicion_stock = and_(
            condicion_stock, StockSede.institucion_id == institucion_id
        )

    consulta_productos = (
        select(
            Producto.producto_id,
            Producto.nombre,
            Producto.unidad_medida,
            Producto.stock_minimo,
            Producto.institucion_id,
            Categoria.nombre_cat.label("categoria_nombre"),
            func.coalesce(func.sum(StockSede.stock_actual), 0).label("stock_total"),
            func.count(StockSede.stock_sede_id).label("sedes_total"),
            func.coalesce(
                func.sum(
                    case(
                        (StockSede.stock_actual <= Producto.stock_minimo, 1),
                        else_=0,
                    )
                ),
                0,
            ).label("sedes_criticas"),
        )
        .join(Categoria, Producto.categoria_id == Categoria.categoria_id)
        .outerjoin(StockSede, condicion_stock)
        .group_by(
            Producto.producto_id,
            Producto.nombre,
            Producto.unidad_medida,
            Producto.stock_minimo,
            Producto.institucion_id,
            Categoria.nombre_cat,
        )
        .order_by(Producto.nombre, Producto.producto_id)
    )
    if institucion_id is not None:
        # El catalogo es institucional: un rol limitado no ve el producto ajeno.
        consulta_productos = consulta_productos.where(
            Producto.institucion_id == institucion_id
        )
    # Feature 014 (AC-4): el selector de alta solo ofrece disponibilidad
    # operativa (`producto.activo AND categoria.activo`), igual que existencias y
    # listados de catalogo.
    consulta_productos = consulta_productos.where(
        Producto.activo.is_(True), Categoria.activo.is_(True)
    )

    consulta_solicitantes = (
        select(
            Usuario.usuario_id,
            Usuario.nombre,
            Usuario.apellido,
            Usuario.correo,
            Departamento.nombre_dep.label("departamento_nombre"),
        )
        .join(Departamento, Usuario.departamento_id == Departamento.departamento_id)
        .order_by(Usuario.apellido, Usuario.nombre, Usuario.usuario_id)
    )
    # El catalogo de solicitantes se acota por rol (D-3, AC-9).
    consulta_solicitantes = _acotar_consulta_solicitantes(
        db, consulta_solicitantes, identidad
    )

    return CatalogosTicketRespuesta(
        prioridades=[PrioridadRespuesta.model_validate(p) for p in prioridades],
        estados=[EstadoTicketRespuesta.model_validate(e) for e in estados],
        productos=[
            ProductoCatalogoRespuesta(
                producto_id=fila.producto_id,
                nombre=fila.nombre,
                unidad_medida=fila.unidad_medida,
                categoria_nombre=fila.categoria_nombre,
                stock_total=fila.stock_total,
                # Criticidad por sede (D-6): alguna sede en o bajo el minimo. Un
                # producto sin ninguna sede conserva la semantica de "sin
                # existencia" (`0 <= stock_minimo`) del catalogo.
                es_critico=(
                    fila.sedes_criticas > 0
                    if fila.sedes_total > 0
                    else es_stock_critico(0, fila.stock_minimo)
                ),
                institucion_id=fila.institucion_id,
            )
            for fila in db.execute(consulta_productos).all()
        ],
        solicitantes=[
            SolicitanteRespuesta.model_validate(fila)
            for fila in db.execute(consulta_solicitantes).mappings().all()
        ],
    )


@dataclass(frozen=True)
class _ProcesoTicket:
    """Read model derivado del proceso de un pedido (spec §9.8, D-21/D-23).

    Lo calcula `_cargar_proceso_tickets` una sola vez por lectura y lo consumen
    el listado (en lote) y el detalle. No es un estado canonico ni se persiste.
    """

    etiqueta_proceso: str
    explicacion_proceso: str
    estado_orden_cobertura: Optional[str]
    stock_disponible: bool
    entrega_confirmada: bool
    gestionado_por_bodeguero: Optional[GestorProcesoRespuesta]
    gestionado_por_administrador: Optional[GestorProcesoRespuesta]
    #: Fila `Cerrado -> Cerrado` de la confirmacion (solo la expone el detalle).
    entrega_confirmada_en: Optional[datetime] = None
    entrega_confirmada_por_nombre: Optional[str] = None
    entrega_confirmada_por_apellido: Optional[str] = None


def _nombre_estado_de_ticket(ticket: Ticket) -> Optional[str]:
    """Nombre canonico del estado del ticket, o `None` si no se resuelve."""
    estado = getattr(ticket, "estado", None)
    return estado.nombre if estado is not None else None


def _ticket_participa_en_simulacion(ticket: Ticket) -> bool:
    """Solo los `EnCurso` con sede entran en la simulacion de la 020 (D-17)."""
    if ticket.sede_id is None:
        return False
    nombre = _nombre_estado_de_ticket(ticket)
    return (nombre or "").strip().casefold() == NOMBRE_ESTADO_EN_CURSO


def _cargar_stock_disponible_por_ticket(
    db: Session, tickets: List[Ticket]
) -> dict[int, bool]:
    """`stock_disponible` con **una** simulacion por sede distinta (D-17).

    `compra_service.calcular_cobertura_tickets` ya devuelve `{ticket_id: bool}`
    para todos los `EnCurso` de una sede; se invoca una sola vez por sede y el
    resto de pedidos queda en `False` sin consultar.
    """
    stock = {ticket.ticket_id: False for ticket in tickets}
    por_sede: dict[int, List[Ticket]] = {}
    for ticket in tickets:
        if _ticket_participa_en_simulacion(ticket):
            por_sede.setdefault(ticket.sede_id, []).append(ticket)
    for sede_id, tickets_sede in por_sede.items():
        cobertura = compra_service.calcular_cobertura_tickets(db, sede_id)
        for ticket in tickets_sede:
            stock[ticket.ticket_id] = cobertura.get(ticket.ticket_id, False)
    return stock


def _cargar_estado_orden_cobertura_por_ticket(
    db: Session, ticket_ids: List[int]
) -> dict[int, str]:
    """OC activa mas avanzada que cubre cada pedido, en **una** consulta (AC-38).

    `Cancelada` y `Borrador` no cuentan y un plan sin `cantidad_asignada > 0`
    tampoco; el resultado se normaliza al nombre canonico del rango para que no
    dependa del casing del catalogo ni del orden de las filas.
    """
    if not ticket_ids:
        return {}
    filas = db.execute(
        select(OrdenCompraTicket.ticket_id, OrdenCompra.estado)
        .join(
            OrdenCompra,
            OrdenCompra.orden_compra_id == OrdenCompraTicket.orden_compra_id,
        )
        .where(OrdenCompraTicket.ticket_id.in_(ticket_ids))
        .where(OrdenCompraTicket.cantidad_asignada > 0)
    ).all()
    rangos: dict[int, int] = {}
    for ticket_id, estado in filas:
        rango = rango_estado_orden(estado)
        if rango > rangos.get(ticket_id, 0):
            rangos[ticket_id] = rango
    return {
        ticket_id: _NOMBRE_ESTADO_ORDEN_POR_RANGO[rango]
        for ticket_id, rango in rangos.items()
        if rango > 0
    }


def _estado_orden_cobertura_de_asignaciones(asignaciones) -> Optional[str]:
    """OC activa mas avanzada entre las asignaciones ya cargadas (AC-38).

    El detalle ya carga todas las OC del pedido (`asignaciones_db`, incluidas
    las canceladas), de modo que deriva la cobertura sin una consulta extra.
    """
    rango = 0
    for fila in asignaciones:
        if fila.orden is None or fila.cantidad_asignada <= 0:
            continue
        rango = max(rango, rango_estado_orden(fila.orden.estado))
    return _NOMBRE_ESTADO_ORDEN_POR_RANGO.get(rango)


def _cargar_confirmaciones_por_ticket(
    db: Session, ticket_ids: List[int]
) -> dict[int, dict]:
    """Fila `Cerrado -> Cerrado` con el motivo canonico, por pedido (D-25).

    `Cerrado` se resuelve una vez por nombre (menor id ante duplicados) y la
    consulta junta al actor para exponer la linea «Entregado el … por …».

    Enmienda 26/Nov/2026 (D-34/AC-61): la confirmacion es un evento **mientras
    el pedido sigue en `Cerrado`**. Una anulacion administrativa posterior deja
    la fila intacta (es inmutable), pero su pedido ya no puede presentarse como
    entregado; por eso la lectura se limita a los tickets cuyo estado vigente
    sigue siendo el `Cerrado` canonico.
    """
    if not ticket_ids:
        return {}
    estados = db.execute(
        select(EstadoTicket).order_by(EstadoTicket.estado_id)
    ).scalars().all()
    cerrado = _resolver_estado_por_nombre(estados, NOMBRE_ESTADO_CERRADO)
    if cerrado is None:
        return {}
    filas = db.execute(
        select(
            HistorialTransicionTicket.ticket_id,
            HistorialTransicionTicket.fecha_transicion,
            Usuario.nombre,
            Usuario.apellido,
        )
        .join(
            Usuario,
            Usuario.usuario_id == HistorialTransicionTicket.usuario_id,
        )
        .join(
            Ticket,
            Ticket.ticket_id == HistorialTransicionTicket.ticket_id,
        )
        .where(HistorialTransicionTicket.ticket_id.in_(ticket_ids))
        .where(Ticket.estado_id == cerrado.estado_id)
        .where(HistorialTransicionTicket.estado_origen_id == cerrado.estado_id)
        .where(HistorialTransicionTicket.estado_destino_id == cerrado.estado_id)
        .where(HistorialTransicionTicket.motivo == MOTIVO_CONFIRMACION_ENTREGA)
        .order_by(
            HistorialTransicionTicket.fecha_transicion.desc(),
            HistorialTransicionTicket.historial_transicion_id.desc(),
        )
    ).all()
    confirmaciones: dict[int, dict] = {}
    for ticket_id, fecha, nombre, apellido in filas:
        confirmaciones.setdefault(
            ticket_id,
            {"fecha": fecha, "nombre": nombre, "apellido": apellido},
        )
    return confirmaciones


def _cargar_gestores_por_ticket(
    db: Session, ticket_ids: List[int]
) -> dict[int, dict]:
    """Ultimo Bodeguero y ultimo Administrador del historial, por pedido (D-23).

    **Una** consulta para todo el conjunto, con el rol **vigente** de `usuario`
    (el historial no persiste el rol del momento). El orden es el del historial
    (`fecha_transicion DESC`, `historial_transicion_id DESC`) y la primera fila
    de cada rol gana; la fila de creacion participa si su actor tiene el rol.
    """
    if not ticket_ids:
        return {}
    filas = db.execute(
        select(
            HistorialTransicionTicket.ticket_id,
            Rol.nombre_rol,
            Usuario.usuario_id,
            Usuario.nombre,
            Usuario.apellido,
        )
        .join(
            Usuario,
            Usuario.usuario_id == HistorialTransicionTicket.usuario_id,
        )
        .join(Rol, Rol.rol_id == Usuario.rol_id)
        .where(HistorialTransicionTicket.ticket_id.in_(ticket_ids))
        .where(
            func.lower(Rol.nombre_rol).in_(
                (
                    _ROL_GESTOR_BODEGUERO.casefold(),
                    _ROL_GESTOR_ADMINISTRADOR.casefold(),
                )
            )
        )
        .order_by(
            HistorialTransicionTicket.fecha_transicion.desc(),
            HistorialTransicionTicket.historial_transicion_id.desc(),
        )
    ).all()
    gestores: dict[int, dict] = {}
    for ticket_id, nombre_rol, usuario_id, nombre, apellido in filas:
        rol = (nombre_rol or "").strip().casefold()
        if rol not in _ROLES_GESTORES:
            continue
        por_rol = gestores.setdefault(ticket_id, {})
        if rol not in por_rol:
            por_rol[rol] = GestorProcesoRespuesta(
                usuario_id=usuario_id, nombre=nombre, apellido=apellido
            )
    return gestores


def _cargar_proceso_tickets(
    db: Session,
    tickets: List[Ticket],
    *,
    coberturas_orden: Optional[dict[int, Optional[str]]] = None,
) -> dict[int, _ProcesoTicket]:
    """Read model de proceso de todo el conjunto, en bloques fijos (plan §9.2).

    Calcula en lote `stock_disponible`, la cobertura de OC, las confirmaciones y
    los gestores; nada se consulta dentro de un bucle por ticket, de modo que el
    numero de consultas no depende de cuantos pedidos haya en la lectura.

    `coberturas_orden` permite al detalle reutilizar sus `asignaciones` ya
    cargadas y evitar la consulta de OC (plan §9.2).
    """
    if not tickets:
        return {}
    ticket_ids = [ticket.ticket_id for ticket in tickets]
    stock = _cargar_stock_disponible_por_ticket(db, tickets)
    coberturas = (
        _cargar_estado_orden_cobertura_por_ticket(db, ticket_ids)
        if coberturas_orden is None
        else coberturas_orden
    )
    confirmaciones = _cargar_confirmaciones_por_ticket(db, ticket_ids)
    gestores = _cargar_gestores_por_ticket(db, ticket_ids)

    proceso: dict[int, _ProcesoTicket] = {}
    for ticket in tickets:
        confirmacion = confirmaciones.get(ticket.ticket_id)
        entrega_confirmada = confirmacion is not None
        etiqueta, explicacion = derivar_etiqueta(
            _nombre_estado_de_ticket(ticket),
            stock_disponible=stock.get(ticket.ticket_id, False),
            estado_orden_cobertura=coberturas.get(ticket.ticket_id),
            entrega_confirmada=entrega_confirmada,
        )
        por_rol = gestores.get(ticket.ticket_id, {})
        proceso[ticket.ticket_id] = _ProcesoTicket(
            etiqueta_proceso=etiqueta,
            explicacion_proceso=explicacion,
            estado_orden_cobertura=coberturas.get(ticket.ticket_id),
            stock_disponible=stock.get(ticket.ticket_id, False),
            entrega_confirmada=entrega_confirmada,
            gestionado_por_bodeguero=por_rol.get(
                _ROL_GESTOR_BODEGUERO.casefold()
            ),
            gestionado_por_administrador=por_rol.get(
                _ROL_GESTOR_ADMINISTRADOR.casefold()
            ),
            entrega_confirmada_en=confirmacion["fecha"] if confirmacion else None,
            entrega_confirmada_por_nombre=(
                confirmacion["nombre"] if confirmacion else None
            ),
            entrega_confirmada_por_apellido=(
                confirmacion["apellido"] if confirmacion else None
            ),
        )
    return proceso


def _institucion_para_acciones(
    db: Session, identidad: IdentidadAutenticada | None
) -> str | None:
    """Institucion efectiva del actor para la matriz, resuelta **una** vez.

    `None` con identidad ausente o alcance global (Superadmin): la matriz no
    ofrece acciones fuera de una institucion operativa. Un rol limitado sin
    institucion resoluble responde 403 por `alcance_institucional`, igual que el
    resto del servicio (007 D-4).
    """
    if identidad is None or ambito_service.es_alcance_global(identidad):
        return None
    return ambito_service.alcance_institucional(db, identidad)


def _calcular_accion_pendiente(
    ticket: Ticket,
    proceso: _ProcesoTicket | None,
    identidad: IdentidadAutenticada | None,
    capacidades: CapacidadesAccion | None,
    institucion_id: str | None,
) -> str | None:
    """Accion vigente del usuario sobre un pedido, segun la matriz de §6.

    Funcion **pura**: solo lee el ticket, el read model ya calculado, la
    identidad y las capacidades inyectadas. No consulta la base, no muta el
    pedido y no cambia `stock_disponible`, `entrega_confirmada` ni la etiqueta.

    Matriz exacta (D-6):

    * Administrador + `EnRevision` + su institucion + `kanban` -> `aprobar`.
    * Bodeguero + `EnCurso` + la sede del pedido + su institucion + `kanban` ->
      `retirar` con stock o `esperar_stock` sin el.
    * Solicitante dueño + `Cerrado` sin confirmar + su institucion + `tickets` ->
      `confirmar_entrega`.
    * Cualquier otro caso o la capacidad de la mutacion apagada -> `None`.
    """
    if identidad is None or ticket is None:
        return None
    capacidades = capacidades or CapacidadesAccion()
    rol = permisos.nombre_rol_de(identidad)
    estado = (_nombre_estado_de_ticket(ticket) or "").strip().casefold()
    institucion_ticket = getattr(ticket, "institucion_id", None)
    misma_institucion = (
        institucion_id is not None and institucion_ticket == institucion_id
    )

    if rol == _ROL_ADMINISTRADOR:
        if (
            estado == NOMBRE_ESTADO_EN_REVISION
            and capacidades.kanban
            and misma_institucion
        ):
            return ACCION_APROBAR
        return None

    if rol == _ROL_BODEGUERO:
        sede_usuario = getattr(identidad.usuario, "sede_id", None)
        misma_sede = (
            ticket.sede_id is not None and sede_usuario == ticket.sede_id
        )
        if (
            estado == NOMBRE_ESTADO_EN_CURSO
            and capacidades.kanban
            and misma_sede
            and misma_institucion
        ):
            disponible = bool(proceso.stock_disponible) if proceso else False
            return ACCION_RETIRAR if disponible else ACCION_ESPERAR_STOCK
        return None

    if rol == _SOLICITANTE:
        es_dueno = ticket.usuario_id == identidad.usuario.usuario_id
        confirmada = bool(proceso.entrega_confirmada) if proceso else False
        if (
            estado == NOMBRE_ESTADO_CERRADO
            and capacidades.tickets
            and es_dueno
            and misma_institucion
            and not confirmada
        ):
            return ACCION_CONFIRMAR_ENTREGA
        return None

    return None


def calcular_acciones_para_tickets(
    db: Session,
    tickets: List[Ticket],
    identidad: IdentidadAutenticada | None,
    capacidades: CapacidadesAccion | None = None,
) -> dict[int, str | None]:
    """`accion_pendiente` de un lote de pedidos con **una** carga de proceso.

    Usable por la campana: resuelve la institucion del actor una sola vez y
    carga en bloque el stock, la cobertura, las confirmaciones y los gestores
    (`_cargar_proceso_tickets`), de modo que el numero de consultas no crece con
    el numero de avisos ni de pedidos. Despues aplica la funcion pura de la
    matriz. Un ticket repetido comparte clave en el diccionario resultante.
    """
    lista = list(tickets or [])
    if not lista:
        return {}
    acciones: dict[int, str | None] = {
        ticket.ticket_id: None for ticket in lista
    }
    if identidad is None:
        return acciones
    institucion_id = _institucion_para_acciones(db, identidad)
    proceso = _cargar_proceso_tickets(db, lista)
    for ticket in lista:
        acciones[ticket.ticket_id] = _calcular_accion_pendiente(
            ticket,
            proceso.get(ticket.ticket_id),
            identidad,
            capacidades,
            institucion_id,
        )
    return acciones


#: Acciones que suman al contador de «Pedidos» (enmienda AC-27). `esperar_stock`
#: es un estado neutro y `None` no es una accion, asi que ninguno cuenta.
ACCIONES_CONTADAS = frozenset(
    {ACCION_APROBAR, ACCION_RETIRAR, ACCION_CONFIRMAR_ENTREGA}
)


def contar_acciones_pendientes(
    db: Session,
    identidad: IdentidadAutenticada | None,
    capacidades: CapacidadesAccion | None = None,
) -> int:
    """Numero de tickets que requieren una accion del usuario (AC-27).

    Reutiliza la misma matriz de D-6 y el mismo calculo en lote que exponen el
    listado y la campana:

    1. resuelve la institucion del actor **una** vez y acota la consulta con el
       alcance de `GET /tickets/` (enmienda 03/Dic/2026: Bodeguero, su sede;
       Solicitante, su departamento; Administrador, su institucion);
    2. filtra candidatos por el estado que puede accionar cada rol —
       `EnRevision` para el Administrador, `EnCurso` para el Bodeguero y
       `Cerrado` para el Solicitante— con un filtro sobre la relacion al
       catalogo de estados;
    3. llama **una** vez a `calcular_acciones_para_tickets`, que carga el read
       model de proceso en bloque, y cuenta solo `aprobar`, `retirar` y
       `confirmar_entrega`.

    El prefiltro SQL de lectura **no amplia el conteo** (D-29/AC-41/AC-49): el
    Bodeguero solo cuenta los `EnCurso` de su sede —el de otra sede o con
    `sede_id` nulo la matriz pura lo deja en `None`— y el Solicitante solo sus
    `Cerrado` sin confirmar, porque `_calcular_accion_pendiente` compara
    `ticket.usuario_id`; los pedidos de colegas del mismo departamento que la
    lectura devuelve no suman. La consulta sigue siendo un numero fijo de
    sentencias, sin N+1. Un Solicitante sin departamento resoluble recibe
    **403** antes por `_institucion_para_acciones`, no `0`; un Bodeguero sin
    sede con institucion resoluble devuelve `0`. `kanban` apagada deja fuera las
    acciones de Administrador/Bodeguero y `tickets` apagada las del Solicitante;
    el endpoint sigue siendo el que responde 403 por capacidad.
    """
    if identidad is None:
        return 0
    rol = permisos.nombre_rol_de(identidad)
    if rol == _ROL_ADMINISTRADOR:
        estado = NOMBRE_ESTADO_EN_REVISION
    elif rol == _ROL_BODEGUERO:
        estado = NOMBRE_ESTADO_EN_CURSO
    elif rol == _SOLICITANTE:
        estado = NOMBRE_ESTADO_CERRADO
    else:
        # Sin rol de la matriz (Superadmin o desconocido) no hay acciones que
        # contar. La autorizacion HTTP ya responde 403 antes de llegar aqui.
        return 0

    institucion_id = _institucion_para_acciones(db, identidad)
    consulta = (
        select(Ticket)
        .options(selectinload(Ticket.estado))
        # `has` evita duplicar el ticket si el catalogo tuviera dos estados con
        # el mismo nombre; el join devolveria una fila por coincidencia.
        .where(Ticket.estado.has(func.lower(EstadoTicket.nombre) == estado))
    )
    consulta = _acotar_consulta_tickets(
        db, consulta, identidad, institucion_id=institucion_id
    )
    tickets = db.execute(consulta).scalars().all()
    if not tickets:
        return 0
    acciones = calcular_acciones_para_tickets(
        db, tickets, identidad, capacidades
    )
    return sum(1 for accion in acciones.values() if accion in ACCIONES_CONTADAS)


def _aplicar_proceso(
    respuesta,
    proceso: _ProcesoTicket,
    accion_pendiente: str | None = None,
):
    """Copia los campos derivados del read model en el DTO de respuesta."""
    respuesta.etiqueta_proceso = proceso.etiqueta_proceso
    respuesta.explicacion_proceso = proceso.explicacion_proceso
    respuesta.estado_orden_cobertura = proceso.estado_orden_cobertura
    respuesta.stock_disponible = proceso.stock_disponible
    respuesta.entrega_confirmada = proceso.entrega_confirmada
    respuesta.gestionado_por_bodeguero = proceso.gestionado_por_bodeguero
    respuesta.gestionado_por_administrador = proceso.gestionado_por_administrador
    respuesta.accion_pendiente = accion_pendiente
    return respuesta


def _respuesta_ticket_con_proceso(
    db: Session,
    ticket: Ticket,
    *,
    coberturas_orden: Optional[dict[int, Optional[str]]] = None,
    identidad: IdentidadAutenticada | None = None,
    capacidades: CapacidadesAccion | None = None,
) -> TicketRespuesta:
    """`TicketRespuesta` de un pedido con su read model de proceso (D-21).

    Lo usan las mutaciones que prometen la etiqueta en el 200 (aprobacion y
    confirmacion de entrega, spec §9.4/§9.9), el `201` del alta y cualquier
    lectura de un pedido unico que necesite el mismo read model. El DTO se
    construye dentro de la sesion vigente para no depender de relaciones ya
    desasociadas.

    Feature 016 (T10): con `identidad` y `capacidades` tambien calcula
    `accion_pendiente` con la matriz pura; sin ellas el campo queda en `None`
    (invocaciones historicas del servicio sin actor).
    """
    proceso = _cargar_proceso_tickets(
        db, [ticket], coberturas_orden=coberturas_orden
    )[ticket.ticket_id]
    institucion_id = _institucion_para_acciones(db, identidad)
    return _aplicar_proceso(
        TicketRespuesta.model_validate(ticket),
        proceso,
        _calcular_accion_pendiente(
            ticket, proceso, identidad, capacidades, institucion_id
        ),
    )


def listar_tickets(
    db: Session,
    estado_id: Optional[int] = None,
    identidad: IdentidadAutenticada | None = None,
    capacidades: CapacidadesAccion | None = None,
) -> List[TicketRespuesta]:
    """Lista los tickets con el read model de proceso ya poblado.

    El orden es explicito y no el que devuelva la base: `fecha_creacion`
    descendente con desempate por `ticket_id` descendente. En SQLite
    `CURRENT_TIMESTAMP` no tiene subsegundo, asi que sin el desempate el orden
    de las altas de un mismo segundo seria el que quisiera el motor (AC-27).

    `selectinload` en cadena resuelve `detalles`, el `producto` anidado y su
    `categoria` -los tres niveles que `DetalleTicketRespuesta` serializa- en un
    numero FIJO de consultas, en vez de una por ticket y otra por detalle.
    `categoria` se carga eager de forma explicita porque la lectura global del
    Superadmin (`global_service._LectorPostgres`) cierra la sesion de cada
    tenant **antes** de que FastAPI serialice la respuesta: sin precargarla, el
    `lazy="select"` de `Producto.categoria` revienta con `DetachedInstanceError`
    sobre el objeto ya desasociado (500 en `GET /tickets/`). Se descarta
    `joinedload` en la coleccion porque multiplicaria las filas del ticket por
    cada detalle. `estado` tambien se precarga porque la etiqueta de proceso se
    deriva de su nombre canonico.

    El filtro por `estado_id` se comprueba con `is not None`: un `0` o un id
    valido nunca deben confundirse con "sin filtro".

    Feature 007 (D-3/AC-6/AC-8; enmienda 03/Dic/2026, D-21/D-26/AC-35/AC-44): la
    lectura se acota por rol: el Solicitante recibe los pedidos cuyo autor
    pertenece a su departamento actual (los suyos y los de sus colegas);
    el Bodeguero, solo los de su sede dentro de su institucion; el
    Administrador, todos los de su institucion, incluidas todas las sedes y los
    `sede_id` nulos. Sin sede o sin departamento, el conjunto queda vacio por la
    guardia de `_acotar_consulta_tickets`; el 403 del Solicitante sin
    departamento lo produce `_institucion_para_acciones` antes de listar.

    Ampliacion 25/Nov/2026 (§9.8, AC-39): deja de devolver ORM y devuelve
    `TicketRespuesta` con `etiqueta_proceso`, `explicacion_proceso`,
    `estado_orden_cobertura`, `stock_disponible`, `entrega_confirmada` y los dos
    gestores, calculados por lote en `_cargar_proceso_tickets`.
    """
    consulta = (
        select(Ticket)
        .options(
            selectinload(Ticket.detalles)
            .selectinload(DetalleTicket.producto)
            .selectinload(Producto.categoria),
            selectinload(Ticket.estado),
        )
        .order_by(Ticket.fecha_creacion.desc(), Ticket.ticket_id.desc())
    )
    # Feature 016 (T10): la institucion se resuelve **una vez** y se comparte
    # con el acotamiento por institucion y con la matriz de `accion_pendiente`.
    institucion_id = _institucion_para_acciones(db, identidad)
    consulta = _acotar_consulta_tickets(
        db, consulta, identidad, institucion_id=institucion_id
    )
    if estado_id is not None:
        consulta = consulta.where(Ticket.estado_id == estado_id)
    tickets = db.execute(consulta).scalars().all()
    if not tickets:
        return []
    proceso = _cargar_proceso_tickets(db, tickets)
    return [
        _aplicar_proceso(
            TicketRespuesta.model_validate(ticket),
            proceso[ticket.ticket_id],
            _calcular_accion_pendiente(
                ticket,
                proceso[ticket.ticket_id],
                identidad,
                capacidades,
                institucion_id,
            ),
        )
        for ticket in tickets
    ]


def _verificar_referencia(db: Session, modelo, valor: int, etiqueta: str) -> None:
    """Comprueba que una FK exista y, si no, lanza 404 nombrando la referencia.

    Se valida **antes** de escribir, no confiando en la FK de la base: si se
    deja que la violacion llegue al `INSERT`, la respuesta es un 500 opaco que
    no dice que faltó ni cual. El mensaje nombra el tipo de referencia y su
    valor, para que el error sea accionable (`spec.md` AC-6, AC-7).
    """
    if db.get(modelo, valor) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No existe {etiqueta} indicado: {valor}",
        )


def _verificar_productos(
    db: Session,
    detalles,
    institucion_id: str | None,
    *,
    permitidos_inactivos: set[int] | None = None,
) -> None:
    """Valida todos los `producto_id` del payload antes de escribir nada.

    Los ids se deduplican con un `set` para que cinco lineas del mismo producto
    costen una sola busqueda, y el mensaje reporta **el id mas bajo** que falla
    (`sorted`) para que sea determinista entre ejecuciones.

    Feature 008 (D-4/AC-11): un producto de otra institucion se **oculta con
    404**, con el mismo mensaje que uno inexistente, de modo que un id ajeno no
    revele su existencia. Con alcance global (`institucion_id is None`) no se
    restringe por institucion.

    Feature 014 (AC-4/AC-9): la disponibilidad es el predicado conjunto
    `producto.activo AND categoria.activo`. Un producto no disponible responde
    **409** (existe, pero no se puede pedir). `permitidos_inactivos` es el
    conjunto de ids que la edicion de un ticket `EnRevision` conserva porque ya
    figuran en sus detalles actuales; el alta no lo usa (siempre vacio). Las dos
    pasadas (existencia/pertenencia y luego disponibilidad) garantizan que el
    conjunto completo se valide **antes** de tocar los detalles.
    """
    ids_requeridos = {detalle.producto_id for detalle in detalles}
    productos: dict[int, Producto] = {}
    for producto_id in sorted(ids_requeridos):
        producto = db.get(Producto, producto_id)
        if producto is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"No existe producto indicado: {producto_id}",
            )
        ambito_service.exigir_pertenencia(
            ambito_service.institucion_de_recurso(producto),
            institucion_id,
            detalle=f"No existe producto indicado: {producto_id}",
        )
        productos[producto_id] = producto

    conservados = permitidos_inactivos or set()
    for producto_id in sorted(ids_requeridos):
        producto = productos[producto_id]
        categoria_activa = (
            producto.categoria is not None and producto.categoria.activo
        )
        if producto.activo and categoria_activa:
            continue
        if producto_id in conservados:
            continue
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"El producto indicado no esta disponible: {producto_id}",
        )


def _sede_vigente_de_solicitante(db: Session, usuario: Usuario | None) -> int:
    """Sede vigente del departamento del solicitante, o **409** sin fallback.

    Feature 011 (spec D-5/AC-9): al crear un ticket se copia a `ticket.sede_id` la
    sede del departamento del solicitante. Un departamento sin sede asignada
    -o inexistente- impide el alta con **409**, sin usar una sede por defecto
    (regla 3/8 de la spec). La validacion no escribe, de modo que un rechazo no
    deja ticket parcial.
    """
    if usuario is None or usuario.departamento_id is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="El departamento del solicitante no tiene una sede asignada",
        )
    departamento = db.get(Departamento, usuario.departamento_id)
    if departamento is None or departamento.sede_id is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="El departamento del solicitante no tiene una sede asignada",
        )
    return departamento.sede_id


def _registrar_transicion(
    db: Session,
    ticket: Ticket,
    estado_origen_id: int | None,
    estado_destino_id: int,
    identidad: IdentidadAutenticada | None,
    motivo: str | None,
) -> None:
    """Inserta una fila del historial de transiciones (AC-9, AC-11, D-10).

    Debe invocarse **dentro** de la misma transaccion que el cambio de estado
    que documenta, sin commit propio: si la fila no puede escribirse, el
    `rollback` del llamador revierte tambien el cambio de estado y no queda
    ningun efecto parcial (`constitucion.md` §3, AC-11).

    El actor es la identidad autenticada; en invocacion directa al servicio
    sin identidad (no observable por HTTP) se atribuye a `ticket.usuario_id`
    (plan decision 9). `estado_origen_id` es nulo **solo** en la fila de
    creacion del ticket (AC-9); toda transicion posterior declara su origen.
    """
    actor_id = (
        identidad.usuario.usuario_id
        if identidad is not None
        else ticket.usuario_id
    )
    db.add(
        HistorialTransicionTicket(
            ticket_id=ticket.ticket_id,
            estado_origen_id=estado_origen_id,
            estado_destino_id=estado_destino_id,
            usuario_id=actor_id,
            motivo=motivo,
        )
    )


def _publicar_pedido(ticket: Ticket, motivo: str) -> None:
    """Anuncia `pedidos` por el cambio ya confirmado del ticket (028, T8).

    Se invoca **despues** del `commit()` de la mutacion y antes de proyectar la
    respuesta (plan §5.2): una mutacion rechazada, revertida o que termina en
    error nunca llega aqui. El dueno es `ticket.usuario_id` y la institucion la
    instantanea obligatoria `ticket.institucion_id` -la misma columna que usa el
    filtro de audiencia del bus-, de modo que la publicacion no consulta la base
    ni depende de una sesion ya cerrada.

    El fail-open es del servicio de eventos (D-8/AC-8): un fallo del almacen o
    del sobre no propaga, no revierte la transaccion confirmada y no cambia el
    status ni el cuerpo de la mutacion.
    """
    evento_service.publicar_pedidos(
        ticket.institucion_id,
        motivo,
        usuario_ids={ticket.usuario_id},
    )


def _publicar_pedido_e_inventario(ticket: Ticket, motivo: str) -> None:
    """Anuncia `pedidos` e `inventario` en **un solo** sobre (028, T9).

    Lo usan las dos mutaciones que mueven stock y pertenecen al pedido: el
    retiro y la anulacion administrativa del retiro. Se invoca **despues** del
    `commit()` de su unica transaccion, igual que `_publicar_pedido`, de modo
    que un 409, un rollback o un fallo de escritura nunca publica. Un unico
    mensaje con el conjunto de dominios evita que el suscriptor emita dos
    frames para la misma mutacion (plan §5.1); el fail-open sigue siendo el del
    servicio de eventos.
    """
    evento_service.publicar_pedidos_e_inventario(
        ticket.institucion_id,
        motivo,
        usuario_ids={ticket.usuario_id},
    )


def crear_ticket(
    db: Session,
    datos: TicketCrear,
    identidad: IdentidadAutenticada | None = None,
    capacidades: CapacidadesAccion | None = None,
) -> TicketRespuesta:
    """Persiste el ticket y sus detalles en una sola transaccion ACID.

    Antes este flujo hacia dos `commit()`: el ticket quedaba persistido aunque
    fallara el alta de algun detalle, dejando un ticket huerfano. Ver
    `constitucion.md` §3 (Consistencia Transaccional).

    Las cuatro referencias del payload se comprueban **antes** del primer
    `add()`, con dos motivos:

    1. Devolver 404 con un mensaje util en vez de un 500 de FK.
    2. No dejar nada escrito cuando el payload es invalido: todavia no hay
       nada que revertir, y por eso el `rollback()` va en el `try` de abajo y
       no aqui.

    El `except` es `Exception` y no `HTTPException` a proposito: dentro del
    `try` no se lanzan 404 (ya salieron antes) sino fallos de base, que no
    heredan de `HTTPException`.

    El `rollback()` explicito no es lo que impide el ticket huerfano (eso lo
    hace la prevalidacion, que no escribe nada): es la red exigida por
    `constitucion.md` §3 ante cualquier fallo de base.

    Sobre por que se conserva si con el `get_db` actual resultaria redundante:
    `get_db` hace `db.close()` en su `finally` y `close()` ya revierte, asi que
    borrarlo deja la suite en verde (comprobado por mutacion). Se mantiene
    porque este metodo debe ser correcto por si mismo y no gracias al cleanup
    de quien lo llama, que es lo que dejaria de ser cierto en cuanto dos
    tickets compartieran transaccion.

    Feature 007 (D-3/AC-6), enmendada el 22/Oct/2026 (003 D-33/D-35, 007
    AC-18/AC-20, 008 D-7/AC-11) y el 26/Nov/2026 (007 D-11/D-12, AC-21…AC-25):
    la matriz deja el alta **solo al Solicitante**, pero este servicio no repite
    esa regla: es agnostico del rol por diseño. Cuando recibe una identidad, la
    autoria queda en `identidad.usuario.usuario_id`, sin excepcion; el
    `usuario_id` del payload es opcional y se ignora por completo: no se valida
    como referencia, de modo que un id propio, ajeno o inexistente no produce
    404/422. Administrador, Bodeguero y Superadmin reciben el 403 en la
    dependencia del endpoint, antes de llegar aqui; la invocacion directa sin
    identidad (ticket automatico de la 016) conserva el mismo contrato.

    Feature 008 (D-4/AC-11): el ticket se ancla a la institucion de la identidad
    autenticada y cada producto del detalle debe pertenecer a esa misma
    institucion. Un producto ajeno se **oculta con 404**, igual que si no
    existiera. Todo rechazo ocurre **antes del primer `add()`**, de modo que no
    quedan ticket ni detalle parciales. Se pueblan `ticket.institucion_id` y
    `detalle_ticket.institucion_id` con esa institucion, satisfaciendo las claves
    compuestas del esquema (AC-4).

    Orden de validacion de la enmienda (plan 008 §«Enmienda»): autoatribucion ->
    institucion de la identidad -> prioridad/estado -> productos frente a esa
    institucion -> sede del departamento de la identidad (409 si no resoluble) ->
    reglas de estado inicial -> escritura transaccional. La sede se resuelve
    siempre por `usuario.departamento_id`, nunca como fallback a `usuario.sede_id`.

    Enmienda 26/Nov/2026 de la 013 (D-27/D-28/AC-51): todo ticket nace en
    `EnRevision`, resuelto por nombre canonico; cualquier otro `estado_id`
    responde **409** (precondicion, no 404/422) antes del primer `add()`, sin
    dejar ticket ni detalle parciales, y un catalogo sin `EnRevision` tambien
    deniega cerrado (409). Queda derogado el alta directa en `Cerrado` y su
    sellado de `fecha_cierre` (004 AC-17): `Cerrado` solo se alcanza por el
    retiro. Ademas la creacion inserta su fila de historial
    (origen nulo, destino = estado inicial, actor = identidad o
    `ticket.usuario_id`; decision 9) en la misma transaccion del ticket (AC-9,
    AC-11).

    Correccion post-cierre T31 (AC-39/AC-41): devuelve `TicketRespuesta` con el
    read model de proceso ya poblado, no el ORM. El tablero inserta el `201` sin
    reconsultar el listado, de modo que la tarjeta del pedido nuevo necesita la
    misma `etiqueta_proceso` que el listado. El alta sigue naciendo en
    `EnRevision`; lo unico que cambia es la respuesta.

    Feature 016 (D-4/AC-8, T4): el alta crea `pedido_creado` para los
    Administradores de la institucion **antes** del `commit` y con el ticket ya
    provisto de `ticket_id` (primer `flush`). Es el primer evento del catalogo
    que se cablea; el Solicitante actor queda excluido y el Bodeguero no forma
    parte de la audiencia. El `201` y la publicacion 028 posterior al commit no
    cambian.
    """
    # Enmienda D-33/D-7: autoatribucion **incondicional y primera**. La autoria es
    # siempre la identidad autenticada, cualquiera sea el rol y el valor enviado
    # en `usuario_id` (que ya no es una referencia y no se valida). La invocacion
    # directa al servicio sin identidad (no observable por HTTP) usa el
    # `usuario_id` del DTO como solicitante; si ese id viene omitido, el alta
    # termina en 409 al no poder resolver la sede del departamento.
    if identidad is not None:
        datos = datos.model_copy(
            update={"usuario_id": identidad.usuario.usuario_id}
        )
        solicitante = identidad.usuario
    else:
        solicitante = db.get(Usuario, datos.usuario_id)

    # Institucion efectiva del actor (`None` = Superadmin, que la matriz ya
    # rechaza) y del usuario de sesion: el ticket y sus detalles se anclan a ella.
    institucion_ticket = _institucion_efectiva(db, identidad)
    if institucion_ticket is None:
        institucion_ticket = _institucion_de_usuario(db, solicitante)

    _verificar_referencia(db, Prioridad, datos.prioridad_id, "prioridad")
    _verificar_referencia(db, EstadoTicket, datos.estado_id, "estado")
    _verificar_productos(db, datos.detalles, institucion_ticket)

    # Feature 011 (spec D-5/AC-9): instantanea de la sede vigente del departamento
    # del solicitante. Se resuelve **antes** de escribir; sin sede el alta es 409.
    sede_ticket = _sede_vigente_de_solicitante(db, solicitante)

    # Enmienda 26/Nov/2026 (D-27/AC-51): el estado inicial es siempre
    # `EnRevision`, resuelto por nombre canonico (menor `estado_id` ante
    # duplicados, plan §3.2). El `estado_id` del DTO es obligatorio y debe ser
    # ese id; cualquier otro responde 409 antes del primer `add()` para no
    # dejar ticket ni detalle parciales. Sin `EnRevision` en el catalogo el alta
    # deniega cerrado (409), como el resto de las reglas por nombre.
    estados = db.execute(
        select(EstadoTicket).order_by(EstadoTicket.estado_id)
    ).scalars().all()
    estado_inicial = _resolver_estado_por_nombre(estados, NOMBRE_ESTADO_EN_REVISION)
    if estado_inicial is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "El catalogo de estados no contiene 'EnRevision': el alta no "
                "puede resolver su estado inicial"
            ),
        )
    if datos.estado_id != estado_inicial.estado_id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "El estado inicial de un ticket nuevo debe ser 'EnRevision' "
                f"(estado_id={estado_inicial.estado_id}); se recibio "
                f"estado_id={datos.estado_id}"
            ),
        )

    try:
        nuevo_ticket = Ticket(
            **datos.model_dump(exclude={"detalles"}),
            institucion_id=institucion_ticket,
            sede_id=sede_ticket,
        )
        db.add(nuevo_ticket)
        db.flush()  # asigna ticket_id sin cerrar la transaccion

        for detalle in datos.detalles:
            db.add(
                DetalleTicket(
                    ticket_id=nuevo_ticket.ticket_id,
                    producto_id=detalle.producto_id,
                    cantidad_solicitada=detalle.cantidad_solicitada,
                    cantidad_entregada=0,
                    institucion_id=institucion_ticket,
                )
            )

        # AC-9/decision 9: la creacion es una mutacion del ciclo de vida y
        # registra su fila de historial (origen nulo, destino = estado
        # inicial) en la MISMA transaccion que el ticket.
        _registrar_transicion(
            db,
            nuevo_ticket,
            estado_origen_id=None,
            estado_destino_id=datos.estado_id,
            identidad=identidad,
            motivo=None,
        )

        # Feature 016 (D-4/D-5, AC-8/AC-9/AC-10, T4): el alta deja su aviso
        # personal para los Administradores de la institucion en la MISMA
        # transaccion, antes del commit. El actor es la identidad autenticada y,
        # en la invocacion directa sin identidad, el solicitante del ticket
        # (mismo criterio que la fila de historial); el servicio excluye al
        # actor, deduplica y deja `detalle` nulo porque `pedido_creado` no
        # guarda motivo. Si la insercion falla, la excepcion propaga y el
        # `rollback` de abajo revierte ticket, historial y aviso juntos: la
        # mutacion no se confirma con un aviso huerfano ni al reves.
        notificacion_service.crear_evento(
            db,
            notificacion_service.TIPO_CREADO,
            ticket=nuevo_ticket,
            actor_id=(
                identidad.usuario.usuario_id
                if identidad is not None
                else nuevo_ticket.usuario_id
            ),
        )

        db.commit()
        db.refresh(nuevo_ticket)
    except Exception:
        db.rollback()
        raise

    # Feature 028 (T8): el alta confirmada anuncia `pedidos` con el solicitante
    # como dueno, despues del commit y antes de proyectar el read model.
    _publicar_pedido(nuevo_ticket, MOTIVO_EVENTO_ALTA)

    # T31: el `201` publica el mismo read model que el listado. La sesion sigue
    # abierta (el `commit` no la cierra), asi que la etiqueta, el stock, la
    # cobertura y los gestores se derivan sin objetos desasociados. Feature 016
    # (T10): tambien calcula `accion_pendiente` con la matriz y las capacidades
    # inyectadas por el endpoint.
    return _respuesta_ticket_con_proceso(
        db,
        nuevo_ticket,
        identidad=identidad,
        capacidades=capacidades,
    )


def actualizar_estado_ticket(
    db: Session,
    ticket_id: int,
    estado_id: int,
    identidad: IdentidadAutenticada | None = None,
) -> Ticket:
    """Aplica una transicion del flujo lineal con terminales por nombre, atomicamente.

    Orden de validacion (D-8): ticket (404) -> estado pedido (404) -> flujo
    (409). El flujo se evalua sobre los indices del catalogo ordenado por
    `estado_id` (D-1): un paso en cualquier direccion entre contiguos; el
    indice actual igual al destino y la distancia != 1 rechazan sin tocar el
    ticket.

    `Cerrado` y `Anulado` son los dos estados terminales, resueltos por
    **nombre canonico** (casefold, menor `estado_id` ante duplicados) y nunca
    por su posicion en el catalogo (013 D-4, enmienda AC-26): ninguno admite
    salida en **ningun** catalogo, y el cambio de estado tampoco puede llevar
    a `Cerrado` ni a `Anulado`. La terminalidad ordinal de la 004 (el ultimo
    estado del catalogo no se sale) quedo **derogada** por la enmienda: la
    ultima posicion no otorga terminalidad a ningun otro estado; la
    contiguidad del flujo lineal entre los estados operativos se conserva.

    El cierre se reconoce por nombre `casefold() == "cerrado"` sobre ese
    mismo catalogo, nunca por un id fijo (D-3); si el nombre esta repetido,
    gana el de menor `estado_id`. `fecha_cierre` ya no se sella en esta
    funcion: con la terminalidad por nombre, toda peticion cuyo destino sea
    `Cerrado` responde 409, de modo que los dos caminos vigentes de sellado
    son el alta directa (004 AC-17) y el despacho transaccional (005), y
    ninguno de los dos la sobrescribe. El unico `commit` del final hace
    estado e historial una sola operacion (`constitucion.md` §3).

    Feature 005 (AC-15, D-1/D-12): el despacho transaccional es el **unico
    camino a `Cerrado`**. Toda peticion cuyo destino sea el `Cerrado`
    canonico responde 409 con el detalle literal que dirige al endpoint de
    despacho, sin mutar el ticket. El estado se resuelve por **nombre**
    (menor `estado_id` ante duplicados), nunca por el ultimo ordinal: en un
    catalogo degenerado el ultimo estado podria no ser `Cerrado`. La guardia
    va despues de validar el flujo (orden D-8) y antes de cualquier
    escritura; los contratos `EnCurso -> Cerrado` de la 004/005 conservan su
    409 y su detalle literal intactos.

    Feature 013 (spec D-4/§6, plan decision 5, enmienda AC-26): `Anulado`
    queda **fuera** del flujo lineal y se resuelve por nombre canonico.
    Cualquier peticion cuyo destino sea `Anulado`, cuyo origen sea `Anulado`
    o cuyo origen sea `Cerrado` responde **409** tras los dos 404 (ticket/
    alcance y estado pedido, orden D-8 intacto) y antes del 409 generico de
    flujo: el de `Anulado` dirige a la operacion de anulacion o rechazo
    correspondiente; el de salida desde `Cerrado` declara que el cierre es
    definitivo y que el despacho es el unico camino a el. Ningun catalogo
    altera estas reglas (AC-26): un ticket ya despachado no puede volver a
    un estado despachable, de modo que no hay camino a una segunda rebaja
    de stock.

    Feature 007 (D-5/AC-6): tras comprobar la existencia se verifica el alcance
    del rol; un ticket de otra institucion (Administrador/Bodeguero) o ajeno al
    Solicitante responde 404, igual que uno inexistente, antes de tocar nada.

    Feature 013 (AC-9/AC-11): toda transicion aceptada inserta su fila de
    historial en la MISMA transaccion que el cambio de estado, via
    `_registrar_transicion`, con la identidad autenticada como actor.

    Feature 016 (D-4/§9, T7): el cambio confirmado tambien crea
    `pedido_cambio_estado` antes del `commit`, para el dueño, el Bodeguero de
    la sede y los Administradores no actores. En el flujo vigente el
    Administrador es el actor y queda excluido, de modo que el aviso efectivo
    va al dueño y al Bodeguero. Un 409 o un rollback no deja filas.
    """
    ticket = db.get(Ticket, ticket_id)
    if not ticket:
        raise _ticket_no_encontrado()

    _verificar_alcance_de_ticket(db, ticket, identidad)

    estados = db.execute(
        select(EstadoTicket).order_by(EstadoTicket.estado_id)
    ).scalars().all()

    indice_destino = next(
        (i for i, e in enumerate(estados) if e.estado_id == estado_id), None
    )
    if indice_destino is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No existe estado indicado: {estado_id}",
        )

    # Guardia 013 (D-4/§6): `Anulado` esta fuera del flujo lineal. Hacia
    # `Anulado` solo se llega por anulacion o rechazo; desde `Anulado` no se
    # sale por ningun camino. El 409 dirige a la operacion correspondiente y
    # va antes del 409 generico de flujo para que toda peticion que toque
    # `Anulado` reciba ese detalle (tras los dos 404 del orden D-8).
    estado_anulado = _resolver_estado_por_nombre(estados, NOMBRE_ESTADO_ANULADO)
    if estado_anulado is not None and estado_id == estado_anulado.estado_id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "El estado 'Anulado' solo se alcanza por anulacion o rechazo; "
                f"use POST /api/v1/tickets/{ticket_id}/anulacion o "
                f"POST /api/v1/tickets/{ticket_id}/rechazo"
            ),
        )
    if estado_anulado is not None and ticket.estado_id == estado_anulado.estado_id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "El ticket esta en 'Anulado', estado terminal del que ninguna "
                "operacion lo saca; la anulacion y el rechazo solo se aplican "
                "desde 'EnRevision'"
            ),
        )

    # Guardia 013 (enmienda D-4, AC-26): `Cerrado` es terminal por nombre
    # canonico en **cualquier** catalogo y nada sale de el por `PATCH
    # /estado`. El 409 declara que el cierre es definitivo y que el despacho
    # de la 005 es el unico camino a el. Va tras los dos 404 y las guardias
    # de `Anulado` (orden D-8) y antes del 409 generico de flujo.
    estado_cierre = _resolver_estado_por_nombre(estados, NOMBRE_ESTADO_CERRADO)
    if estado_cierre is not None and ticket.estado_id == estado_cierre.estado_id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "El ticket esta en 'Cerrado', estado terminal por nombre: el "
                "cierre es definitivo y no admite ninguna salida; el retiro "
                "transaccional es el unico camino a el, use "
                f"POST /api/v1/tickets/{ticket_id}/retiro"
            ),
        )

    indice_actual = next(
        (i for i, e in enumerate(estados) if e.estado_id == ticket.estado_id), None
    )
    fuera_de_flujo = (
        indice_actual is None  # el ticket esta en un estado ya borrado
        or indice_destino == indice_actual
        or abs(indice_destino - indice_actual) != 1
        # La terminalidad **ordinal** de la 004 (el ultimo estado del catalogo
        # no se sale) quedo derogada por la enmienda D-4 de la 013 (AC-26):
        # la terminalidad se resuelve solo por nombre, via las guardias de
        # `Anulado` y `Cerrado` de arriba; la ultima posicion no la otorga
        # ningun otro estado.
    )
    if fuera_de_flujo:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Transicion invalida: el ticket esta en el estado "
                f"{ticket.estado_id} y se pidio {estado_id}; el flujo solo "
                f"admite avanzar o retroceder un paso entre estados contiguos"
            ),
        )

    estado_destino = estados[indice_destino]

    # Guardia AC-15 de la 005 (D-1, D-12), ampliada por la enmienda D-4 de la
    # 013 (AC-26): el despacho transaccional es el **unico camino a `Cerrado`**
    # en cualquier catalogo, no solo para el paso `EnCurso -> Cerrado`. Toda
    # peticion cuyo destino sea el `Cerrado` canonico responde con el MISMO
    # detalle literal de la 005 (los contratos `EnCurso -> Cerrado` quedan
    # intactos) y sin mutar el ticket. El destino se resuelve por **nombre
    # canonico** (menor `estado_id` ante duplicados) y no por el ultimo
    # ordinal, que en un catalogo degenerado podria no ser `Cerrado`. Va
    # despues del flujo (orden D-8) y antes de tocar el ticket; con esta
    # guardia, la reentrada en `Cerrado` es imposible y un ticket ya
    # despachado no vuelve a un estado despachable (sin doble rebaja).
    if (
        estado_cierre is not None
        and estado_destino.estado_id == estado_cierre.estado_id
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "El cierre requiere retiro; use "
                f"POST /api/v1/tickets/{ticket_id}/retiro"
            ),
        )

    try:
        # El origen se captura ANTES de mutar: es el que declara la fila del
        # historial (AC-9).
        estado_origen_id = ticket.estado_id
        ticket.estado_id = estado_id
        # `fecha_cierre` ya no se sella aqui (enmienda AC-26): con `Cerrado`
        # terminal por nombre, toda peticion cuyo destino sea `Cerrado` ya
        # respondio 409 arriba. Los dos caminos vigentes de sellado son el
        # alta directa (004 AC-17) y el despacho (005), ambos con su
        # `if fecha_cierre is None` sin sobrescribir nunca la fecha.

        # AC-11 (013): cambio de estado y su fila de historial son una sola
        # operacion; si la fila falla, el rollback revierte el estado.
        _registrar_transicion(
            db,
            ticket,
            estado_origen_id=estado_origen_id,
            estado_destino_id=estado_id,
            identidad=identidad,
            motivo=None,
        )

        # Feature 016 (D-4/§9, T7): el cambio confirmado deja su aviso en la
        # MISMA transaccion, antes del commit: dueño, Bodeguero(s) de la sede y
        # Administrador(es) no actores. El actor se excluye en el servicio; una
        # invocacion directa sin identidad no crea filas porque el actor es
        # obligatorio (TD-3).
        if identidad is not None:
            notificacion_service.crear_evento(
                db,
                notificacion_service.TIPO_CAMBIO_ESTADO,
                ticket=ticket,
                actor_id=identidad.usuario.usuario_id,
            )

        db.commit()
        db.refresh(ticket)
    except Exception:
        db.rollback()
        raise
    # Feature 028 (T8): solo el cambio confirmado publica. Los 409 (mismo
    # estado, terminales o flujo invalido) lanzan antes del `try` y nunca
    # llegan aqui, de modo que una peticion sin efecto no anuncia nada.
    _publicar_pedido(ticket, MOTIVO_EVENTO_CAMBIO_ESTADO)
    return ticket


def _resolver_estado_por_nombre(estados, nombre: str):
    """Primera coincidencia por nombre, sin distinguir mayusculas (plan §3.2).

    `estados` ya llega ordenado por `estado_id`, de modo que `next` devuelve el
    de **menor id** ante nombres duplicados, que es la regla de la 004 (D-1).
    """
    objetivo = nombre.casefold()
    return next((e for e in estados if e.nombre.casefold() == objetivo), None)


def registrar_retiro_ticket(
    db: Session,
    ticket_id: int,
    datos: TicketRetiro,
    identidad: IdentidadAutenticada | None = None,
) -> Ticket:
    """Registra el retiro de un ticket aprobado: rebaja stock, cierra y audita.

    Sustituye a `despachar_ticket` de la 005 (D-29/AC-55) y conserva su cuerpo
    ACID: el orden de validacion es contractual (`spec.md` §5, plan §3.1-§3.3) y
    **ninguna** comprobacion de negocio escribe. Primero se resuelve la sede del
    Bodeguero (`sede_del_alcance_por_rol`: sin sede -> 409), luego se adquiere el
    bloqueo de la fila del ticket y se comprueba su existencia, la sede del
    pedido (sin sede -> 409; otra sede -> 404) y el ambito institucional; despues
    el actor, el catalogo de estados y la elegibilidad; a continuacion los
    detalles, las referencias de producto, la unicidad de stock y la suficiencia
    del stock total; solo entonces se muta y se hace un **unico** `commit()`.

    Ambito (D-30/AC-56): un ticket de otra sede responde **404 identico** al
    inexistente (el rol si tiene la operacion; el recurso es el que no esta en
    su alcance) y un ticket sin `sede_id` responde **409**.

    El bloqueo (`with_for_update()`) serializa dos retiros del mismo ticket
    (D-9): la segunda peticion espera y, tras el commit de la primera, relee el
    estado `Cerrado` y responde 409 sin crear salidas. SQLite ignora
    `FOR UPDATE`; la garantia concurrente se verifica en PostgreSQL real.

    Cada detalle genera su propio `MovimientoInventario` `SALIDA` con la
    cantidad solicitada y la observacion literal D-29, aunque varias lineas
    compartan producto: el stock se valida **agregado** por producto antes de
    escribir. La rebaja, las cantidades entregadas, el cierre y las salidas son
    una sola transaccion; cualquier fallo de escritura o commit revierte todo y
    se propaga (`constitucion.md` §3).

    Feature 007 (D-5/AC-6): tras comprobar la existencia se verifica el alcance
    del rol; un ticket de otra institucion responde 404 antes de tocar stock,
    estado o auditoria, de modo que la denegacion no muta la transaccion.

    Feature 008 (D-2/D-4/AC-12): el ticket se ancla a la institucion de su
    solicitante y tanto el producto de cada detalle como el stock que se rebaja
    deben pertenecer a esa misma institucion. Una referencia cruzada es una
    inconsistencia que impide resolver el retiro: responde **409**, se evalua
    antes de cualquier escritura y, como el resto de rechazos, no deja stock,
    entrega, estado ni auditoria parciales en la unica transaccion.

    Feature 011 (spec D-5/AC-9): el retiro usa **exclusivamente** la instantanea
    `ticket.sede_id`, nunca la asignacion vigente del departamento; rebaja solo
    el `StockSede` de esa sede y enlaza el movimiento nuevo por `stock_sede_id`,
    que desde la Feature 026 es el unico destino posible.

    Feature 016 (D-4/§9, T7): el retiro confirmado crea `pedido_retirado` antes
    del `commit` para el dueño y los Administradores de la institucion. El
    Bodeguero actor no forma parte de la audiencia y ademas se excluye en el
    servicio; un 409 o un rollback no deja filas.
    """
    # D-30: la sede del Bodeguero acota el retiro. El helper responde 409 si el
    # actor no tiene sede, antes de revelar nada del ticket.
    sede_bodeguero = sede_del_alcance_por_rol(db, identidad)

    ticket = db.execute(
        select(Ticket).where(Ticket.ticket_id == ticket_id).with_for_update()
    ).scalar_one_or_none()
    if ticket is None:
        raise _ticket_no_encontrado()

    # D-30/D-22: las comprobaciones locales de sede del retiro se resuelven
    # **antes** del helper para conservar el orden 409/404 de la 013: el ticket
    # sin sede es una precondicion ausente (409) y no el 404 de ocultamiento.
    # El helper solo se invoca cuando la sede ya es la correcta y aplica la
    # comprobacion de institucion (la sede del actor ya se valido arriba).
    if ticket.sede_id is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "El ticket no tiene una sede asignada (instantanea); "
                "no se puede retirar sin una sede"
            ),
        )
    if ticket.sede_id != sede_bodeguero:
        raise _ticket_no_encontrado()

    _verificar_alcance_de_ticket(db, ticket, identidad)

    # Institucion del ticket (la de su solicitante): todo detalle y el stock que
    # se rebaje debe pertenecer a ella (D-2, AC-12).
    institucion_ticket = _institucion_de_ticket(db, ticket)

    if db.get(Usuario, datos.usuario_id) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No existe usuario indicado: {datos.usuario_id}",
        )

    estados = db.execute(
        select(EstadoTicket).order_by(EstadoTicket.estado_id)
    ).scalars().all()
    estado_en_curso = _resolver_estado_por_nombre(estados, NOMBRE_ESTADO_EN_CURSO)
    estado_cerrado = _resolver_estado_por_nombre(estados, NOMBRE_ESTADO_CERRADO)
    if estado_en_curso is None or estado_cerrado is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "El catalogo de estados no contiene los nombres requeridos para "
                f"retirar ({NOMBRE_ESTADO_EN_CURSO}/{NOMBRE_ESTADO_CERRADO})"
            ),
        )

    if ticket.estado_id != estado_en_curso.estado_id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"El ticket no esta en '{estado_en_curso.nombre}': el retiro "
                "solo se realiza desde ese estado"
            ),
        )

    detalles = db.execute(
        select(DetalleTicket)
        .where(DetalleTicket.ticket_id == ticket_id)
        .order_by(DetalleTicket.detalle_ticket_id)
    ).scalars().all()
    if not detalles:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="El ticket no tiene detalles que retirar",
        )

    # Feature 011 (spec D-5/AC-9): el retiro usa **exclusivamente** la sede
    # almacenada en el ticket, nunca la asignacion vigente del departamento.
    # `ticket.sede_id` ya se valido contra la sede del Bodeguero y contra nulo.
    sede_ticket = ticket.sede_id

    ids_producto = sorted({detalle.producto_id for detalle in detalles})

    # El saldo vigente se lee de `stock_sede` y se bloquea con `FOR UPDATE` en la
    # misma transaccion (patron de la Feature 005): dos retiros concurrentes del
    # mismo ticket o de la misma sede se serializan. SQLite ignora `FOR UPDATE`;
    # la concurrencia real se verifica en PostgreSQL.
    filas_stock = db.execute(
        select(StockSede)
        .where(
            StockSede.sede_id == sede_ticket,
            StockSede.producto_id.in_(ids_producto),
        )
        .with_for_update()
    ).scalars().all()
    stock_por_producto: dict[int, StockSede] = {
        fila.producto_id: fila for fila in filas_stock
    }

    cantidad_requerida: dict[int, int] = {}
    for detalle in detalles:
        cantidad_requerida[detalle.producto_id] = (
            cantidad_requerida.get(detalle.producto_id, 0)
            + detalle.cantidad_solicitada
        )

    # Validacion total antes de escribir: ninguna comprobacion de negocio muta, de
    # modo que un rechazo no deja stock, entrega, estado ni auditoria parciales.
    for producto_id in ids_producto:
        producto = db.get(Producto, producto_id)
        if producto is None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"No se puede resolver el producto {producto_id} de un "
                    "detalle del ticket"
                ),
            )
        # AC-12: el producto del detalle debe ser de la institucion del ticket.
        if not ambito_service.pertenece_al_alcance(
            ambito_service.institucion_de_recurso(producto), institucion_ticket
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"El producto {producto_id} no pertenece a la institucion "
                    "del ticket"
                ),
            )
        fila = stock_por_producto.get(producto_id)
        # AC-12: el stock que se rebaja debe ser de la institucion del ticket.
        if fila is not None and not ambito_service.pertenece_al_alcance(
            fila.institucion_id, institucion_ticket
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"El stock de la sede {sede_ticket} del producto "
                    f"{producto_id} no pertenece a la institucion del ticket"
                ),
            )
        disponible = 0 if fila is None else fila.stock_actual
        requerido = cantidad_requerida[producto_id]
        if disponible < requerido:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"Stock insuficiente para el producto {producto_id}: "
                    f"requerido {requerido}, disponible {disponible}"
                ),
            )

    try:
        for detalle in detalles:
            fila = stock_por_producto[detalle.producto_id]
            fila.stock_actual -= detalle.cantidad_solicitada
            detalle.cantidad_entregada = detalle.cantidad_solicitada
            db.add(
                MovimientoInventario(
                    tipo_movimiento=TIPO_SALIDA,
                    cantidad=detalle.cantidad_solicitada,
                    observacion=PLANTILLA_OBSERVACION_RETIRO.format(
                        ticket_id=ticket.ticket_id,
                        detalle_ticket_id=detalle.detalle_ticket_id,
                        producto_id=detalle.producto_id,
                    ),
                    # Movimiento nuevo: se enlaza por `stock_sede_id`, el unico
                    # destino de auditoria desde la Feature 026 (spec D-2 y §7).
                    stock_sede_id=fila.stock_sede_id,
                )
            )

        ticket.estado_id = estado_cerrado.estado_id
        if ticket.fecha_cierre is None:
            ticket.fecha_cierre = datetime.utcnow()

        # AC-5/AC-9 (013): el retiro es una mutacion del ciclo de vida y
        # suma su fila de historial en la MISMA transaccion ACID que la rebaja
        # de stock; el retiro no exige motivo (motivo nulo).
        _registrar_transicion(
            db,
            ticket,
            estado_origen_id=estado_en_curso.estado_id,
            estado_destino_id=estado_cerrado.estado_id,
            identidad=identidad,
            motivo=None,
        )

        # Feature 016 (D-4/§9, T7): el retiro confirmado deja su aviso para el
        # dueño y los Administradores en la MISMA transaccion, antes del
        # commit. El Bodeguero actor no forma parte de la audiencia y ademas se
        # excluye en el servicio.
        if identidad is not None:
            notificacion_service.crear_evento(
                db,
                notificacion_service.TIPO_RETIRADO,
                ticket=ticket,
                actor_id=identidad.usuario.usuario_id,
            )

        db.commit()
        db.refresh(ticket)
    except Exception:
        db.rollback()
        raise

    # Feature 028 (T9): el retiro confirmado anuncia `pedidos` e `inventario`
    # en un unico sobre, despues de que la transaccion rebajo el stock y cerro
    # el ticket. Un 409 (stock insuficiente, estado no elegible) o un rollback
    # lanzan antes y nunca llegan aqui (plan §5.2, AC-7).
    _publicar_pedido_e_inventario(ticket, MOTIVO_EVENTO_RETIRO)

    return ticket


def aprobar_ticket(
    db: Session,
    ticket_id: int,
    identidad: IdentidadAutenticada | None = None,
    capacidades: CapacidadesAccion | None = None,
) -> TicketRespuesta:
    """Aprueba un pedido y lo deja **siempre** en `EnCurso` (spec D-15/D-16).

    Ampliacion del 25/Nov/2026 (§9.3, AC-29/AC-30/AC-46) y enmienda del
    26/Nov/2026 (D-28/AC-52): es una operacion semantica propia del
    Administrador Institucional. El unico origen es `EnRevision` y el destino es
    el `EnCurso` canonico resuelto por **nombre** (casefold, menor `estado_id`
    ante duplicados), con stock o sin el.

    El orden de validacion es el vigente para las mutaciones de ticket:

    1. El pedido existe y esta en el alcance del rol -> **404** identico para
       inexistente y ajeno (D-8). La fila se bloquea con `with_for_update()`
       (patron de la 005): dos aprobaciones concurrentes producen una sola
       transicion y la segunda responde 409. SQLite ignora el bloqueo.
    2. El catalogo contiene `EnCurso`; sin el, **409** fail-closed.
    3. El estado actual es `EnRevision`; cualquier otro (incluido `EnCurso`,
       `Cerrado`, `Anulado` o un estado fuera del catalogo) responde **409**
       sin escribir.

    La aprobacion **no evalua stock, no reserva y no incluye el pedido en
    ninguna simulacion** (D-17); el stock solo decide la etiqueta de proceso
    posterior. Tampoco toca `fecha_cierre`, el inventario, los movimientos ni
    Compras: el retiro sigue siendo la validacion real y el unico camino a
    `Cerrado` (D-18).

    Escribe **exactamente una** fila de historial con el origen real, destino
    `EnCurso`, actor = identidad de sesion, `motivo` literal
    `MOTIVO_APROBACION` y `orden_compra_id` nulo (D-16), en la MISMA
    transaccion que el cambio de estado: si la fila falla, el `rollback`
    conserva el estado previo (AC-11 vigente).

    Devuelve `TicketRespuesta` con el read model de proceso ya poblado (§9.8):
    el 200 promete la etiqueta derivada del stock y de las OC.

    Feature 016 (D-4/§9, T7): la aprobacion confirmada crea `pedido_aprobado`
    antes del `commit` para el dueño y los Bodegueros de la sede del pedido; el
    Administrador actor se excluye y sin Bodeguero en la sede no hay fila
    operativa. Un 409 o un rollback no deja filas.
    """
    ticket = db.execute(
        select(Ticket).where(Ticket.ticket_id == ticket_id).with_for_update()
    ).scalar_one_or_none()
    if ticket is None:
        raise _ticket_no_encontrado()

    _verificar_alcance_de_ticket(db, ticket, identidad)

    estados = db.execute(
        select(EstadoTicket).order_by(EstadoTicket.estado_id)
    ).scalars().all()
    estado_en_curso = _resolver_estado_por_nombre(estados, NOMBRE_ESTADO_EN_CURSO)
    if estado_en_curso is None:
        # Fail-closed: sin el destino canonico la operacion no puede resolver
        # su estado; 409 y no 500 (mismo criterio que retiro y anulacion).
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "El catalogo de estados no contiene 'EnCurso': la aprobacion "
                "no puede resolver su estado destino"
            ),
        )

    estado_en_revision = _resolver_estado_por_nombre(
        estados, NOMBRE_ESTADO_EN_REVISION
    )
    if (
        estado_en_revision is None
        or ticket.estado_id != estado_en_revision.estado_id
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "La aprobacion solo se aplica a tickets en 'EnRevision'; el "
                "pedido ya esta aprobado o es terminal"
            ),
        )

    try:
        estado_origen_id = ticket.estado_id
        ticket.estado_id = estado_en_curso.estado_id
        # D-15: el destino no depende del stock. D-16: una sola fila con el
        # motivo literal y el actor de la sesion, en la misma transaccion.
        _registrar_transicion(
            db,
            ticket,
            estado_origen_id=estado_origen_id,
            estado_destino_id=estado_en_curso.estado_id,
            identidad=identidad,
            motivo=MOTIVO_APROBACION,
        )

        # Feature 016 (D-4/§9, T7): la aprobacion confirmada deja su aviso para
        # el dueño y el Bodeguero de la sede en la MISMA transaccion, antes del
        # commit. El Administrador actor se excluye en el servicio.
        if identidad is not None:
            notificacion_service.crear_evento(
                db,
                notificacion_service.TIPO_APROBADO,
                ticket=ticket,
                actor_id=identidad.usuario.usuario_id,
            )

        db.commit()
        db.refresh(ticket)
    except Exception:
        db.rollback()
        raise

    # Feature 028 (T8): la aprobacion confirmada anuncia `pedidos` antes de
    # proyectar la etiqueta de proceso.
    _publicar_pedido(ticket, MOTIVO_EVENTO_APROBACION)

    return _respuesta_ticket_con_proceso(
        db, ticket, identidad=identidad, capacidades=capacidades
    )


def confirmar_entrega_ticket(
    db: Session,
    ticket_id: int,
    identidad: IdentidadAutenticada | None = None,
    capacidades: CapacidadesAccion | None = None,
) -> TicketRespuesta:
    """Confirma la entrega de un pedido despachado (spec §9.9, AC-42/AC-43).

    Ampliacion del 25/Nov/2026. Es un **evento** posterior al despacho, no una
    transicion de estado: el pedido sigue en `Cerrado` (terminal) y solo gana la
    evidencia de que el Solicitante dueño recibio los insumos. La operacion
    reutiliza `HistorialTransicionTicket` (precedente de la 021 con las filas
    `EnCurso -> EnCurso`), de modo que **no hay DDL** ni una segunda fuente de
    verdad para la fecha de entrega (D-25).

    El orden de validacion es el contractual:

    1. El pedido existe y esta en el alcance del rol -> **404** identico para
       inexistente y ajeno (D-8). Ademas, y como defensa adicional a la matriz,
       el `usuario_id` del pedido debe ser el de la sesion: la entrega la
       atestigua quien la recibe y no se delega (D-26). La fila se bloquea con
       `with_for_update()` (patron de la 005) para que dos confirmaciones
       concurrentes produzcan una sola fila y la segunda responda 409; SQLite
       ignora el bloqueo.
    2. El catalogo contiene `Cerrado` (resuelto por nombre, menor `estado_id`
       ante duplicados) y el pedido esta en ese estado; si no, **409** sin
       escribir (un pedido no despachado no puede confirmarse).
    3. No existe ya una fila `Cerrado -> Cerrado` con el motivo canonico: la
       confirmacion existe si y solo si esa fila existe, y una segunda peticion
       responde **409** sin duplicarla.

    Escribe **exactamente una** fila con origen y destino `Cerrado`, actor =
    identidad de sesion, `fecha_transicion` del servidor, `motivo` literal
    `MOTIVO_CONFIRMACION_ENTREGA` y `orden_compra_id` nulo. **No** toca
    `ticket.estado_id`, `fecha_cierre`, stock, movimientos ni Compras, y no
    reabre el pedido.

    Devuelve `TicketRespuesta` con `entrega_confirmada = True` y la etiqueta
    «Entregado» (el read model se relee despues del `commit`, por lo que ve la
    fila recien insertada).

    Feature 016 (D-4/§9, T7): la confirmacion confirmada crea
    `pedido_confirmado` antes del `commit` para los Administradores y el
    Bodeguero de la sede; el Solicitante actor no forma parte de la audiencia.
    Un 409 o un rollback no deja filas.
    """
    ticket = db.execute(
        select(Ticket).where(Ticket.ticket_id == ticket_id).with_for_update()
    ).scalar_one_or_none()
    if ticket is None:
        raise _ticket_no_encontrado()

    _verificar_alcance_de_ticket(db, ticket, identidad)
    if (
        identidad is not None
        and ticket.usuario_id != identidad.usuario.usuario_id
    ):
        # D-26: la matriz ya concede la operacion solo al Solicitante, pero la
        # propiedad del pedido se comprueba aqui; un dueño de otra institucion
        # responde el mismo 404 de ocultamiento que uno inexistente.
        raise _ticket_no_encontrado()

    estados = db.execute(
        select(EstadoTicket).order_by(EstadoTicket.estado_id)
    ).scalars().all()
    estado_cerrado = _resolver_estado_por_nombre(estados, NOMBRE_ESTADO_CERRADO)
    if estado_cerrado is None:
        # Fail-closed: sin el estado canonico la operacion no puede resolver su
        # evento; 409 y no 500 (mismo criterio que aprobacion y despacho).
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "El catalogo de estados no contiene 'Cerrado': la confirmacion "
                "de entrega no puede resolver su estado"
            ),
        )

    if ticket.estado_id != estado_cerrado.estado_id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "Solo un pedido 'Cerrado' (despachado) admite la confirmacion "
                "de entrega"
            ),
        )

    confirmacion_previa = db.execute(
        select(HistorialTransicionTicket.historial_transicion_id)
        .where(HistorialTransicionTicket.ticket_id == ticket_id)
        .where(
            HistorialTransicionTicket.estado_origen_id == estado_cerrado.estado_id
        )
        .where(
            HistorialTransicionTicket.estado_destino_id
            == estado_cerrado.estado_id
        )
        .where(HistorialTransicionTicket.motivo == MOTIVO_CONFIRMACION_ENTREGA)
        .limit(1)
    ).first()
    if confirmacion_previa is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="La entrega de este pedido ya fue confirmada por el solicitante",
        )

    try:
        # D-25: una sola fila de evento, con origen = destino = `Cerrado`; no se
        # modifica el estado del pedido ni `fecha_cierre`.
        _registrar_transicion(
            db,
            ticket,
            estado_origen_id=estado_cerrado.estado_id,
            estado_destino_id=estado_cerrado.estado_id,
            identidad=identidad,
            motivo=MOTIVO_CONFIRMACION_ENTREGA,
        )

        # Feature 016 (D-4/§9, T7): la confirmacion confirmada deja su aviso
        # para los Administradores y el Bodeguero de la sede en la MISMA
        # transaccion, antes del commit. El Solicitante actor no forma parte de
        # la audiencia.
        if identidad is not None:
            notificacion_service.crear_evento(
                db,
                notificacion_service.TIPO_CONFIRMADO,
                ticket=ticket,
                actor_id=identidad.usuario.usuario_id,
            )

        db.commit()
        db.refresh(ticket)
    except Exception:
        db.rollback()
        raise

    # Feature 028 (T8): la confirmacion registrada anuncia `pedidos` antes de
    # proyectar la etiqueta «Entregado».
    _publicar_pedido(ticket, MOTIVO_EVENTO_CONFIRMACION_ENTREGA)

    return _respuesta_ticket_con_proceso(
        db, ticket, identidad=identidad, capacidades=capacidades
    )


def _validar_motivo_operacion(motivo: str | None) -> None:
    """Motivo obligatorio y acotado a `LONGITUD_MAXIMA_MOTIVO` -> **422**.

    Se valida en el servicio y **despues** de las comprobaciones de recurso y
    estado, para respetar el orden 404 -> 409 -> 422 (D-6/AC-7).
    """
    if (
        not isinstance(motivo, str)
        or not motivo.strip()
        or len(motivo) > LONGITUD_MAXIMA_MOTIVO
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=(
                "El motivo es obligatorio y no puede exceder "
                f"{LONGITUD_MAXIMA_MOTIVO} caracteres"
            ),
        )


def _es_choque_de_unicidad_de_stock(error: IntegrityError) -> bool:
    """`True` si el error es la carrera de creacion de `stock_sede` (D-40.3).

    El servicio traduce esa carrera a **409** (patron de la 026) en lugar de
    dejarla caer como 500. Cualquier otro `IntegrityError` se relanza para que
    el manejador global lo clasifique (o lo convierta en 500 si es desconocido).
    """
    texto = str(getattr(error, "orig", error)).lower()
    if "stock_sede" not in texto:
        return False
    return "duplicate" in texto or "unique" in texto


def _devolver_stock_de_anulacion(
    db: Session,
    ticket: Ticket,
    detalles: List[DetalleTicket],
    actor_id: int | None = None,
) -> None:
    """Devuelve una `ENTRADA` por detalle entregado y resetea las cantidades.

    Se ejecuta **dentro** de la transaccion de la anulacion (sin commit propio):
    bloquea la fila `stock_sede` de la sede del ticket por `producto_id` y, si
    falta, la crea con `stock_actual = 0` siguiendo el patron de la recepcion de
    la 020, para luego incrementarla. La devolucion **no** exige
    `producto.activo` ni `sede.activo`: la mercaderia ya salio y la auditoria
    debe reflejarla (excepcion acotada de la 020).

    Feature 016 (T8, AC-26): antes de devolver se simula la cobertura de la sede
    y, despues del `flush()` que deja el saldo devuelto en la sesion, se simula
    otra vez. Los **otros** pedidos `EnCurso` que pasan a cubiertos reciben
    `pedido_desbloqueado` para su dueño en esta MISMA transaccion. La logica de
    devolucion, cantidades y auditoria no cambia: solo se agrega el aviso. Sin
    actor (invocacion directa sin identidad) no se crean filas (TD-3) y el
    pedido anulado nunca es destinatario de su propia devolucion.
    """
    institucion_ticket = _institucion_de_ticket(db, ticket)
    # La cobertura "antes" se lee con el saldo previo a las entradas; sin
    # detalles, sin sede o sin actor no hay desbloqueo posible que anunciar.
    cobertura_antes = (
        compra_service.calcular_cobertura_tickets(db, ticket.sede_id)
        if actor_id is not None and detalles and ticket.sede_id is not None
        else None
    )
    for detalle in detalles:
        fila = db.execute(
            select(StockSede)
            .where(
                StockSede.sede_id == ticket.sede_id,
                StockSede.producto_id == detalle.producto_id,
            )
            .with_for_update()
        ).scalar_one_or_none()
        if fila is None:
            fila = StockSede(
                sede_id=ticket.sede_id,
                producto_id=detalle.producto_id,
                institucion_id=institucion_ticket,
                stock_actual=0,
            )
            db.add(fila)
            db.flush()
        fila.stock_actual += detalle.cantidad_entregada

        db.add(
            MovimientoInventario(
                tipo_movimiento=TIPO_ENTRADA,
                cantidad=detalle.cantidad_entregada,
                observacion=PLANTILLA_OBSERVACION_DEVOLUCION.format(
                    ticket_id=ticket.ticket_id,
                    detalle_ticket_id=detalle.detalle_ticket_id,
                    producto_id=detalle.producto_id,
                ),
                stock_sede_id=fila.stock_sede_id,
            )
        )
        detalle.cantidad_entregada = 0

    if cobertura_antes is None:
        return

    # El saldo devuelto ya esta pendiente en la sesion: `flush()` lo deja visible
    # a la simulacion y, si la cobertura no desbloquea a nadie, no se escribe
    # ninguna fila. El pedido anulado queda fuera por estado (`Cerrado`) y, como
    # refuerzo, por id: la devolucion solo puede anunciar a OTROS pedidos.
    db.flush()
    cobertura_despues = compra_service.calcular_cobertura_tickets(
        db, ticket.sede_id
    )
    otros_ids = [
        otro_id
        for otro_id, cubierto in cobertura_despues.items()
        if cubierto
        and not cobertura_antes.get(otro_id, False)
        and otro_id != ticket.ticket_id
    ]
    if not otros_ids:
        return
    tickets = {
        otro.ticket_id: otro
        for otro in db.execute(
            select(Ticket).where(Ticket.ticket_id.in_(otros_ids))
        )
        .scalars()
        .all()
    }
    # Una fila por `(pedido, dueño)`; `crear_desbloqueos` deduplica y nunca
    # avisa al Bodeguero actor ni a otros Bodegueros (AC-10/§5 regla 6).
    notificacion_service.crear_desbloqueos(
        db,
        [tickets[otro_id] for otro_id in otros_ids if otro_id in tickets],
        actor_id,
    )


def _anular_retiro_administrativo(
    db: Session,
    ticket: Ticket,
    motivo: str | None,
    identidad: IdentidadAutenticada | None,
    estado_anulado: EstadoTicket,
    estado_cerrado: EstadoTicket,
) -> Ticket:
    """Rama `Cerrado` de la anulacion: devuelve el stock y cierra el pedido.

    Precondiciones en el orden contractual (plan §10.5): rol **409**, sin
    confirmacion previa **409** (D-34), con sede **409** (D-40.2) y motivo
    valido **422**. La confirmacion es inmutable: su fila no se borra ni se
    reescribe. La mutacion es una sola transaccion con `commit` unico y
    `rollback` ante cualquier excepcion.
    """
    if permisos.nombre_rol_de(identidad) != _ROL_ADMINISTRADOR:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "La anulacion del retiro es una operacion administrativa: solo "
                "el Administrador puede devolver el stock de un pedido "
                "'Cerrado'"
            ),
        )

    # D-34: la confirmacion del Solicitante cierra la puerta a la anulacion. La
    # consulta corre dentro del bloqueo del ticket; la fila no se toca.
    confirmacion_previa = db.execute(
        select(HistorialTransicionTicket.historial_transicion_id)
        .where(HistorialTransicionTicket.ticket_id == ticket.ticket_id)
        .where(
            HistorialTransicionTicket.estado_origen_id == estado_cerrado.estado_id
        )
        .where(
            HistorialTransicionTicket.estado_destino_id == estado_cerrado.estado_id
        )
        .where(HistorialTransicionTicket.motivo == MOTIVO_CONFIRMACION_ENTREGA)
        .limit(1)
    ).first()
    if confirmacion_previa is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "La entrega de este pedido ya fue confirmada por el "
                "solicitante: el retiro no puede anularse"
            ),
        )

    # D-40.2: sin sede no hay destino al que devolver la mercaderia.
    if ticket.sede_id is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "El ticket no tiene una sede asignada (instantanea): no hay "
                "destino para devolver el stock del retiro"
            ),
        )

    _validar_motivo_operacion(motivo)

    detalles = db.execute(
        select(DetalleTicket)
        .where(DetalleTicket.ticket_id == ticket.ticket_id)
        .where(DetalleTicket.cantidad_entregada > 0)
        .order_by(DetalleTicket.detalle_ticket_id)
    ).scalars().all()

    actor_id = (
        identidad.usuario.usuario_id if identidad is not None else None
    )

    try:
        # La devolucion crea, en esta misma transaccion, el
        # `pedido_desbloqueado` de los OTROS `EnCurso` que cubre (T8/AC-26).
        _devolver_stock_de_anulacion(
            db, ticket, detalles, actor_id=actor_id
        )

        ticket.estado_id = estado_anulado.estado_id
        # D-32: un `Anulado` no conserva `fecha_cierre`; la fecha del retiro
        # queda en la fila `EnCurso -> Cerrado` del historial.
        ticket.fecha_cierre = None

        _registrar_transicion(
            db,
            ticket,
            estado_origen_id=estado_cerrado.estado_id,
            estado_destino_id=estado_anulado.estado_id,
            identidad=identidad,
            motivo=motivo,
        )

        # Feature 016 (T8, AC-25): la anulacion administrativa del retiro deja
        # su aviso con el motivo en `detalle` para el dueño, el Administrador(es)
        # y el Bodeguero(s) de la sede, excluidos los actores, antes del commit
        # unico. Una invocacion directa sin identidad no crea filas (TD-3).
        if actor_id is not None:
            notificacion_service.crear_evento(
                db,
                notificacion_service.TIPO_ANULADO,
                ticket=ticket,
                actor_id=actor_id,
                estado_origen_id=estado_cerrado.estado_id,
                detalle=motivo,
            )

        db.commit()
        db.refresh(ticket)
    except IntegrityError as error:
        db.rollback()
        if _es_choque_de_unicidad_de_stock(error):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    "El saldo de la sede para un producto del retiro ya existe: "
                    "reintente la anulacion"
                ),
            ) from error
        raise
    except Exception:
        db.rollback()
        raise

    # Feature 028 (T9): la anulacion administrativa del retiro devuelve stock y
    # cambia el estado; anuncia los dos dominios en un unico sobre. Se publica
    # despues del commit unico: los 409 de rol, confirmacion previa, sede,
    # estado o stock, y cualquier rollback, lanzan antes y no anuncian (AC-7).
    _publicar_pedido_e_inventario(ticket, MOTIVO_EVENTO_ANULACION)

    return ticket


def _cambiar_a_anulado(
    db: Session,
    ticket_id: int,
    motivo: str | None,
    identidad: IdentidadAutenticada | None = None,
    *,
    tipo_operacion: Literal["anulacion", "rechazo"],
) -> Ticket:
    """Anula un ticket con motivo, atomicamente. Helper unico de la 013.

    La anulacion y el rechazo comparten camino y estado destino (`Anulado`);
    `tipo_operacion` decide si la rama administrativa del retiro esta
    disponible (enmienda 26/Nov/2026, D-32/D-33/D-40). El orden de validacion
    es el contractual (spec §5, plan §10.5) y **ninguna** comprobacion escribe
    hasta la mutacion final:

    1. El ticket existe y esta en el alcance del rol -> **404** (inexistente y
       ajeno, identicos; D-8). La fila se bloquea con `with_for_update()` desde
       el inicio: dos anulaciones concurrentes se serializan y la segunda relee
       `Anulado` (SQLite ignora el bloqueo; el gated lo verifica en PostgreSQL).
    2. El catalogo contiene `Anulado` (si no, **409**) y el ticket no esta ya
       en ese estado (**409**).
    3. `EnCurso` y cualquier estado fuera de `EnRevision`/`Cerrado` responden
       **409**. `Cerrado` solo entra por `anulacion`: un `/rechazo` sobre un
       retiro responde **409** sin devolver stock (D-40.1).
    4. La rama `Cerrado` exige rol `Administrador` (**409**), ausencia de
       confirmacion previa (**409**, D-34), `ticket.sede_id` no nulo (**409**,
       D-40.2) y un motivo valido (**422**), en ese orden.
    5. El motivo se valida al final tambien en la rama `EnRevision` (**422**,
       D-6), despues de 404 y 409.

    En `Cerrado` la mutacion devuelve el stock (una `ENTRADA` por detalle
    entregado), resetea `cantidad_entregada`, deja `fecha_cierre` nula y
    registra `Cerrado -> Anulado` con el motivo literal (D-32). En
    `EnRevision` solo cambia el estado y suma su fila: no escribe stock ni
    `fecha_cierre` (D-5). Ambas ramas comparten el `commit` unico y el
    `rollback` ante excepcion.
    """
    ticket = db.execute(
        select(Ticket).where(Ticket.ticket_id == ticket_id).with_for_update()
    ).scalar_one_or_none()
    if ticket is None:
        raise _ticket_no_encontrado()

    _verificar_alcance_de_ticket(db, ticket, identidad)

    estados = db.execute(
        select(EstadoTicket).order_by(EstadoTicket.estado_id)
    ).scalars().all()
    estado_anulado = _resolver_estado_por_nombre(estados, NOMBRE_ESTADO_ANULADO)
    if estado_anulado is None:
        # Spec §6: sin `Anulado` en el catalogo del tenant la operacion no
        # puede resolver su estado destino; es un 409, no un 500.
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "El catalogo de estados no contiene 'Anulado': la operacion "
                "no esta disponible en esta instalacion"
            ),
        )

    if ticket.estado_id == estado_anulado.estado_id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="El ticket ya esta en 'Anulado'",
        )

    estado_en_revision = _resolver_estado_por_nombre(
        estados, NOMBRE_ESTADO_EN_REVISION
    )
    estado_cerrado = _resolver_estado_por_nombre(estados, NOMBRE_ESTADO_CERRADO)

    # D-32/D-40.1: la rama administrativa solo existe para la anulacion; el
    # rechazo conserva el 409 de estado y nunca devuelve stock.
    if (
        ticket.estado_id == estado_cerrado.estado_id
        and tipo_operacion == "anulacion"
    ):
        # Feature 028 (T9): esta rama publica `pedidos` + `inventario` dentro
        # de `_anular_retiro_administrativo`, despues de su commit unico. El
        # `return` evita que la rama `EnRevision` de abajo publique otra vez.
        return _anular_retiro_administrativo(
            db,
            ticket,
            motivo,
            identidad,
            estado_anulado,
            estado_cerrado,
        )

    if (
        estado_en_revision is None
        or ticket.estado_id != estado_en_revision.estado_id
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "El estado actual no admite anulacion ni rechazo: solo se "
                "admite 'EnRevision'"
            ),
        )

    _validar_motivo_operacion(motivo)

    try:
        estado_origen_id = ticket.estado_id
        ticket.estado_id = estado_anulado.estado_id
        # D-5: `fecha_cierre` NO se sella; la anulacion no es un cierre por
        # retiro y no escribe stock ni movimientos.

        # AC-9/AC-11: la fila del historial con el motivo literal viaja en la
        # MISMA transaccion que el cambio de estado.
        _registrar_transicion(
            db,
            ticket,
            estado_origen_id=estado_origen_id,
            estado_destino_id=estado_anulado.estado_id,
            identidad=identidad,
            motivo=motivo,
        )

        # Feature 016 (T8, AC-25): la anulacion/rechazo en `EnRevision` deja su
        # aviso para el dueño y el Administrador(es) —nunca el Bodeguero— con
        # el motivo en `detalle`, en la MISMA transaccion y antes del commit.
        # El actor se excluye en el servicio; una invocacion directa sin
        # identidad no crea filas (TD-3). Los 409 de `EnCurso` y del rechazo
        # sobre `Cerrado` lanzan arriba y nunca llegan aqui (AC-8).
        if identidad is not None:
            notificacion_service.crear_evento(
                db,
                (
                    notificacion_service.TIPO_ANULADO
                    if tipo_operacion == "anulacion"
                    else notificacion_service.TIPO_RECHAZADO
                ),
                ticket=ticket,
                actor_id=identidad.usuario.usuario_id,
                estado_origen_id=estado_origen_id,
                detalle=motivo,
            )

        db.commit()
        db.refresh(ticket)
    except Exception:
        db.rollback()
        raise

    # Feature 028 (T8): `tipo_operacion` ya es el motivo del contrato
    # (`anulacion` o `rechazo`). Se publica **una sola vez** desde este helper
    # compartido: `anular_ticket` y `rechazar_ticket` no duplican la llamada.
    _publicar_pedido(
        ticket,
        (
            MOTIVO_EVENTO_ANULACION
            if tipo_operacion == "anulacion"
            else MOTIVO_EVENTO_RECHAZO
        ),
    )

    return ticket


def anular_ticket(
    db: Session,
    ticket_id: int,
    motivo: str | None,
    identidad: IdentidadAutenticada | None = None,
) -> Ticket:
    """Anulacion de un ticket (spec D-1/D-3/D-6; matriz 013: Solicitante y
    Administrador). Delega en `_cambiar_a_anulado` con `tipo_operacion`
    `anulacion`: es la unica que abre la rama administrativa del retiro
    (D-32/D-33) y devuelve stock desde `Cerrado`.
    """
    return _cambiar_a_anulado(
        db, ticket_id, motivo, identidad, tipo_operacion="anulacion"
    )


def rechazar_ticket(
    db: Session,
    ticket_id: int,
    motivo: str | None,
    identidad: IdentidadAutenticada | None = None,
) -> Ticket:
    """Rechazo de un ticket (spec D-1/D-3/D-6; matriz 013: Bodeguero y
    Administrador). Comparte `_cambiar_a_anulado` con la anulacion; el estado
    destino es el mismo (`Anulado`) y solo difieren roles y semantica publica.
    Sobre un `Cerrado` responde 409 sin devolver stock (D-40.1).
    """
    return _cambiar_a_anulado(
        db, ticket_id, motivo, identidad, tipo_operacion="rechazo"
    )


def editar_ticket(
    db: Session,
    ticket_id: int,
    datos: TicketEditar,
    identidad: IdentidadAutenticada | None = None,
) -> Ticket:
    """Edita asunto, descripcion, prioridad y detalles de un ticket `EnRevision`.

    Feature 013 (spec D-9, plan decision 7, AC-13…AC-16) y enmienda del
    26/Nov/2026 (D-28/AC-53). El orden de validacion es estricto y **ninguna**
    comprobacion escribe hasta la mutacion final:

    1. El ticket existe y esta en el alcance del rol -> **404** (inexistente y
       ajeno, identicos; D-8).
    2. El ticket esta en `EnRevision` (resuelto por nombre canonico; si el
       catalogo no lo contiene, fail-closed) -> si no, **409** sin tocar
       cabecera ni detalles (AC-14).
    3. Validacion total del payload: la prioridad existe (**404** nombrando la
       referencia) y todos los productos existen y pertenecen a la
       institucion del ticket (**404** identico para inexistente y ajeno;
       `_verificar_referencia`/`_verificar_productos`, misma regla que el
       alta). La forma del payload (asunto, cantidad no positiva, detalles
       vacios) la valida `TicketEditar` en Pydantic con 422 antes del
       servicio (AC-15).

    Feature 014 (AC-9): antes de validar se capturan los `producto_id` de los
    detalles **actuales**. Un producto no disponible (inactivo o de categoria
    inactiva) se acepta solo si su id ya figura en ese conjunto: se conserva el
    item y se puede cambiar su cantidad. Un id no presente en los detalles
    actuales responde **409** antes de borrar o reemplazar nada.

    La escritura es atomica (AC-15, plan decision 7): la cabecera se
    actualiza, los detalles previos se **borran** y los nuevos se insertan en
    la MISMA transaccion; cualquier fallo revierte cabecera y detalles sin
    items parciales. No se tocan estado, solicitante, sede ni institucion
    (AC-13), el solicitante no se reatribuye (el payload no lleva
    `usuario_id`) y **no** se registra fila de historial: editar no es una
    mutacion de estado (D-10).

    Feature 016 (D-4/§9, AC-24, T7): la edicion confirmada crea
    `pedido_editado` antes del `commit`. Si edita el Solicitante, el aviso va
    al Administrador(es); si edita el Administrador, va al Solicitante dueño.
    El actor se excluye en ambos casos y el Bodeguero no recibe aviso de
    edicion. La regla es por mutacion: dos ediciones legitimas del mismo actor
    dejan dos filas, porque no hay unicidad global `(tipo, ticket, usuario)`.
    """
    ticket = db.get(Ticket, ticket_id)
    if not ticket:
        raise _ticket_no_encontrado()

    _verificar_alcance_de_ticket(db, ticket, identidad)

    estados = db.execute(
        select(EstadoTicket).order_by(EstadoTicket.estado_id)
    ).scalars().all()
    estado_en_revision = _resolver_estado_por_nombre(
        estados, NOMBRE_ESTADO_EN_REVISION
    )
    if (
        estado_en_revision is None
        or ticket.estado_id != estado_en_revision.estado_id
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="La edicion solo se aplica a tickets en estado 'EnRevision'",
        )

    institucion_ticket = _institucion_de_ticket(db, ticket)
    _verificar_referencia(db, Prioridad, datos.prioridad_id, "prioridad")

    # Feature 014 (AC-9): el reemplazo es completo, asi que los ids inactivos
    # que se conservan se deciden contra los detalles **actuales** del ticket,
    # capturados antes de validar y de borrar nada. El alta no tiene esta
    # excepcion: todo producto no disponible responde 409.
    ids_actuales = set(
        db.execute(
            select(DetalleTicket.producto_id).where(
                DetalleTicket.ticket_id == ticket.ticket_id
            )
        ).scalars().all()
    )
    _verificar_productos(
        db,
        datos.detalles,
        institucion_ticket,
        permitidos_inactivos=ids_actuales,
    )

    try:
        ticket.asunto = datos.asunto
        ticket.descripcion = datos.descripcion
        ticket.prioridad_id = datos.prioridad_id

        # Reemplazo del conjunto completo de detalles (D-9): se borran los
        # previos y se insertan los nuevos en la MISMA transaccion que la
        # cabecera; sin escritura parcial (AC-15). `cantidad_entregada` en 0
        # es la misma regla del alta: en `EnRevision` nada fue entregado.
        db.execute(
            delete(DetalleTicket).where(
                DetalleTicket.ticket_id == ticket.ticket_id
            )
        )
        for detalle in datos.detalles:
            db.add(
                DetalleTicket(
                    ticket_id=ticket.ticket_id,
                    producto_id=detalle.producto_id,
                    cantidad_solicitada=detalle.cantidad_solicitada,
                    cantidad_entregada=0,
                    institucion_id=institucion_ticket,
                )
            )

        # Feature 016 (D-4/§9, AC-24, T7): la edicion confirmada deja su aviso en
        # la MISMA transaccion, antes del commit. El servicio resuelve la
        # audiencia cruzada: edita el Solicitante -> Admin(es); edita el
        # Administrador -> dueño. El actor se excluye y el Bodeguero no recibe
        # aviso de edicion.
        if identidad is not None:
            notificacion_service.crear_evento(
                db,
                notificacion_service.TIPO_EDITADO,
                ticket=ticket,
                actor_id=identidad.usuario.usuario_id,
            )

        db.commit()
        db.refresh(ticket)
    except Exception:
        db.rollback()
        raise

    # Feature 028 (T8): la edicion confirmada anuncia `pedidos`; editar no es
    # una transicion de estado y el dueno del pedido no cambia.
    _publicar_pedido(ticket, MOTIVO_EVENTO_EDICION)

    return ticket


def _cargar_ticket_para_detalle(db: Session, ticket_id: int) -> Ticket:
    """Ticket con TODO lo que `TicketDetalleRespuesta` serializa, eager.

    Los tres niveles de `detalles -> producto -> categoria` y las cuatro
    relaciones de cabecera (`usuario -> departamento`, `prioridad`, `estado` y
    `sede`) se precargan con `selectinload` en cadena: un numero FIJO de
    consultas en vez de una por nivel. La precarga eager tambien protege la
    lectura global del Superadmin (`global_service._LectorPostgres`): el DTO se
    construye dentro de la sesion de cada tenant, pero precargar garantiza que
    ningun `lazy="select"` dependa de una sesion ya cerrada al serializar
    (patron documentado en `listar_tickets`).
    """
    consulta = (
        select(Ticket)
        .options(
            selectinload(Ticket.detalles)
            .selectinload(DetalleTicket.producto)
            .selectinload(Producto.categoria),
            selectinload(Ticket.usuario).selectinload(Usuario.departamento),
            selectinload(Ticket.prioridad),
            selectinload(Ticket.estado),
            selectinload(Ticket.sede),
        )
        .where(Ticket.ticket_id == ticket_id)
    )
    ticket = db.execute(consulta).scalars().first()
    if ticket is None:
        raise _ticket_no_encontrado()
    return ticket


def obtener_ticket_detalle(
    db: Session,
    ticket_id: int,
    identidad: IdentidadAutenticada | None = None,
    capacidades: CapacidadesAccion | None = None,
) -> TicketDetalleRespuesta:
    """Detalle del ticket con cabecera, items y campos resueltos (spec §6, D-13).

    Feature 013 (AC-18/AC-19): el alcance es el mismo que en el resto de
    operaciones de tickets —el Solicitante lee por el departamento actual del
    autor, Administrador y Bodeguero por institucion (y por sede el Bodeguero:
    otra sede o `sede_id` nulo -> **404**) y Superadmin con alcance global (la
    capa HTTP lo compone con `global_service.leer_global_unico` sobre la sesion
    de cada tenant)— y un ticket inexistente o fuera de alcance responde **404**
    identico, sin revelar existencia (D-8). Enmienda 03/Dic/2026
    (D-19/D-22/D-26/AC-36/AC-45): la lectura usa `modo="lectura"` del helper y
    **no concede escritura**; sin departamento resoluble, el Solicitante recibe
    **403** antes de leer (D-31). Solo lectura: no muta nada.

    Los campos de presentacion (`estado_nombre`, `prioridad_nombre`,
    `solicitante_*`, `departamento_nombre`, `sede_nombre`) se resuelven aqui,
    en la capa de servicios, para que el DTO no dependa de la vista ni de la
    capa HTTP (AGENTS §6).

    Feature 020 (AC-10/AC-11): `stock_disponible` se calcula con la misma
    simulacion greedy que usa la recepcion de compras
    (`compra_service.calcular_cobertura_tickets`). Es una propiedad derivada:
    no reserva stock, no cambia el estado del ticket y un ticket sin sede
    instantanea queda en `False`.

    Ampliacion 25/Nov/2026 (§9.8, AC-39): completa la base con el read model de
    proceso por el mismo helper del listado (`_cargar_proceso_tickets`) y agrega
    la linea de entrega (`entrega_confirmada_en` y `_por_*`) desde la fila
    `Cerrado -> Cerrado`. `estado_orden_cobertura` se deriva de las
    `asignaciones` ya cargadas (incluyen las OC canceladas) para no duplicar la
    consulta del listado; `asignaciones` y `cadena_productos` no cambian.
    """
    ticket = _cargar_ticket_para_detalle(db, ticket_id)
    _verificar_alcance_de_ticket(db, ticket, identidad, modo="lectura")

    solicitante = ticket.usuario
    departamento = solicitante.departamento if solicitante is not None else None
    respuesta = TicketDetalleRespuesta.model_validate(ticket)
    respuesta.estado_nombre = ticket.estado.nombre if ticket.estado else None
    respuesta.prioridad_nombre = (
        ticket.prioridad.nombre if ticket.prioridad else None
    )
    respuesta.solicitante_id = ticket.usuario_id
    respuesta.solicitante_nombre = solicitante.nombre if solicitante else None
    respuesta.solicitante_apellido = (
        solicitante.apellido if solicitante else None
    )
    respuesta.solicitante_correo = solicitante.correo if solicitante else None
    respuesta.departamento_nombre = (
        departamento.nombre_dep if departamento else None
    )
    respuesta.sede_nombre = ticket.sede.nombre if ticket.sede else None

    # Feature 021 (AC-5, D-7, DT-6): asignaciones y cadena por producto. La
    # lectura no cambia el alcance de la 013/017 ni `stock_disponible`.
    asignaciones_db = (
        db.execute(
            select(OrdenCompraTicket)
            .options(
                selectinload(OrdenCompraTicket.orden),
                selectinload(OrdenCompraTicket.producto),
            )
            .where(OrdenCompraTicket.ticket_id == ticket_id)
            .order_by(OrdenCompraTicket.orden_compra_ticket_id.asc())
        )
        .scalars()
        .all()
    )
    respuesta.asignaciones = [
        AsignacionTicketRespuesta(
            orden_compra_ticket_id=fila.orden_compra_ticket_id,
            orden_compra_id=fila.orden_compra_id,
            numero_oc=fila.orden.numero_oc if fila.orden else None,
            estado_orden=fila.orden.estado if fila.orden else "",
            producto_id=fila.producto_id,
            producto_nombre=fila.producto.nombre if fila.producto else "",
            cantidad_asignada=fila.cantidad_asignada,
            cantidad_faltante=fila.cantidad_faltante,
            fecha_asignacion=fila.fecha_asignacion,
        )
        for fila in asignaciones_db
        if fila.orden is not None
    ]

    # Ampliacion §9.8: el detalle reutiliza sus asignaciones para la cobertura
    # de OC (sin consulta extra) y el resto del read model se calcula igual que
    # en el listado, de modo que ambas vistas no puedan divergir (AC-39).
    proceso = _cargar_proceso_tickets(
        db,
        [ticket],
        coberturas_orden={
            ticket.ticket_id: _estado_orden_cobertura_de_asignaciones(
                asignaciones_db
            )
        },
    )[ticket.ticket_id]
    # Feature 016 (T10): el detalle hereda el campo aditivo y lo calcula con la
    # misma matriz que el listado, el `201` y la campana.
    _aplicar_proceso(
        respuesta,
        proceso,
        _calcular_accion_pendiente(
            ticket,
            proceso,
            identidad,
            capacidades,
            _institucion_para_acciones(db, identidad),
        ),
    )
    respuesta.entrega_confirmada_en = proceso.entrega_confirmada_en
    respuesta.entrega_confirmada_por_nombre = (
        proceso.entrega_confirmada_por_nombre
    )
    respuesta.entrega_confirmada_por_apellido = (
        proceso.entrega_confirmada_por_apellido
    )

    comprado: dict[int, int] = {}
    recibido: dict[int, int] = {}
    for fila in asignaciones_db:
        estado_orden = fila.orden.estado if fila.orden else None
        if estado_orden not in _ESTADOS_ORDEN_COMPRADO:
            continue
        comprado[fila.producto_id] = (
            comprado.get(fila.producto_id, 0) + fila.cantidad_asignada
        )
        if estado_orden == _ESTADO_ORDEN_RECIBIDA:
            recibido[fila.producto_id] = (
                recibido.get(fila.producto_id, 0) + fila.cantidad_asignada
            )

    estado_nombre = ticket.estado.nombre if ticket.estado else None
    es_terminal = estado_nombre in _ESTADOS_TERMINALES
    cubierto_stock: dict[int, int] = {}
    if not es_terminal and ticket.sede_id is not None:
        productos_del_ticket = {detalle.producto_id for detalle in ticket.detalles}
        claves = {
            (ticket.sede_id, producto_id)
            for producto_id in productos_del_ticket
        }
        for clave, simulaciones in compra_service._simular_claves(
            db, ticket.institucion_id, claves
        ).items():
            for simulacion in simulaciones:
                if simulacion.ticket_id == ticket_id:
                    cubierto_stock[clave[1]] = simulacion.cubierto_stock

    orden_productos: list[int] = []
    solicitado: dict[int, int] = {}
    entregado: dict[int, int] = {}
    nombres_producto: dict[int, str] = {}
    for detalle in ticket.detalles:
        producto_id = detalle.producto_id
        if producto_id not in solicitado:
            orden_productos.append(producto_id)
            solicitado[producto_id] = 0
            entregado[producto_id] = 0
            nombres_producto[producto_id] = (
                detalle.producto.nombre if detalle.producto else ""
            )
        solicitado[producto_id] += detalle.cantidad_solicitada
        entregado[producto_id] += detalle.cantidad_entregada or 0

    respuesta.cadena_productos = []
    for producto_id in orden_productos:
        if es_terminal:
            faltante = 0
        else:
            pendiente = comprado.get(producto_id, 0) - recibido.get(
                producto_id, 0
            )
            base = max(0, solicitado[producto_id] - entregado[producto_id])
            faltante = max(
                0,
                base - pendiente - cubierto_stock.get(producto_id, 0),
            )
        respuesta.cadena_productos.append(
            CadenaProductoTicketRespuesta(
                producto_id=producto_id,
                producto_nombre=nombres_producto[producto_id],
                solicitado=solicitado[producto_id],
                comprado=comprado.get(producto_id, 0),
                recibido=recibido.get(producto_id, 0),
                entregado=entregado[producto_id],
                faltante=faltante,
            )
        )
    return respuesta


def _fila_historial_a_respuesta(
    fila: HistorialTransicionTicket,
) -> HistorialTransicionRespuesta:
    """DTO de una fila del historial con sus estados y actor resueltos (AC-9)."""
    estado_origen = fila.estado_origen
    estado_destino = fila.estado_destino
    usuario = fila.usuario
    # Feature 021 (AC-6): la OC de desbloqueo se expone con su numero resuelto;
    # el resto de las transiciones la dejan nula. Se conserva aunque la OC se
    # cancele despues: es auditoria, no cobertura viva.
    orden_compra = fila.orden_compra
    return HistorialTransicionRespuesta(
        historial_transicion_id=fila.historial_transicion_id,
        ticket_id=fila.ticket_id,
        estado_origen_id=fila.estado_origen_id,
        estado_destino_id=fila.estado_destino_id,
        usuario_id=fila.usuario_id,
        fecha_transicion=fila.fecha_transicion,
        motivo=fila.motivo,
        estado_origen_nombre=estado_origen.nombre if estado_origen else None,
        estado_destino_nombre=estado_destino.nombre if estado_destino else None,
        usuario_nombre=usuario.nombre if usuario else None,
        usuario_apellido=usuario.apellido if usuario else None,
        orden_compra_id=fila.orden_compra_id,
        numero_oc=orden_compra.numero_oc if orden_compra else None,
    )


def obtener_historial_ticket(
    db: Session, ticket_id: int, identidad: IdentidadAutenticada | None = None
) -> List[HistorialTransicionRespuesta]:
    """Transiciones del ticket en orden determinista (spec §6, AC-9/AC-10).

    Mismo alcance por rol que el detalle (AC-18/AC-19): 404 identico para
    inexistente y fuera de alcance; Superadmin global via la capa HTTP. El
    orden es `fecha_transicion DESC, historial_transicion_id DESC` (mas
    reciente primero, desempate estable por id ante timestamps iguales de
    SQLite, que no tiene subsegundos). Un ticket sin transiciones devuelve la
    lista vacia; un ticket legado previo a la 013 no inventa filas (AC-12).

    Es la unica lectura del historial: no hay operacion publica de creacion,
    edicion o borrado de sus filas (AC-10). Las relaciones `estado_origen`,
    `estado_destino` y `usuario` se precargan eager para resolver los nombres
    de presentacion en un numero fijo de consultas y sin depender de sesiones
    ya cerradas (lector global del Superadmin).
    """
    ticket = db.get(Ticket, ticket_id)
    if ticket is None:
        raise _ticket_no_encontrado()
    _verificar_alcance_de_ticket(db, ticket, identidad, modo="lectura")

    consulta = (
        select(HistorialTransicionTicket)
        .options(
            selectinload(HistorialTransicionTicket.estado_origen),
            selectinload(HistorialTransicionTicket.estado_destino),
            selectinload(HistorialTransicionTicket.usuario),
            selectinload(HistorialTransicionTicket.orden_compra),
        )
        .where(HistorialTransicionTicket.ticket_id == ticket_id)
        .order_by(
            HistorialTransicionTicket.fecha_transicion.desc(),
            HistorialTransicionTicket.historial_transicion_id.desc(),
        )
    )
    return [
        _fila_historial_a_respuesta(fila)
        for fila in db.execute(consulta).scalars().all()
    ]
