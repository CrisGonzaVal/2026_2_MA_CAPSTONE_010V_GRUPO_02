"""DTOs de notificaciones in-app (Feature 016, spec §8).

El contrato es cerrado y personal: la campana recibe `no_leidas`, `total` y la
pagina de notificaciones del usuario autenticado; marcar una exige `leida=true`
(solo existe «marcar leida», no «marcar no leida»); marcar todas no lleva
cuerpo. `titulo` y `mensaje` no son columnas: los compone el servicio al leer
(D-3) y por eso el DTO no los declara con `from_attributes` en exclusiva, sino
como un read model que se construye en `notificacion_service`.

`accion_pendiente` es calculada por T10/T16 (matriz de §6 y contador); el
campo es aditivo para no cambiar el contrato.
"""

from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


class NotificacionRespuesta(BaseModel):
    """Item de la campana y de la respuesta de «marcar leida» (spec §8.1)."""

    model_config = ConfigDict(from_attributes=True)

    notificacion_id: int
    tipo: str = Field(
        description="Tipo técnico del catálogo cerrado de §5 (p. ej. `pedido_creado`)."
    )
    titulo: str = Field(
        description="Título derivado del tipo, el ticket, el actor y el motivo."
    )
    mensaje: str = Field(
        description=(
            "Mensaje derivado al leer; no se persiste ni se expone `detalle` por "
            "separado porque ya se incorpora aquí."
        )
    )
    ticket_id: int = Field(description="Pedido al que enlaza el aviso.")
    leida: bool
    fecha_creacion: datetime
    fecha_lectura: Optional[datetime] = Field(
        default=None,
        description="Sello de lectura; nulo mientras la notificación no se lea.",
    )
    accion_pendiente: Optional[str] = Field(
        default=None,
        description=(
            "Acción vigente del destinatario sobre el ticket (`aprobar`, "
            "`retirar`, `esperar_stock` o `confirmar_entrega`); `None` si no "
            "hay o si la capacidad de la mutación está apagada."
        ),
    )


class NotificacionesRespuesta(BaseModel):
    """Respuesta de `GET /api/v1/notificaciones/` (spec §8.1)."""

    no_leidas: int = Field(
        description="Total de no leídas del usuario, no solo de la página."
    )
    total: int = Field(description="Total de notificaciones del usuario.")
    notificaciones: List[NotificacionRespuesta] = Field(
        description=(
            "Página ordenada por `fecha_creacion DESC, notificacion_id DESC`."
        )
    )


class MarcarLeidaSolicitud(BaseModel):
    """Cuerpo de `PATCH /api/v1/notificaciones/{notificacion_id}` (spec §8.2).

    Solo existe «marcar leída»: `false` y cualquier campo extra responden 422.
    """

    model_config = ConfigDict(extra="forbid")

    leida: Literal[True] = Field(
        description="Debe ser `true`; no existe la operación de marcar no leída."
    )


class MarcarLeidaRespuesta(BaseModel):
    """Respuesta de `PATCH /api/v1/notificaciones/{notificacion_id}` (spec §8.2)."""

    notificacion: NotificacionRespuesta
    no_leidas: int = Field(
        description=(
            "Contador real posterior del usuario; puede ser mayor que 0 si "
            "llegó una notificación concurrente."
        )
    )


class MarcarTodasRespuesta(BaseModel):
    """Respuesta de `PATCH /api/v1/notificaciones/leidas` (spec §8.3)."""

    actualizadas: int = Field(
        description="Filas no leídas del usuario que cambiaron a leídas."
    )
    no_leidas: int = Field(
        description=(
            "Contador real posterior a la operación; normalmente 0, pero puede "
            "ser > 0 si una notificación concurrente llegó después del UPDATE."
        )
    )
