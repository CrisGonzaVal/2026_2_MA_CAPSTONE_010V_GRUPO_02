from pathlib import Path
from urllib.parse import quote, urlsplit

from pydantic import ValidationInfo, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

#: Version de la aplicacion publicada en OpenAPI y en la metrica
#: `compustock_app_info`. Conserva el valor que `main.py` ya declaraba.
VERSION_APLICACION = "1.0.0"

#: Version objetivo del DDL de tenant (stack §5). Es la constante
#: de despliegue compartida por el codigo que resuelve el tenant y por la
#: instalacion limpia: el enrutamiento exige **igualdad exacta** contra
#: este token y se incrementa con cada cambio posterior de DDL. La
#: Feature 011 subio el objetivo de `010.1` a `011.1`; la Feature 012 agrego el
#: estado canonico `control.institucion.activo` y las capacidades por institucion
#: (`control.funcion_institucion`) y el estado logico de sede/departamento, asi
#: que el objetivo subio de `011.1` a `012.1`; la Feature 013 agrega el estado
#: `Anulado` al catalogo replicado y la tabla `historial_transicion_ticket` en
#: control y en cada tenant, de modo que el objetivo sube de `012.1` a `013.1`
#: (spec 013, AC-20/AC-21). La Feature 014 agrega el estado reversible
#: `producto.activo`/`categoria.activo` y los dos historiales de transicion del
#: catalogo (`historial_transicion_producto`/`historial_transicion_categoria`)
#: en control y en cada tenant, de modo que el objetivo sube de `013.1` a
#: `014.1` (spec 014, AC-13/AC-14). La Feature 020 agrega el catalogo global de
#: proveedores y las tablas de orden, detalle y factura de compra en control y en
#: cada tenant, ademas de la septima capacidad `compras`, de modo que el objetivo
#: sube de `014.1` a `020.1` (spec 020, AC-2/AC-14). La Feature 021 agrega la tabla
#: `orden_compra_ticket` y la columna `historial_transicion_ticket.orden_compra_id`
#: en control y en cada tenant, de modo que el objetivo sube de `020.1` a `021.1`
#: (spec 021, AC-6/AC-11). La Feature 026 retira la tabla `inventario` (el saldo
#: vigente es `stock_sede`), anade indices P0 y restricciones de dominio, de modo
#: que el objetivo sube a `026.0` (spec 026, AC-13/AC-14). La enmienda
#: 27/Nov/2026 de la 012 retira la tabla puente auxiliar del modelo
#: organizacional, de modo que el objetivo sube a `026.1` (spec 012, AC-33/AC-34).
#: La Feature 016 agrega la tabla `notificacion` en control y en cada tenant
#: (aviso personal persistente, 22.ª entidad de dominio), de modo que el objetivo
#: sube de `026.1` a `016.1` (spec 016, AC-1/AC-2).
VERSION_ESQUEMA_OBJETIVO = "016.1"


#: Raiz de `backend/`. Localiza los `.env` sin depender del directorio desde el
#: que se lanza `uvicorn`; en la imagen Docker ninguno existe y toda la
#: configuracion llega por variables de entorno (docker compose, Render, Neon).
DIRECTORIO_BACKEND = Path(__file__).resolve().parents[2]

#: Esquemas aceptados en un origen CORS/`azp`.
_ESQUEMAS_ORIGEN = frozenset({"http", "https"})


def validar_lista_origenes(valor: str, nombre: str) -> list[str]:
    """Valida una lista de origenes y devuelve las entradas normalizadas.

    Regla unica para `ALLOWED_ORIGINS` (CORS) y `AZP_PERMITIDOS` (Feature 030):
    lista separada por comas, recortada y sin entradas vacias; cada origen es
    `http(s)://host[:puerto]`, sin path, barra final, query, fragmento,
    credenciales ni comodines. Un valor vacio, un `*` o un origen mal formado
    impiden arrancar: fallar al arrancar es mas barato que un CORS roto en
    silencio o un `azp` aceptado de mas. La guarda de `crear_app()` reaplica la
    misma regla porque un `settings` monkeypatcheado no pasa por los
    validadores de Pydantic.
    """
    origenes = [origen.strip() for origen in valor.split(",") if origen.strip()]
    if not origenes:
        raise ValueError(
            f"{nombre} no puede quedar vacio: declare al menos un "
            "origen explicito separado por comas."
        )
    for origen in origenes:
        _validar_origen(origen, nombre)
    return origenes


def _validar_origen(origen: str, nombre: str) -> None:
    """Rechaza toda entrada que no sea `http(s)://host[:puerto]`."""

    def rechazar(motivo: str) -> ValueError:
        return ValueError(
            f"{nombre} tiene un origen invalido ({origen!r}): {motivo}. "
            "Use http(s)://host[:puerto], sin path, barra final, query, "
            "fragmento, comodines ni credenciales."
        )

    if "*" in origen:
        raise rechazar("no se admiten comodines")
    if any(caracter.isspace() for caracter in origen):
        raise rechazar("no puede contener espacios")

    try:
        partes = urlsplit(origen)
    except ValueError:
        raise rechazar("no es una URL valida") from None

    if partes.scheme.lower() not in _ESQUEMAS_ORIGEN:
        raise rechazar("el esquema debe ser http o https")
    if not partes.hostname:
        raise rechazar("el host no puede quedar vacio")
    if partes.username is not None or partes.password is not None:
        raise rechazar("no se admiten credenciales")
    if partes.path or partes.query or partes.fragment:
        raise rechazar(
            "no se admite path, query ni fragmento (la barra final tampoco)"
        )
    try:
        partes.port
    except ValueError:
        raise rechazar("el puerto no es valido") from None


class Settings(BaseSettings):
    # El `.env` del backend manda sobre el de la raiz: el de la raiz alimenta a
    # docker compose (interpolacion y Clerk) y el del backend fija la conexion
    # cuando se levanta uvicorn desde el host. Las variables del proceso
    # (contenedor, Render, CI) siempre ganan a ambos archivos.
    model_config = SettingsConfigDict(
        env_file=(DIRECTORIO_BACKEND.parent / ".env", DIRECTORIO_BACKEND / ".env"),
        env_file_encoding="utf-8",
    )

    # Conexion a PostgreSQL. `config.py` no guarda ningun valor: los pone el
    # `.env` de la raiz en local, docker compose en el contenedor y Render/Neon
    # en la nube. Si definen los cuatro componentes (la contrasena puede ir
    # vacia) se compone la URL; si falta alguno, `app.db.database` falla con un
    # mensaje accionable en vez de inventar una conexion.
    DB_USER: str = ""
    DB_PASSWORD: str = ""
    DB_HOST: str = ""
    DB_PORT: str = ""
    DB_NAME: str = ""

    #: Cadena completa de conexion (Neon, Render, VPS). Si esta definida tiene
    #: prioridad sobre los componentes `DB_*`: en Neon basta pegar la que entrega
    #: el panel, incluido `?sslmode=require`.
    #: Se llama `DB_URL` y no `DATABASE_URL` a proposito: esa ultima es una
    #: variable generica que otros proyectos de la maquina pueden tener definida
    #: (aqui apunta a otra base) y el proceso la heredaria en silencio.
    DB_URL: str = ""

    CLERK_PUBLISHABLE_KEY: str = ""
    CLERK_SECRET_KEY: str = ""
    CLERK_ISSUER: str = ""

    # Feature 024 (D-6): CORS por entorno con lista explicita y sin comodines.
    # Default solo para desarrollo local (4200 dev server, 8080 nginx).
    ALLOWED_ORIGINS: str = "http://localhost:4200,http://localhost:8080"
    # Feature 030 (AC-9): origenes (`azp`) del token de sesion aceptados. Misma
    # regla de formato que CORS; el default local conserva la suite heredada.
    AZP_PERMITIDOS: str = "http://localhost:4200,http://localhost:8080"
    # Feature 024 (R-2): nivel y formato del logging estructurado. Un valor
    # desconocido no rompe el arranque: `core/observabilidad.py` lo normaliza.
    LOG_LEVEL: str = "INFO"
    LOG_FORMAT: str = "json"

    # Feature 025 (D-8): limite de tasa distribuido con Redis.
    REDIS_URL: str = "redis://127.0.0.1:6380/0"
    LIMITE_TASA_HABILITADO: bool = True
    LIMITE_TASA_MAX_PETICIONES: int = 120
    LIMITE_TASA_VENTANA_SEGUNDOS: int = 60
    LIMITE_TASA_CONFIAR_PROXY: bool = False

    # Feature 028 (D-14): canal de actualizacion en tiempo real. El interruptor
    # permite retirar la funcion de un despliegue sin revertir la feature; el
    # latido mantiene viva la conexion y nunca supera los 30 s que toleran los
    # proxies; el margen cierra el flujo antes de que venza el token y la vida
    # maxima acota la obsolescencia de capacidades e institucion.
    TIEMPO_REAL_HABILITADO: bool = True
    TIEMPO_REAL_LATIDO_SEGUNDOS: int = 25
    MARGEN_RELOJ_SEGUNDOS: int = 10
    VIDA_MAXIMA_CONEXION_SEGUNDOS: int = 300

    @field_validator("LIMITE_TASA_MAX_PETICIONES", "LIMITE_TASA_VENTANA_SEGUNDOS")
    @classmethod
    def validar_limite_positivo(cls, valor: int) -> int:
        """Un maximo o una ventana no positivos romperian el limitador."""
        if valor < 1:
            raise ValueError(
                "LIMITE_TASA_MAX_PETICIONES y LIMITE_TASA_VENTANA_SEGUNDOS "
                "deben ser enteros mayores o iguales a 1."
            )
        return valor

    @field_validator("TIEMPO_REAL_LATIDO_SEGUNDOS")
    @classmethod
    def validar_latido_tiempo_real(cls, valor: int) -> int:
        """Un latido fuera de 1-30 s no evita el corte del proxy o satura."""
        if not 1 <= valor <= 30:
            raise ValueError(
                "TIEMPO_REAL_LATIDO_SEGUNDOS debe estar entre 1 y 30 segundos."
            )
        return valor

    @field_validator("MARGEN_RELOJ_SEGUNDOS", "VIDA_MAXIMA_CONEXION_SEGUNDOS")
    @classmethod
    def validar_ventana_positiva_tiempo_real(cls, valor: int) -> int:
        """Una ventana no positiva cerraria el flujo nada mas abrirlo."""
        if valor < 1:
            raise ValueError(
                "MARGEN_RELOJ_SEGUNDOS y VIDA_MAXIMA_CONEXION_SEGUNDOS deben "
                "ser enteros mayores o iguales a 1."
            )
        return valor

    @model_validator(mode="after")
    def validar_url_redis(self):
        """Solo exige esquema Redis cuando el limitador va a conectarse."""
        if self.LIMITE_TASA_HABILITADO and not self.REDIS_URL.startswith(
            ("redis://", "rediss://")
        ):
            raise ValueError(
                "REDIS_URL debe empezar por redis:// o rediss:// cuando "
                "LIMITE_TASA_HABILITADO esta activo."
            )
        return self

    @field_validator("ALLOWED_ORIGINS", "AZP_PERMITIDOS")
    @classmethod
    def validar_origenes(cls, valor: str, info: ValidationInfo) -> str:
        """Normaliza y valida la lista con la regla unica de origenes (D-6).

        Un `ALLOWED_ORIGINS=""` dejaria la SPA rota con un error de CORS en el
        navegador y un 200 del backend, el diagnostico mas caro de encontrar.
        Fallar al arrancar es mas barato que un fallback silencioso.
        """
        nombre = info.field_name or "ALLOWED_ORIGINS"
        return ",".join(validar_lista_origenes(valor, nombre))

    @property
    def origenes_permitidos(self) -> list[str]:
        return [
            origen.strip()
            for origen in self.ALLOWED_ORIGINS.split(",")
            if origen.strip()
        ]

    @property
    def azp_permitidos(self) -> frozenset[str]:
        return frozenset(
            origen.strip()
            for origen in self.AZP_PERMITIDOS.split(",")
            if origen.strip()
        )

    @field_validator("DB_URL")
    @classmethod
    def normalizar_cadena_base_datos(cls, valor: str) -> str:
        """Fija el driver `psycopg2` en las cadenas sin driver de los proveedores.

        SQLAlchemy 2.1 resuelve `postgresql://` (sin driver) al dialecto psycopg
        v3, que no esta instalado: el proyecto usa `psycopg2-binary`. Neon y
        Render entregan la cadena sin driver, asi que se reescriben los dos
        esquemas sin driver a `postgresql+psycopg2://`; una URL que ya trae un
        driver explicito queda identica (idempotente). Se conservan credenciales,
        host, puerto, base y query string.
        """
        valor = valor.strip()
        for esquema_sin_driver in ("postgresql://", "postgres://"):
            if valor.startswith(esquema_sin_driver):
                return "postgresql+psycopg2://" + valor.removeprefix(
                    esquema_sin_driver
                )
        return valor

    @model_validator(mode="after")
    def completar_cadena_base_datos(self):
        """Compone la URL desde `DB_*` cuando estan los cuatro componentes."""
        if self.DB_URL:
            return self
        if all((self.DB_USER, self.DB_HOST, self.DB_PORT, self.DB_NAME)):
            self.DB_URL = (
                "postgresql+psycopg2://"
                f"{quote(self.DB_USER, safe='')}:{quote(self.DB_PASSWORD, safe='')}"
                f"@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}"
            )
        return self


settings = Settings()
