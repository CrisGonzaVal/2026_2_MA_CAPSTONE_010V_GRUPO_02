# Plan técnico — Feature 030: Despliegue de la demostración en la nube

**Feature:** `030-despliegue-demo/`
**Spec:** [spec.md](spec.md) — **aprobada (01/Dic/2026)**; `@reviewer` **APROBADO**
**Plan:** borrador para aprobación (01/Dic/2026)
**Tareas:** [tasks.md](tasks.md)
**Hito:** 2 — 11/Dic/2026
**Regla:** este plan implementa la spec aprobada; no la reescribe. Cualquier cambio de alcance vuelve
a la spec y requiere aprobación. No se toca el modelo de datos, el contrato de negocio, la matriz de
permisos, el mecanismo de autenticación ni las features 029/015.

> **Corrección de coherencia aplicada a la spec (01/Dic/2026).** Antes de planificar se cerraron las
> tres notas no bloqueantes del `@reviewer`: D-10 habla de hosts **locales y reservados**; la allowlist
> de AC-4 incluye los reservados; y AC-5 unifica los fixtures exceptuados (`db`, `redis`, `*.example`,
> `*.test`, `*.invalid`). El alcance aprobado no cambia.

> **Sin dependencias nuevas.** Ni el backend ni el frontend agregan paquetes. El test de secretos usa
> `stdlib` + `git`; `frontend/vercel.json` es configuración; el resto son variables de entorno.

## 0. Resumen ejecutivo

La 030 pone CompuStock ERP en internet con **una sola configuración** y sin tocar el producto. Se
resuelven cinco bloqueos concretos —puerto fijo en la imagen, orígenes `azp` hardcodeados, pool que no
sobrevive a la suspensión de Neon, SPA sin proxy fuera de Docker e higiene de secretos sin control— y se
agrega la evidencia de despliegue. La base de Neon **ya está sembrada** y no se re-siembra.

El cambio de producto es mínimo y acotado: `backend/Dockerfile` (puerto inyectable), `config.py` +
`security.py` (allowlist de orígenes por entorno), `database.py` (`pool_pre_ping`), `frontend/vercel.json`
(reescrituras del mismo origen) y `.gitignore` + plantillas + un test de seguridad. La limpieza del
Compose local (DT-03) es de dos líneas. El despliegue, la rotación de secretos y el runbook son
documentación y operación manual en paneles.

La feature se implementa en **14 tareas** (T1–T13 + T9.1): T1–T4 son la guardia de secretos (rojo →
verde, incluida la normalización de fixtures que exige la nota 4), T5–T8 son los cambios de código y
configuración, T9–T12 son el despliegue real y la verificación end-to-end, **T9.1** corrige el
normalizador de `DB_URL` detectado al desplegar, y T13 es el cierre. **El SSE en vivo es requisito de
cierre** y se prueba tras el segundo pase de variables, no al final.

## 1. Estado verificado y frontera

### 1.1 Lo que existe hoy (leído en el repositorio)

| Hecho | Evidencia |
|---|---|
| `backend/Dockerfile` fija `--port 8000` en `CMD` y `HEALTHCHECK` sobre `localhost:8000` | `Dockerfile:39-46` |
| `security.py` compara `azp` contra un `frozenset` literal | `security.py:40,137` |
| `ALLOWED_ORIGINS` valida no vacío pero acepta `*` | `config.py:150-173` |
| El engine de negocio se crea sin `pool_pre_ping`; readiness usa `NullPool` | `database.py:28,47-62` |
| `frontend/vercel.json` no existe; `URL_API = '/api/v1'` es relativo | glob del repo; `url-api.ts:7` |
| `.gitignore` ignora `.env` pero no `.env.*`, ni claves, ni `secrets/` | `.gitignore:1-27` |
| `backend/.env.example` usa `usuario:clave@ep-xxx-pooler…` y no lista todas las variables | `backend/.env.example:15-26` |
| `env.example` no lista `ALLOWED_ORIGINS`, Redis, límite de tasa ni tiempo real | `env.example:13-32` |
| `docker-compose.yml` tiene `version: '3.8'` y publica `"${DB_PORT:-5433}:5432"` en todas las interfaces | `docker-compose.yml:1,15-16` |
| El test unitario de configuración usa `u:p@neon.example` y `u:p@h…` (dos cadenas con `h`) | `test_configuracion_base_datos.py:61,72,78` |
| `normalizar_cadena_base_datos` solo reescribe `postgres://`; una `postgresql://` sin driver se conserva y SQLAlchemy 2.1 la resuelve a **psycopg v3**, que no está instalado | `config.py:175-187`; `test_configuracion_base_datos.py:61-80`; fallo del arranque en Render (T9) |
| La suite vigente es **2508/145** y `ng test` **906**; el contrato es **77** matriz / **79** paths | `MEMORY.md` (30/Nov/2026) |
| La base del demo está sembrada: 4 tenants, 26/23 tablas, `016.1`, mapa 17, funciones 28, proveedores 3 | contexto verificado de la spec §1.4 |

### 1.2 Frontera

- **Dentro:** `backend/Dockerfile`, `backend/app/core/config.py`, `backend/app/core/security.py`,
  `backend/app/main.py` (solo la guardia de orígenes), `backend/app/db/database.py`,
  `backend/tests/no_funcional/seguridad/` (test nuevo y extensión de `test_cors_024.py`),
  `backend/tests/funcional/unitarios/test_configuracion_base_datos.py` (fixtures), `frontend/vercel.json`
  (nuevo), `.gitignore`, `env.example`, `backend/.env.example`, `docker-compose.yml`
  (solo `version:` y el mapeo del 5433) y la documentación de la feature.
- **Fuera:** `database/`, modelos, DTOs, endpoints, matriz de permisos, capacidades, DDL, semilla,
  `frontend/src/**`, `frontend/nginx.conf`, `frontend/Dockerfile`, `angular.json`, `package.json`,
  `requirements*.txt`, la 029 y la 015. **No** se registra un `render.yaml` (D-11).

### 1.3 Orden de trabajo

1. **Guardia de secretos primero** (T1–T4): la prueba se escribe en rojo, se corrige `.gitignore`, se
   normalizan plantillas y fixtures y recién entonces se verifica. La nota 4 del `@reviewer` obliga a
   que la actualización de `backend/.env.example` y de los fixtures de `test_configuracion_base_datos.py`
   ocurra **antes** de ejecutar las verificaciones de AC-3/AC-4.
2. **Cambios de backend y configuración** (T5–T8) con su prueba unitaria o de integración por cambio.
3. **Despliegue real** (T9–T12): el backend se despliega antes que la SPA porque la SPA necesita su URL;
   el dominio de la SPA vuelve al backend en el segundo pase.
4. **Cierre** (T13): suites completas, contrato, deuda, documentación y humo local.

## 2. Diseño técnico por cambio

### 2.1 `backend/Dockerfile` — puerto inyectable y sonda coherente

La imagen debe escuchar donde el proveedor la espera sin perder el default local.

```dockerfile
ENV PORT=8000
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD sh -c 'curl -fsS "http://127.0.0.1:${PORT}/health" || exit 1'
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT} --no-access-log"]
```

- `ENV PORT=8000` da el default y documenta la variable; la expansión ocurre **en el contenedor**, no en
  el build.
- `exec` conserva el PID 1 para que la señal de parada llegue a uvicorn.
- No se toca el `WORKDIR`, las etapas ni `libpq`.

**Verificación (AC-7):** construir y correr con `PORT=9090` y sin `PORT`; `/health` debe responder en el
puerto correspondiente.

### 2.2 `backend/app/core/config.py` — orígenes por entorno y normalización de `DB_URL`

Se agrega la variable y **un único validador compartido** por las dos listas:

```python
AZP_PERMITIDOS: str = "http://localhost:4200,http://localhost:8080"
```

Contrato del validador (aplica a `AZP_PERMITIDOS` y a `ALLOWED_ORIGINS`):

- Lista separada por coma; se recortan espacios y se descartan entradas vacías; **al menos una**.
- Cada entrada: `^https?://<host>([:<puerto>])?$` con host no vacío y puerto 1–65535.
- Rechaza `*`, `http://*`, un host sin esquema (`dominio.com`), una barra final (`https://dominio/`), un
  path o query (`https://dominio/app`), un esquema distinto de `http`/`https` (`ftp://…`) y un host vacío
  (`http://:4200`).
- `ALLOWED_ORIGINS` conserva el mensaje accionable de lista vacía que ya usan `main.py` y sus tests.

API pública del módulo (sin crear módulos nuevos):

- `validar_origen(valor: str) -> str` y `validar_origenes(valor: str) -> str` (helpers de módulo).
- `Settings.azp_permitidos -> frozenset[str]` (misma forma que `origenes_permitidos`).
- `validar_lista_origenes(valor: str) -> list[str]`: usado por `main.py` como guardia de arranque, de modo
  que una instancia mutada en pruebas (`settings.ALLOWED_ORIGINS = "*"`) también falle cerrada.

**Por qué un helper y no dos validadores copiados:** el contrato es uno solo y un test parametrizado lo
cubre una vez; copiarlo permite que las dos listas se desincronicen (H-12/H-28).

**Alternativa descartada:** validar solo en `main.py` — un `Settings()` con `*` arrancaría y el fallo
aparecería en la primera petición. **Alternativa descartada:** un módulo `origenes.py` nuevo — añade una
capa para dos funciones.

#### 2.2.1 `DB_URL` sin driver (defecto detectado al desplegar T9)

SQLAlchemy **2.1** resuelve el esquema `postgresql://` **sin driver** al dialecto **psycopg (v3)**, que
no está instalado (el proyecto usa `psycopg2-binary`). La cadena de Neon llega exactamente así y el
arranque falla con `ModuleNotFoundError: No module named 'psycopg'` en `create_engine`
(`app/db/database.py:31`). En local no se detectó porque la URL se compone desde `DB_*` con
`postgresql+psycopg2://` y el normalizador actual solo reescribe `postgres://`.

`normalizar_cadena_base_datos` pasa a reescribir **los dos esquemas sin driver** a
`postgresql+psycopg2://`, conservando credenciales, host, puerto, base y **query string**
(`?sslmode=require`):

| Entrada | Salida |
|---|---|
| `postgresql://tu_usuario:tu_clave@host_falso/db?sslmode=require` | `postgresql+psycopg2://tu_usuario:tu_clave@host_falso/db?sslmode=require` |
| `postgres://tu_usuario:tu_clave@host_falso:5432/db` | `postgresql+psycopg2://tu_usuario:tu_clave@host_falso:5432/db` |
| `postgresql+psycopg2://tu_usuario:tu_clave@host_falso/db` | idéntica (idempotente) |

No se agrega `psycopg` a `requirements.txt`: el driver del proyecto es `psycopg2-binary`.

**Por qué normalizar en vez de exigir `+psycopg2`:** el contrato de la spec es que **la cadena de Neon
sirve tal cual** (§1.4/§7.1); pedir un retoque manual en el panel ya falló una vez y no es reproducible.

**Alternativa descartada:** instalar `psycopg` v3 — cambia el driver de toda la suite y duplica
dependencias de PostgreSQL. **Alternativa descartada:** documentar que la URL “debe llevar `+psycopg2`” —
deja un paso manual que contradice el contrato y vuelve a romperse en el próximo proveedor.

### 2.3 `backend/app/core/security.py` — la allowlist se lee de la configuración

```python
from app.core.config import settings
...
if claims.get("azp") not in settings.azp_permitidos:
    raise ErrorAutenticacion("origen no autorizado")
```

- Se elimina el `frozenset` literal `AZP_PERMITIDOS` del módulo; no queda ningún otro importador (grep
  confirmado: solo se usa en la línea 137).
- La comparación sigue siendo de **igualdad exacta** y el fallo sigue siendo **401** (falla cerrado); un
  `azp` ausente se rechaza igual que hoy.
- `settings.azp_permitidos` se evalúa **por petición** (propiedad), así que un cambio en pruebas o en
  arranque se refleja sin reinstanciar el módulo.

**Verificación (AC-9):** test de integración con default, dominio configurado, origen ajeno (401) y
arranques fallidos; la suite heredada de `azp` sigue verde sin declarar la variable.

### 2.4 `backend/app/db/database.py` — `pool_pre_ping` solo en negocio

```python
engine = create_engine(resolver_url_base_datos(), pool_pre_ping=True)
```

- El motor de negocio comprueba la conexión al sacarla del pool; sobrevive a la suspensión de Neon.
- `opciones_motor_readiness`, `crear_motor_readiness` y `motor_readiness` **no cambian**: siguen con
  `NullPool`, `connect_timeout=1` y `statement_timeout=1500`.
- No se toca `SessionLocal`, `crear_sesion_control` ni `crear_sesion_esquema`.

**Verificación (AC-10):** test unitario que afirma `engine.pool._pre_ping is True` y que el motor de
readiness es `NullPool`; evidencia manual tras ≥ 6 minutos de inactividad.

### 2.5 `frontend/vercel.json` — mismo origen, barra final y sin cacheo

Archivo nuevo en `frontend/`, con el **Root Directory** en el panel
`Fase 2/Evidencias Proyecto/Evidencias de sistema/frontend` (ruta **relativa a la raíz del repositorio**, que es
`Proyecto Capstone`; no al workspace local) y el resto **en el archivo**, que se lee desde esa raíz. El
`destination` usa la URL real de Render al momento de la tarea T10 (el placeholder `<backend>` de la spec
se sustituye por el host definitivo; es un dato público).

```json
{
  "outputDirectory": "dist/frontend-app/browser",
  "rewrites": [
    { "source": "/api/v1/eventos", "destination": "https://<backend>.onrender.com/api/v1/eventos/" },
    { "source": "/api/v1/eventos/", "destination": "https://<backend>.onrender.com/api/v1/eventos/" },
    { "source": "/api/v1/tickets", "destination": "https://<backend>.onrender.com/api/v1/tickets/" },
    { "source": "/api/v1/tickets/", "destination": "https://<backend>.onrender.com/api/v1/tickets/" },
    { "source": "/api/v1/dashboard", "destination": "https://<backend>.onrender.com/api/v1/dashboard/" },
    { "source": "/api/v1/dashboard/", "destination": "https://<backend>.onrender.com/api/v1/dashboard/" },
    { "source": "/api/v1/notificaciones", "destination": "https://<backend>.onrender.com/api/v1/notificaciones/" },
    { "source": "/api/v1/notificaciones/", "destination": "https://<backend>.onrender.com/api/v1/notificaciones/" },
    { "source": "/api/:path*", "destination": "https://<backend>.onrender.com/api/:path*" },
    { "source": "/(.*)", "destination": "/index.html" }
  ],
  "headers": [
    {
      "source": "/api/:path*",
      "headers": [ { "key": "x-vercel-enable-rewrite-caching", "value": "0" } ]
    }
  ]
}
```

Reglas duras:

- **Sin encadenamiento:** la forma sin barra va **directamente** al destino del backend con barra; la URL
  pública no cambia y el navegador sigue en el mismo origen.
- **`headers` de nivel superior**, nunca dentro de una reescritura (el objeto de rewrite solo admite
  `source`, `destination`, `permanent`, `has` y `missing`).
- **Sin `trailingSlash` ni `cleanUrls`.**
- **Sin secretos:** solo la URL pública del backend.
- El JSON se valida con `Get-Content frontend/vercel.json | ConvertFrom-Json` antes de cada push.

### 2.6 `.gitignore` — variantes, claves y negación de plantillas

```gitignore
# Entornos (solo se versionan las plantillas)
.env
.env.*
!.env.example

# Claves y certificados
*.pem
*.key
*.p12
*.pfx
secrets/
```

- Se conserva todo lo existente (`__pycache__`, `node_modules`, `dist`, etc.).
- `env.example` (sin punto) no se ve afectado por `.env.*`; `backend/.env.example` se re-incluye con la
  negación, que debe ir **después** de la regla que lo ignora.

### 2.7 Plantillas `env.example` y `backend/.env.example`

Dos plantillas con **roles distintos** y los mismos nombres (la duplicación es solo de nombres, nunca de
valores):

- `env.example` — **Compose y el `.env` local**: bloque PostgreSQL (incluida `DB_URL` **comentada** con
  `tu_usuario:tu_clave@host_falso`), Clerk, y por nombre `ALLOWED_ORIGINS`, `AZP_PERMITIDOS`, `REDIS_URL`,
  `LIMITE_TASA_HABILITADO`, `LIMITE_TASA_MAX_PETICIONES`, `LIMITE_TASA_VENTANA_SEGUNDOS`,
  `LIMITE_TASA_CONFIAR_PROXY`, `TIEMPO_REAL_HABILITADO`, `TIEMPO_REAL_LATIDO_SEGUNDOS`, `LOG_LEVEL` y
  `LOG_FORMAT`. Solo defaults locales o placeholders.
- `backend/.env.example` — **backend aislado (Render/VPS)**: `DB_URL` pasa de `usuario:clave@ep-xxx…` a
  `postgresql://tu_usuario:tu_clave@host_falso/apt_erp?sslmode=require` (comentada) y se agregan **los
  mismos nombres** de operación, con los mismos defaults locales o placeholders; se conserva la nota de
  que Clerk vive en el `.env` de la raíz y no se duplica.
- Cada plantilla declara su rol en la cabecera; **ninguna** lleva un valor real ni un host con forma de
  proveedor. AC-3 queda verificable sobre cualquiera de las dos.

### 2.8 `backend/tests/no_funcional/seguridad/test_secretos_versionado_030.py`

Estructura (una sola prueba por caso lógico, todas en un pase):

```text
raiz(por defecto) = Path(__file__).resolve().parents[4]   # Fase 2/Evidencias Proyecto/Evidencias de sistema
verificar(raiz) -> list[Hallazgo]                          # función pura, testeable con un repo temporal
```

- **Ejecución de git:** `subprocess.run(["git", "-C", str(raiz), ...], capture_output=True,
  text=True, encoding="utf-8", errors="replace")`; `git -c core.quotepath=false` para nombres.
- **Caso 1 — versionado:** `git ls-files`, basename `^\.env(\.|$)` y **excluye** `*.env.example`.
- **Caso 2 — ignorado:** una ejecución de `git check-ignore --no-index --quiet` **por ruta** (`.env`,
  `.env.local`, `.env.production`, `.env.neon`); falla si alguna no está ignorada.
- **Caso 3 — patrón sensible:** lee cada archivo versionado como texto (`errors="ignore"`), aplica
  `sk_(live|test)_[A-Za-z0-9_-]{20,}`, bloques `-----BEGIN … PRIVATE KEY-----` y cadenas de conexión
  con credenciales. Para las cadenas usa `urllib.parse.urlsplit`, exige usuario o contraseña y clasifica
  el host: **local** (`localhost`, `127.0.0.1`, `::1`, `db`, `redis`) o **reservado** (`host_falso`,
  `*.example`, `*.test`, `*.invalid`) → permitido; cualquier otro host → hallazgo.
- **Caso 4 — historia:** `git log --all --name-only --pretty=format:` (o los pathspecs `:(glob)**/.env`,
  `:(glob)**/.env.*`, `:(glob,exclude)**/.env.example`), filtrando `.env*` y descartando `.env.example`.
- **Allowlist cerrada:** solo literales exactos (`sk_test_falso`, `sk_test_falso_017`,
  `sk_test_valor_falso`), plantilla vacía, credenciales locales y hosts locales/reservados. **Nunca un
  prefijo** de `sk_test_`.
- **Caso negativo:** crea un repositorio temporal con `git init`, copia el `.gitignore` del proyecto,
  escribe un `backend/.env` versionado con credenciales **generadas en memoria** (`secrets.token_hex(16)`),
  un `.env.local` **no** ignorado y un `.env` real en la historia; `git add -A` y commit con
  `git -c user.name=… -c user.email=… commit`. `verificar(tmp)` debe devolver los cuatro diagnósticos.
- **Caso positivo:** un repositorio temporal con historia **solo** de `backend/.env.example` no produce
  hallazgo.
- **Skip:** `pytest.mark.skipif(shutil.which("git") is None, ...)`. Sin red ni dependencias nuevas.

**Nota de higiene:** la prueba no contiene fixtures con forma de secreto; cualquier valor con esa forma se
genera en runtime. Así el `git grep` de AC-3 y el propio escaneo quedan en verde.

### 2.9 `docker-compose.yml` — limpieza local (DT-03)

- Quitar la línea `version: '3.8'` (Compose v2 ya no la usa y emite advertencia).
- Publicar el puerto de `db` solo en loopback:
  `- "127.0.0.1:${DB_PORT:-5433}:5432"`.
- **No se toca nada más**: servicios, volúmenes, red, `DB_PORT: 5432` del backend y variables.

### 2.10 Runbook y evidencia

`docs/spec/features/030-despliegue-demo/evidencia/README.md` con:

1. Prerrequisito de la base (conteos de verificación, sin cadena ni contraseña).
2. Paso 1 — Render Key Value (URL interna).
3. Paso 2 — Render web service con **Root Directory `Fase 2/Evidencias Proyecto/Evidencias de sistema/backend`** (relativo a la
   raíz del repositorio), variables **por nombre**, sonda `/health` y plan Free.
4. Paso 3 — Vercel con **Root Directory `Fase 2/Evidencias Proyecto/Evidencias de sistema/frontend`** (relativo a la raíz del
   repositorio), `frontend/vercel.json`, ruta profunda y API.
5. Paso 4 — segundo pase con `ALLOWED_ORIGINS` **y** `AZP_PERMITIDOS` juntos.
6. Paso 5 — verificación final (login de los cuatro roles, mutación por relectura, SSE de dos sesiones,
   arranque en frío, suspensión de la base).
7. Rotación de secretos (rotar **antes** de limpiar la historia) y escaneo/protección de push del
   repositorio, sin GHAS.
8. Rutina de calentamiento previa a la demostración.

Los valores sensibles se enmascaran; se documentan las URLs públicas.

## 3. Decisiones técnicas

| ID | Decisión | Por qué / alternativa descartada |
|---|---|---|
| **TD-1** | `PORT` con default en `ENV`, `CMD` y `HEALTHCHECK` en forma shell sobre `${PORT}`. | El proveedor asigna el puerto; expandir en el contenedor evita dos imágenes. Alternativa: fijar el puerto en el panel, que no cambia lo que el proceso escucha. |
| **TD-2** | Un **validador de orígenes compartido** en `config.py` para `ALLOWED_ORIGINS` y `AZP_PERMITIDOS`, y guardia en `crear_app`. | Un solo contrato, un solo test parametrizado; una instancia mutada también falla cerrada. Alternativa: validar solo en `Settings` (un `settings.ALLOWED_ORIGINS = "*"` en pruebas o en un futuro cargador pasaría). |
| **TD-3** | `settings.azp_permitidos` como propiedad `frozenset` y lectura por petición en `security.py`. | La comparación es exacta y el cambio de variable no requiere reiniciar el módulo en pruebas. Alternativa: constante recalculada al importar (el monkeypatch de tests no aplica). |
| **TD-4** | `pool_pre_ping=True` **solo** en el engine de negocio. | Neon suspende a los 5 min; readiness ya usa `NullPool` y no debe cambiar. Alternativa: `pool_recycle` corto, que no evita conexiones muertas entre reciclados. |
| **TD-5** | `vercel.json` con **8 reglas exactas** (par por ruta), la regla general, el fallback y `headers` de nivel superior. | El proveedor no encadena rewrites; la forma sin barra debe ir directo al destino con barra. Alternativa: un comodín que no preserva la barra (produce 307 al host del backend). |
| **TD-6** | El test de secretos clasifica **hosts** con `urlsplit` en lugar de aceptar cualquier cadena. | Permite fixtures documentales (`neon.example`) sin abrir la puerta a hosts reales. Alternativa: allowlist de cadenas completas, que envejece con cada fixture. |
| **TD-7** | Los fixtures de `test_configuracion_base_datos.py` se **normalizan** (host `h` → `host_falso`, `u:p` → `tu_usuario:tu_clave`). | Deja el escáner estricto sin literales de conveniencia. Alternativa: añadir `h` y `u:p` a la allowlist (debilita la regla). |
| **TD-8** | El Compose **no** recibe `AZP_PERMITIDOS`: el default de `Settings` cubre local. | D-15 limita el cambio a `version:` y al mapeo del 5433. Alternativa: añadir la variable al Compose, que rompe esa restricción sin aportar nada. |
| **TD-9** | La evidencia se escribe en `evidencia/README.md`, con capturas enmascaradas y sin cadena de Neon. | Es el patrón de 014/020/021/024/028. Alternativa: dejar los pasos solo en la spec, que ya remite a la evidencia. |
| **TD-10** | **Sin `render.yaml`.** Configuración por panel + runbook. | Un blueprint con secretos es un vector de fuga y puede divergir del panel (D-11). |
| **TD-11** | `normalizar_cadena_base_datos` reescribe `postgresql://` **y** `postgres://` sin driver a `postgresql+psycopg2://`, conserva la query string y es idempotente con `+psycopg2`. | SQLAlchemy 2.1 resuelve `postgresql://` a **psycopg v3**, que no está instalado; la cadena de Neon debe servir tal cual. Alternativa: instalar `psycopg` (cambia el driver) o exigir `+psycopg2` en el panel (paso manual que ya falló). |

## 4. Orden de despliegue real

El orden es normativo y no se salta ningún paso (spec §6):

| # | Paso | Resultado | Verificación |
|---|---|---|---|
| 0 | **Neon (prerrequisito cumplido)** | Base sembrada con TLS | Conteos: `control` 26, 23 por tenant, `016.1`, mapa 17, funciones 28, proveedores 3 |
| 1 | **Render Key Value** | URL interna `redis://red-xxxx:6379` | Instancia en la misma región; acceso externo **no** habilitado |
| 2 | **Render web service** | `https://<backend>.onrender.com`; **Root Directory `Fase 2/Evidencias Proyecto/Evidencias de sistema/backend`** | `/health` 200; `/ready` 200 con la base despierta; `/openapi.json` 79 paths |
| 3 | **Vercel** | `https://<app>.vercel.app`; **Root Directory `Fase 2/Evidencias Proyecto/Evidencias de sistema/frontend`** | Ruta profunda 200 HTML; `/api/v1/…` con `X-Request-ID`; transporte SSE con token controlado |
| 4 | **Segundo pase al backend** | `ALLOWED_ORIGINS` **y** `AZP_PERMITIDOS` juntos | CORS con el origen de la SPA; login 200; **prueba SSE completa de dos sesiones justo después** |
| 5 | **Verificación final** | Evidencia | Cuatro roles, mutación por relectura, SSE, arranque en frío, suspensión de la base |

> **Rutas raíz de los paneles.** Render y Vercel las piden **relativas a la raíz del repositorio**
> (`Proyecto Capstone`), no al workspace local: `Fase 2/Evidencias Proyecto/Evidencias de sistema/backend` y
> `Fase 2/Evidencias Proyecto/Evidencias de sistema/frontend`. El `vercel.json` vive en `frontend/` y se lee desde esa raíz; el
> `outputDirectory` sigue siendo `dist/frontend-app/browser`.

> **Corrección T9.1 entre los pasos 2 y 3.** El arranque en Render destapó que `postgresql://` sin
> driver resuelve a psycopg v3 (no instalado). Antes de crear la SPA se ejecuta **T9.1** (normalizador),
> se hace push y Render redespliega; la verificación del paso 2 se repite con la URL **sin driver** y
> `?sslmode=require`.

**Dependencia circular de dominios:** el backend se despliega primero para obtener su URL (que necesita
`vercel.json`); la SPA se despliega después para obtener su dominio (que necesita `ALLOWED_ORIGINS` y
`AZP_PERMITIDOS`). El ciclo se corta con un segundo pase **de solo variables** sobre el backend, que
reinicia sin cambiar la imagen.

**Calentamiento previo a la demostración:** una petición a `/health` y un login, y confirmar que la base
respondió; se mide la duración del arranque en frío y se registra.

## 5. Estrategia de pruebas

### 5.1 Por cambio (TDD: prueba primero)

| Cambio | Prueba | Comando |
|---|---|---|
| `.gitignore` + plantillas + test de secretos | `test_secretos_versionado_030.py` (4 casos + positivo/negativo) | `cd backend; pytest tests/no_funcional/seguridad/test_secretos_versionado_030.py -v` |
| `config.py` (orígenes) | Casos válidos e inválidos por `Settings(_env_file=None, …)` | `pytest tests/no_funcional/seguridad/test_azp_030.py -v` |
| `config.py` (`DB_URL`) | `postgresql://` y `postgres://` → `postgresql+psycopg2://`, query string conservada e idempotencia | `pytest tests/funcional/unitarios/test_configuracion_base_datos.py -v` |
| `security.py` | `azp` default, configurado, ajeno, ausente | ídem + `test_auth.py` |
| `ALLOWED_ORIGINS` | Rechazo de `*`, barra final, sin esquema, path y lista vacía | `pytest tests/no_funcional/seguridad/test_cors_024.py -v` |
| `database.py` | `_pre_ping` en negocio y `NullPool` en readiness | `pytest tests/funcional/unitarios/test_pool_pre_ping_030.py -v` |
| `Dockerfile` | Arranque con y sin `PORT` | `docker build` + `docker run` (T5) |
| `vercel.json` | JSON válido y estructura | `Get-Content frontend/vercel.json \| ConvertFrom-Json` |

Los tests nuevos no agregan dependencias y no tocan la base real. Los que necesitan PostgreSQL real
siguen siendo gated (`POSTGRES_TEST_URL`) y no se usan para esta feature.

### 5.2 Al cierre

```powershell
cd backend
pytest
$env:POSTGRES_TEST_URL = "postgresql://postgres:postgres@localhost:5433/postgres"
$env:REDIS_TEST_URL    = "redis://127.0.0.1:6380/15"
pytest tests/funcional/sistema tests/no_funcional/rendimiento

cd ..\frontend
$env:CHROME_BIN = "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
npx ng test --watch=false --browsers=ChromeHeadless
npx ng build --configuration production
```

- Suites esperadas: backend **≥ 2508 passed / 145 skipped / 0 failed** + los casos nuevos; `ng test`
  **≥ 906 SUCCESS / 0 failed**; `ng build` limpio.
- Contrato: `curl -s https://<backend>.onrender.com/openapi.json | ConvertFrom-Json` con **79** paths
  (77 de `/api/v1`).
- Humo local en **4200** y **8080** (regresión; 8080 no refleja Vercel y no se reconstruye).
- Demo: `curl` a `/health`, `/ready`, login de los cuatro roles, mutación por relectura, SSE de dos
  sesiones y `curl -N` al flujo.

## 6. Riesgos y mitigaciones

| Riesgo | Probabilidad | Impacto | Mitigación |
|---|---|---|---|
| Render duerme el servicio a los 15 min y el arranque en frío tarda ~1 min | Alta | Medio | Calentamiento obligatorio (§4) y medición declarada en la evidencia |
| Neon consume CU-horas o se suspende a los 5 min | Media | Medio | `pool_pre_ping` (AC-10); la base no se resiembra ni se castiga con consultas pesadas |
| Vercel no propaga el SSE | Media | **Alto** | Requisito de cierre: transporte con token controlado en el paso 3, prueba completa tras el paso 4; se corrige con reglas exactas o cabeceras; **no** hay URL directa ni degradación |
| La plataforma normaliza la barra final | Media | **Alto** | Pares de reglas exactas con y sin barra, directos al destino con barra; `trailingSlash`/`cleanUrls` prohibidos |
| El limitador (600/min) resulta compartido por el proxy | Alta | Medio | Mecanismo verificado en aislamiento; el demo se registra como observado; un 429 se espera y se documenta |
| `frontend/vercel.json` con una URL equivocada deja la API sin destino | Media | Medio | La URL se sustituye en T10, después de tener el servicio; validación de JSON y prueba `/api/v1/...` |
| Un secreto se cuela antes de que exista CI | Media | **Alto** | Test de secretos + `.gitignore` + escaneo/protección de push + rotación primero; GHAS no se contrata |
| Confundir 8080 con Vercel | Media | Bajo | Regla explícita y humo de regresión; 8080 no se reconstruye |
| El Compose con 5433 en loopback rompe los gated por IPv6 | Baja | Bajo | `127.0.0.1:5433` documentado, mismo patrón que Redis |
| Clerk dev con banner y sin dominio registrado | Alta | Bajo | Aceptado; el control es la allowlist `azp` del backend |

## 7. Evidencia y enmascarado

Se captura y se versiona en `evidencia/README.md`:

- Conteos de la base del demo (sin cadena ni contraseña).
- Panel de variables de Render y Vercel con los valores **enmascarados** (solo nombres visibles).
- Salida de `/health`, `/ready` y `/openapi.json` (79 paths).
- Login de los cuatro roles y una mutación releída.
- `curl -N` del SSE con `listo` y latido, y el refresco entre dos sesiones.
- Medición del arranque en frío y del comportamiento tras la suspensión de Neon.
- Informe del test de secretos y del escaneo del repositorio.

No se versionan: cadena de Neon, contraseña, `CLERK_SECRET_KEY`, URL de Redis con auth, ni tokens de
sesión. Las capturas se revisan antes de subirlas.

## 8. Criterios de cierre

1. Los 22 AC con evidencia en la spec y en `evidencia/README.md`.
2. `pytest` y `ng test` en verde, `ng build` limpio y contrato **77/79** intacto.
3. Runbook ejecutado de principio a fin: cuatro roles, mutación por relectura, **SSE en vivo por el mismo
   origen** (prueba completa tras el paso 4) y barra final en ambas formas.
4. Los cuatro casos del test de secretos en verde y el caso negativo demostrado, sobre la raíz del
   proyecto y con un `.env` anidado.
5. `deuda-tecnica.md` actualizada (DT-02 absorbida; DT-03 cerrada en su parte local; R-03 activada;
   DT-01 mitigada; DT-07/08/09 abiertas), `stack.md` con el entorno de demostración, `AGENTS.md` §3/§5,
   `MEMORY.md` al día y la fila de la 030 en `roadmap.md`.
6. Declaración de que 8080 no refleja Vercel y de que la 029 sigue pendiente.

## 9. Dependencias y supuestos

- **Depende de:** 006 (identidad y `azp`), 024 (`/health`, `/ready`, CORS), 025 (limitador), 028 (SSE),
  016 (campana). **No depende de** la 015 y **no reabre** la 029.
- La base de Neon sigue sembrada y sin cambios de esquema; los planes gratuitos continúan disponibles.
- **Las rutas raíz de los paneles son relativas a la raíz del repositorio** (`Proyecto Capstone`), no al
  workspace local: `Fase 2/Evidencias Proyecto/Evidencias de sistema/backend` y `Fase 2/Evidencias Proyecto/Evidencias de sistema/frontend`.
- El host del backend se conoce al crear el servicio y el de la SPA al crear el proyecto; los
  placeholders de la spec se sustituyen en la evidencia.
- **Sin preguntas abiertas:** las decisiones D-1…D-18 y las notas del `@reviewer` están cerradas.
