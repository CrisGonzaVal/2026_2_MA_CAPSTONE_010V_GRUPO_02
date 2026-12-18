# AGENTS.md — Compustock ERP

## 0. Alcance de Trabajo (regla de mayor prioridad)

**Este directorio es el único territorio de trabajo.**

- Toda lectura, escritura, edición, búsqueda, análisis o ejecución ocurre dentro de `Fase 2/Evidencias Proyecto/Evidencias de sistema/` (la carpeta donde vive este archivo). Nada fuera.
- **Única excepción: los comandos de git.** `git status`, `git diff`, `git log`, `git show`, `git add`, `git commit` pueden ejecutarse sobre el repositorio completo, porque la raíz del repo está por encima. Aun así, al reportar resultados de git, **enfócate solo en los cambios de este proyecto** e ignora lo que ocurra en otras fases.
- **No leas, listes ni explores las fases anteriores o posteriores.** `../../../Fase 1/`, `../../../Fase 3/` y cualquier otra carpeta hermana están **fu de alcance**. No abras archivos `.docx`, `.pdf`, diagramas, prototipos ni prototipos UI/UX de otras fases, aunque aparezcan listados en `git status`.
- Si una tarea parece requerir un archivo fuera de este directorio, **pide permiso antes**. No lo asumas.
- Solo sales de aquí si el usuario lo dice explícitamente ("revisa la Fase 1", "mira el prototype de UX", etc.).

> El repositorio git que contiene este proyecto también incluye `Fase 1/` y `Fase 3/`. Eso es un hecho del repo, no una invitación a leerlas.

## 1. Misión y Propósito
Compustock ERP es un sistema web para la administración centralizada, trazabilidad y abastecimiento de insumos de ofimática, orientado a resolver el desabastecimiento en sedes descentralizadas mediante un flujo guiado de tickets y control de inventario físico.

## 2. Actores del Sistema
- **Superadmin**: Administrador global del SaaS; aprovisiona instituciones/sedes y audita métricas del sistema.
- **Administrador Institucional**: Gestiona usuarios, departamentos y el catálogo maestro de categorías e insumos.
- **Bodeguero / Encargado de Suministros**: Gestiona stock físico, supervisa el tablero Kanban y registra el retiro de pedidos aprobados, rebajando el inventario.
- **Solicitante (Funcionario)**: Consulta disponibilidad de insumos en tiempo real y emite tickets de requerimiento justificados para su departamento.

## 3. Stack Tecnológico (estado actual)
- **Frontend**: Angular 18.2+ (Standalone Components, Signals, TypeScript 5.5, Tailwind CSS 3.4).
- **Backend**: FastAPI + Uvicorn (Python 3.10+, Pydantic v2, SQLAlchemy 2.0 con psycopg2 — síncrono, pydantic-settings).
- **Base de Datos**: PostgreSQL 16 (Docker Compose: puerto local 5433, contenedor expone 5432; base por defecto `apt_erp`).
- **Límite de tasa distribuido**: Redis 7.2-alpine (Feature 025), efímero (`--save ""`, `--appendonly no`), `--maxmemory 64mb` con `allkeys-lru` y puerto publicado solo en `127.0.0.1:6380`. El backend lo consume con `redis==8.1.0` asíncrono: ventana fija de 60 s y 120 peticiones por IP sobre `/api/v1/*`, **fail-open** con aviso cada 10 s y métrica `compustock_rate_limit_requests_total{resultado}`. Config en `backend/app/core/config.py` (`REDIS_URL`, `LIMITE_TASA_HABILITADO`, `LIMITE_TASA_MAX_PETICIONES`, `LIMITE_TASA_VENTANA_SEGUNDOS`, `LIMITE_TASA_CONFIAR_PROXY`). Es complementario al borde nginx de la 024, no lo reemplaza.
- **Tiempo real**: SSE con `GET /api/v1/eventos/` y bus Redis Pub/Sub efímero (Feature 028); el evento solo invalida y el cliente relee por los GET existentes. La norma vive en `docs/spec/stack.md` §1.3.
- **Notificaciones in-app**: campana personal con `GET /api/v1/notificaciones/`, `PATCH /api/v1/notificaciones/{id}` y `PATCH /api/v1/notificaciones/leidas`, y contador de acciones `GET /api/v1/tickets/acciones-pendientes` con el badge de «Pedidos» (Feature 016), persistidas en la tabla `notificacion` del tenant (22.ª entidad de dominio) y actualizadas con el hub de la 028; matriz **77** y `/openapi.json` **79**. La norma vive en `docs/spec/stack.md` §1.4.
- **Autenticación**: Clerk (Feature 006, Release 2.0). La sesión la administra Angular con `@clerk/clerk-js` (UI prebuilt) y presenta el token vigente como Bearer; FastAPI valida el JWT de sesión contra el JWKS de `CLERK_ISSUER` y obtiene el correo primario verificado del Backend API de Clerk con `CLERK_SECRET_KEY`. No existe emisión ni aceptación de JWT local HS256. Config en `backend/app/core/config.py` (`CLERK_PUBLISHABLE_KEY`, `CLERK_SECRET_KEY`, `CLERK_ISSUER`).
- **Entorno local**: Docker Compose levanta `db`, `backend` (puerto 8000) y `frontend` (puerto 8080).

## 4. Estructura del Espacio de Trabajo
Las rutas son relativas a la raíz de `Fase 2/Evidencias Proyecto/Evidencias de sistema/` (donde vive este archivo). Arquitectura definida en `docs/spec/stack.md`:
- `docs/spec/` — Documentación viva de Spec-Driven Development (única fuente de verdad): `constitucion.md`, `roadmap.md`, `stack.md`.
- `docs/diagramas/` — Diagramas en **HTML + PNG** generados con el skill `diagram-design`: casos de uso por actor y vista general del sistema.
- `docs/spec/features/` — Especificaciones por incremento (`spec.md`, `plan.md`, `tasks.md`).
- `backend/` — API REST FastAPI: `app/main.py`, `app/core/` (`config.py`, `security.py`, `permisos.py`), `app/db/database.py`, `app/models/` (por entidad), `app/schemas/` (DTOs), `app/services/` (lógica ACID), `app/api/dependencies.py`, `app/api/v1/api.py`, `app/api/v1/endpoints/` (auth, usuarios, inventario, tickets, dashboard, organizacion, compras, control, eventos, notificaciones) y `tests/` (pytest, **organizados por tipo de prueba**: `tests/funcional/` con `unitarios`, `integracion`, `sistema`, `e2e`, `aceptacion` y `humo`; `tests/no_funcional/` con `rendimiento`, `seguridad`, `carga_estres`, `escalabilidad`, `usabilidad` y `compatibilidad`. Ver `backend/tests/README.md`). Desde la Feature 010 el esquema efectivo de cada petición se resuelve en el esquema de control (`schema_translate_map` por ejecución).
- `frontend/` — Aplicación web Angular: `src/app/core/` (guards, interceptors, services), `src/app/shared/` (components, config, interfaces, utils), `src/app/features/` (dashboard, inventario, tickets, administracion, compras y control — cada una con `<feature>.routes.ts` y, cuando aplica, `services/`; más `auth` y `acceso-denegado`, sin `routes.ts` propio) y `public/`. Administración publica **3 vistas** (sedes, departamentos y usuarios); no hay vista de encargados desde la enmienda de la 012. El registro de sus pruebas por tipo vive en `src/testing/`: `funcional/` (índice de los specs y de las evidencias de aceptación) y `no_funcional/` (`usabilidad` y `compatibilidad`, pendientes); `src/testing/clerk-falso.ts` es el doble de Clerk que usan tres specs. Los specs siguen junto a su sujeto por convención de Angular.
- `database/` — Dos scripts SQL, sin migraciones. El prefijo numérico **es funcional**: `docker-compose.yml` monta esta carpeta en `/docker-entrypoint-initdb.d` y PostgreSQL los ejecuta **en orden alfabético** al crear el volumen, con `ON_ERROR_STOP=1`. `01_esquema.sql` crea el DDL completo (`control` con 26 tablas + un esquema `tenant_<slug>_<hash>` por institución con las 23 tablas de negocio) y siembra la topología de instituciones; `02_datos_semilla.sql` llena la semilla QA, la reparte a los tenants, puebla el mapa y fija la versión `016.1`, con guardia fail-closed y `BEGIN/COMMIT`. Los cambios de esquema se resuelven recreando el volumen (`down -v`), nunca con migraciones. Ver `database/README.md`. Contrato vigente: matriz **77** y `/openapi.json` **79** (77 v1 + `/` + `/health`).
- `.agents/skills/` — Skills del proyecto (ver §9). `opencode.json` y `skills-lock.json` configuran tooling.
- `docs/spec/deuda-tecnica.md` — Registro único de deuda técnica abierta: hallazgos, severidad dev/producción y cierre propuesto. Fuente única; ningun otro archivo (`roadmap.md`, `MEMORY.md`) repite su contenido.

> **Fuera de alcance**: `../../../Fase 1/` y `../../../Fase 3/` existen en el mismo repositorio pero **no se leen** (ver §0). No son fuente de verdad para este trabajo.

> **Nota de migración**: el código actual está en fase de migración a esta estructura, que es la normativa desde hoy.

## 5. Comandos de Operación
- Levantar infraestructura local: `docker compose -f docker-compose.yml up -d` (levanta `db`, `redis`, `backend` y `frontend`)
- Reset de la base QA (borra el volumen y vuelve a sembrar): `docker compose -f docker-compose.yml down -v` y luego `up -d`. En Windows hay atajos `reset-db.cmd` / `reset-db.ps1` en la raíz.
- Backend dev server: `cd backend && uvicorn app.main:app --reload --port 8000` (lee el `.env` de la raíz: debe tener el bloque `DB_*` o `DB_URL`; plantilla y notas en `backend/.env.example`)
- Frontend dev server: `cd frontend && npm start` (puerto 4200)
- **Dos puertos del frontend, y no son lo mismo.** `4200` es el dev server de `npm start` y
  siempre sirve el código actual. `8080` es el contenedor nginx: sirve un **build de
  producción congelado en la imagen**, sin volumen montado, así que no ve los cambios del
  código. Para que el 8080 refleje una feature hay que reconstruir la imagen:
  `docker compose -f docker-compose.yml build frontend` y luego `up -d frontend`. Hazlo al
  cerrar cada feature: verificar en 8080 sin reconstruir da falsos negativos ("la vista
  sigue igual") y falsos positivos.
- Backend tests (suite activa desde la Feature 001, Fase C):
  ```
  cd backend
  python -m venv .venv && .venv\Scripts\activate
  pip install -r requirements.txt -r requirements-dev.txt
  pytest
  ```
  La suite corre sobre SQLite en memoria, asi que no necesita el contenedor `db`.
  **Los tests están organizados por tipo de prueba** en `backend/tests/`:
  `funcional/` (`unitarios`, `integracion`, `sistema`, `e2e`, `aceptacion`, `humo`)
  y `no_funcional/` (`rendimiento`, `seguridad`, `carga_estres`, `escalabilidad`,
  `usabilidad`, `compatibilidad`). Ver `backend/tests/README.md`. Para correr un
  grupo: `pytest tests/funcional/unitarios`, `pytest tests/no_funcional/seguridad`, etc.
  Ojo: `backend/.dockerignore` excluye `tests/` y `requirements-dev.txt`, asi que
  los tests **no** viven dentro de la imagen; hay que correrlos desde el host.
  Los tests gated de PostgreSQL 16 corren con
  `$env:POSTGRES_TEST_URL = "postgresql://postgres:postgres@localhost:5433/postgres"`;
  crean bases temporales desechables, nunca tocan `apt_erp`.
  Los tests gated de Redis (Feature 025) corren con
  `$env:REDIS_TEST_URL = "redis://127.0.0.1:6380/15"` y exigen que la URL termine en
  `/15`: vacían esa base al empezar y al terminar, nunca tocan la base 0. Sin la
  variable se omiten.
  Ojo con Redis en Windows: el puerto se publica solo en IPv4 y `localhost` resuelve
  primero `::1`, así que hay que usar `127.0.0.1:6380`, no `localhost:6380`.
- Frontend tests (configurado):
  ```
  cd frontend
  npx ng test --watch=false --browsers=ChromeHeadless
  ```
  **No usar `npm test` a secas**: Karma arranca en modo watch y el comando se queda
  esperando. Además esta máquina no tiene Chrome, solo Edge, así que hay que
  apuntar el launcher antes:
  ```
  $env:CHROME_BIN = "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
  ```
- Frontend lint (meta — no configurado aún): `cd frontend && ng lint`

## 6. Convenciones de Código
- **Idioma — identificadores en español (aplica a backend y frontend):**
  - Variables, parámetros, funciones, métodos, clases, campos de interfaces y type aliases se escriben **en español**.
  - **No se renombran**: nombres de archivo y carpetas (los de `docs/spec/stack.md`), tablas y columnas de BD (§7), ni APIs de terceros (`BaseModel`, `ConfigDict`, `BaseSettings`, `Column`, `relationship`, `FastAPI`, `APIRouter`, `Depends`, `HTTPException`, `signal`, `computed`, `inject`, `input`, `output`, `CanActivateFn`, `HttpInterceptorFn`, `loadComponent`, `loadChildren`).
  - **Excepción Angular**: los sufijos estructurales (`Component`, `Service`, `Guard`, `Interceptor`, `Pipe`, `Routes`) se conservan porque son vocabulario del framework. Se españoliza el dominio: `auth.service.ts` exporta `AutenticacionService`, no `AuthService`.
  - Origen: Feature 001 (`docs/spec/features/001-reestructuracion-modular/spec.md` §4).
- **Backend**:
  - Nombres de funciones y variables en `snake_case`.
  - Toda ruta REST debe declarar `response_model`, `status_code` explícito y documentación OpenAPI.
  - La lógica de negocio reside en `app/services/`, nunca directamente en los controladores de ruta (`app/api/v1/endpoints/`).
  - **Solo sintaxis Pydantic v2**: prohibido `class Config:` — usar `model_config = ConfigDict(...)` (o `SettingsConfigDict` en `BaseSettings`). Usar `model_validate()` en lugar de `from_orm()`.
  - La `Session` se inyecta con `Depends(get_db)`; nunca se instancia a mano en un endpoint.
  - No escribir SQL raw: utilizar consultas tipadas mediante SQLAlchemy ORM o Core.
- **Frontend**:
  - Componentes, servicios e interfaces en `kebab-case.ts`.
  - Sin uso de `NgModule`: arquitectura 100% Standalone con `inject()` para inyección de dependencias.
  - Gestión de estado reactivo mediante `computed()` y `signal()`.
  - Nada de CSS quemado en templates ni `styles: []` en componentes: solo clases de Tailwind.
  - **Convención «iconos y marca solo vía catálogo + wrapper» (Feature 029):**
    - `shared/config/iconos.ts` es la **única puerta a `@ng-icons/core` y `@ng-icons/lucide`**: está prohibido importar esos paquetes (o iconos sueltos) en cualquier otro archivo. Exporta `ICONOS` (33 claves semánticas), `NombreIcono` y reexporta `NgIcon`/`provideIcons`.
    - Las vistas consumen `<app-icono nombre="…" [tamano]="16|20|28" />` (`shared/components/icono/`); el wrapper registra `provideIcons(ICONOS)` localmente y fija `aria-hidden`, `data-icono` y el trazo 2. Escala cerrada 16/20/28; no se dimensionan iconos con `text-*`.
    - `shared/config/marca.ts` es la **única fuente de rutas de marca** y `app-marca` (`shared/components/marca/`) el único consumidor; está prohibido escribir `marca/*.svg` o `public/marca` fuera del catálogo. Los assets viven en `frontend/public/marca/`.
    - Un icono nuevo se agrega primero a `ICONOS` y a la tabla de la spec §6.5 de la 029, nunca directamente a una vista. Un rediseño se resuelve en los catálogos y wrappers.
  - **UI responsive del shell (Feature 031):** tres tramos con Tailwind (`<768`, `768–1023`, `≥1024`), estado por tramo sin persistencia, panel móvil `<dialog>` con `showModal()`, altura `dvh` con respaldo `vh` y tramo derivado de `matchMedia`. Sin librerías de UI ni `karma.conf.js`; la suite usa el doble `src/testing/match-media-falso.ts`. La norma completa vive en `docs/spec/stack.md` §1.6.
- **Base de Datos**:
  - Tablas y columnas en minúsculas en plural o singular consistente (`snake_case`).
  - Claves primarias obligatorias `SERIAL PRIMARY KEY` o `IDENTITY`.

## 7. Prohibiciones Estrictas ("No hagas")
- No escribas código en `backend/` o `frontend/` sin una especificación (`spec.md`) y plan (`plan.md`) aprobados en `docs/spec/features/`.
- No alteres el modelo de datos canónico (22 entidades de dominio, incluida `notificacion` desde la Feature 016, sin tabla auxiliar `departamento_encargado`, retirada por la enmienda de la Feature 012; las estructuras auxiliares de `control` — p. ej. las columnas de invitación y la tabla de motivos/constancias de la 017 — se rigen por `docs/spec/stack.md`) sin justificación aprobada en `docs/spec/stack.md`.
- No cambies el esquema de autenticación ni reintroduzcas JWT local HS256: Clerk es la única autoridad de autenticación desde la Feature 006. La autorización por rol (guards, permisos, redirecciones por rol) se implementó en la Feature 007; no se reabre ni se reimplementa fuera de su matriz central.
- No instales paquetes en `package.json` o `requirements.txt` sin previo análisis de dependencias.
- No subas secretos, credenciales ni archivos `.env` al repositorio.
- **No leas ni modifiques nada fuera de `Fase 2/Evidencias Proyecto/Evidencias de sistema/`** — incluidas las fases hermanas. Los comandos de git son la única excepción (ver §0).

## 8. Flujo de Trabajo (Spec-Driven Development)
1. Leer `docs/spec/constitucion.md`, `docs/spec/roadmap.md` y `docs/spec/stack.md` antes de cada tarea.
2. Cada funcionalidad debe poseer su carpeta `docs/spec/features/NNN-nombre-feature/`.
3. Ciclo de ejecución: `spec.md` (Qué y Criterios) → `plan.md` (Cómo técnico) → `tasks.md` (Checklist de tareas) → Código verificado contra pruebas.
4. Si la certeza de una decisión es inferior al 80%, solicitar clarificación en lugar de asumir.
5. **Cierre de feature = verificación, no marcado.** Marcar `[x]` en `roadmap.md` solo después de: (a) `tasks.md` con todas sus casillas marcadas, incluidos los checks de "Cierre"; (b) `spec.md` §5 con cada AC marcado y **su evidencia de verificación**; (c) tests en verde; (d) recorrido en los **dos** puertos (§5).
6. **Una feature no está cerrada hasta que 8080 la refleja.** 4200 es el recorrido funcional (incluye escritura real contra la BD) y es la evidencia principal. 8080 exige antes `docker compose -f docker-compose.yml build frontend` + `up -d frontend`, y el recorrido ahí es de humo: que la vista nueva esté y que el flujo básico responda. No es redundante con 4200, porque fallan cosas que el dev server nunca ejecuta: el build de producción con sus presupuestos, el `try_files` de nginx para rutas Angular, y el cacheo de bundles con hash. Ojo con la asimetría: **el backend sí se actualiza solo** (el contenedor monta `./backend/app` como volumen y corre `uvicorn --reload`), el frontend no. Por eso una feature que solo toca Python no necesita reconstruir la imagen para probar su API, aunque 8080 siga mostrando el frontend viejo.
7. **Mover o borrar un archivo no actualiza los `.md` que lo citan.** Al cerrar una feature, hacer un `grep` de coherencia sobre `AGENTS.md`, `MEMORY.md` y `.agents/skills/` para confirmar que ninguna ruta citada ni afirmación sobre el estado del proyecto quedó obsoleta. Una skill desactualizada es peor que un `.md` desactualizado: se carga sola e instruye al agente sobre código que ya no existe.
8. **La base se reconstruye, no se migra.** `database/` solo contiene `01_esquema.sql` y `02_datos_semilla.sql`. Si un cambio toca el esquema, actualiza `01_`; si toca los datos QA, `02_`; y verifica el arranque limpio con `down -v` + `up -d`. No se crean scripts ni carpetas de migración.

## 9. Skills, Agentes y Comandos del Proyecto
Las convenciones de §6 y el flujo de §8 están codificados como skills en `.agents/skills/`, con ejemplos de código antes/después. Cargar la que corresponda **antes** de escribir:

| Skill | Se activa cuando... |
|---|---|
| `sdd-workflow` | al iniciar cualquier implementación, o al retomar una tarea de `tasks.md` |
| `angular-standalone` | al crear, editar o revisar cualquier archivo bajo `frontend/src/` |
| `fastapi-pydantic-v2` | al crear, editar o revisar cualquier `.py` bajo `backend/` |
| `tdd` | al escribir cualquier test nuevo |
| `frontend-design` | al crear un componente o vista **nueva** (dirección visual) |
| `web-design-guidelines` | al auditar UI existente (accesibilidad, responsive) |
| `grill-me` | antes de aprobar un plan o spec que quieres estresar con preguntas duras |
| `systematic-debugging` | al depurar un bug o test rojo difícil (reproducir → aislar → hipótesis → verificar) |
| `diagram-design` | al crear o rediseñar diagramas (casos de uso, arquitectura, ER, despliegue) para las evidencias; su salida vive en `docs/diagramas/` |

### Agentes SDD (`.opencode/agents/`)

| Agente | Modo | Rol |
|---|---|---|
| `coordinator` | primary | Dirige el flujo SDD completo: reparte fases entre los subagentes, exige aprobación del usuario entre fases y transmite el contexto. No edita código |
| `planner` | subagent | Redacta `spec.md`, `plan.md` y `tasks.md` en `docs/spec/features/`. Solo puede editar dentro de `docs/spec/**` |
| `implementer` | subagent | Ejecuta **UNA** tarea de `tasks.md` con tests primero y la marca `[x]`. Para si el plan falla |
| `reviewer` | subagent | Clarificación QA de la spec y validación AC por AC. Nunca modifica archivos; emite `VEREDICTO: APROBADO` o `VEREDICTO: CAMBIOS NECESARIOS` |

### Comandos SDD (`/sdd-*`)

| Comando | Fase | Agente |
|---|---|---|
| `/sdd-constitution` | Revisar/crear la constitución | planner |
| `/sdd-spec NNN-nombre idea` | Especificación (entrevista + `spec.md`) | planner |
| `/sdd-clarify NNN-nombre` | Clarificación (QA, solo detecta) | reviewer |
| `/sdd-plan NNN-nombre` | Planificación (`plan.md`) | planner |
| `/sdd-tasks NNN-nombre` | Tareas (`tasks.md`) | planner |
| `/sdd-implement NNN-nombre Tn` | Implementar UNA tarea | implementer |
| `/sdd-validate NNN-nombre` | Validación AC por AC | reviewer |
| `/sdd-change NNN-nombre requisito` | Cambio de requisito (primero la spec) | planner |
| `/sdd-status NNN-nombre` | Estado y siguiente paso | plan |

Los comandos que escriben (`spec`, `plan`, `tasks`, `constitution`, `change`) corren en el subagente `@planner` (con edición limitada a `docs/spec/**`); los de QA y validación (`clarify`, `validate`), en el subagente `@reviewer`; y el que toca código y tests (`implement`), en el subagente `@implementer`. `/sdd-status` es el único que corre en el agente built-in `plan`. Los cinco que escriben y los tres subagentes heredan el modelo de la sesión: no hay `model:` fijado en ningún agente ni comando.

El MCP `chrome-devtools` (habilitado en `opencode.json`) permite verificar UI, consola y vista móvil desde la validación sin salir de la terminal.

## 10. Memoria
- Al empezar, lee `MEMORY.md` para conocer el estado del proyecto y las decisiones tomadas.
- Al terminar una tarea, actualízalo: estado actual, decisiones importantes (con su porqué) y errores a evitar.
- Mantenlo breve (máximo ~50 líneas): resume o elimina lo que ya no aporte.
- Si algo se convierte en una regla permanente, propón moverlo a `AGENTS.md` en lugar de dejarlo en la memoria.
- No guardes nunca datos sensibles (claves, tokens, datos personales).

`MEMORY.md` es estado_y_decisiones, **no** norma. Si algo entra en `MEMORY.md` y ya no
depende de la feature en curso, su lugar es `AGENTS.md` (§6, §7) o `docs/spec/stack.md`.

## 11. Límites
✅ Siempre:
- Actualizar `MEMORY.md` al terminar cada tarea (§10).
- Leer `MEMORY.md` al empezar, antes de planificar.
- Mantener los tests en verde: `pytest` en `backend/` y `ng test` en `frontend/`.
- Verificar el contrato con `/openapi.json` tras tocar endpoints (AC-2).
