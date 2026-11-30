"""Pruebas unitarias de la Feature 016: modelo, DTOs y textos derivados.

T1 dejo el modelo `Notificacion` en la metadata SQLite y el catalogo cerrado de
nueve tipos. T2 agrega los DTOs, la validacion del cuerpo de «marcar leida» y
la composicion del titulo y el mensaje (D-3/TD-7), sin tocar la base: los textos
se derivan del hecho guardado (tipo, ticket, actor y motivo), no de una copia.

El catalogo del codigo se contrasta con el `CHECK` real de
`database/01_esquema.sql` (bloques de `control` y de la plantilla tenant), de
modo que una modificacion del DDL que no llegue al modelo rompa esta prueba.
La estructura de columnas, FKs e indices se acredita en el gated PostgreSQL
`tests/funcional/sistema/test_notificaciones_postgres_016.py`.
"""

import re
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from app.db.database import Base
from app.models import Notificacion, TIPOS_NOTIFICACION
from app.schemas.notificacion_schema import (
    MarcarLeidaRespuesta,
    MarcarLeidaSolicitud,
    MarcarTodasRespuesta,
    NotificacionRespuesta,
    NotificacionesRespuesta,
)
from app.services import notificacion_service

RAIZ = Path(__file__).resolve().parents[4]
ESQUEMA_SQL = RAIZ / "database" / "01_esquema.sql"

COLUMNAS_NOTIFICACION = {
    "notificacion_id",
    "institucion_id",
    "usuario_id",
    "ticket_id",
    "tipo",
    "actor_usuario_id",
    "detalle",
    "leida",
    "fecha_creacion",
    "fecha_lectura",
}

TIPOS_ESPERADOS = (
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


# ---------------------------------------------------------------------------
# T1: modelo y catalogo
# ---------------------------------------------------------------------------


def test_notificacion_se_registra_en_la_metadata():
    """AC-1: el modelo importable y su tabla forman parte de `Base.metadata`."""
    assert "notificacion" in Base.metadata.tables
    tabla = Base.metadata.tables["notificacion"]
    assert tabla is Notificacion.__table__
    assert COLUMNAS_NOTIFICACION <= set(tabla.columns.keys())
    assert not tabla.columns["actor_usuario_id"].nullable
    assert not tabla.columns["usuario_id"].nullable
    assert not tabla.columns["institucion_id"].nullable
    assert not tabla.columns["ticket_id"].nullable
    assert not tabla.columns["tipo"].nullable
    assert not tabla.columns["leida"].nullable
    assert tabla.columns["detalle"].nullable
    assert tabla.columns["fecha_lectura"].nullable


def test_catalogo_de_tipos_coincide_con_el_check_del_ddl():
    """AC-2: el codigo y el `CHECK` comparten la misma lista cerrada."""
    assert TIPOS_NOTIFICACION == TIPOS_ESPERADOS

    checks = {
        restriccion.name: str(restriccion.sqltext)
        for restriccion in Notificacion.__table__.constraints
        if restriccion.__class__.__name__ == "CheckConstraint"
    }
    assert {
        "notificacion_tipo_ck",
        "notificacion_detalle_ck",
        "notificacion_lectura_ck",
        "notificacion_fecha_lectura_ck",
    } <= set(checks)
    for tipo in TIPOS_ESPERADOS:
        assert f"'{tipo}'" in checks["notificacion_tipo_ck"], tipo


def test_catalogo_del_codigo_coincide_con_los_dos_checks_del_ddl():
    """T2/AC-2: la lista del modelo y los dos `CHECK` reales del DDL son iguales.

    `01_esquema.sql` declara el `CHECK` en `control` y en la plantilla tenant.
    El bloque de la plantilla usa comillas escapadas por ser un literal SQL, por
    eso se normalizan antes de extraer los tipos.
    """
    texto = ESQUEMA_SQL.read_text(encoding="utf-8")
    bloques = re.findall(
        r"CONSTRAINT notificacion_tipo_ck CHECK \(tipo IN \((.*?)\)\)",
        texto,
        flags=re.S,
    )

    assert len(bloques) == 2, "control y plantilla tenant declaran el CHECK"
    for bloque in bloques:
        normalizado = bloque.replace("''", "'")
        tipos = [
            valor.strip()
            for valor in re.findall(r"'([^']+)'", normalizado)
            if valor.strip()
        ]
        assert tuple(tipos) == TIPOS_ESPERADOS


def test_notificacion_declara_los_tres_indices():
    """AC-2: los indices del contador, la lista y el ticket existen en el ORM."""
    nombres = {indice.name for indice in Notificacion.__table__.indexes}
    assert {
        "notificacion_usuario_leida_fecha_idx",
        "notificacion_usuario_fecha_idx",
        "notificacion_institucion_ticket_idx",
    } <= nombres


# ---------------------------------------------------------------------------
# T2: DTOs del contrato de §8
# ---------------------------------------------------------------------------


def test_notificacion_respuesta_declara_los_nueve_campos_del_contrato():
    """AC-3: el item de la campana expone el contrato cerrado de §8.1."""
    assert set(NotificacionRespuesta.model_fields) == {
        "notificacion_id",
        "tipo",
        "titulo",
        "mensaje",
        "ticket_id",
        "leida",
        "fecha_creacion",
        "fecha_lectura",
        "accion_pendiente",
    }
    assert not NotificacionRespuesta.model_fields["accion_pendiente"].is_required()


def test_respuestas_de_listado_marcado_declaran_sus_campos():
    """AC-3/AC-4/AC-5: contadores y cargas de las tres operaciones."""
    assert set(NotificacionesRespuesta.model_fields) == {
        "no_leidas",
        "total",
        "notificaciones",
    }
    assert set(MarcarLeidaSolicitud.model_fields) == {"leida"}
    assert set(MarcarLeidaRespuesta.model_fields) == {"notificacion", "no_leidas"}
    assert set(MarcarTodasRespuesta.model_fields) == {"actualizadas", "no_leidas"}


def test_marcar_leida_solicitud_solo_acepta_true_y_rechaza_extras():
    """AC-4: `false`, otro valor o un campo extra responden 422 en el contrato."""
    assert MarcarLeidaSolicitud(leida=True).leida is True
    with pytest.raises(ValidationError):
        MarcarLeidaSolicitud(leida=False)
    with pytest.raises(ValidationError):
        MarcarLeidaSolicitud(leida="true")
    with pytest.raises(ValidationError):
        MarcarLeidaSolicitud(leida=True, usuario_id=2)


def test_accion_pendiente_queda_nula_hasta_la_matriz_de_t10():
    """T2 deja el seam de `accion_pendiente`: la campana aun no calcula acciones."""
    ahora = datetime(2026, 11, 29, 12, 0, 0)
    respuesta = NotificacionRespuesta(
        notificacion_id=1,
        tipo="pedido_aprobado",
        titulo="Pedido aprobado",
        mensaje="El pedido #1 «Cuadernos» fue aprobado.",
        ticket_id=1,
        leida=False,
        fecha_creacion=ahora,
        fecha_lectura=None,
    )
    assert respuesta.accion_pendiente is None


def test_esperar_stock_no_es_un_tipo_del_catalogo():
    """§5/§6: `esperar_stock` es un estado neutro de la tarjeta, no un aviso."""
    assert "esperar_stock" not in TIPOS_NOTIFICACION
    assert "esperar_stock" not in TIPOS_ESPERADOS


# ---------------------------------------------------------------------------
# T2: textos derivados (D-3, TD-7 y §5)
# ---------------------------------------------------------------------------


def _notificacion_de_prueba(
    tipo: str,
    *,
    detalle: str | None = None,
    estado: str = "EnCurso",
    asunto: str = "Cuadernos de oficina",
) -> SimpleNamespace:
    """Hecho guardado minimo para derivar el texto sin base de datos."""
    return SimpleNamespace(
        tipo=tipo,
        detalle=detalle,
        ticket=SimpleNamespace(
            ticket_id=42,
            asunto=asunto,
            estado=SimpleNamespace(nombre=estado),
        ),
        actor=SimpleNamespace(nombre="Ana", apellido="Pérez"),
    )


@pytest.mark.parametrize(
    "tipo, detalle, estado, rol, titulo, mensaje",
    [
        (
            "pedido_creado",
            None,
            "EnRevision",
            "Administrador",
            "Nuevo pedido por aprobar",
            "El Solicitante Ana Pérez creó el pedido #42 «Cuadernos de oficina».",
        ),
        (
            "pedido_editado",
            None,
            "EnRevision",
            "Administrador",
            "Pedido editado",
            "Ana Pérez editó el pedido #42 «Cuadernos de oficina».",
        ),
        (
            "pedido_aprobado",
            None,
            "EnCurso",
            "Solicitante",
            "Pedido aprobado",
            "El pedido #42 «Cuadernos de oficina» fue aprobado.",
        ),
        (
            "pedido_aprobado",
            None,
            "EnCurso",
            "Bodeguero",
            "Pendiente de retiro",
            "El pedido #42 «Cuadernos de oficina» fue aprobado.",
        ),
        (
            "pedido_retirado",
            None,
            "Cerrado",
            "Administrador",
            "Pedido retirado",
            "El Bodeguero Ana Pérez retiró el pedido #42 «Cuadernos de oficina».",
        ),
        (
            "pedido_retirado",
            None,
            "Cerrado",
            "Solicitante",
            "Pendiente de confirmar entrega",
            "El Bodeguero Ana Pérez retiró el pedido #42 «Cuadernos de oficina».",
        ),
        (
            "pedido_confirmado",
            None,
            "Cerrado",
            "Administrador",
            "Entrega confirmada",
            "El Solicitante Ana Pérez confirmó la entrega del pedido #42 "
            "«Cuadernos de oficina».",
        ),
        (
            "pedido_anulado",
            "Sin presupuesto",
            "EnRevision",
            "Administrador",
            "Pedido anulado",
            "Ana Pérez anuló el pedido #42 «Cuadernos de oficina»: Sin presupuesto.",
        ),
        (
            "pedido_rechazado",
            "No corresponde",
            "EnRevision",
            "Solicitante",
            "Pedido rechazado",
            "Ana Pérez rechazó el pedido #42 «Cuadernos de oficina»: No corresponde.",
        ),
        (
            "pedido_cambio_estado",
            None,
            "EnCurso",
            "Bodeguero",
            "Pedido actualizado",
            "El pedido #42 «Cuadernos de oficina» pasó a EnCurso.",
        ),
        (
            "pedido_desbloqueado",
            None,
            "EnCurso",
            "Solicitante",
            "Stock disponible",
            "El pedido #42 «Cuadernos de oficina» ya tiene stock disponible.",
        ),
    ],
)
def test_texto_derivado_por_tipo_y_rol(
    tipo, detalle, estado, rol, titulo, mensaje
):
    """§5/TD-7: titulo y mensaje se componen con actor, asunto, estado y motivo."""
    notificacion = _notificacion_de_prueba(
        tipo, detalle=detalle, estado=estado
    )
    assert notificacion_service._texto_de(notificacion, rol) == (
        titulo,
        mensaje,
    )


def test_pedido_aprobado_cambia_el_titulo_solo_para_el_bodeguero():
    """TD-7: el mismo hecho se cuenta como accion a quien actua y como aviso al dueño."""
    aprobado = _notificacion_de_prueba("pedido_aprobado", estado="EnCurso")
    assert notificacion_service._texto_de(aprobado, "Bodeguero")[0] == (
        "Pendiente de retiro"
    )
    assert notificacion_service._texto_de(aprobado, "Solicitante")[0] == (
        "Pedido aprobado"
    )


def test_pedido_retirado_cambia_el_titulo_solo_para_el_dueno():
    """TD-7: el dueño ve la accion de confirmar; el Administrador, el aviso."""
    retirado = _notificacion_de_prueba("pedido_retirado", estado="Cerrado")
    assert notificacion_service._texto_de(retirado, "Solicitante")[0] == (
        "Pendiente de confirmar entrega"
    )
    assert notificacion_service._texto_de(retirado, "Administrador")[0] == (
        "Pedido retirado"
    )
