"""T1/T14 (Feature 016): `notificacion` en PostgreSQL 16 real - gated.

SQLite no reproduce namespaces, FKs compuestas ni el DDL por esquema, asi que la
tabla nueva de la Feature 016 solo se acredita contra PostgreSQL 16:

  * **T1 (estructura)** - `notificacion` existe en `control` y en cada tenant,
    con las diez columnas del modelo de §7.1 de la spec; las FK simples a
    `institucion` y `usuario` (destinatario y actor), la FK compuesta
    `(institucion_id, ticket_id) -> ticket` y la PK; los cuatro `CHECK` del
    catalogo de tipos, el detalle obligatorio en anulacion/rechazo, la
    coherencia `leida`/`fecha_lectura` y `fecha_lectura >= fecha_creacion`; los
    tres indices de contador, listado e institucion/ticket; y la tabla nace
    vacia en `control` y en los cuatro tenants (sin backfill).
  * **T14 (acreditacion)** - la instalacion limpia deja **26 tablas en control
    y 23 por tenant** con token `016.1`; PostgreSQL **rechaza** de verdad una
    fila que viola las FKs o los checks; dos tenants **no cruzan** listado,
    marcado ni ids (un id de otro tenant responde el 404 oculto); una
    notificacion confirmada **entre el `UPDATE` de «marcar todas» y su
    `count`** deja el contador real > 0 (el badge se fija a ese valor, no a 0);
    y la lista **pagina mas de una pagina** sobre el motor real. La estructura
    de FKs/checks/indices vive en los tests de T1 de este mismo modulo.

COMO ACTIVARLOS
    docker compose -f docker-compose.yml up -d db
    $env:POSTGRES_TEST_URL = "postgresql://postgres:postgres@localhost:5433/postgres"
    cd backend; python -m pytest tests/funcional/sistema/test_notificaciones_postgres_016.py

    Sin `POSTGRES_TEST_URL` los tests se **saltan** con una razon clara y la
    suite local (SQLite) sigue verde. La URL apunta a una base de mantenimiento
    donde el test **crea y destruye** una base temporal propia; no toca `apt_erp`.
"""

from __future__ import annotations

import os
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit
from uuid import uuid4

import pytest

try:  # `psycopg2` es dependencia declarada; el guard evita un error de coleccion.
    import psycopg2

    _PSYCOPG2_DISPONIBLE = True
except ImportError:  # pragma: no cover - entorno sin la dependencia
    _PSYCOPG2_DISPONIBLE = False

from fastapi import HTTPException
from sqlalchemy import create_engine, event, select
from sqlalchemy.orm import joinedload
from sqlalchemy.pool import NullPool

from app.models import Notificacion, Rol, Usuario
from app.services import notificacion_service
from app.services.auth_service import IdentidadAutenticada
from app.services.tenant_service import nombre_esquema_para_institucion

_POSTGRES_TEST_URL = os.environ.get("POSTGRES_TEST_URL")

pytestmark = pytest.mark.skipif(
    not _POSTGRES_TEST_URL or not _PSYCOPG2_DISPONIBLE,
    reason=(
        "Requiere PostgreSQL 16 real: exporta POSTGRES_TEST_URL="
        "postgresql://postgres:postgres@localhost:5433/postgres y levanta el "
        "contenedor `db` (docker compose up -d db)."
    ),
)

RAIZ = Path(__file__).resolve().parents[4]
ESQUEMA_SQL = RAIZ / "database" / "01_esquema.sql"
SEMILLA_SQL = RAIZ / "database" / "02_datos_semilla.sql"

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

TIPOS_NOTIFICACION = (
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

#: Destino de cada FK: tabla y columnas referenciadas.
REFERENCIAS_ESPERADAS = {
    "notificacion_institucion_fk": ("institucion", {"institucion_id"}),
    "notificacion_usuario_fk": ("usuario", {"usuario_id"}),
    "notificacion_actor_fk": ("usuario", {"usuario_id"}),
    "notificacion_ticket_institucion_fk": (
        "ticket",
        {"institucion_id", "ticket_id"},
    ),
}

CHECKS_ESPERADOS = {
    "notificacion_tipo_ck",
    "notificacion_detalle_ck",
    "notificacion_lectura_ck",
    "notificacion_fecha_lectura_ck",
}

INDICES_ESPERADOS = {
    "notificacion_usuario_leida_fecha_idx",
    "notificacion_usuario_fecha_idx",
    "notificacion_institucion_ticket_idx",
}


# ---------------------------------------------------------------------------
# Base temporal y utilidades
# ---------------------------------------------------------------------------


def _sin_driver(url: str) -> str:
    return url.replace("postgresql+psycopg2://", "postgresql://")


def _url_con_base(url: str, nombre: str) -> str:
    partes = urlsplit(url)
    return urlunsplit((partes.scheme, partes.netloc, "/" + nombre, "", ""))


@contextmanager
def _base_temporal():
    """Crea una base PostgreSQL efimera y la destruye al salir (nunca `apt_erp`)."""
    dsn = _sin_driver(_POSTGRES_TEST_URL or "")
    admin = psycopg2.connect(dsn)
    admin.autocommit = True
    nombre = f"compustock_016_{uuid4().hex[:12]}"
    with admin.cursor() as cur:
        cur.execute(f'CREATE DATABASE "{nombre}"')
    try:
        conexion = psycopg2.connect(_url_con_base(dsn, nombre))
        try:
            yield conexion
        finally:
            conexion.close()
    finally:
        with admin.cursor() as cur:
            cur.execute(
                "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
                "WHERE datname = %s AND pid <> pg_backend_pid()",
                (nombre,),
            )
            cur.execute(f'DROP DATABASE IF EXISTS "{nombre}"')
        admin.close()


def _ejecutar(conexion, sql: str, params=None):
    with conexion.cursor() as cur:
        if params is None:
            cur.execute(sql)
        else:
            cur.execute(sql, params)
        filas = cur.fetchall() if cur.description else []
    conexion.commit()
    return filas


def _un_escalar(conexion, sql: str, params=None):
    return _ejecutar(conexion, sql, params)[0][0]


def _ejecutar_script(conexion, ruta: Path) -> None:
    _ejecutar(conexion, ruta.read_text(encoding="utf-8"))


def _instalar(conexion) -> None:
    _ejecutar_script(conexion, ESQUEMA_SQL)
    _ejecutar_script(conexion, SEMILLA_SQL)


def _esquemas(conexion) -> list[str]:
    """`control` y los cuatro tenants de la topologia QA."""
    return ["control"] + [
        nombre_esquema_para_institucion(fila[0])
        for fila in _ejecutar(
            conexion,
            "SELECT institucion_id FROM control.institucion "
            "WHERE institucion_id <> 'CTRL-SAAS' ORDER BY institucion_id",
        )
    ]


def _columnas(conexion, esquema: str, tabla: str) -> set[str]:
    return {
        fila[0]
        for fila in _ejecutar(
            conexion,
            "SELECT column_name FROM information_schema.columns "
            "WHERE table_schema = %s AND table_name = %s",
            (esquema, tabla),
        )
    }


def _restricciones(conexion, esquema: str, tabla: str) -> dict[str, tuple[str, list[str]]]:
    """Devuelve `nombre -> (tipo, columnas ordenadas)` de cada restriccion."""
    filas = _ejecutar(
        conexion,
        "SELECT tc.constraint_type, tc.constraint_name, kcu.column_name "
        "FROM information_schema.table_constraints tc "
        "JOIN information_schema.key_column_usage kcu "
        "  ON kcu.constraint_name = tc.constraint_name "
        " AND kcu.constraint_schema = tc.constraint_schema "
        "WHERE tc.table_schema = %s AND tc.table_name = %s "
        "ORDER BY tc.constraint_name, kcu.ordinal_position",
        (esquema, tabla),
    )
    agrupadas: dict[str, tuple[str, list[str]]] = {}
    for tipo, nombre, columna in filas:
        agrupadas.setdefault(nombre, (tipo, []))[1].append(columna)
    return agrupadas


def _referencias(conexion, esquema: str, tabla: str) -> dict[str, tuple[str, set[str]]]:
    """Destino `(tabla, columnas)` de cada FK de la tabla."""
    filas = _ejecutar(
        conexion,
        "SELECT rc.constraint_name, ccu.table_name, ccu.column_name "
        "FROM information_schema.referential_constraints rc "
        "JOIN information_schema.constraint_column_usage ccu "
        "  ON ccu.constraint_name = rc.unique_constraint_name "
        " AND ccu.constraint_schema = rc.unique_constraint_schema "
        "WHERE rc.constraint_schema = %s "
        "  AND rc.constraint_name IN ("
        "    SELECT constraint_name FROM information_schema.table_constraints "
        "    WHERE table_schema = %s AND table_name = %s "
        "      AND constraint_type = 'FOREIGN KEY')",
        (esquema, esquema, tabla),
    )
    agrupadas: dict[str, tuple[str, set[str]]] = {}
    for nombre, tabla_destino, columna in filas:
        agrupadas.setdefault(nombre, (tabla_destino, set()))[1].add(columna)
    return agrupadas


def _checks(conexion, esquema: str, tabla: str) -> dict[str, str]:
    filas = _ejecutar(
        conexion,
        "SELECT c.conname, pg_get_constraintdef(c.oid) "
        "FROM pg_constraint c "
        "JOIN pg_class t ON t.oid = c.conrelid "
        "JOIN pg_namespace n ON n.oid = t.relnamespace "
        "WHERE n.nspname = %s AND t.relname = %s AND c.contype = 'c'",
        (esquema, tabla),
    )
    return dict(filas)


def _indices(conexion, esquema: str, tabla: str) -> dict[str, str]:
    filas = _ejecutar(
        conexion,
        "SELECT indexname, indexdef FROM pg_indexes "
        "WHERE schemaname = %s AND tablename = %s",
        (esquema, tabla),
    )
    return dict(filas)


# ---------------------------------------------------------------------------
# AC-2: tabla, columnas, FKs, checks e indices
# ---------------------------------------------------------------------------


def test_notificacion_tiene_las_columnas_del_modelo_en_control_y_tenant():
    """AC-1/AC-2: las diez columnas de §7.1 en ambos esquemas."""
    with _base_temporal() as conexion:
        _instalar(conexion)

        for esquema in _esquemas(conexion):
            assert _columnas(conexion, esquema, "notificacion") == COLUMNAS_NOTIFICACION


def test_notificacion_declara_la_pk_y_las_fks_correctas():
    """AC-2: PK y FKs simples/compuestas con sus nombres y destinos."""
    with _base_temporal() as conexion:
        _instalar(conexion)

        for esquema in _esquemas(conexion):
            restricciones = _restricciones(conexion, esquema, "notificacion")
            assert restricciones["notificacion_pkey"] == (
                "PRIMARY KEY",
                ["notificacion_id"],
            ), esquema
            for nombre, columnas in (
                ("notificacion_institucion_fk", ["institucion_id"]),
                ("notificacion_usuario_fk", ["usuario_id"]),
                ("notificacion_actor_fk", ["actor_usuario_id"]),
                (
                    "notificacion_ticket_institucion_fk",
                    ["institucion_id", "ticket_id"],
                ),
            ):
                assert restricciones[nombre] == ("FOREIGN KEY", columnas), (
                    esquema,
                    nombre,
                )

            assert _referencias(conexion, esquema, "notificacion") == (
                REFERENCIAS_ESPERADAS
            ), esquema


def test_notificacion_aplica_los_cuatro_checks_del_dominio():
    """AC-2: catalogo cerrado, detalle, coherencia de lectura y de fechas."""
    with _base_temporal() as conexion:
        _instalar(conexion)

        for esquema in _esquemas(conexion):
            checks = _checks(conexion, esquema, "notificacion")
            assert CHECKS_ESPERADOS <= set(checks), (esquema, checks)

            tipos = checks["notificacion_tipo_ck"]
            for tipo in TIPOS_NOTIFICACION:
                assert f"'{tipo}'" in tipos, (esquema, tipo)

            detalle = checks["notificacion_detalle_ck"]
            assert "pedido_anulado" in detalle and "pedido_rechazado" in detalle, (
                esquema,
                detalle,
            )
            assert "detalle" in detalle, (esquema, detalle)

            lectura = checks["notificacion_lectura_ck"]
            assert "leida" in lectura and "fecha_lectura" in lectura, (
                esquema,
                lectura,
            )

            fechas = checks["notificacion_fecha_lectura_ck"]
            assert "fecha_lectura" in fechas and "fecha_creacion" in fechas, (
                esquema,
                fechas,
            )


def test_notificacion_declara_los_tres_indices_de_lectura():
    """AC-2: contador, listado paginado y lado referenciante de la FK."""
    with _base_temporal() as conexion:
        _instalar(conexion)

        for esquema in _esquemas(conexion):
            indices = _indices(conexion, esquema, "notificacion")
            assert INDICES_ESPERADOS <= set(indices), (esquema, indices)

            contador = indices["notificacion_usuario_leida_fecha_idx"]
            assert "usuario_id" in contador and "leida" in contador, contador
            assert "fecha_creacion DESC" in contador, contador
            assert "notificacion_id DESC" in contador, contador

            listado = indices["notificacion_usuario_fecha_idx"]
            assert "usuario_id" in listado and "fecha_creacion DESC" in listado
            assert "notificacion_id DESC" in listado

            ticket = indices["notificacion_institucion_ticket_idx"]
            assert "(institucion_id, ticket_id)" in ticket, ticket


def test_notificacion_nace_vacia_en_control_y_en_cada_tenant():
    """AC-1/AC-2: sin backfill ni filas de ejemplo en la instalacion limpia."""
    with _base_temporal() as conexion:
        _instalar(conexion)

        for esquema in _esquemas(conexion):
            assert (
                _un_escalar(conexion, f'SELECT count(*) FROM "{esquema}".notificacion')
                == 0
            ), esquema


# ---------------------------------------------------------------------------
# T14 - Base instalada, doble tenant, concurrencia y paginacion
# ---------------------------------------------------------------------------


def _motor_de(conexion):
    """Motor SQLAlchemy sin pool sobre la base temporal (patron de la 020)."""
    nombre_base = conexion.get_dsn_parameters()["dbname"]
    url = _url_con_base(_sin_driver(_POSTGRES_TEST_URL or ""), nombre_base)
    url = url.replace("postgresql://", "postgresql+psycopg2://", 1)
    return create_engine(url, poolclass=NullPool, future=True)


@contextmanager
def _base_instalada():
    """Base temporal con la instalacion limpia y un motor por sesion real."""
    with _base_temporal() as conexion:
        _instalar(conexion)
        motor = _motor_de(conexion)
        try:
            yield conexion, motor
        finally:
            motor.dispose()


@contextmanager
def _sesion_tenant(motor, esquema: str):
    """Sesion de negocio ligada al esquema tenant (mismo cableado que `get_db`)."""
    from app.db.database import crear_sesion_esquema

    db = crear_sesion_esquema(esquema, motor=motor)
    try:
        yield db
    finally:
        db.close()


def _esquema_de_institucion(institucion_id: str) -> str:
    return nombre_esquema_para_institucion(institucion_id)


def _tablas(conexion, esquema: str) -> set[str]:
    filas = _ejecutar(
        conexion,
        "SELECT table_name FROM information_schema.tables "
        "WHERE table_schema = %s AND table_type = 'BASE TABLE'",
        (esquema,),
    )
    return {fila[0] for fila in filas}


def _version_de(conexion, esquema: str) -> str:
    return _un_escalar(conexion, f'SELECT version FROM "{esquema}".version_esquema')


def _identidad(motor, esquema: str, rol: str) -> IdentidadAutenticada:
    """Identidad suelta con ids persistidos del tenant (patron de la 020)."""
    with _sesion_tenant(motor, esquema) as db:
        actor = (
            db.execute(
                select(Usuario)
                .options(joinedload(Usuario.rol))
                .join(Usuario.rol)
                .where(Rol.nombre_rol == rol)
                .order_by(Usuario.usuario_id)
                .limit(1)
            )
            .scalars()
            .first()
        )
        assert actor is not None, f"la semilla debe tener un {rol} en {esquema}"
        datos = {
            "usuario_id": actor.usuario_id,
            "nombre": actor.nombre,
            "apellido": actor.apellido,
            "correo": actor.correo,
            "departamento_id": actor.departamento_id,
            "rol_id": actor.rol_id,
            "sede_id": actor.sede_id,
        }

    usuario = Usuario(**datos)
    usuario.rol = Rol(rol_id=datos["rol_id"], nombre_rol=rol)
    return IdentidadAutenticada(usuario=usuario, sub=f"gated-016-{rol.casefold()}")


def _aviso(
    institucion_id: str,
    *,
    usuario_id: int,
    ticket_id: int,
    actor_id: int,
    tipo: str = "pedido_creado",
) -> Notificacion:
    """Fila de aviso para sembrar escenarios de lectura (no pasa por el servicio)."""
    return Notificacion(
        institucion_id=institucion_id,
        usuario_id=usuario_id,
        ticket_id=ticket_id,
        tipo=tipo,
        actor_usuario_id=actor_id,
    )


def _rechaza_insercion(conexion, sql: str, params) -> None:
    """Ejecuta un INSERT que PostgreSQL debe rechazar y deja la conexion limpia."""
    with pytest.raises(psycopg2.Error):
        with conexion.cursor() as cur:
            cur.execute(sql, params)
    conexion.rollback()


def test_instalacion_limpia_crea_26_tablas_de_control_23_por_tenant_y_016_1():
    """AC-1: el volumen limpio deja `notificacion` y el token vigente."""
    with _base_instalada() as (conexion, _motor):
        esquemas = _esquemas(conexion)
        assert len(esquemas) == 5, esquemas  # control + cuatro tenants

        for esquema in esquemas:
            tablas = _tablas(conexion, esquema)
            esperado = 26 if esquema == "control" else 23
            assert len(tablas) == esperado, (esquema, len(tablas))
            assert "notificacion" in tablas, esquema
            assert _version_de(conexion, esquema) == "016.1", esquema

        assert (
            _un_escalar(conexion, "SELECT count(*) FROM control.notificacion") == 0
        )
        assert (
            _un_escalar(
                conexion, "SELECT count(*) FROM control.version_esquema"
            )
            == 1
        )


def test_postgres_rechaza_avisos_que_violan_las_fks_y_los_checks():
    """AC-2: las restricciones se aplican al insertar, no solo en el catalogo.

    La existencia y la forma de las FKs, checks e indices se acredita en los
    tests de T1 de este modulo; aqui PostgreSQL rechaza la fila invalida.
    """
    with _base_instalada() as (conexion, _motor):
        esquema = _esquema_de_institucion("INST-001")
        plantilla = (
            f'INSERT INTO "{esquema}".notificacion '
            "(institucion_id, usuario_id, ticket_id, tipo, actor_usuario_id, "
            "detalle, leida, fecha_lectura) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s)"
        )
        invalidas = {
            "tipo fuera del catalogo": (
                "INST-001", 14, 1, "pedido_inventado", 13, None, False, None,
            ),
            "anulacion sin detalle": (
                "INST-001", 14, 1, "pedido_anulado", 13, None, False, None,
            ),
            "rechazo sin detalle": (
                "INST-001", 14, 1, "pedido_rechazado", 13, None, False, None,
            ),
            "leida sin fecha_lectura": (
                "INST-001", 14, 1, "pedido_creado", 13, None, True, None,
            ),
            "usuario inexistente": (
                "INST-001", 99999, 1, "pedido_creado", 13, None, False, None,
            ),
            "actor inexistente": (
                "INST-001", 14, 1, "pedido_creado", 99999, None, False, None,
            ),
            "pedido de otro tenant": (
                "INST-001", 14, 9, "pedido_creado", 13, None, False, None,
            ),
            "institucion de otro tenant": (
                "INST-002", 14, 1, "pedido_creado", 13, None, False, None,
            ),
        }
        for caso, parametros in invalidas.items():
            _rechaza_insercion(conexion, plantilla, parametros)

        fechas = (
            f'INSERT INTO "{esquema}".notificacion '
            "(institucion_id, usuario_id, ticket_id, tipo, actor_usuario_id, "
            "leida, fecha_creacion, fecha_lectura) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s)"
        )
        _rechaza_insercion(
            conexion,
            fechas,
            (
                "INST-001", 14, 1, "pedido_creado", 13, True,
                datetime(2026, 1, 2, 8, 0), datetime(2026, 1, 1, 8, 0),
            ),
        )

        _ejecutar(
            conexion,
            plantilla,
            ("INST-001", 14, 1, "pedido_creado", 13, None, False, None),
        )
        _ejecutar(
            conexion,
            plantilla,
            (
                "INST-001", 13, 1, "pedido_anulado", 14,
                "Duplicado en revision", False, None,
            ),
        )
        assert (
            _un_escalar(conexion, f'SELECT count(*) FROM "{esquema}".notificacion')
            == 2
        )


def test_dos_tenants_no_cruzan_listado_marcado_ni_ids():
    """AC-7/AC-18: el aviso de otro tenant no se lee, no se marca y no existe."""
    with _base_instalada() as (conexion, motor):
        propio = _esquema_de_institucion("INST-001")
        ajeno = _esquema_de_institucion("INST-002")
        identidad_propia = _identidad(motor, propio, "Administrador")
        usuario_propio = identidad_propia.usuario.usuario_id

        with _sesion_tenant(motor, propio) as db:
            db.add_all(
                [
                    _aviso(
                        "INST-001",
                        usuario_id=usuario_propio,
                        ticket_id=1,
                        actor_id=13,
                    ),
                    _aviso(
                        "INST-001",
                        usuario_id=usuario_propio,
                        ticket_id=2,
                        actor_id=13,
                    ),
                ]
            )
            db.commit()

        # El tenant ajeno solo siembra al Solicitante 8; se crea un actor propio.
        with _sesion_tenant(motor, ajeno) as db:
            actor_ajeno = Usuario(
                nombre="Actriz",
                apellido="Ajena",
                correo="actriz.ajena.016@compustock.cl",
                departamento_id=8,
                rol_id=2,
            )
            db.add(actor_ajeno)
            db.flush()
            actor_ajeno_id = actor_ajeno.usuario_id
            db.commit()

        # Id fijo y alto, para que no colisione con el de `INST-001`. La columna
        # es IDENTITY `GENERATED ALWAYS`, asi que se pisa con `OVERRIDING SYSTEM
        # VALUE`; el ORM no puede (y no debe) hacerlo.
        _ejecutar(
            conexion,
            f'INSERT INTO "{ajeno}".notificacion '
            "(notificacion_id, institucion_id, usuario_id, ticket_id, tipo, "
            "actor_usuario_id) OVERRIDING SYSTEM VALUE "
            "VALUES (%s, %s, %s, %s, %s, %s)",
            (10_000, "INST-002", 8, 9, "pedido_creado", actor_ajeno_id),
        )

        identidad_ajena = _identidad(motor, ajeno, "Solicitante")
        assert identidad_ajena.usuario.usuario_id == 8

        with _sesion_tenant(motor, propio) as db:
            campana = notificacion_service.listar_notificaciones(
                db, identidad_propia
            )
        assert campana.total == 2
        assert campana.no_leidas == 2
        assert {aviso.ticket_id for aviso in campana.notificaciones} == {1, 2}
        assert all(
            aviso.notificacion_id != 10_000 for aviso in campana.notificaciones
        ), "el id del otro tenant no se cuela en el listado"

        with _sesion_tenant(motor, ajeno) as db:
            campana_ajena = notificacion_service.listar_notificaciones(
                db, identidad_ajena
            )
        assert campana_ajena.total == 1
        assert campana_ajena.no_leidas == 1
        assert campana_ajena.notificaciones[0].notificacion_id == 10_000
        assert campana_ajena.notificaciones[0].ticket_id == 9

        # El id que solo existe en el otro tenant responde el 404 identico.
        with _sesion_tenant(motor, propio) as db:
            with pytest.raises(HTTPException) as error:
                notificacion_service.marcar_leida(db, 10_000, identidad_propia)
        assert error.value.status_code == 404

        with _sesion_tenant(motor, propio) as db:
            marcadas = notificacion_service.marcar_todas(db, identidad_propia)
        assert marcadas.actualizadas == 2
        assert marcadas.no_leidas == 0

        with _sesion_tenant(motor, ajeno) as db:
            assert notificacion_service.contar_no_leidas(db, 8) == 1
            intacta = db.get(Notificacion, 10_000)
            assert intacta is not None and intacta.leida is False
            assert intacta.fecha_lectura is None

        with _sesion_tenant(motor, ajeno) as db:
            marcadas_ajenas = notificacion_service.marcar_todas(
                db, identidad_ajena
            )
        assert marcadas_ajenas.actualizadas == 1
        assert marcadas_ajenas.no_leidas == 0

        with _sesion_tenant(motor, propio) as db:
            assert (
                notificacion_service.contar_no_leidas(db, usuario_propio) == 0
            )


def test_una_insercion_entre_el_update_y_el_count_deja_el_contador_real():
    """AC-5/AC-16/TD-13: el contador posterior refleja la fila concurrente.

    El hook `after_commit` corre exactamente despues del `UPDATE` de «marcar
    todas» y antes del `count`, sobre otra conexion ya confirmada; no hay
    esperas ni tiempos arbitrarios.
    """
    with _base_instalada() as (_conexion, motor):
        esquema = _esquema_de_institucion("INST-001")
        identidad = _identidad(motor, esquema, "Administrador")
        usuario_id = identidad.usuario.usuario_id

        with _sesion_tenant(motor, esquema) as db:
            db.add_all(
                [
                    _aviso(
                        "INST-001",
                        usuario_id=usuario_id,
                        ticket_id=1,
                        actor_id=13,
                    )
                    for _ in range(3)
                ]
            )
            db.commit()

        inserciones: list[int] = []

        def _insertar_concurrente(_sesion) -> None:
            """Confirma un aviso nuevo entre el `UPDATE` y el `count`."""
            if inserciones:
                return
            with _sesion_tenant(motor, esquema) as otra:
                otra.add(
                    _aviso(
                        "INST-001",
                        usuario_id=usuario_id,
                        ticket_id=2,
                        actor_id=13,
                    )
                )
                otra.commit()
            inserciones.append(usuario_id)

        with _sesion_tenant(motor, esquema) as db:
            event.listen(db, "after_commit", _insertar_concurrente)
            try:
                respuesta = notificacion_service.marcar_todas(db, identidad)
            finally:
                event.remove(db, "after_commit", _insertar_concurrente)
            campana = notificacion_service.listar_notificaciones(db, identidad)

        assert inserciones == [usuario_id], (
            "el hook debe insertar exactamente entre el UPDATE y el count"
        )
        assert respuesta.actualizadas == 3
        assert respuesta.no_leidas == 1, (
            "una notificacion concurrente ya confirmada no puede quedar detras "
            "de un 0 optimista"
        )
        assert campana.no_leidas == respuesta.no_leidas, (
            "el badge se fija al contador real que devolvio el servidor"
        )
        assert campana.total == 4
        sin_leer = [aviso for aviso in campana.notificaciones if not aviso.leida]
        assert len(sin_leer) == 1
        assert sin_leer[0].ticket_id == 2
        assert all(
            aviso.fecha_lectura is not None
            for aviso in campana.notificaciones
            if aviso.leida
        )


def test_la_lista_pagina_mas_de_una_pagina_en_postgresql():
    """AC-22: 25 avisos se leen en dos paginas con `total` y `no_leidas` reales."""
    with _base_instalada() as (conexion, motor):
        esquema = _esquema_de_institucion("INST-001")
        identidad = _identidad(motor, esquema, "Administrador")
        usuario_id = identidad.usuario.usuario_id
        origen = datetime(2026, 1, 1, 8, 0, 0)

        with _sesion_tenant(motor, esquema) as db:
            for indice in range(25):
                fila = _aviso(
                    "INST-001",
                    usuario_id=usuario_id,
                    ticket_id=1 if indice % 2 == 0 else 2,
                    actor_id=13,
                )
                fila.fecha_creacion = origen + timedelta(minutes=indice)
                db.add(fila)
            db.commit()

        with _sesion_tenant(motor, esquema) as db:
            primera = notificacion_service.listar_notificaciones(
                db, identidad, limite=20, desplazamiento=0
            )
            segunda = notificacion_service.listar_notificaciones(
                db, identidad, limite=20, desplazamiento=20
            )

        assert primera.total == segunda.total == 25
        assert primera.no_leidas == segunda.no_leidas == 25
        assert len(primera.notificaciones) == 20
        assert len(segunda.notificaciones) == 5

        ids_primera = [aviso.notificacion_id for aviso in primera.notificaciones]
        ids_segunda = [aviso.notificacion_id for aviso in segunda.notificaciones]
        assert set(ids_primera).isdisjoint(ids_segunda)
        mayor = _un_escalar(
            conexion,
            f'SELECT max(notificacion_id) FROM "{esquema}".notificacion',
        )
        assert ids_primera[0] == mayor, "orden fecha_creacion DESC"
        assert ids_primera == sorted(ids_primera, reverse=True)
        assert ids_segunda == sorted(ids_segunda, reverse=True)
        assert max(ids_segunda) < min(ids_primera)

