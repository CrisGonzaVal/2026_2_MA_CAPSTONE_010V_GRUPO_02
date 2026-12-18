"""AC-1, AC-2, AC-3 y AC-4 de la Feature 030: higiene de secretos versionados.

La comprobacion es ejecutable y falla, no es una convencion: recorre el arbol
versionado y la historia del **proyecto** (`Fase 2/Evidencias Proyecto/Evidencias de sistema`) y
devuelve un `Hallazgo` por cada hueco.

Raiz acotada (D-10, H-04)
-------------------------
`raiz` se deriva de la ubicacion de este archivo (`parents[4]`) y llega a
`verificar()` como parametro, de modo que el mismo chequeo se puede apuntar a un
repositorio temporal. **Nunca** se usa `git rev-parse --show-toplevel`: la raiz
del repositorio git contiene las fases hermanas (`Fase 1`, `Fase 3`), que estan
fuera de alcance. Todos los comandos se ejecutan con `git -C <raiz>` y la
historia se acota con el *pathspec* `.`.

Casos (D-10)
------------
1. `.env` o variante versionado (`git ls-files`), en cualquier profundidad.
   Las plantillas (`*.env.example`) estan permitidas y se excluyen.
2. `.env` o variante no ignorado (`git check-ignore --no-index`), **ruta por
   ruta**: una coincidencia global no demuestra que todas esten cubiertas.
3. Patron sensible en un archivo versionado: clave del proveedor de identidad
   (`sk_live_`/`sk_test_` con cola de longitud real), bloque de clave privada y
   cadena de conexion con credenciales hacia un host que no es local ni
   reservado. Las claves publicables (`pk_*`) son publicas por diseno y no se
   marcan.
4. `.env` o variante en la historia, en cualquier profundidad.

Allowlist cerrada (AC-4, H-05)
------------------------------
Solo se admiten literales exactos (`sk_test_falso`, `sk_test_falso_017`,
`sk_test_valor_falso`), hosts locales (`localhost`, `127.0.0.1`, `::1`, `db`,
`redis`), hosts reservados (`host_falso`, `*.example`, `*.test`, `*.invalid`) y
marcadores de plantilla entre `<` y `>`. No existe un prefijo permitido: un
`sk_test_` de longitud real que no sea exactamente uno de los fixtures es un
hallazgo, y por eso la clave dev de la instancia real no se cuela.

Higiene de este archivo (V-02)
------------------------------
El test no contiene fixtures con forma de secreto: los patrones se construyen
por concatenacion y cada credencial de los casos sinteticos se genera en tiempo
de ejecucion con `secrets.token_hex()`. Asi el `git grep` de AC-3 y el propio
escaneo del proyecto quedan limpios.

Sin dependencias nuevas: solo biblioteca estandar y `git` por `subprocess`. No
toca la base de datos ni el repositorio real: los casos sinteticos viven en
`tmp_path`.
"""

import re
import secrets
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator
from urllib.parse import urlsplit

import pytest

#: Raiz del proyecto: `backend/tests/no_funcional/seguridad/<este archivo>`.
#: `parents[4]` es `Fase 2/Evidencias Proyecto/Evidencias de sistema`; nunca se resuelve con
#: `git rev-parse --show-toplevel` porque esa raiz incluye las fases hermanas.
raiz = Path(__file__).resolve().parents[4]

CASO_VERSIONADO = 1
CASO_NO_IGNORADO = 2
CASO_PATRON_SENSIBLE = 3
CASO_HISTORIA = 4

#: Rutas de entorno que deben estar ignoradas. Se evaluan por separado.
RUTAS_DE_ENTORNO = (".env", ".env.local", ".env.production", ".env.neon")

HOSTS_LOCALES = frozenset({"localhost", "127.0.0.1", "::1", "db", "redis"})
HOST_RESERVADO_EXACTO = "host_falso"
SUFIJOS_RESERVADOS = (".example", ".test", ".invalid")

#: Fixtures ya existentes en el repositorio. Solo literales exactos.
CLAVES_FICTICIAS = frozenset(
    {"sk_test_falso", "sk_test_falso_017", "sk_test_valor_falso"}
)

_PATRON_ARCHIVO_ENTORNO = re.compile(r"^\.env(\.|$)")
#: Se compone por concatenacion para que este archivo no contenga el literal.
_PATRON_CLAVE = re.compile("sk_" + r"(?:live|test)_" + r"[A-Za-z0-9_-]{20,}")
#: Igual: el bloque PEM se arma en tiempo de ejecucion.
_PATRON_CLAVE_PRIVADA = re.compile(
    r"-{5}" + "BEGIN " + r"[A-Z ]*PRIVATE KEY" + r"-{5}"
)
_PATRON_CADENA = re.compile(
    r"(?:postgres|postgresql)(?:\+psycopg2)?://[^\s\"'`]+"
    r"|rediss?://[^\s\"'`]+"
)
#: Puntuacion de cierre que puede quedar pegada a una cadena en Markdown o codigo.
_PUNTUACION_FINAL = ".,;:)]}>*|"

pytestmark = pytest.mark.skipif(
    shutil.which("git") is None,
    reason="la comprobacion de secretos requiere el ejecutable de git",
)


@dataclass(frozen=True)
class Hallazgo:
    """Un hueco de higiene de secretos, con su caso, su ruta y su regla."""

    caso: int
    ruta: str
    regla: str

    def __str__(self) -> str:
        return f"[caso {self.caso}] {self.ruta}: {self.regla}"


def _ejecutar_git(
    raiz_escaneada: Path, *argumentos: str
) -> subprocess.CompletedProcess:
    """Ejecuta git **acotado** a la raiz recibida con `git -C`.

    La raiz es siempre un parametro: no se deriva de `git rev-parse
    --show-toplevel` ni de ninguna otra consulta al repositorio contenedor.
    """
    return subprocess.run(
        [
            "git",
            "-C",
            str(raiz_escaneada),
            "-c",
            "core.quotepath=false",
            *argumentos,
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )


def _exigir_git(
    resultado: subprocess.CompletedProcess, raiz_escaneada: Path, comando: str
) -> None:
    if resultado.returncode != 0:
        raise RuntimeError(
            f"`git {comando}` fallo en {raiz_escaneada}: "
            f"{resultado.stderr.strip() or resultado.returncode}"
        )


def _es_plantilla(nombre: str) -> bool:
    """Una plantilla (`*.env.example`) es un archivo permitido."""
    return nombre.lower().endswith(".env.example")


def _es_archivo_de_entorno(nombre: str) -> bool:
    return _PATRON_ARCHIVO_ENTORNO.match(nombre) is not None


def _host_permitido(host: str | None) -> bool:
    """Clasifica el host de una cadena de conexion con credenciales.

    Permitidos: hosts locales (incluidos los nombres de servicio del Compose) y
    hosts reservados (no resuelven a un destino real). Cualquier otro host es un
    hallazgo, aunque lleve puerto. Un host ausente no tiene destino que filtrar.
    """
    if not host:
        return True
    normalizado = host.lower().strip("[]")
    if normalizado in HOSTS_LOCALES or normalizado == HOST_RESERVADO_EXACTO:
        return True
    return normalizado.endswith(SUFIJOS_RESERVADOS)


def _patrones_sensibles(texto: str) -> Iterator[str]:
    """Reglas sensibles encontradas en el texto de un archivo versionado.

    No marca `pk_*` (clave publicable, publica por diseno) ni las cadenas hacia
    hosts locales o reservados. Los marcadores de plantilla entre `<` y `>`
    (`<host-interno>`, `<clave>`) no son cadenas reales y se omiten.
    """
    for coincidencia in _PATRON_CLAVE.finditer(texto):
        valor = coincidencia.group(0)
        if valor in CLAVES_FICTICIAS:
            continue
        yield f"clave del proveedor de identidad con forma real ({valor[:9]}…)"

    for _ in _PATRON_CLAVE_PRIVADA.finditer(texto):
        yield "bloque de clave privada"

    for coincidencia in _PATRON_CADENA.finditer(texto):
        candidata = coincidencia.group(0).rstrip(_PUNTUACION_FINAL)
        if "<" in candidata or ">" in candidata:
            continue
        try:
            partes = urlsplit(candidata)
        except ValueError:
            continue
        if not partes.password:
            continue
        if _host_permitido(partes.hostname):
            continue
        yield (
            "cadena de conexion con credenciales hacia el host "
            f"'{partes.hostname}' ({partes.scheme})"
        )


def _archivos_versionados(raiz_escaneada: Path) -> list[str]:
    """Rutas del indice, relativas a la raiz escaneada (`git -C`)."""
    resultado = _ejecutar_git(raiz_escaneada, "ls-files", "-z")
    _exigir_git(resultado, raiz_escaneada, "ls-files")
    return [ruta for ruta in resultado.stdout.split("\0") if ruta]


def _revisar_versionados(rutas: list[str]) -> list[Hallazgo]:
    """Caso 1: `.env` o variante versionado, en cualquier profundidad."""
    hallazgos: list[Hallazgo] = []
    for ruta in rutas:
        nombre = Path(ruta).name
        if not _es_archivo_de_entorno(nombre) or _es_plantilla(nombre):
            continue
        hallazgos.append(
            Hallazgo(
                CASO_VERSIONADO,
                ruta,
                "archivo de entorno versionado (.env o variante); "
                "solo se versionan las plantillas *.env.example",
            )
        )
    return hallazgos


def _revisar_no_ignorados(raiz_escaneada: Path) -> list[Hallazgo]:
    """Caso 2: cada ruta de entorno debe estar ignorada, una por una."""
    hallazgos: list[Hallazgo] = []
    for ruta in RUTAS_DE_ENTORNO:
        resultado = _ejecutar_git(
            raiz_escaneada, "check-ignore", "--no-index", "--quiet", ruta
        )
        if resultado.returncode == 0:
            continue
        if resultado.returncode == 1:
            hallazgos.append(
                Hallazgo(
                    CASO_NO_IGNORADO,
                    ruta,
                    "la ruta no esta cubierta por .gitignore "
                    "(sin la regla o con la negacion de las plantillas rota)",
                )
            )
            continue
        _exigir_git(resultado, raiz_escaneada, "check-ignore")
    return hallazgos


def _revisar_patrones(
    raiz_escaneada: Path, rutas: list[str]
) -> list[Hallazgo]:
    """Caso 3: patron sensible dentro de un archivo versionado."""
    hallazgos: list[Hallazgo] = []
    for ruta in rutas:
        try:
            texto = (raiz_escaneada / ruta).read_text(
                encoding="utf-8", errors="ignore"
            )
        except OSError:
            continue
        for regla in _patrones_sensibles(texto):
            hallazgos.append(Hallazgo(CASO_PATRON_SENSIBLE, ruta, regla))
    return hallazgos


def _revisar_historia(raiz_escaneada: Path) -> list[Hallazgo]:
    """Caso 4: `.env` o variante en la historia, en cualquier profundidad.

    `-- .` acota el recorrido a la raiz escaneada; la salida de `git log` trae
    las rutas relativas a la raiz del repositorio, asi que se filtra por el
    nombre del archivo y se excluyen las plantillas.
    """
    resultado = _ejecutar_git(
        raiz_escaneada,
        "log",
        "--all",
        "--name-only",
        "--pretty=format:",
        "--",
        ".",
    )
    _exigir_git(resultado, raiz_escaneada, "log")

    hallazgos: dict[str, Hallazgo] = {}
    for linea in resultado.stdout.splitlines():
        nombre_completo = linea.strip()
        if not nombre_completo:
            continue
        nombre = Path(nombre_completo).name
        if not _es_archivo_de_entorno(nombre) or _es_plantilla(nombre):
            continue
        hallazgos.setdefault(
            nombre_completo,
            Hallazgo(
                CASO_HISTORIA,
                nombre_completo,
                "archivo de entorno en la historia; borrarlo no revierte "
                "la fuga: primero se rota el secreto (D-14)",
            ),
        )
    return list(hallazgos.values())


def verificar(raiz_repositorio: Path) -> list[Hallazgo]:
    """Recorre los cuatro casos de D-10 sobre `raiz_repositorio`.

    Funcion pura respecto del repositorio real: todo comando se ejecuta con
    `git -C raiz_repositorio`, de modo que apuntarla a un repositorio temporal
    no toca ni el indice ni la historia del proyecto.
    """
    raiz_escaneada = Path(raiz_repositorio).resolve()
    versionados = _archivos_versionados(raiz_escaneada)
    return [
        *_revisar_versionados(versionados),
        *_revisar_no_ignorados(raiz_escaneada),
        *_revisar_patrones(raiz_escaneada, versionados),
        *_revisar_historia(raiz_escaneada),
    ]


def _crear_repositorio(raiz_temporal: Path) -> None:
    _exigir_git(
        _ejecutar_git(raiz_temporal, "init", "-q"),
        raiz_temporal,
        "init",
    )


def _agregar(raiz_temporal: Path, *rutas: str, forzar: bool = False) -> None:
    argumentos = ["add", "-f", *rutas] if forzar else ["add", *rutas]
    _exigir_git(
        _ejecutar_git(raiz_temporal, *argumentos), raiz_temporal, "add"
    )


def _confirmar(raiz_temporal: Path, mensaje: str) -> None:
    """Commit con identidad explicita, sin tocar la configuracion global."""
    _exigir_git(
        _ejecutar_git(
            raiz_temporal,
            "-c",
            "user.name=Prueba 030",
            "-c",
            "user.email=prueba030@example.invalid",
            "-c",
            "commit.gpgsign=false",
            "commit",
            "-q",
            "-m",
            mensaje,
        ),
        raiz_temporal,
        "commit",
    )


def _repositorio_con_solo_plantilla(raiz_temporal: Path) -> None:
    """GITIGNORE correcto y una plantilla vacia en la historia (caso positivo)."""
    _crear_repositorio(raiz_temporal)
    (raiz_temporal / ".gitignore").write_text(
        "# Entornos: solo se versionan las plantillas\n"
        ".env\n"
        ".env.*\n"
        "!.env.example\n",
        encoding="utf-8",
    )
    backend = raiz_temporal / "backend"
    backend.mkdir()
    (backend / ".env.example").write_text(
        "DB_URL=\nCLERK_PUBLISHABLE_KEY=\nCLERK_SECRET_KEY=\n",
        encoding="utf-8",
    )
    _agregar(raiz_temporal, ".gitignore", "backend/.env.example")
    _confirmar(raiz_temporal, "plantilla con nombres y placeholders vacios")


def _repositorio_con_huecos(raiz_temporal: Path) -> None:
    """Repositorio temporal con los cuatro huecos, con datos generados.

    `.gitignore` ignora `.env`, `.env.production` y `.env.neon`, pero **no**
    `.env.local`; `backend/.env` entra al indice con `git add -f`; las
    credenciales y el host se generan en memoria; `frontend/.env` queda solo en
    la historia tras un `git rm`.
    """
    _crear_repositorio(raiz_temporal)
    (raiz_temporal / ".gitignore").write_text(
        ".env\n.env.production\n.env.neon\n", encoding="utf-8"
    )
    backend = raiz_temporal / "backend"
    frontend = raiz_temporal / "frontend"
    backend.mkdir()
    frontend.mkdir()

    (backend / ".env").write_text("MODO=demostracion\n", encoding="utf-8")
    (backend / ".env.example").write_text("DB_URL=\n", encoding="utf-8")
    (frontend / ".env").write_text("MODO=historial\n", encoding="utf-8")
    (raiz_temporal / ".env.local").write_text("EXTRA=1\n", encoding="utf-8")

    usuario = "usuario_" + secrets.token_hex(4)
    clave = secrets.token_hex(16)
    host = "host-" + secrets.token_hex(4)
    (backend / "credenciales_ficticias.txt").write_text(
        "\n".join(
            (
                "CLERK_SECRET_KEY=" + "sk_" + "test_" + secrets.token_hex(20),
                "CLERK_SECRET_KEY_ALT="
                + "sk_"
                + "live_"
                + secrets.token_hex(20),
                "DB_URL="
                + "postgresql+psycopg2"
                + "://"
                + usuario
                + ":"
                + clave
                + "@"
                + host
                + "/apt_erp",
                "REDIS_URL="
                + "redis"
                + "://"
                + ":"
                + secrets.token_hex(16)
                + "@"
                + host
                + ":6379",
            )
        )
        + "\n",
        encoding="utf-8",
    )

    _agregar(raiz_temporal, ".gitignore", "backend/.env.example")
    # Los dos `.env` estan ignorados: entran con `-f`, como cuando alguien
    # fuerza el archivo por encima de la regla.
    _agregar(raiz_temporal, "backend/.env", forzar=True)
    _agregar(raiz_temporal, "frontend/.env", forzar=True)
    _agregar(raiz_temporal, "backend/credenciales_ficticias.txt")
    _confirmar(raiz_temporal, "con un entorno versionado y un secreto ficticio")

    _exigir_git(
        _ejecutar_git(raiz_temporal, "rm", "-q", "frontend/.env"),
        raiz_temporal,
        "rm",
    )
    _confirmar(raiz_temporal, "se retira el entorno del frontend del indice")


@pytest.fixture(scope="module")
def hallazgos_del_proyecto() -> list[Hallazgo]:
    """Un solo recorrido del proyecto para los cuatro casos parametrizados."""
    return verificar(raiz)


def test_la_raiz_por_defecto_es_la_del_proyecto_y_no_la_del_repositorio():
    """La raiz escaneada es `Fase 2/Evidencias Proyecto/Evidencias de sistema`, no el toplevel."""
    assert raiz == Path(__file__).resolve().parents[4]
    assert raiz.name == "Evidencias de sistema"
    assert raiz.parent.name == "Evidencias Proyecto"
    assert raiz.parent.parent.name == "Fase 2"
    assert (raiz / "AGENTS.md").is_file()
    assert (raiz / "backend" / "tests" / "conftest.py").is_file()


def test_los_hallazgos_nombran_la_ruta_relativa_a_la_raiz(
    hallazgos_del_proyecto,
):
    for hallazgo in hallazgos_del_proyecto:
        assert not Path(hallazgo.ruta).is_absolute(), hallazgo
        assert ".." not in Path(hallazgo.ruta).parts, hallazgo


@pytest.mark.parametrize(
    "caso",
    [CASO_VERSIONADO, CASO_NO_IGNORADO, CASO_PATRON_SENSIBLE, CASO_HISTORIA],
    ids=["caso1-versionado", "caso2-no-ignorado", "caso3-patron", "caso4-historia"],
)
def test_el_proyecto_no_tiene_hallazgos(caso, hallazgos_del_proyecto):
    """Los cuatro casos de D-10, en un solo pase, sobre el proyecto."""
    propios = [h for h in hallazgos_del_proyecto if h.caso == caso]
    assert not propios, "\n".join(str(h) for h in propios)


@pytest.mark.parametrize(
    "host",
    [
        "localhost",
        "127.0.0.1",
        "::1",
        "db",
        "redis",
        "host_falso",
        "neon.example",
        "base.test",
        "destino.invalid",
    ],
)
def test_los_hosts_locales_y_reservados_estan_permitidos(host):
    assert _host_permitido(host)


@pytest.mark.parametrize(
    "host",
    [
        "h",
        "neon.tech",
        "ep-pooler.us-east-2.aws.neon.tech",
        "10.0.0.5",
        "almacen-privado",
    ],
)
def test_cualquier_otro_host_es_un_hallazgo(host):
    assert not _host_permitido(host)


def test_la_allowlist_de_claves_solo_admite_literales_exactos():
    for literal in sorted(CLAVES_FICTICIAS):
        assert list(_patrones_sensibles(literal)) == []

    # Una clave con la misma raiz que un fixture y cola de longitud real no es
    # el fixture: la allowlist es cerrada y no admite prefijos.
    parecida = "sk_" + "test_" + "falso" + "0" * 20
    assert list(_patrones_sensibles(parecida)) != []


def test_las_claves_publicables_no_son_secretos():
    publicable = "pk_" + "test_" + secrets.token_hex(20)
    assert list(_patrones_sensibles(publicable)) == []


@pytest.mark.parametrize("host", ["localhost", "db", "host_falso", "neon.example"])
def test_las_credenciales_hacia_hosts_permitidos_no_son_hallazgo(host):
    cadena = (
        "postgresql"
        + "://"
        + "postgres"
        + ":"
        + "postgres"
        + "@"
        + host
        + ":5432/apt_erp"
    )
    assert list(_patrones_sensibles(cadena)) == []


def test_una_cadena_con_credenciales_hacia_un_host_real_es_hallazgo():
    cadena = (
        "postgresql"
        + "://"
        + "usuario"
        + ":"
        + secrets.token_hex(16)
        + "@"
        + "bd-"
        + secrets.token_hex(4)
        + ":5432/apt_erp"
    )
    assert list(_patrones_sensibles(cadena)) != []


def test_una_historia_con_solo_la_plantilla_no_produce_hallazgo(tmp_path):
    """Caso positivo (V-01): la plantilla no es un entorno real."""
    _repositorio_con_solo_plantilla(tmp_path)

    hallazgos = verificar(tmp_path)

    assert hallazgos == [], "\n".join(str(h) for h in hallazgos)


def test_un_repositorio_con_huecos_devuelve_los_cuatro_diagnosticos(tmp_path):
    """Caso negativo (H-03, H-05, H-19, H-21): cuatro casos en un solo pase."""
    _repositorio_con_huecos(tmp_path)

    hallazgos = verificar(tmp_path)

    assert {h.caso for h in hallazgos} == {
        CASO_VERSIONADO,
        CASO_NO_IGNORADO,
        CASO_PATRON_SENSIBLE,
        CASO_HISTORIA,
    }, "\n".join(str(h) for h in hallazgos)

    assert [
        h.ruta for h in hallazgos if h.caso == CASO_VERSIONADO
    ] == ["backend/.env"]
    assert [
        h.ruta for h in hallazgos if h.caso == CASO_NO_IGNORADO
    ] == [".env.local"]

    patrones = [h for h in hallazgos if h.caso == CASO_PATRON_SENSIBLE]
    assert {h.ruta for h in patrones} == {"backend/credenciales_ficticias.txt"}
    assert len(patrones) == 4, "\n".join(str(h) for h in patrones)

    assert {
        h.ruta for h in hallazgos if h.caso == CASO_HISTORIA
    } == {"backend/.env", "frontend/.env"}


def test_la_verificacion_no_sube_al_repositorio_que_contiene_la_raiz(tmp_path):
    """La raiz recibida manda: un `.env` del repositorio padre no se escanea."""
    _crear_repositorio(tmp_path)
    (tmp_path / ".gitignore").write_text(".env\n", encoding="utf-8")
    (tmp_path / ".env").write_text("PADRE=1\n", encoding="utf-8")
    _agregar(tmp_path, ".gitignore", ".env", forzar=True)
    _confirmar(tmp_path, "hueco en el repositorio padre")

    anidada = tmp_path / "proyecto"
    anidada.mkdir()
    _repositorio_con_solo_plantilla(anidada)

    assert verificar(anidada) == []
    assert any(
        h.caso == CASO_VERSIONADO and h.ruta == ".env"
        for h in verificar(tmp_path)
    )
