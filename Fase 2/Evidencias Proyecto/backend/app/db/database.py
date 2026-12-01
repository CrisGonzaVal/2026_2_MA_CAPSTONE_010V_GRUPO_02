from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, declarative_base, sessionmaker
from sqlalchemy.pool import NullPool

from app.core.config import settings

# `engine`, `SessionLocal` y `Base` conservan el nombre canonico de SQLAlchemy
# (ver excepcion de identificadores en spec.md §4). Renombrarlos romperia la
# convencion con la que los referencia cualquier herramienta del ecosistema.


def resolver_url_base_datos() -> str:
    """URL de negocio configurada, o error explicito si no hay ninguna.

    `config.py` no trae credenciales: sin `DB_URL` ni los cuatro componentes
    `DB_*`, el arranque falla aqui en lugar de intentar una base imaginaria.
    """
    if settings.DB_URL:
        return settings.DB_URL
    raise RuntimeError(
        "No hay conexion a PostgreSQL configurada: defina DB_URL (por ejemplo, "
        "la cadena de Neon) o DB_USER, DB_PASSWORD, DB_HOST, DB_PORT y DB_NAME "
        "en el .env de la raiz o en las variables de entorno."
    )


# Feature 030 (AC-10): Neon suspende el computo y deja conexiones muertas en el
# pool; `pool_pre_ping` las descarta antes de entregarlas a una peticion. El
# motor de `/ready` conserva su `NullPool` sin pre-ping (cada sonda es efimera).
engine = create_engine(resolver_url_base_datos(), pool_pre_ping=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()


def opciones_motor_readiness(url: str) -> dict:
    """Opciones del motor dedicado a sondas de disponibilidad (Feature 024).

    `NullPool` evita conservar una conexion muerta entre sondas. En PostgreSQL
    se acota la espera a 1 s en conexion y 1500 ms en sentencia; en SQLite
    (suite) solo se aplica `NullPool`. El motor de negocio y su pool no se
    tocan.

    Los 2 s iniciales los consumia el driver completo y el overhead del handler
    empujaba `/ready` por encima de los 2 s de AC-10 (medido en T12: 2.3 s con
    un host que no responde). El plan contempla el descenso y la constancia en
    la evidencia.
    """
    opciones: dict = {"poolclass": NullPool}
    if url.startswith("postgresql"):
        opciones["connect_args"] = {
            "connect_timeout": 1,
            "options": "-c statement_timeout=1500",
        }
    return opciones


def crear_motor_readiness(url: str | None = None) -> Engine:
    """Motor efimero para `/ready`, independiente del pool de negocio."""
    cadena = url or resolver_url_base_datos()
    return create_engine(cadena, **opciones_motor_readiness(cadena))


motor_readiness = crear_motor_readiness()

#: Esquema del contexto global de control (stack §1/§7). Es la unica disposicion
#: en la que vive el registro institucional canonico, el mapa `correo -> esquema`,
#: el rol Superadmin y su identidad.
ESQUEMA_CONTROL = "control"


def crear_sesion_control(motor: Engine | None = None) -> Session:
    """Sesion del contexto global de control, ligada **explicitamente** a `control`.

    La sesion de control fija su esquema con `schema_translate_map={None:
    'control'}` (nunca `search_path`), de modo que resuelve a `control` sin
    depender del `search_path` de la base:

    * **Instalacion limpia** (`01_esquema.sql`): el DDL fija
      `ALTER DATABASE ... SET search_path TO control, public`, asi que las
      referencias sin prefijo ya resuelven a `control`; la traduccion explicita
      produce el mismo resultado (`control.tabla`) y no depende de ese ajuste.

    En SQLite (suite ordinaria, AC-16) no se simulan esquemas: se devuelve una
    sesion sobre el contexto logico unico, sin traduccion de namespace.
    """
    motor_base = motor or engine
    if motor_base.dialect.name == "postgresql":
        motor_base = motor_base.execution_options(
            schema_translate_map={None: ESQUEMA_CONTROL}
        )
    return SessionLocal(bind=motor_base)


def crear_sesion_esquema(nombre_esquema: str, motor: Engine | None = None) -> Session:
    """Sesion de negocio ligada al esquema tenant, con mapa **por ejecucion**.

    El `schema_translate_map` traduce el esquema logico comun de los modelos
    (`None`) al esquema tenant resuelto en control. Se aplica a una **copia** del
    engine, de modo que el `Engine` compartido y su pool nunca quedan con estado
    de tenant: al cerrar la sesion la conexion vuelve al pool sin `search_path`
    alterado ni tenant residual (stack §6). El esquema **no** se selecciona con
    `search_path`.

    En SQLite (suite ordinaria) no se simulan esquemas: se devuelve una sesion
    sobre el contexto logico unico (AC-16), sin traduccion de namespace.
    """
    motor_base = motor or engine
    if motor_base.dialect.name == "postgresql":
        motor_base = motor_base.execution_options(
            schema_translate_map={None: nombre_esquema}
        )
    return SessionLocal(bind=motor_base)
