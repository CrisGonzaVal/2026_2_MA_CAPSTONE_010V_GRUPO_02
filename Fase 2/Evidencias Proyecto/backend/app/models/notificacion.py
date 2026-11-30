"""Modelo de notificaciones in-app (Feature 016).

`Notificacion` es la **22.ª entidad de dominio** y el registro personal y
persistente de los cambios de pedido que involucran a cada usuario. La
justificacion aprobada vive en `docs/spec/stack.md` §1.4 y en la spec 016
(D-1 a D-3, §7): una fila por destinatario y mutacion, con el hecho (tipo,
ticket, actor y motivo), no una copia del mensaje; el titulo y el mensaje se
componen en la lectura.

La tabla se crea en cada esquema tenant y, por paridad estructural del DDL
canonico, en `control` (vacia). Las FKs son locales al esquema: la compuesta
`(institucion_id, ticket_id) -> ticket` impide apuntar a un pedido de otra
institucion y las dos simples a `usuario` distinguen destinatario y actor.
`actor_usuario_id` es `NOT NULL` porque todas las acciones del catalogo tienen
actor (spec D-3).
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    TIMESTAMP,
    Boolean,
    CheckConstraint,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    false,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.database import Base

#: Catalogo cerrado de tipos (spec §5). Es la fuente unica que comparten el
#: `CHECK` del DDL, el modelo y el servicio de notificaciones.
TIPOS_NOTIFICACION: tuple[str, ...] = (
    "pedido_creado",
    "pedido_editado",
    "pedido_aprobado",
    "pedido_retirado",
    "pedido_confirmado",
    "pedido_anulado",
    "pedido_rechazado",
    "pedido_cambio_estado",
    "pedido_desbloqueado",
)

_TIPOS_SQL = ", ".join(f"'{tipo}'" for tipo in TIPOS_NOTIFICACION)


class Notificacion(Base):
    """Aviso personal de un pedido para un destinatario (Feature 016).

    Una fila por mutacion y destinatario; el actor queda excluido por el
    servicio. `detalle` guarda solo el motivo de anulacion/rechazo (el resto lo
    deja nulo) y el estado de lectura es por usuario.
    """

    __tablename__ = "notificacion"
    __table_args__ = (
        ForeignKeyConstraint(
            ["institucion_id"],
            ["institucion.institucion_id"],
            name="notificacion_institucion_fk",
        ),
        ForeignKeyConstraint(
            ["usuario_id"],
            ["usuario.usuario_id"],
            name="notificacion_usuario_fk",
        ),
        ForeignKeyConstraint(
            ["actor_usuario_id"],
            ["usuario.usuario_id"],
            name="notificacion_actor_fk",
        ),
        # Un aviso no puede apuntar a un pedido de otra institucion.
        ForeignKeyConstraint(
            ["institucion_id", "ticket_id"],
            ["ticket.institucion_id", "ticket.ticket_id"],
            name="notificacion_ticket_institucion_fk",
        ),
        CheckConstraint(
            f"tipo IN ({_TIPOS_SQL})",
            name="notificacion_tipo_ck",
        ),
        CheckConstraint(
            "tipo NOT IN ('pedido_anulado', 'pedido_rechazado') "
            "OR detalle IS NOT NULL",
            name="notificacion_detalle_ck",
        ),
        CheckConstraint(
            "(leida = FALSE AND fecha_lectura IS NULL) "
            "OR (leida = TRUE AND fecha_lectura IS NOT NULL)",
            name="notificacion_lectura_ck",
        ),
        CheckConstraint(
            "fecha_lectura IS NULL OR fecha_lectura >= fecha_creacion",
            name="notificacion_fecha_lectura_ck",
        ),
    )

    notificacion_id: Mapped[int] = mapped_column(
        Integer, primary_key=True, index=True, autoincrement=True
    )
    #: Ancla institucional del aviso; se deriva del ticket.
    institucion_id: Mapped[str] = mapped_column(String(20), nullable=False)
    #: Destinatario del aviso.
    usuario_id: Mapped[int] = mapped_column(Integer, nullable=False)
    #: Pedido del aviso (FK compuesta con `institucion_id`).
    ticket_id: Mapped[int] = mapped_column(Integer, nullable=False)
    tipo: Mapped[str] = mapped_column(String(40), nullable=False)
    #: Quien ejecuto la mutacion; nunca es el destinatario (actor excluido).
    actor_usuario_id: Mapped[int] = mapped_column(Integer, nullable=False)
    #: Motivo de anulacion/rechazo (obligatorio para esos dos tipos).
    detalle: Mapped[str | None] = mapped_column(String(500), nullable=True)
    leida: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=false()
    )
    fecha_creacion: Mapped[datetime] = mapped_column(
        TIMESTAMP, nullable=False, server_default=func.current_timestamp()
    )
    #: Se sella al marcar leida; nula mientras no se lea.
    fecha_lectura: Mapped[datetime | None] = mapped_column(TIMESTAMP, nullable=True)

    # Relaciones fijadas a los ids simples con `primaryjoin` explicito: hay dos
    # FK a `usuario` (destinatario y actor) y una compuesta a `ticket`, asi que
    # `foreign_keys` evita depender del orden de las claves.
    ticket = relationship(
        "Ticket",
        primaryjoin="Notificacion.ticket_id == Ticket.ticket_id",
        foreign_keys="Notificacion.ticket_id",
    )
    usuario = relationship(
        "Usuario",
        primaryjoin="Notificacion.usuario_id == Usuario.usuario_id",
        foreign_keys="Notificacion.usuario_id",
    )
    actor = relationship(
        "Usuario",
        primaryjoin="Notificacion.actor_usuario_id == Usuario.usuario_id",
        foreign_keys="Notificacion.actor_usuario_id",
    )


#: Indices de §7.1: contador de no leidas, lista completa paginada y lado
#: referenciante de la FK compuesta. El orden descendente acompaña el
#: `ORDER BY fecha_creacion DESC, notificacion_id DESC`.
Index(
    "notificacion_usuario_leida_fecha_idx",
    Notificacion.usuario_id,
    Notificacion.leida,
    Notificacion.fecha_creacion.desc(),
    Notificacion.notificacion_id.desc(),
)
Index(
    "notificacion_usuario_fecha_idx",
    Notificacion.usuario_id,
    Notificacion.fecha_creacion.desc(),
    Notificacion.notificacion_id.desc(),
)
Index(
    "notificacion_institucion_ticket_idx",
    Notificacion.institucion_id,
    Notificacion.ticket_id,
)
