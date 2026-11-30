from datetime import datetime
from typing import Annotated, List, Optional

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.schemas.producto_schema import ProductoRespuesta


class DetalleTicketCrear(BaseModel):
    model_config = ConfigDict(extra="forbid")

    producto_id: int = Field(
        ge=1, description="Producto pedido. Debe existir en el catalogo."
    )
    cantidad_solicitada: int = Field(
        gt=0,
        description="Unidades pedidas. Es una peticion, no una entrega: puede exceder el stock.",
    )


class DetalleTicketRespuesta(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    detalle_ticket_id: int
    producto_id: int
    cantidad_solicitada: int
    cantidad_entregada: int
    producto: Optional[ProductoRespuesta] = None


class TicketCrear(BaseModel):
    """Payload de `POST /api/v1/tickets/`.

    Enmienda D-33 (003) / D-7 (008): `usuario_id` es **opcional e ignorado**. La
    autoria del ticket la fija el servidor con la identidad autenticada, sea cual
    sea el rol autorizado; enviar un id propio, ajeno o inexistente no cambia el
    autor ni produce 404/422/403. Se conserva en el contrato solo por compatibilidad
    de los clientes existentes.
    """

    model_config = ConfigDict(extra="forbid")

    usuario_id: Optional[int] = Field(
        default=None,
        description=(
            "Opcional e **ignorado**: la autoria queda fijada por el servidor con "
            "la identidad autenticada. Enviarlo (propio, ajeno o inexistente) no "
            "cambia el autor ni produce 404/422/403."
        ),
    )
    prioridad_id: int = Field(
        ge=1, description="Prioridad. Debe existir en `prioridad`."
    )
    estado_id: int = Field(
        ge=1,
        description=(
            "Estado inicial. Obligatorio: debe ser el id del estado `EnRevision` "
            "del catalogo —el ticket nace siempre ahi (D-27/AC-51)—; cualquier "
            "otro estado existente responde **409**."
        ),
    )
    asunto: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=3, max_length=150)
    ] = Field(description="Titulo breve del requerimiento.")
    descripcion: Optional[str] = Field(
        default=None,
        max_length=500,
        description="Justificacion del requerimiento.",
    )
    detalles: List[DetalleTicketCrear] = Field(
        min_length=1,
        description="Al menos una linea de detalle. Vacio es un 422, no un ticket sin items.",
    )


class TicketActualizarEstado(BaseModel):
    model_config = ConfigDict(extra="forbid")

    estado_id: int = Field(ge=1)


class TicketRetiro(BaseModel):
    """Payload minimo de `POST /tickets/{ticket_id}/retiro` (D-29/AC-55).

    La sesion Clerk y el permiso de rol se resuelven en la ruta. El actor del
    retiro viaja explicito en el cuerpo y solo se valida su existencia: no se
    persiste en `movimiento_inventario` ni se le atribuye el historial.
    """

    model_config = ConfigDict(extra="forbid")

    usuario_id: int = Field(
        ge=1, description="Actor que retira. Debe existir en `usuario`."
    )


class TicketMotivo(BaseModel):
    """Payload de `POST /tickets/{ticket_id}/anulacion` y `.../rechazo`.

    Feature 013 (spec D-6, plan decision 3): `motivo` se declara **sin**
    restriccion de vacio/longitud en Pydantic. La validacion (no vacio, hasta
    `LONGITUD_MAXIMA_MOTIVO` = 500) es del servicio, que responde 422: si el
    schema rechazara el payload, el 422 se dispararia antes del handler y se
    adelantaria al 404 (ticket inexistente o fuera de alcance) y al 409
    (estado actual inadmisible) del orden 404 -> 409 -> 422 del AC-7.
    """

    motivo: str = Field(
        description=(
            "Motivo obligatorio de la anulacion o el rechazo. No puede estar "
            "vacio ni exceder los 500 caracteres (lo valida el servicio)."
        )
    )


class TicketEditar(BaseModel):
    """Payload de `PUT /tickets/{ticket_id}` (Feature 013, spec D-9).

    Equivalente al del alta, menos la autoría: no lleva `usuario_id` (el
    solicitante no cambia), ni `estado_id` (solo se edita en `EnRevision`), ni
    sede ni institucion (intactas). El **conjunto completo** de detalles
    reemplaza al previo (plan decision 7). La forma se valida aqui (422) y
    las referencias en el servicio (404), que escribe cabecera y detalles en
    una sola transaccion (AC-13…AC-15).
    """

    model_config = ConfigDict(extra="forbid")

    asunto: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=3, max_length=150)
    ] = Field(description="Titulo breve del requerimiento.")
    descripcion: Optional[str] = Field(
        default=None,
        max_length=500,
        description="Justificacion del requerimiento.",
    )
    prioridad_id: int = Field(
        ge=1, description="Prioridad. Debe existir en `prioridad`."
    )
    detalles: List[DetalleTicketCrear] = Field(
        min_length=1,
        description=(
            "Al menos una linea de detalle. El conjunto reemplaza al previo "
            "por completo; vacio es un 422."
        ),
    )


class GestorProcesoRespuesta(BaseModel):
    """Ultimo actor de un rol que gestiono el pedido (Feature 013, D-23).

    Read model de `historial_transicion_ticket` + `usuario`: nombre y apellido
    del usuario cuyo rol **vigente** es el consultado. No es una entidad ORM ni
    se persiste; lo arma `ticket_service` al construir el read model.
    """

    model_config = ConfigDict(from_attributes=True)

    usuario_id: int = Field(
        description="Usuario del historial que gestiono el pedido."
    )
    nombre: str = Field(description="Nombre del usuario.")
    apellido: str = Field(description="Apellido del usuario.")


class TicketRespuesta(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    ticket_id: int
    usuario_id: int
    prioridad_id: int
    estado_id: int
    asunto: str
    descripcion: Optional[str] = None
    fecha_creacion: datetime
    fecha_cierre: Optional[datetime] = None
    #: Instantanea de la sede del departamento al crearse el ticket (Feature 011,
    #: spec D-5/AC-9). La expone el alta y el despacho; los tickets legados sin
    #: migrar la conservan en `None`.
    sede_id: Optional[int] = None
    #: Feature 013 (ampliacion §9.8, D-21): etiqueta de proceso derivada por el
    #: servidor para el listado y el detalle. No es un estado canonico ni se
    #: persiste; la precedencia vive en `ticket_proceso.derivar_etiqueta`.
    etiqueta_proceso: str = Field(
        default="",
        description=(
            "Etiqueta de proceso derivada (p. ej. «En revisión»). No es un "
            "estado canónico ni se persiste."
        ),
    )
    explicacion_proceso: str = Field(
        default="",
        description=(
            "Frase corta que dice qué falta o qué sigue en el proceso del pedido."
        ),
    )
    estado_orden_cobertura: Optional[str] = Field(
        default=None,
        description=(
            "Estado de la OC activa más avanzada que cubre el pedido "
            "(`Recibida`, `Facturada` o `Emitida`); `None` si no hay."
        ),
    )
    # Feature 020 (AC-10/AC-11): propiedad calculada con la misma simulacion
    # greedy que usa la recepcion de compras. No es columna ni cambia el estado.
    # La ampliacion de la 013 la sube a la base para exponerla tambien en el
    # listado; el detalle la hereda y no la duplica.
    stock_disponible: bool = Field(
        default=False,
        description=(
            "True si el saldo de la sede cubre todos los detalles del ticket "
            "segun prioridad y FIFO; no reserva stock ni muta el ticket."
        ),
    )
    entrega_confirmada: bool = Field(
        default=False,
        description=(
            "True si el Solicitante dueño ya confirmó la entrega; la etiqueta "
            "pasa a «Entregado» sin cambiar el estado canónico."
        ),
    )
    #: Feature 016 (D-6/AC-12): acción vigente del usuario sobre el pedido.
    #: Es derivada y aditiva: no cambia el estado, el stock ni la confirmación.
    accion_pendiente: Optional[str] = Field(
        default=None,
        description=(
            "Acción vigente del usuario sobre el pedido: `aprobar`, `retirar`, "
            "`esperar_stock` o `confirmar_entrega`; `None` si no hay o si la "
            "capacidad de la mutación (`kanban`/`tickets`) está apagada."
        ),
    )
    gestionado_por_bodeguero: Optional[GestorProcesoRespuesta] = Field(
        default=None,
        description=(
            "Último usuario con rol vigente Bodeguero que gestionó el pedido; "
            "`None` si no hay."
        ),
    )
    gestionado_por_administrador: Optional[GestorProcesoRespuesta] = Field(
        default=None,
        description=(
            "Último usuario con rol vigente Administrador que gestionó el "
            "pedido; `None` si no hay."
        ),
    )
    detalles: List[DetalleTicketRespuesta] = []


class AccionesPendientesRespuesta(BaseModel):
    """Conteo de tickets accionables del usuario (Feature 016, enmienda AC-27).

    Respuesta de `GET /api/v1/tickets/acciones-pendientes`. Es un contador de
    **tickets**, no de notificaciones ni de avisos no leidos: reutiliza el
    `accion_pendiente` del pedido (D-6/D-16) y no expone ids ni asuntos. No
    incluye `esperar_stock` (estado neutro) ni `None`.
    """

    total: int = Field(
        ge=0,
        description=(
            "Numero de tickets con `accion_pendiente` en `aprobar`, `retirar` o "
            "`confirmar_entrega` para el usuario actual; excluye "
            "`esperar_stock` y las notificaciones."
        ),
    )


class AsignacionTicketRespuesta(BaseModel):
    """OC que cubre un pedido (Feature 021, AC-5).

    Read model de `orden_compra_ticket` + `orden_compra`: incluye las filas de
    OC canceladas para auditoria, marcadas por `estado_orden`. La UI no las suma
    a la cobertura activa. Los nombres se resuelven en `ticket_service`.
    """

    orden_compra_ticket_id: int
    orden_compra_id: int
    numero_oc: Optional[str] = None
    estado_orden: str
    producto_id: int
    producto_nombre: str
    cantidad_asignada: int
    cantidad_faltante: int
    fecha_asignacion: datetime


class CadenaProductoTicketRespuesta(BaseModel):
    """Avance por producto del pedido (Feature 021, D-7/AC-5).

    `comprado` suma las asignaciones de OC activas (`Emitida` + `Facturada` +
    `Recibida`); `recibido`, solo las `Recibida`; `entregado`, la cantidad ya
    despachada. `faltante` es 0 en un pedido terminal y, si no, la necesidad
    neta viva despues del stock parcial y los planes pendientes.
    """

    producto_id: int
    producto_nombre: str
    solicitado: int
    comprado: int
    recibido: int
    entregado: int
    faltante: int


class TicketDetalleRespuesta(TicketRespuesta):
    """Detalle completo de `GET /api/v1/tickets/{ticket_id}` (Feature 013).

    Extiende `TicketRespuesta` (cabecera + fechas + items con su `producto`
    anidado) con los campos resueltos que la vista de detalle necesita para
    presentar el ticket sin cruzar catalogos (spec §6, D-13, AC-23): estado,
    prioridad, solicitante con su departamento, y la sede instantanea. Son
    columnas de tablas relacionadas, no de `ticket`, por lo que los puebla
    `ticket_service.obtener_ticket_detalle` y no `from_attributes`.

    La Feature 021 agrega `asignaciones` (OC que cubren el pedido, incluidas las
    canceladas) y `cadena_productos` (solicitado → comprado → recibido →
    entregado → faltante). Ambas listas son lecturas derivadas: no cambian el
    estado del pedido ni `stock_disponible`.

    La ampliación del 25/Nov/2026 (§9.8) agrega la línea de entrega
    (`entrega_confirmada_en` y `_por_*`) y hereda `stock_disponible` de
    `TicketRespuesta`, donde vive desde entonces para no duplicarlo.
    """

    estado_nombre: Optional[str] = Field(
        default=None, description="Nombre canónico del estado actual del ticket."
    )
    prioridad_nombre: Optional[str] = Field(
        default=None, description="Nombre de la prioridad del ticket."
    )
    solicitante_id: Optional[int] = Field(
        default=None, description="Usuario solicitante (espejo de `usuario_id`)."
    )
    solicitante_nombre: Optional[str] = None
    solicitante_apellido: Optional[str] = None
    solicitante_correo: Optional[str] = None
    departamento_nombre: Optional[str] = Field(
        default=None, description="Departamento del solicitante."
    )
    sede_nombre: Optional[str] = Field(
        default=None,
        description=(
            "Nombre de la sede instantanea del ticket (`sede_id`); `None` en un "
            "ticket legado sin instantanea."
        ),
    )
    # Feature 013 (ampliacion §9.8, D-25): linea «Entregado el … por …». Se
    # derivan de la fila `Cerrado → Cerrado` con el motivo canonico del
    # historial; el estado canonico no cambia y `fecha_cierre` no se toca.
    entrega_confirmada_en: Optional[datetime] = Field(
        default=None,
        description=(
            "Fecha del servidor de la confirmación de entrega; `None` si el "
            "pedido no está confirmado."
        ),
    )
    entrega_confirmada_por_nombre: Optional[str] = Field(
        default=None,
        description="Nombre del Solicitante que confirmó la entrega.",
    )
    entrega_confirmada_por_apellido: Optional[str] = Field(
        default=None,
        description="Apellido del Solicitante que confirmó la entrega.",
    )
    #: Feature 021: OC que cubren el pedido, incluidas las canceladas.
    asignaciones: List[AsignacionTicketRespuesta] = []
    #: Feature 021: avance por producto (D-7). Una fila por detalle del pedido.
    cadena_productos: List[CadenaProductoTicketRespuesta] = []


class HistorialTransicionRespuesta(BaseModel):
    """Fila de `GET /api/v1/tickets/{ticket_id}/historial` (Feature 013).

    Read model de `historial_transicion_ticket` (spec §6, AC-9/AC-10): los
    siete campos tabulares mas los resueltos de presentación (`*_nombre`) que
    la vista de detalle usa para mostrar el historial legible —actor y
    de→a— sin cruzar catalogos. `estado_origen_id` es nulo **solo** en la fila
    de creación del ticket. La lectura es de solo escritura en el servidor y
    ordena de forma determinista (spec §6): `fecha_transicion DESC,
    historial_transicion_id DESC`.
    """

    model_config = ConfigDict(from_attributes=True)

    historial_transicion_id: int
    ticket_id: int
    estado_origen_id: Optional[int] = None
    estado_destino_id: int
    usuario_id: int
    fecha_transicion: datetime
    motivo: Optional[str] = Field(
        default=None,
        description=(
            "Motivo literal de la anulación o el rechazo; nulo en creación, "
            "cambio de estado y despacho."
        ),
    )
    estado_origen_nombre: Optional[str] = None
    estado_destino_nombre: Optional[str] = None
    usuario_nombre: Optional[str] = None
    usuario_apellido: Optional[str] = None
    #: Feature 021: OC que desbloqueo el pedido en la recepcion. Nulo en el
    #: resto de las transiciones. `numero_oc` lo resuelve el servicio.
    orden_compra_id: Optional[int] = None
    numero_oc: Optional[str] = None


class PrioridadRespuesta(BaseModel):
    """Proyeccion de la tabla `prioridad`, que solo tiene tres columnas."""

    model_config = ConfigDict(from_attributes=True)

    prioridad_id: int
    nombre: str
    descripcion: Optional[str] = None


class EstadoTicketRespuesta(BaseModel):
    """Proyeccion de la tabla `estado_ticket`."""

    model_config = ConfigDict(from_attributes=True)

    estado_id: int
    nombre: str
    descripcion: Optional[str] = None


class ProductoCatalogoRespuesta(BaseModel):
    """Read model de `producto` + `categoria` + stock agregado. Sin
    `from_attributes` porque `categoria_nombre` y `stock_total` no son columnas
    de la entidad: los arma `ticket_service.obtener_catalogos()`.

    Feature 008 (AC-8): `institucion_id` atribuye cada producto a su institucion,
    de modo que la lectura global de Superadmin no mezcle registros homonimos de
    instituciones distintas. Para un rol limitado coincide con su institucion.

    Feature 011 (D-2/D-6): `stock_total` es la suma de los saldos por sede del
    tenant (nunca del inventario departamental legado) y `es_critico` se evalua
    **por sede**: alguna sede en o bajo el minimo marca el producto.
    """

    producto_id: int
    nombre: str
    unidad_medida: Optional[str] = None
    categoria_nombre: str
    stock_total: int
    es_critico: bool
    institucion_id: Optional[str] = None


class SolicitanteRespuesta(BaseModel):
    """Read model de `usuario` + `departamento`. Sin `from_attributes` porque
    `departamento_nombre` no es una columna de `usuario`."""

    usuario_id: int
    nombre: str
    apellido: str
    correo: str
    departamento_nombre: str


class CatalogosTicketRespuesta(BaseModel):
    """Las cuatro listas salen siempre, aunque esten vacias: el formulario
    distingue "no hay catalogo" de "el backend no respondio", y para eso hace
    falta la clave presente con lista vacia."""

    prioridades: List[PrioridadRespuesta]
    estados: List[EstadoTicketRespuesta]
    productos: List[ProductoCatalogoRespuesta]
    solicitantes: List[SolicitanteRespuesta]
