# Tareas — Feature 030: Despliegue de la demostración en la nube

**Feature:** `030-despliegue-demo/`
**Spec:** [spec.md](spec.md) — aprobada (01/Dic/2026); `@reviewer` **APROBADO**
**Plan:** [plan.md](plan.md) — borrador para aprobación (01/Dic/2026)
**Hito:** 2 — 11/Dic/2026

> **Sin dependencias nuevas.** No se instala nada en `requirements*.txt` ni en `package.json`. El test de
> secretos usa `stdlib` + `git`; `vercel.json` es configuración.

> **Granularidad.** 14 tareas (T1–T13 + T9.1) para que `@implementer` ejecute **una por llamada**. T1–T4
> son la guardia de secretos y van **antes** de cualquier verificación de cierre (nota 4 del
> `@reviewer`): primero la prueba en rojo, después `.gitignore`, después plantillas y fixtures, y recién
> entonces el verde. T9–T12 son **manuales** (paneles y credenciales); no las ejecuta el implementador sin
> el usuario. T9.1 nace del fallo real de T9 en Render.

> **Orden.** `T1 → T2 → T3 → T4`; `T5, T6, T7, T8` en cualquier orden tras T4; `T9 → T9.1 → T10 → T11 →
> T12 → T13`. T9.1 se ejecuta **antes** de crear la SPA; T10 necesita la URL de Render de T9 y T11
> necesita el dominio de Vercel de T10.

> **Rutas raíz de los paneles.** Render y Vercel las piden **relativas a la raíz del repositorio**
> (`Proyecto Capstone`), no al workspace local: `Fase 2/Evidencias Proyecto/Evidencias de sistema/backend` y
> `Fase 2/Evidencias Proyecto/Evidencias de sistema/frontend`. El `vercel.json` vive en `frontend/` y se lee desde esa raíz;
> `outputDirectory` sigue siendo `dist/frontend-app/browser`.

## Convenciones

- Cada tarea escribe **primero** la prueba que falla (TDD) y deja la suite en verde antes de marcarse.
- No se relaja una prueba existente para que pase. Si una expectativa cambia (por ejemplo, una cadena
  de fixture), se justifica en la tarea y en la evidencia.
- Las casillas `[ ]` las marca el implementador al completar, no el planificador.
- Toda tarea termina con su verificación exacta en PowerShell y con la suite que corresponda.
- **Backend:** `cd backend; pytest`.
- **Frontend:** `cd frontend; $env:CHROME_BIN = "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"; npx ng test --watch=false --browsers=ChromeHeadless`.
- **Nunca** `npm test` a secas (Karma queda en watch).
- **No** se toca `database/`, el modelo, los DTOs, la matriz, los endpoints ni `frontend/src/**`.

---

## T1 — Test de secretos versionados en rojo

**ACs:** AC-4 (base), AC-2, AC-3 (anticipación).
**Toca:** `backend/`.
**Depende de:** nada.
**Manual:** no.

**Objetivo:** crear la comprobación ejecutable de D-10 que falla hoy y que será la guardia de la feature.

**Archivos:**
- `backend/tests/no_funcional/seguridad/test_secretos_versionado_030.py` (nuevo).

**Pasos:**

- [x] Implementar `raiz = Path(__file__).resolve().parents[4]` (`Fase 2/Evidencias Proyecto/Evidencias de sistema`) y una
      función `verificar(raiz) -> list[Hallazgo]` inyectable.
- [x] Caso 1: `git ls-files`, basename `^\.env(\.|$)` y exclusión de `*.env.example`.
- [x] Caso 2: `git check-ignore --no-index --quiet` **por ruta** (`.env`, `.env.local`,
      `.env.production`, `.env.neon`).
- [x] Caso 3: patrones de clave (`sk_(live|test)_[A-Za-z0-9_-]{20,}`, bloque PEM) y cadenas de conexión
      con credenciales; clasificar host con `urlsplit` (local/reservado permitido; otro, hallazgo).
- [x] Caso 4: historia con `git log --all --name-only` y pathspecs glob, excluyendo `*.env.example`.
- [x] Caso positivo (historia con solo `backend/.env.example`) y negativo (repo temporal con `git init`,
      `-c user.name/-c user.email`, credenciales generadas con `secrets.token_hex(16)`).
- [x] `skipif` si `shutil.which("git") is None`; sin fixtures con forma de secreto en el archivo.

  **Resultado (rojo esperado, 01/Dic/2026):** 30 tests, **2 failed / 28 passed** en 21,12 s.
  Fallan `caso2-no-ignorado` (`.env.local`, `.env.production`, `.env.neon` sin regla en
  `.gitignore`) y `caso3-patron` (`backend/.env.example` con host de proveedor y 4 líneas de
  `test_configuracion_base_datos.py` con host `h`). Casos 1 y 4, el positivo, el negativo
  (cuatro diagnósticos en un pase) y la prueba de raíz acotada (repo anidado) en verde.

**Verificación:**

```powershell
cd backend
pytest tests/no_funcional/seguridad/test_secretos_versionado_030.py -v
```

**Esperado (rojo):** fallan al menos el caso 2 (`.env.local` no ignorado) y el caso 3 (fixtures con host
`h` en `test_configuracion_base_datos.py`). El caso 1 y el 4 pueden pasar ya.

**Hecho cuando:** la prueba existe, es determinista, no toca la base y **falla por las razones
esperadas**, con mensajes que nombran la ruta y la regla.

---

## T2 — `.gitignore` de entornos, claves y plantillas

**ACs:** AC-1 (y desbloquea AC-2/AC-4).
**Toca:** raíz (`backend/` no).
**Depende de:** T1 (la prueba define el contrato).

**Objetivo:** que ningún `.env` ni variante, clave o certificado pueda versionarse, y que las plantillas
sigan versionándose.

**Archivos:**
- `.gitignore`.

**Pasos:**

- [x] Añadir `.env` y `.env.*`, con `!.env.example` **después** de la regla que lo ignora.
- [x] Añadir `*.pem`, `*.key`, `*.p12`, `*.pfx` y `secrets/`.
- [x] Conservar todas las reglas existentes.

**Verificación (una ruta por comando, nunca todas juntas):**

```powershell
git check-ignore --no-index -v .env
git check-ignore --no-index -v .env.local
git check-ignore --no-index -v .env.production
git check-ignore --no-index -v .env.neon
git check-ignore --no-index -v secrets/clave.pem
git check-ignore --no-index -v clave.pem
git check-ignore --no-index -v clave.key
git check-ignore --no-index -v env.example              # debe salir SIN línea (exit 1)
git check-ignore --no-index --quiet backend/.env.example   # exit 1: la plantilla NO está ignorada
git ls-files --error-unmatch backend/.env.example          # exit 0: la plantilla sigue versionada
```

**Nota sobre la plantilla de `backend/`:** no se comprueba con `git check-ignore -v`. La negación
`!.env.example` también coincide, así que git imprime esa línea con exit 0 y parece «ignorada» sin
serlo. La comprobación válida es `--quiet` (exit 1 = no ignorada) más `git ls-files --error-unmatch`
(exit 0 = versionada); el exit 0 de `-v` no significa «ignorado».

**Hecho cuando:** cada ruta ignorada devuelve **una línea de regla** y las dos plantillas constan como
**no** ignoradas (`--quiet`, exit 1) y **versionadas** (`git ls-files --error-unmatch`, exit 0).

**Resultado (01/Dic/2026):** `.gitignore` de la raíz con una sección nueva
`# Entornos, claves y certificados (Feature 030)`: `.env`, `.env.*`, `!.env.example`, `*.pem`, `*.key`,
`*.p12`, `*.pfx`, `secrets/`; `.env` se movió allí desde el bloque de Python y el resto de las reglas
(Python, Angular/Node, logs, dumps, IDEs) quedó intacto. `git check-ignore --no-index -v` devuelve **una
línea** para `.env` (`.gitignore:25:.env`), `.env.local` / `.env.production` / `.env.neon` (`.env.*:26`),
`secrets/clave.pem` (`secrets/:32`), `clave.pem` (`*.pem:28`) y `clave.key` (`*.key:29`); `env.example`
sale sin línea (exit 1), como se espera.

**Matiz del propio `git` (git 2.45.1) en la última comprobación:** `git check-ignore --no-index -v
backend/.env.example` **no** sale vacío, sino con la línea de la **negación** `!.env.example` y exit 0.
Con `-v`, git informa el último patrón que coincide, y una negación también coincide; ese 0 **no**
significa «ignorado». La plantilla **no** está ignorada: `git check-ignore --no-index --quiet
backend/.env.example` devuelve exit 1 (la comprobación que usa el caso 2 del test), `git check-ignore
--no-index --quiet env.example` exit 1, `git status --ignored=matching` no lista ninguna de las dos y
`git ls-files --error-unmatch` confirma que siguen versionadas. Se mantiene `!.env.example` porque es lo
que exige el paso 1 y `.env.*` es la única forma de cubrir variantes no enumeradas.

---

## T3 — Plantillas y fixtures normalizados (antes de verificar AC-3/AC-4)

**ACs:** AC-3, AC-4 (fixtures), nota 4 del `@reviewer`.
**Toca:** `backend/` y raíz.
**Depende de:** T2.

**Objetivo:** que las plantillas solo tengan nombres y placeholders, y que los fixtures del test unitario
no parezcan secretos reales.

**Archivos:**
- `env.example`.
- `backend/.env.example`.
- `backend/tests/funcional/unitarios/test_configuracion_base_datos.py` (**solo fixtures y sus
  expectativas**; no se cambia el comportamiento probado).

**Pasos:**

- [x] `backend/.env.example`: `DB_URL` comentada a
      `postgresql://tu_usuario:tu_clave@host_falso/apt_erp?sslmode=require` (sin host con forma de
      proveedor).
- [x] `env.example` (plantilla de Compose y del `.env` local): agregar por nombre `ALLOWED_ORIGINS`,
      `AZP_PERMITIDOS`, `REDIS_URL`, `LIMITE_TASA_HABILITADO`, `LIMITE_TASA_MAX_PETICIONES`,
      `LIMITE_TASA_VENTANA_SEGUNDOS`, `LIMITE_TASA_CONFIAR_PROXY`, `TIEMPO_REAL_HABILITADO`,
      `TIEMPO_REAL_LATIDO_SEGUNDOS`, `LOG_LEVEL` y `LOG_FORMAT`, con defaults locales o placeholders.
- [x] `backend/.env.example` (plantilla canónica de un backend aislado en Render/VPS): agregar **los
      mismos nombres** con los mismos defaults locales o placeholders, conservando la nota de que Clerk
      vive en el `.env` de la raíz y no se duplica aquí. La duplicación es solo de **nombres**: cada
      archivo tiene su lector y ningún valor real se repite. Así AC-3 es verificable sobre cualquiera de
      las dos plantillas.
- [x] Declarar en la cabecera de cada plantilla su rol: `env.example` = Compose/local; `backend/.env.example`
      = backend aislado (Render/VPS).
- [x] En `test_configuracion_base_datos.py`, normalizar las **dos** cadenas con host `h` (la variante
      `postgres://` con puerto y base, y la variante `postgresql://` sin puerto) a
      `tu_usuario:tu_clave@host_falso…` y sus expectativas; se normalizan también las credenciales `u:p`
      del host reservado `neon.example` a `tu_usuario:tu_clave@neon.example`.
- [x] No tocar `database/`, DDL ni semilla.

**Verificación:**

```powershell
cd backend
pytest tests/funcional/unitarios/test_configuracion_base_datos.py -v
```

```powershell
git grep -nE 'postgres(ql)?(\+psycopg2)?://[^:@/[:space:]]+:[^@/[:space:]]+@'
```

**Esperado:** el test unitario sigue verde; el `git grep` solo muestra hosts locales o reservados y
marcadores (`tu_usuario:tu_clave`, `host_falso`, `*.example`).

**Hecho cuando:** `env.example` y `backend/.env.example` listan todas las variables del demo por nombre
(cada una en al menos una, y las de operación en ambas), la plantilla de `DB_URL` usa `host_falso`, cada
plantilla declara su rol y los fixtures con `h` ya no existen.

---

## T4 — Test de secretos en verde y suite de seguridad

**ACs:** AC-2, AC-4, AC-5, AC-6.
**Toca:** `backend/`.
**Depende de:** T1, T2, T3.

**Objetivo:** cerrar la guardia de secretos con los seis casos en verde y sin falsos positivos.

**Archivos:**
- `backend/tests/no_funcional/seguridad/test_secretos_versionado_030.py` (ajustes si hace falta).

**Verificación:**

```powershell
cd backend
pytest tests/no_funcional/seguridad/test_secretos_versionado_030.py -v
pytest tests/no_funcional/seguridad
```

```powershell
git grep -nE 'sk_(live|test)_[A-Za-z0-9_-]{20,}|-----BEGIN'
git grep -nE 'rediss?://([^:@/[:space:]]*):[^@/[:space:]]{16,}@'
```

**Esperado:** los seis casos en verde (4 + positivo + negativo); ambos `git grep` sin resultados (exit 1);
la suite de seguridad completa sin fallos.

**Hecho cuando:** el caso negativo devuelve los cuatro diagnósticos en el repo temporal, el positivo no
produce hallazgo, la allowlist es cerrada (locales y reservados, literales exactos) y el repositorio real
queda limpio.

- [x] **T4 completada (01/Dic/2026).**

**Resultado (01/Dic/2026):**

- **Test de secretos:** `pytest tests/no_funcional/seguridad/test_secretos_versionado_030.py -v` →
  **30 passed** en 18,06 s. Los seis casos están cubiertos: los cuatro parametrizados sobre el proyecto
  (`caso1-versionado`, `caso2-no-ignorado`, `caso3-patron`, `caso4-historia`), el **positivo**
  (`test_una_historia_con_solo_la_plantilla_no_produce_hallazgo` → `[]`) y el **negativo**
  (`test_un_repositorio_con_huecos_devuelve_los_cuatro_diagnosticos` → los cuatro casos en un pase, con
  `backend/.env` versionado, `.env.local` no ignorado, cuatro patrones sintéticos y los dos `.env` en la
  historia). La prueba de raíz acotada (repo anidado) y las de allowlist cerrada también en verde.
- **Suite de seguridad completa:** `pytest tests/no_funcional/seguridad` → **522 passed, 4 warnings** en
  131,37 s (0 failed, 0 skipped). Ningún test heredado cambia de resultado; no se tocó ningún archivo de
  la app ni de los tests existentes.
- **Grep de claves y bloques PEM:** el comando de la verificación (patrón de clave secreta + marca de
  inicio de bloque PEM) → **sin resultados (exit 1)** sobre el árbol versionado.
- **Grep de Redis con contraseña:** `git grep -nE 'rediss?://([^:@/[:space:]]*):[^@/[:space:]]{16,}@'`
  → **sin resultados (exit 1)**, incluida la forma con usuario vacío.
- **Grep de cadenas PostgreSQL con credenciales:** coincidencias revisadas una a una: `localhost:5433`
  (guías y tests gated), `db:5432` (`test_salud_024.py`), `host_falso` (`backend/.env.example`,
  `env.example` y fixtures de `test_configuracion_base_datos.py`), `neon.example` (mismo test) y
  `127.0.0.1:1` (fixture aislado de AC-8 en `spec.md`). Todas locales, reservadas o marcadores; ninguna
  hacia un host real. `opencode.json` apunta a `localhost` (entorno local).
- **Auditoría ampliada con `--untracked` (previa al commit de la carpeta 030):** no aparece ninguna
  cadena PostgreSQL ni Redis prohibida en los archivos nuevos. Las únicas coincidencias del patrón de
  clave/PEM son **citas del propio patrón** en `plan.md:260`, `spec.md:693`, `spec.md:1005` y en el
  bloque de verificación de `tasks.md`: no son bloques PEM ni secretos. Al versionarse la carpeta 030,
  el primer grep de AC-5 devolverá esas líneas de documentación; conviene partirlas al reescribir la
  cita en el cierre (T13) para que el grep quede literalmente vacío. El **test** de secretos no las
  marca (la coincidencia de su regex exige la cabecera completa y la cita lleva puntos suspensivos):
  simulación de `_patrones_sensibles` sobre los 44 archivos de la 030 y la carpeta de seguridad → sin
  hallazgos en fuentes (solo `.pyc` ignorados por `__pycache__/`).

---

## T5 — `$PORT` en la imagen del backend

**ACs:** AC-7.
**Toca:** `backend/`.
**Depende de:** T4.

**Objetivo:** que el contenedor escuche el puerto que inyecta el proveedor, con `8000` por defecto.

**Archivos:**
- `backend/Dockerfile`.

**Pasos:**

- [x] `ENV PORT=8000`; `HEALTHCHECK` con `sh -c 'curl -fsS "http://127.0.0.1:${PORT}/health"'`.
- [x] `CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT} --no-access-log"]`.
- [x] No tocar etapas, `WORKDIR`, dependencias ni `EXPOSE`.

**Verificación:**

```powershell
docker build -t compustock-backend-030 ./backend
docker run --rm -d --name b030-9090 -e PORT=9090 -p 9090:9090 -e DB_URL=sqlite+pysqlite:///:memory: compustock-backend-030
curl.exe -fsS http://localhost:9090/health
docker rm -f b030-9090
docker run --rm -d --name b030-8000 -p 8000:8000 -e DB_URL=sqlite+pysqlite:///:memory: compustock-backend-030
curl.exe -fsS http://localhost:8000/health
docker rm -f b030-8000
```

**Esperado:** `{"status":"healthy"}` en `9090` con `PORT` y en `8000` sin ella.

**Hecho cuando:** ambos arranques responden y la sonda usa la misma variable que el arranque.

- [x] **T5 completada (01/Dic/2026).**

**Resultado (01/Dic/2026):**

- **Build:** `docker build -t compustock-backend-030 ./backend` → imagen `compustock-backend-030:latest`
  (`d9b1f79a663d`, 326 MB) construida sin errores. `HEALTHCHECK` y `CMD` pasan a forma shell para
  expandir `${PORT}` en tiempo de ejecución, con `ENV PORT=8000` como default. Etapas, `WORKDIR`,
  dependencias y `EXPOSE 8000` sin cambios.
- **`PORT=9090`:** `docker run --rm -d --name b030-9090 -e PORT=9090 -p 9090:9090 ...` →
  `curl http://localhost:9090/health` devuelve **`{"status":"healthy"}`**; el log muestra
  `Uvicorn running on http://0.0.0.0:9090`; dentro del contenedor `PORT=9090` y
  `curl -fsS "http://127.0.0.1:${PORT}/health"` responde igual. `docker inspect .State.Health` queda
  **`healthy`** (la primera sonda del `start-period` falló por el arranque y la siguiente respondió).
- **Sin `PORT` (default 8000):** el 8000 del host estaba ocupado por `compustock_backend` de Compose; se
  detuvo, se ejecutó el comando exacto de la tarea y `curl http://localhost:8000/health` devolvió
  **`{"status":"healthy"}`**; dentro del contenedor `PORT=8000` y la sonda con `${PORT}` respondió igual.
  Se eliminó el contenedor de prueba y se reinició `compustock_backend`, verificado con
  `{"status":"healthy"}`. Sin tocar Compose, la misma prueba con `-p 18000:8000` también había dado
  `healthy`.

---

## T6 — `AZP_PERMITIDOS`, validación de orígenes y `security.py`

**ACs:** AC-9, AC-11 (rechazo de `*`).
**Toca:** `backend/`.
**Depende de:** T4.

**Objetivo:** que el origen del token y la lista CORS se declaren por entorno, con una regla de formato
única y fallo cerrado.

**Archivos:**
- `backend/app/core/config.py`.
- `backend/app/core/security.py`.
- `backend/app/main.py` (solo la guardia de orígenes; no se toca CORS ni el resto).
- `backend/tests/no_funcional/seguridad/test_azp_030.py` (nuevo).
- `backend/tests/no_funcional/seguridad/test_cors_024.py` (extender con `*` y formatos inválidos).

**Pasos (prueba primero):**

- [x] Escribir `test_azp_030.py`: default aceptado; dominio configurado aceptado; origen ajeno 401; y
      arranques fallidos por `""`, `*`, `http://*`, `dominio.com`, `https://dominio/`,
      `https://dominio/app`, `ftp://dominio` y `http://:4200`.
- [x] Extender `test_cors_024.py`: `ALLOWED_ORIGINS="*"` y un origen mal formado impiden `crear_app()`.
- [x] `config.py`: agregar `AZP_PERMITIDOS` (default local), el validador compartido y
      `azp_permitidos` como `frozenset`; exponer `validar_lista_origenes` para `main.py`.
- [x] `security.py`: eliminar el `frozenset` literal y comparar contra `settings.azp_permitidos`.
- [x] `main.py`: usar `validar_lista_origenes(settings.ALLOWED_ORIGINS)` en la guardia de arranque.

**Verificación:**

```powershell
cd backend
pytest tests/no_funcional/seguridad/test_azp_030.py -v
pytest tests/no_funcional/seguridad/test_cors_024.py tests/no_funcional/seguridad/test_auth.py -v
pytest
```

**Esperado:** los casos nuevos en verde; la suite heredada de `azp` y CORS sigue verde **sin** declarar la
variable; `pytest` global sin fallos.

**Hecho cuando:** `azp` y CORS se leen de la configuración con la **misma** regla, `*` y los formatos
inválidos impiden arrancar, y ningún test existente se relajó.

- [x] **T6 completada (01/Dic/2026).**

**Resultado (01/Dic/2026):**

- **Diseño del validador:** `validar_lista_origenes(valor, nombre)` en `config.py` separa por comas,
  recorta y descarta vacíos, exige al menos uno y valida cada entrada con `urlsplit`: esquema `http`/
  `https`, host no vacío, puerto opcional válido, sin path, barra final, query, fragmento, credenciales,
  espacios ni comodines. `ALLOWED_ORIGINS` y `AZP_PERMITIDOS` comparten el validador vía
  `@field_validator(..., info)`; `main.py` reaplica la misma función sobre el valor vigente (un
  `settings` monkeypatcheado no pasa por Pydantic) y `security.py` compara el `azp` contra
  `settings.azp_permitidos` (frozenset), manteniendo el 401 cerrado y el mensaje «origen no autorizado».
- **`test_azp_030.py` (nuevo):** **30 passed** en 6,74 s. Default local aceptado con token firmado y
  JWKS efímero (200 en `/api/v1/auth/me`), `azp` ajeno 401 con el local 200 como guarda, dominio
  configurado aceptado (200) y el local anterior rechazado (401), arranques fallidos con los ocho
  valores en ambas variables, y normalización de espacios/entradas vacías en el validador compartido.
  Los helpers de clave/JWKS se reutilizan de `test_auth.py`; no se añaden credenciales ni JWT reales.
- **`test_cors_024.py` extendido:** **11 passed** (8 heredados + 3 nuevos: `*`, `dominio.com` y
  `https://dominio/app` impiden `crear_app()`).
- **Suites heredadas:** `test_cors_024.py + test_auth.py + test_configuracion_024.py` → **114 passed** en
  36,03 s, sin declarar `AZP_PERMITIDOS` (el default local conserva la suite de la 006 y el recorte de
  la 024).
- **Suite global:** `pytest` → **2571 passed, 145 skipped, 0 failed** en 837,18 s (13:57); los 145
  `skipped` son los módulos gated de PostgreSQL/Redis sin sus variables de entorno.

---

## T7 — `pool_pre_ping` en el motor de negocio

**ACs:** AC-10.
**Toca:** `backend/`.
**Depende de:** T4.

**Objetivo:** que la primera petición tras la suspensión de Neon no falle por una conexión muerta.

**Archivos:**
- `backend/app/db/database.py`.
- `backend/tests/funcional/unitarios/test_pool_pre_ping_030.py` (nuevo).

**Pasos (prueba primero):**

- [x] Test: `database.engine.pool._pre_ping is True` y `motor_readiness.pool` es `NullPool`.
- [x] `create_engine(resolver_url_base_datos(), pool_pre_ping=True)`.
- [x] No tocar `opciones_motor_readiness`, `crear_motor_readiness` ni las sesiones.

**Verificación:**

```powershell
cd backend
pytest tests/funcional/unitarios/test_pool_pre_ping_030.py -v
pytest
```

**Hecho cuando:** el test pasa, readiness sigue sin `pool_pre_ping` y la suite global está verde.

- [x] **T7 completada (01/Dic/2026).**

**Resultado (01/Dic/2026):**

- **Cambio:** el motor de negocio se crea con
  `create_engine(resolver_url_base_datos(), pool_pre_ping=True)`; una única línea más el comentario que
  explica la suspensión de Neon. `opciones_motor_readiness`, `crear_motor_readiness`, `SessionLocal` y las
  factorías de sesión quedaron intactas.
- **`test_pool_pre_ping_030.py` (nuevo):** **3 passed** en 0,71 s. Antes del cambio fallaba el caso de
  negocio (`1 failed, 2 passed`); ahora `engine.pool._pre_ping is True`, `motor_readiness.pool` es
  `NullPool` y el pool de readiness no activa `pre_ping`.
- **Suite global:** `pytest` → **2574 passed, 145 skipped, 0 failed** en 588,95 s (9:48). Son los 2571
  de referencia más los 3 casos nuevos; los 145 `skipped` siguen siendo los módulos gated de
  PostgreSQL/Redis sin sus variables de entorno. Ningún test existente cambió de resultado.

---

## T8 — Compose local: `version:` fuera y 5433 en loopback

**ACs:** AC-21.
**Toca:** raíz.
**Depende de:** T4.

**Objetivo:** quitar la advertencia de Compose y dejar de exponer PostgreSQL a la red local (DT-03).

**Archivos:**
- `docker-compose.yml`.

**Pasos:**

- [x] Quitar `version: '3.8'`.
- [x] Cambiar el mapeo de `db` a `- "127.0.0.1:${DB_PORT:-5433}:5432"`.
- [x] No tocar servicios, volúmenes, red, `DB_PORT: 5432` del backend ni variables.

**Verificación:**

```powershell
docker compose -f docker-compose.yml config -q
docker compose -f docker-compose.yml up -d db
docker ps --filter name=compustock_db --format "{{.Ports}}"
cd backend
$env:POSTGRES_TEST_URL = "postgresql://postgres:postgres@localhost:5433/postgres"
pytest tests/funcional/sistema
```

**Esperado:** `config -q` sin advertencia de `version`; el mapeo es `127.0.0.1:5433->5432/tcp`; los gated
de PostgreSQL siguen verdes (si el resolvedor eligiera IPv6, usar `127.0.0.1:5433`, mismo patrón que Redis).

**Hecho cuando:** el compose valida sin advertencias, el puerto queda en loopback y los gated pasan.

- [x] **T8 completada (01/Dic/2026).**

**Resultado (01/Dic/2026):**

- **Compose:** `version: '3.8'` eliminado; el mapeo de `db` pasa a
  `- "127.0.0.1:${DB_PORT:-5433}:5432"` con un comentario que cita DT-03. Servicios, volúmenes, red,
  `DB_PORT: 5432` interno del backend y variables intactos.
- **Validación:** `docker compose -f docker-compose.yml config -q` → exit 0 **sin** la advertencia de
  `version` (antes salía `the attribute \`version\` is obsolete`).
- **Recreo y mapeo:** `docker compose up -d db` recreó `compustock_db` (volumen conservado) y
  `docker ps` muestra **`127.0.0.1:5433->5432/tcp`**; `docker port` confirma `5432/tcp -> 127.0.0.1:5433`.
  El `db` quedó `healthy`.
- **Backend tras el recreo:** `compustock_backend` sigue `Up (healthy)`, `/health` → **200** y `/ready` →
  **`{"status":"ready"}`**; el pool con `pool_pre_ping` (T7) descartó las conexiones muertas y reconectó.
- **Gated PostgreSQL 16:** con `POSTGRES_TEST_URL=postgresql://postgres:postgres@localhost:5433/postgres`,
  `pytest tests/funcional/sistema` → **161 passed, 0 failed, 0 skipped** en 2452,52 s (40:52). `localhost`
  resolvió y conectó por IPv4, así que **no** hizo falta el ajuste a `127.0.0.1:5433`; ambos hosts se
  comprobaron con psycopg2 (`select 1`) y responden. No se borró el volumen (`down -v` no se usó).

---

## T9 — Runbook, Render Key Value y backend desplegado (MANUAL)

**ACs:** AC-8, AC-12, AC-18, AC-19 (base), AC-20 (borrador).
**Toca:** docs + paneles.
**Depende de:** T5, T6, T7, T8.
**Manual:** **sí** (credenciales y paneles).

**Objetivo:** dejar el backend escuchando en Render con su Redis y el runbook escrito con nombres, no
valores.

**Archivos:**
- `docs/spec/features/030-despliegue-demo/evidencia/README.md` (nuevo).

**Pasos:**

- [ ] Escribir el runbook (orden, variables **por nombre**, verificación por paso, rotación y push
      protection, calentamiento).
- [ ] Registrar el prerrequisito de la base con sus conteos (sin cadena ni contraseña).
- [ ] Crear **Render Key Value** en la misma región; copiar la URL **interna** `redis://…:6379` al
      servicio (no habilitar acceso externo).
- [ ] Crear el **web service** con el repo, **Root Directory `Fase 2/Evidencias Proyecto/Evidencias de sistema/backend`**
      (relativo a la raíz del repositorio, no al workspace local), Docker, plan Free y sonda `/health`.
- [ ] Declarar las variables del backend por nombre (incluida `AZP_PERMITIDOS` y `REDIS_URL`), sin
      escribir valores en el repositorio.
- [ ] Verificar y capturar: `/health` 200, `/ready` 200, `/openapi.json` 79 paths, `REDIS_URL` interno y
      `compustock_rate_limit_requests_total` creciendo tras unas peticiones.

**Verificación:**

```powershell
curl.exe -s -o NUL -w "%{http_code}" https://<backend>.onrender.com/health
curl.exe -s https://<backend>.onrender.com/ready
curl.exe -s https://<backend>.onrender.com/openapi.json | ConvertFrom-Json | Select-Object -ExpandProperty paths | Measure-Object
```

**Hecho cuando:** el servicio responde `/health` y `/ready`, el contrato está en 79 paths, el limitador
apunta al Redis interno y la evidencia no contiene valores sensibles.

---

## T9.1 — Normalizar `postgresql://` al driver psycopg2

**ACs:** AC-8 (arranque del demo) y el contrato de `DB_URL` de la spec §1.4/§7.1 (“la cadena de Neon sirve
tal cual”).
**Toca:** `backend/`.
**Depende de:** T9 (defecto detectado al desplegar) y T3 (fixtures ya normalizados).
**Manual:** **parcial** (el push y la verificación en Render requieren el panel).

**Objetivo:** que una cadena `postgresql://…` **sin driver** —la que entrega Neon— arranque el backend sin
tocar el panel, sin agregar `psycopg` y sin romper la suite.

**Defecto:** SQLAlchemy 2.1 resuelve `postgresql://` al dialecto **psycopg (v3)**, que no está instalado.
El arranque en Render falla con `ModuleNotFoundError: No module named 'psycopg'` en `create_engine`
(`app/db/database.py:31`). En local no se vio porque `DB_URL` se compone desde `DB_*` con
`postgresql+psycopg2://`, `normalizar_cadena_base_datos` solo reescribe `postgres://` y los tests
**afirman que `postgresql://` se conserva**. Workaround temporal ya aplicado por el usuario en Render:
`DB_URL` con `+psycopg2` manual.

**Archivos:**
- `backend/app/core/config.py`.
- `backend/tests/funcional/unitarios/test_configuracion_base_datos.py`.

**Pasos (prueba primero):**

- [x] Actualizar `test_la_url_completa_tiene_prioridad_sobre_los_componentes`: la URL
      `postgresql://…?sslmode=require` ahora se espera como `postgresql+psycopg2://…?sslmode=require`
      (la prioridad sobre `DB_*` no cambia).
- [x] Actualizar `test_recorta_espacios_y_conserva_el_esquema_postgresql`: recorta y **normaliza**; se
      renombra a `test_recorta_espacios_y_normaliza_el_esquema_postgresql` y se justifica en la tarea (la
      expectativa cambia a propósito, no se relaja para que pase).
- [x] Añadir un caso `postgresql+psycopg2://…` que quede **idempotente** (sin doble driver) y un caso
      `postgres://…` que siga normalizando a `postgresql+psycopg2://`.
- [x] `normalizar_cadena_base_datos`: reescribir `postgresql://` y `postgres://` a
      `postgresql+psycopg2://`; no tocar una URL que ya trae `+psycopg2`; conservar credenciales, host,
      puerto, base y **query string** (`?sslmode=require`).
- [x] **No** agregar `psycopg` a `requirements.txt`: el driver del proyecto es `psycopg2-binary`.

**Verificación:**

```powershell
cd backend
pytest tests/funcional/unitarios/test_configuracion_base_datos.py -v
pytest
```

```powershell
git add backend/app/core/config.py backend/tests/funcional/unitarios/test_configuracion_base_datos.py
git commit -m "fix(030): normalizar postgresql:// a psycopg2 en DB_URL"
git push
```

```powershell
# Tras el redeploy automático de Render, con DB_URL SIN driver y con ?sslmode=require:
curl.exe -s -o NUL -w "%{http_code}" https://<backend>.onrender.com/health
curl.exe -s https://<backend>.onrender.com/ready
```

**Esperado:** los tres casos de normalización y la suite global en verde; Render arranca con la URL **sin
driver**, `/health` 200 y `/ready` `{"status":"ready"}`.

**Hecho cuando:** la cadena de Neon sirve tal cual (sin `+psycopg2` manual), la normalización es
idempotente, la query string se conserva, no se agregó `psycopg` y la evidencia registra ambas formas
(`postgresql://` y `postgresql+psycopg2://`) funcionando. El workaround del panel puede retirarse después
del fix.

- [x] **T9.1 completada (01/Dic/2026).**

**Resultado (01/Dic/2026):**

- **Causa corregida:** `normalizar_cadena_base_datos` reescribe **ambos** esquemas sin driver
  (`postgresql://` y `postgres://`) a `postgresql+psycopg2://`; una URL con driver explícito
  (`postgresql+psycopg2://…`) queda idéntica. Credenciales, host, puerto, base y `?sslmode=require` se
  conservan. No se agregó nada a `requirements.txt`.
- **Tests unitarios:** `test_configuracion_base_datos.py` → **9 passed** en 1,72 s. Antes del cambio:
  **2 failed / 7 passed** (la prioridad y el recorte esperaban `postgresql://` sin driver). Se renombró
  `test_recorta_espacios_y_conserva_el_esquema_postgresql` a
  `test_recorta_espacios_y_normaliza_el_esquema_postgresql` y se agregó
  `test_la_url_con_driver_psycopg2_es_idempotente`. Las expectativas cambian a propósito por el nuevo
  contrato; no se relaja ninguna aserción.
- **Normalización de la evidencia del plan:** la tabla de `plan.md` §2.2.1 usaba el fixture
  `u:p@h` (host `h`), que el test de secretos marca (5 hallazgos del caso 3). Se normalizó a
  `tu_usuario:tu_clave@host_falso` —la misma decisión C-04 de T3— sin cambiar el contrato descrito:
  ambas formas de la tabla siguen siendo el ejemplo de entrada/salida.
- **Suite global:** `pytest` → **2575 passed, 145 skipped, 0 failed** en 632,20 s (10:32); es el conteo
  previo (2574) más el caso idempotente nuevo. El test de secretos quedó **30/30** antes y después del
  commit.
- **Render:** falta el redeploy y la comprobación manual (`/health` 200 y `/ready` ready con `DB_URL` sin
  driver). Tras el redeploy, el panel puede conservar `DB_URL` con `+psycopg2` **o** volver a la cadena
  de Neon sin driver: las dos formas normalizan al mismo dialecto.

---

## T10 — `frontend/vercel.json` con la URL real y despliegue en Vercel (MANUAL)

**ACs:** AC-13, AC-14, AC-15.
**Toca:** `frontend/` (solo `vercel.json`) + panel.
**Depende de:** T9 (URL de Render).
**Manual:** **sí** (creación del proyecto).

**Objetivo:** servir la SPA con el mismo origen, la barra final cubierta y sin cacheo de la API.

**Archivos:**
- `frontend/vercel.json` (nuevo).

**Pasos:**

- [x] Crear el archivo con los 8 pares exactos (eventos, tickets, dashboard, notificaciones), la regla
      `/api/:path*`, el fallback `/(.*)`, `outputDirectory` y el `headers` **de nivel superior** con
      `x-vercel-enable-rewrite-caching: 0`; sustituir `<backend>` por el host real de Render.
- [x] Sin `trailingSlash`, `cleanUrls` ni `headers` dentro de una reescritura.
- [x] Validar el JSON y hacer commit/push.
- [ ] Crear el proyecto en Vercel con **Root Directory `Fase 2/Evidencias Proyecto/Evidencias de sistema/frontend`** (relativo
      a la raíz del repositorio); sin variables de entorno. El `vercel.json` se lee desde esa raíz y
      `outputDirectory` sigue siendo `dist/frontend-app/browser`.
- [ ] Verificar ruta profunda, favicons y API a través del rewrite.

**Nota (01/Dic/2026):** vercel.json listo; pendiente proyecto Vercel del usuario.

**Resultado de archivo (01/Dic/2026):** `frontend/vercel.json` creado y validado con `ConvertFrom-Json`:
10 rewrites (8 exactas —4 sin barra que van directo al destino con barra y 4 con barra—, la general
`/api/:path*` y el fallback `/(.*)`), 1 entrada de `headers` de nivel superior con
`x-vercel-enable-rewrite-caching: 0`, `outputDirectory` `dist/frontend-app/browser`, solo las claves
`outputDirectory`/`rewrites`/`headers`, sin `trailingSlash`, sin `cleanUrls` y sin `headers` dentro de
ninguna reescritura. Commit y push realizados; la creación del proyecto y la verificación en el dominio
quedan pendientes (manuales).

**Verificación:**

```powershell
Get-Content frontend/vercel.json | ConvertFrom-Json | Out-Null
curl.exe -s -o NUL -w "%{http_code} %{content_type}" https://<app>.vercel.app/tickets
curl.exe -s -o NUL -w "%{http_code} %{content_type}" https://<app>.vercel.app/marca/isotipo.svg
curl.exe -s -i https://<app>.vercel.app/api/v1/auth/me
curl.exe -s -o NUL -w "%{http_code} %{content_type}" https://<app>.vercel.app/marca/archivo-inexistente.svg
```

**Esperado:** JSON válido; `/tickets` 200 `text/html`; el SVG 200 `image/svg+xml`; `/api/v1/auth/me` 401
JSON con `X-Request-ID`; el asset inexistente **404 o 200 `text/html`** (se documenta cuál, sin
presuponerlo).

**Hecho cuando:** la SPA se sirve, la API llega por el mismo origen y la evidencia registra la respuesta
observada del asset inexistente.

---

## T10.1 — Rewrite de `/usuarios/` y `no-store` en la API (corrección post-despliegue)

**ACs:** AC-13, AC-14 (mismo origen y barra final), AC-15.
**Toca:** `frontend/vercel.json` + panel.
**Depende de:** T10 (defecto detectado al verificar el dominio).
**Manual:** **parcial** (la verificación en Vercel requiere el panel).

**Objetivo:** que la pestaña Usuarios deje de recibir el `index.html` y que las respuestas de la API
viajen sin caché del CDN.

**Evidencia (02/Dic/2026):**

- `GET https://compustock.vercel.app/api/v1/usuarios/` → **200 `text/html`** (SPA), `X-Vercel-Cache: HIT`,
  `Age: 6891`.
- `GET https://compustock.vercel.app/api/v1/usuarios` → **307** hacia
  `https://compustock-backend.onrender.com/api/v1/usuarios/` (uvicorn, cross-origin).
- `/api/v1/usuarios/roles`, `/api/v1/organizacion/sedes`, `/api/v1/organizacion/departamentos`,
  `/api/v1/tickets/7/historial` y `/api/v1/auth/me` → **401 JSON** (los rewrites funcionan).
- Causa: la regla general `/api/:path*` no cubre rutas con **barra final**; solo los pares exactos. La
  pestaña Usuarios llama `/api/v1/usuarios/` (con barra) y el `forkJoin` falla entero.

**Pasos:**

- [x] Añadir antes de `/api/:path*` el par exacto `/api/v1/usuarios` y `/api/v1/usuarios/` → destino con
      barra (sin encadenar rewrites ni producir el 307 cross-origin).
- [x] Añadir `Cache-Control: no-store` a la entrada de `headers` de `/api/:path*`, junto a
      `x-vercel-enable-rewrite-caching: 0`.
- [x] Validar el JSON y el orden de reglas.
- [ ] Verificar en el dominio (manual): ambas formas de usuarios con 401 JSON sin token y
      `Cache-Control: no-store`; purgar la caché del proyecto si el CDN conserva el HTML viejo.

**Verificación:**

```powershell
Get-Content frontend/vercel.json | ConvertFrom-Json | Out-Null
curl.exe -s -o NUL -w "%{http_code} %{content_type}`n" https://compustock.vercel.app/api/v1/usuarios/
curl.exe -s -o NUL -w "%{http_code} %{content_type}`n" https://compustock.vercel.app/api/v1/usuarios
curl.exe -s -D - -o NUL https://compustock.vercel.app/api/v1/usuarios/ | Select-String -Pattern "cache-control"
```

**Esperado:** JSON válido con 12 rewrites (8 canónicas + 2 de usuarios + general + fallback) y una entrada
de `headers` con las dos cabeceras; en el dominio, ambas formas de usuarios devuelven 401 JSON (sin token)
con `Cache-Control: no-store`, sin 307 hacia Render y sin HTML de la SPA.

**Hecho cuando:** el rewrite exacto de usuarios está versionado y la verificación en el dominio confirma
401 JSON en ambas formas y la ausencia de caché de la API. La comprobación en Vercel queda pendiente
(manual).

**Resultado de archivo (02/Dic/2026):**

- `ConvertFrom-Json` OK; **12 rewrites**: 8 canónicas, 2 de usuarios (`/api/v1/usuarios` y
  `/api/v1/usuarios/` → destino con barra), la general `/api/:path*` y el fallback `/(.*)`, en ese orden.
- `headers` de nivel superior con `x-vercel-enable-rewrite-caching: 0` y `Cache-Control: no-store`.
- `/api/v1/usuarios/roles` no queda atrapada por las reglas exactas de usuarios (sigue por la general);
  sin `trailingSlash`, sin `cleanUrls` y sin `headers` dentro de reescrituras.
- Commit y push realizados; la verificación en el dominio y la purga de caché, si hace falta, quedan
  pendientes (manuales).

---

## T10.2 — Rewrite de las rutas de control con barra final (corrección post-despliegue)

**ACs:** AC-13, AC-14 (mismo origen y barra final), AC-15.
**Toca:** `frontend/vercel.json` + panel.
**Depende de:** T10.1 (misma causa: la regla general no cubre la barra final).
**Manual:** **parcial** (la comprobación en Vercel requiere el panel).

**Objetivo:** que el portal de control del Superadmin deje de recibir el `index.html` en las rutas que
llama con barra final.

**Evidencia (02/Dic/2026):**

- `GET https://compustock.vercel.app/api/v1/control/instituciones/` → **200 `text/html`** (SPA).
- `GET https://compustock.vercel.app/api/v1/control/instituciones/1/usuarios/` → **200 `text/html`** (SPA).
- Causa: misma que T10.1; la regla general `/api/:path*` no cubre rutas con barra final. Revisado
  `frontend/src/app/features/control/services/control.service.ts`: las llamadas con barra final son
  `GET/POST /control/instituciones/` y `GET/POST /control/instituciones/:institucionId/usuarios/`; el
  detalle, `estado` y `capacidades` no llevan barra y siguen por la regla general.

**Pasos:**

- [x] Añadir antes de `/api/:path*` dos pares exactos (con y sin barra) para
      `/api/v1/control/instituciones` y `/api/v1/control/instituciones/:institucionId/usuarios`, con
      destino directo a la forma con barra.
- [x] Validar el JSON, el orden y que las reglas exactas no atrapen el detalle ni `capacidades`.
- [ ] Verificar en el dominio (manual): ambas rutas de control con 401 JSON sin token, sin 307 ni HTML;
      probar el portal del Superadmin en incógnito y purgar caché si el CDN conserva el HTML viejo.

**Verificación:**

```powershell
Get-Content frontend/vercel.json | ConvertFrom-Json | Out-Null
curl.exe -s -o NUL -w "%{http_code} %{content_type}`n" https://compustock.vercel.app/api/v1/control/instituciones/
curl.exe -s -o NUL -w "%{http_code} %{content_type}`n" https://compustock.vercel.app/api/v1/control/instituciones/1/usuarios/
```

**Esperado:** JSON válido con 16 rewrites (8 canónicas + 2 usuarios + 4 control + general + fallback) y el
`headers` de nivel superior intacto; en el dominio, ambas rutas devuelven 401 JSON sin token, sin 307 hacia
Render y sin HTML de la SPA.

**Hecho cuando:** los cuatro rewrites de control están versionados y la verificación en el dominio
confirma 401 JSON en las rutas de control. La comprobación en Vercel queda pendiente (manual).

**Resultado de archivo (02/Dic/2026):**

- `ConvertFrom-Json` OK; **16 rewrites** en orden: 8 canónicas → 2 de usuarios → 4 de control → general →
  fallback.
- Las cuatro reglas de control apuntan a la forma con barra; `/api/v1/control/instituciones/1` (detalle) y
  `.../1/capacidades` **no** quedan atrapadas por ellas y siguen por `/api/:path*`.
- `headers` de nivel superior intacto con `x-vercel-enable-rewrite-caching: 0` y
  `Cache-Control: no-store`; sin `trailingSlash`, sin `cleanUrls` y sin `headers` dentro de reescrituras.
- Commit y push realizados; la verificación en el dominio y la purga de caché, si hace falta, quedan
  pendientes (manuales).

---

## T11 — Segundo pase de variables y login de los cuatro roles (MANUAL)

**ACs:** AC-9 (demo), AC-11 (demo), AC-16.
**Toca:** panel de Render + evidencia.
**Depende de:** T10 (dominio de Vercel).
**Manual:** **sí**.

**Objetivo:** autorizar el dominio de la SPA en el backend **a la vez** en CORS y en `azp`, y demostrar el
login real.

**Pasos:**

- [ ] En Render, declarar **juntos** `ALLOWED_ORIGINS` y `AZP_PERMITIDOS` con el dominio de la SPA (sin
      barra final, sin comodín) y redesplegar solo variables.
- [ ] Verificar `Access-Control-Allow-Origin` con el origen de la SPA y el login de los cuatro roles.
- [ ] Documentar en la evidencia la tabla rol → inicio de sesión → vista inicial.

**Verificación:**

```powershell
curl.exe -sI -H "Origin: https://<app>.vercel.app" https://<backend>.onrender.com/health | Select-String -Pattern "access-control-allow-origin"
```

**Esperado:** el encabezado refleja el dominio de la SPA; los cuatro roles entran y `/api/v1/auth/me`
devuelve su rol y ámbito; la suite local sigue verde sin declarar la variable.

**Hecho cuando:** el dominio queda autorizado en ambos controles y el login funciona para Administrador,
Bodeguero, Solicitante y Superadmin.

---

## T12 — SSE por el mismo origen y verificación end-to-end (MANUAL)

**ACs:** AC-17 (**requisito de cierre**), AC-16 (mutación), AC-10 (suspensión), AC-8 (sonda).
**Toca:** evidencia + operación.
**Depende de:** T11.
**Manual:** **sí**.

**Objetivo:** acreditar el canal en vivo a través de Vercel y cerrar el recorrido del demo.

**Pasos:**

- [ ] Transporte temprano: con un token controlado, `curl -N` a `/api/v1/eventos/` → `listo` en < 5 s
      (esta prueba **no** es la de la SPA).
- [ ] Prueba completa tras el paso 4: dos sesiones reales; una mutación en una refresca la otra; latido
      < 30 s; ambas formas del recurso (con y sin barra) sin 307 al host del backend.
- [ ] Si el flujo no se propaga: corregir reglas exactas o cabeceras y **repetir**; el cierre no avanza
      (no hay URL directa ni degradación).
- [ ] Mutación real verificada **por relectura** del recurso y su historial.
- [ ] Tras ≥ 6 min de inactividad, una petición de negocio responde 200 y el servicio no se reinicia;
      `/health` 200 con la base suspendida.
- [ ] Medir y registrar el arranque en frío.

**Verificación:**

```powershell
curl.exe -N -H "Authorization: Bearer <token>" https://<app>.vercel.app/api/v1/eventos/
```

**Esperado:** `text/event-stream`, `listo`, latido y `cambio`; consola limpia en DevTools; sin 307
cross-origin.

**Hecho cuando:** el canal funciona por el mismo origen en las dos sesiones, la mutación se relee y el
comportamiento tras la suspensión está documentado.

---

## T13 — Cierre: suites, contrato, deuda y documentación

**ACs:** AC-1…AC-22 (verificación final), AC-20, AC-22.
**Toca:** docs + suites.
**Depende de:** T12.

**Objetivo:** dejar la feature cerrada según `AGENTS.md` §8.5/§8.6.

**Pasos:**

- [ ] Actualizar `docs/spec/stack.md` (entorno de demostración), `AGENTS.md` §3/§5, `MEMORY.md`,
      `roadmap.md` y `deuda-tecnica.md` (DT-02 absorbida; DT-03 parcial; R-03 activada; DT-01 mitigada;
      DT-07/08/09 abiertas).
- [ ] Completar `evidencia/README.md` con capturas enmascaradas y la tabla de AC.
- [ ] Marcar los AC en `spec.md` con su evidencia y los `[x]` en `tasks.md`.

**Verificación:**

```powershell
cd backend
pytest
$env:POSTGRES_TEST_URL = "postgresql://postgres:postgres@localhost:5433/postgres"
$env:REDIS_TEST_URL = "redis://127.0.0.1:6380/15"
pytest tests/funcional/sistema tests/no_funcional/rendimiento
cd ..\frontend
$env:CHROME_BIN = "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
npx ng test --watch=false --browsers=ChromeHeadless
npx ng build --configuration production
```

```powershell
curl.exe -s https://<backend>.onrender.com/openapi.json | ConvertFrom-Json | Select-Object -ExpandProperty paths | Measure-Object
```

**Esperado:** backend ≥ 2508/145 + nuevos, `ng test` ≥ 906, `ng build` limpio, contrato 79 paths (77 de
`/api/v1`), humo en 4200 y 8080 sin regresión.

**Hecho cuando:** las suites están verdes, el contrato no cambió, la documentación está al día y la
evidencia cubre los 22 AC.

---

## Cierre

Además de T13, antes de marcar la feature como cerrada:

- [ ] **Suites:** `pytest` (≥ 2508/145 + nuevos) y `ng test` (≥ 906) en verde; `ng build` limpio.
- [ ] **Contrato:** 79 paths, 77 de `/api/v1`; matriz intacta.
- [ ] **Secretos:** los cuatro casos + positivo/negativo en verde; `git grep` de AC-3/AC-5 limpio;
      escaneo y protección de push activos (o limitación declarada).
- [ ] **Runbook:** ejecutado de principio a fin, con SSE completo tras el paso 4 y sin degradación.
- [ ] **4200 y 8080:** humo local de regresión (8080 no se reconstruye y no refleja Vercel).
- [ ] **Documentación:** `stack.md`, `AGENTS.md` §3/§5, `MEMORY.md`, `roadmap.md` y `deuda-tecnica.md`.
- [ ] **Declaraciones:** 8080 no refleja Vercel; la 029 sigue pendiente de su validación.
