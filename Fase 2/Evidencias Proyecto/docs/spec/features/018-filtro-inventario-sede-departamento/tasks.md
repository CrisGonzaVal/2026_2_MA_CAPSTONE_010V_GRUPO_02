# Feature 018 — Tareas

Spec: [`spec.md`](spec.md) · Plan: [`plan.md`](plan.md)

> Ejecutar en orden, una tarea por incremento y con TDD (tests rojos antes de implementación). Si spec y código difieren fuera de lo ya precisado por la spec, detenerse y elevar la duda al coordinator. SQLite cubre contrato; PostgreSQL gated cubre aislamiento por esquema. La matriz 014 se amplía explícitamente, no se reescribe en silencio.

## Backend

- [x] **T1 — Tests rojos para el contrato de filtros y lectura de ámbito.**
  - **Archivos:** nuevo `backend/tests/funcional/integracion/test_filtros_inventario_018.py`; nuevo `backend/tests/funcional/integracion/test_filtros_inventario_018.py` si el seam de servicio lo requiere; ampliaciones indicadas en el plan.
  - Escribir primero contrato esperado para lectura ámbito y `sede_id`: campos/opciones por rol, 401/403/409, `sede_id` válido/inexistente, combinaciones, departamentos de misma/otra sede, ausencia de stock, criticidad/total y filtros existentes. Añadir pruebas rojas de matriz/capacidad/OpenAPI. En SQLite, probar departamento de otra institución visible →403.
  - **AC:** AC-1, AC-2, AC-3, AC-4, AC-6, AC-8, AC-9.
  - **Hecho cuando:** las nuevas pruebas fallan por comportamiento/capacidad ausente y los casos previos permanecen sin alterar; el test de departamento ajeno 403 usa SQLite, no PostgreSQL. **[pytest SQLite]**

- [x] **T2 — Extender matrices y gating conservando historia.**
  - **Archivos:** `backend/app/core/permisos.py`, `backend/app/core/capacidades.py`; `backend/tests/no_funcional/seguridad/test_permisos.py`, `test_ciclo_vida_autorizacion_014.py`, `test_capacidades_gating_012.py` y contratos OpenAPI correspondientes.
  - Añadir solo `GET /api/v1/inventario/ambito` para Administrador+Bodeguero y ligarlo a `inventario`. Actualizar las aserciones absolutas de 014 de 60 a 61; en `test_permisos.py` mantener la referencia 55 como baseline histórico y añadir una expectativa nueva separada. No alterar los roles previos.
  - **AC:** AC-8, AC-9.
  - **Hecho cuando:** tests demuestran matriz exacta 61, 60 operaciones preexistentes con roles idénticos, una única nueva operación con roles requeridos y 403 al apagar `inventario`; `/openapi.json` todavía puede estar rojo hasta T4. **[pytest SQLite]**
  - **Nota de fase:** al cerrar T2 la suite completa quedó en `25 failed / 1301 passed / 70 skipped` (baseline de T1: `26 failed`). Además de las rojas de T1 por comportamiento ausente, quedan 3 rojas **transitorias** de OpenAPI/igualdad autorizadas por el usuario hasta T4: `test_ciclo_vida_autorizacion_014.py::test_openapi_tiene_60_operaciones_tras_014` (ampliada a 61), `test_gobierno_lecturas_017.py::test_openapi_no_publica_lecturas_de_negocio_para_superadmin_ac_15` y `test_permisos_endpoints.py::test_inventario_de_rutas_igual_a_la_matriz_d3` (seams de igualdad contrato↔matriz que se curan al publicarse la ruta). No se excluyó la operación en esos seams por §1.4 ("sin debilitar asserts").

- [x] **T3 — DTOs de ámbito Pydantic v2.**
  - **Archivos:** `backend/app/schemas/inventario_schema.py`; tests de DTO dentro de `backend/tests/funcional/integracion/test_filtros_inventario_018.py` o módulo de schemas dedicado.
  - Definir respuesta y filas de sede/departamento con solo los campos pactados, incluyendo asociación `departamento.sede_id`; no añadir `from_attributes` a mappings agregados sin necesidad. Usar `ConfigDict` si aplica, no `class Config`.
  - **AC:** AC-4, AC-8, AC-9.
  - **Hecho cuando:** tests rojos del DTO pasan, campos son exactos y no hay campos de usuario/ticket/stock. **[pytest SQLite]**
  - **Nota de fase:** los DTO se validan de forma aislada en `backend/tests/funcional/unitarios/test_dto_ambito_018.py` (13 verdes). Ninguna roja de T1 se curó con solo el schema, como se esperaba: la ruta sigue sin existir hasta T4. Suite completa tras T3: `25 failed / 1314 passed / 70 skipped` (misma lista de rojas que el baseline de T2; +13 passed por las pruebas nuevas). Los tres DTO quedan sin `from_attributes` y con la política predeterminada de Pydantic v2 (`extra="ignore"`), fijada por prueba para que un mapping con columnas de más no rompa la respuesta.

- [x] **T4 — Servicios y endpoints para ámbito y filtros.**
  - **Archivos:** `backend/app/services/inventario_service.py`, `backend/app/api/v1/endpoints/inventario.py`; tests de T1.
  - Implementar `obtener_ambito_inventario` con `alcance_institucional` y `sede_del_alcance_por_rol`; opciones activas, sede-departamento, tenant Admin y sede Bodeguero. Publicar GET ámbito con matriz + gating. Ampliar `listar_existencias` y endpoint con `sede_id`; filtrar sede dentro de `condicion_stock` antes del outerjoin, degradar a INNER efectiva cuando haya filtro y jamás hacer lookup previo `db.get(Sede, sede_id)`. Preservar semántica de `departamento_id`, respuestas vacías y agregados.
  - **AC:** AC-1, AC-2, AC-3, AC-4, AC-6, AC-8.
  - **Hecho cuando:** tests API/servicio pasan para 200/`[]`, 403 SQLite de departamento cross-institution, 409 de rol sin sede, filtros y criticidad; OpenAPI declara query/responses, `pytest` SQLite verde. **[pytest SQLite]**
  - **Nota de fase:** `obtener_ambito_inventario` y `sede_id` (dentro de `condicion_stock`, INNER efectivo con filtro organizacional, sin lookup previo) quedan cableados en servicio y ruta. `/openapi.json` publica **61** operaciones (GET ámbito sin `parameters`, con `{200,401,403,409}`; existencias con `sede_id` no requerido y 409 documentado). Suite completa: **1339 passed / 70 skipped / 0 failed**, incluidas las 22 rojas de T1 y las 3 transitorias de OpenAPI/matriz (014, 017 y el seam de igualdad D-3). `tests/funcional/integracion/test_filtros_inventario_018.py` 35/35 y `tests/funcional/unitarios/test_dto_ambito_018.py` 13/13. Decisión no cubierta por el plan: los departamentos del ámbito exigen que su sede esté **activa** además de asignada, para que un Bodeguero con sede desactivada reciba listas vacías (plan §1.3) sin depender de filtrar la colección en memoria.

- [x] **T5 — Aislamiento gated PostgreSQL 16.**
  - **Archivos:** gated de `backend/tests/funcional/integracion/test_filtros_inventario_018.py` o módulo gated específico bajo `backend/tests/`.
  - Añadir prueba tenant A/B de la lectura y el filtro de lista; la sede/departamento de otro esquema no existe en la sesión de actor y da 200/`[]`. No probar 403 de departamento ajeno con PostgreSQL. Mantener intactos los tests 011 de `/inventario/stock` que sí verifican 404 para un recurso ajeno.
  - **AC:** AC-3, AC-4, AC-9.
  - **Hecho cuando:** con `POSTGRES_TEST_URL` el test usa esquemas/tenants temporales, confirma 200/`[]` en filtro y no toca `apt_erp`; suites gated relevantes pasan. **[PostgreSQL gated obligatorio]**
  - **Nota de fase:** nuevo `backend/tests/funcional/sistema/test_filtros_inventario_postgres_018.py` (6 verdes) con `control` + dos tenants reales provisionados por `aprovisionar_institucion` en base **desechable** (`compustock_018t5_*`, guarda explícita; `apt_erp` intacto). Verifica: sede y departamento de otro esquema → **200/`[]`** (mismo id con filas en su propio tenant), lectura de ámbito de Administrador y Bodeguero sin contaminación, catálogo/saldo aislados por esquema y la intersección del rol operativo. Una prueba incluye el **contraste** con `GET /inventario/stock?sede_id=…`, que conserva su **404** de 011 (decisión no pedida por el plan: se fija ahí mismo para documentar la no contradicción de AC-3/AC-9; el módulo 011 no se modificó y sigue verde). Gated completo con `POSTGRES_TEST_URL`: **1415 passed / 0 skipped / 0 failed** (1339 SQLite + 70 gated previos + 6 nuevos). Sin la variable: **1339 passed / 76 skipped / 0 failed** (módulo nuevo omitido por el `skipif`).

## Frontend

- [x] **T6 — Pruebas rojas de roles, servicio y componente.**
  - **Archivos:** `frontend/src/app/core/auth/roles.spec.ts`, `frontend/src/app/features/inventario/inventario.component.spec.ts`.
  - Primero agregar pruebas del helper, options endpoint, filtros query, nota Bodeguero literal/exclusiva, sede y departamento compatibles, indicadores, empty states, 409 sin sede y «Limpiar filtros».
  - **AC:** AC-1…AC-7, AC-8, AC-9.
  - **Hecho cuando:** pruebas añadidas fallan por helper/UI/contrato ausentes sin debilitar las existentes. **[ng test]**
  - **Nota de fase:** suite `npx ng test --watch=false --browsers=ChromeHeadless` (Edge) → **418 total: 16 FAILED / 402 SUCCESS**; baseline previa **399 SUCCESS** intacta (ninguna preexistente cambia de estado) y **19 pruebas nuevas** (4 en `roles.spec.ts`, 4 en `inventario.service.spec.ts` —archivo nuevo, ver decisión—, 11 en `inventario.component.spec.ts`). Las **16 rojas** lo son exclusivamente por comportamiento ausente: helper `puedeVerFiltrosInventario` inexistente (`Expected undefined to be defined`), `obtenerAmbitoInventario()` inexistente y `sede_id` no enviado (`Expected null to be '3'`), ausencia de `<select>` de sede/departamento (`Expected null to be truthy`), sin consulta de existencias al cambiar filtros (`Expected 0 to be 1`), nota D-3 ausente y vacío filtrado ausente. Quedan **3 verdes guardia**: servicio que no envía `sede_id` con `null`/omitido, el Administrador sin la nota D-3 y el Solicitante sin ámbito ni selectores con la vista operativa intacta (AC-7). Decisión no cubierta por el plan: `ng test` compila con tipos estrictos y un error de tipos o un export nominal inexistente aborta TODO el bundle (verificado con una sonda temporal), así que las pruebas rojas que dependen de la superficie de T7/T8 la resuelven por acceso dinámico tipado (registro del módulo, `TestRequest`/DOM) en vez de una importación nominal; T7/T8 las convierten en llamadas directas. Se crea `inventario.service.spec.ts` (el contrato HTTP del servicio no tiene spec existente y el plan §1.5 lo exige en T7); el `AdministradorService` no se consulta en ninguna prueba (`expectNone` de `/organizacion/*`). No se editó `roles.ts`, el servicio, el componente ni la plantilla.

- [x] **T7 — Tipos, helper y consumo HTTP.**
  - **Archivos:** `frontend/src/app/shared/interfaces/index.ts`, `frontend/src/app/core/auth/roles.ts`, `frontend/src/app/features/inventario/services/inventario.service.ts`, `roles.spec.ts`.
  - Añadir DTOs de ámbito y filtros; helper `puedeVerFiltrosInventario`; método `obtenerAmbitoInventario`; parámetros opcionales a `obtenerExistencias`. No importar/injectar `AdministracionService`.
  - **AC:** AC-3, AC-4, AC-5, AC-8.
  - **Hecho cuando:** tests de helper y HTTP verifican roles exactos, params esperados y ausencia de llamadas a endpoints administrativos. **[ng test]**
  - **Nota de fase:** suite `npx ng test --watch=false --browsers=ChromeHeadless` (Edge) → **419 total: 9 FAILED / 410 SUCCESS**. Las **16 rojas de T6 se reducen a 9**, todas de UI del componente (`InventarioComponent … Feature 018`), que implementa T8; las **7 curadas** son las 4 de `roles.spec.ts` y 3 de `inventario.service.spec.ts` (`obtenerAmbitoInventario`, envío de `sede_id` y ausencia de `/organizacion/*`). Ninguna prueba preexistente cambia de estado: las 399 del baseline siguen verdes (`410 = 399 + 10` nuevas verdes de T6 + `1` de T7). Se añadió `FiltrosExistencias` a `shared/interfaces` y una prueba de `departamento_id` (AC-2/plan §1.5), porque T8 envía ambos filtros organizacionales y el servicio debía soportarlos; T6 solo cubría `sede_id`. Decisión no cubierta por el plan: el `expectOne(RUTA)` de T6 comparaba la URL **con** query y con parámetros ya presentes dejaba de casar; T7 selecciona la petición por ruta (`expectOne(predicado)`) y afirma los `params` aparte, sin relajar aserciones. Los tipos usan los nombres exactos del DTO (`sede_id`, `sede_nombre`; `departamento_id`, `departamento_nombre`, `sede_id`; `sedes`, `departamentos`). No se tocó el componente, su plantilla ni el backend.

- [x] **T8 — UI de filtros y estado coordinado.**
  - **Archivos:** `frontend/src/app/features/inventario/inventario.component.ts`, `.html`, `.spec.ts`.
  - Añadir signals/computed para opciones, filtros, opciones departamentales por sede, carga/error de ámbito y query de existencias; plantilla con selectores accesibles y Tailwind. Admin ve sede+departamento; Bodeguero ve departamento y nota literal; Solicitante/Superadmin no ven selectores. Al cambiar sede, borrar departamento incompatible; combinar/limpiar filtros. Franja calculada desde la respuesta filtrada; manejar 409 y estados vacíos distintos.
  - **AC:** AC-1…AC-7, AC-9.
  - **Hecho cuando:** suite de componente cubre interacción completa y pasan todas las pruebas de inventario; ningún control está sin handler ni hay CSS inline. **[ng test]**
  - **Nota de fase:** `npx ng test --watch=false --browsers=ChromeHeadless` (Edge) → **419 total: 0 FAILED / 419 SUCCESS**, y `npx ng build` limpio (sin avisos de presupuesto; `main-7QF7T5XQ.js`). Las 9 rojas de T7 quedan verdes y ninguna preexistente cambia de estado. Accesibilidad de los selectores: `<select id="filtro-sede">` / `<select id="filtro-departamento">` con `name`, `<label for>` visible y anillo `focus-visible`; la opción `''` representa «todas» y los selectores sin opciones quedan `disabled` (no se sustituyen por valores inventados). Decisiones no cubiertas por el plan: (1) `limpiarFiltros` solo vuelve a pedir existencias cuando había un filtro organizacional activo —sin él, el listado cargado ya es el agregado permitido por rol y no se gasta una lectura—; (2) `sedeVisible` compara el rol con `Administrador` en un `computed` porque `roles.ts` (cerrado en T7) no expone un helper de «elige sede» y no se añaden helpers fuera de esa tarea; (3) `cargarCatalogo` reenvía los filtros organizacionales vigentes para que una transición del catálogo no pierda la sede elegida; (4) el helper `consultaExistencias()` de T6 casaba con `httpMock.match(RUTA_EXISTENCIAS)`, que compara `urlWithParams` y por tanto nunca encontraba una consulta con `?sede_id=…`: se cambió a un predicado sobre `request.url` (mismo criterio que T7 en el spec del servicio), sin tocar ninguna aserción de contrato; (5) los helpers heredados `cargar()`/`montarAdmin()` y las dos pruebas que flushan a mano ahora responden también `GET /inventario/ambito`, porque el rol por defecto (Bodeguero) lo pide desde esta tarea.

## Verificación

- [x] **T9 — Suite backend SQLite, matriz, capacidad y OpenAPI.**
  - **Archivos:** suites backend de T1–T4 y regresiones de matriz/gating.
  - Ejecutar `cd backend && pytest`; revisar `/openapi.json` y confirmar 61 operaciones y correspondencia exacta matriz/contrato. Registrar explícitamente actualización 60→61 de las dos aserciones 014, sin alterar su baseline histórico restante.
  - **AC:** AC-1…AC-4, AC-6, AC-8, AC-9.
  - **Hecho cuando:** suite SQLite termina 0 failed; OpenAPI incluye GET ámbito y `sede_id`, los gating/responses están documentados y no quedan inconsistencias entre rutas y matriz. **[pytest SQLite]**
  - **Nota de fase:** `python -m pytest -q` (venv del backend) → **1339 passed / 76 skipped / 0 failed** (301,55 s; los 76 omitidos son los gated sin `POSTGRES_TEST_URL`). Suites focalizadas: `tests/funcional/unitarios/test_dto_ambito_018.py` **13 passed**, `tests/funcional/integracion/test_filtros_inventario_018.py` **35 passed**. Contrato vivo (`app.openapi()`, no un fake): **61** operaciones v1 y conjunto de claves **idéntico** al de `MATRIZ_PERMISOS` (61 = 61, sin diferencias en ninguna dirección); `GET /api/v1/inventario/ambito` publicada con `operationId obtener_ambito_inventario_api_v1_inventario_ambito_get`, `response_model` `AmbitoInventarioRespuesta`, `security: HTTPBearer`, sin `parameters` y respuestas **200/401/403/409**; `GET /inventario/existencias` publica `sede_id` **no requerido** (`integer|null`) con descripción semántica de 018, conserva `departamento_id`, `q`, `categoria_id` y `solo_criticos`, y documenta **200/401/403/409/422**. Gating: `capacidad_de_operacion` devuelve `inventario` para ámbito y existencias; la ruta de ámbito encadena `requiere_operacion` + `requiere_capacidad` y la prueba de capacidad apagada da 403 para los dos roles. Roles históricos sin desviación: baseline de 55 de `test_permisos.py` (55/55 idénticas), `MATRIZ_012` (44, aplicando las retiradas de la 017), `OPERACIONES_013` (5) y `OPERACIONES_014` (5) coinciden fila por fila, y la **única** clave fuera de todas las transcripciones históricas es `('GET', '/api/v1/inventario/ambito')` con `{Administrador, Bodeguero}`. Las dos aserciones absolutas de la 014 (`test_matriz_tiene_exactamente_60_operaciones_tras_014` y `test_openapi_tiene_60_operaciones_tras_014`) ya están en **61** y conservan su comentario de ampliación explícita por la 018 (verificado en T2, sin cambios aquí). No se modificó ningún archivo: la verificación no encontró defecto. Observación para T13: el 403 de `/inventario/existencias` con `inventario` apagado no tiene aserción HTTP dedicada (sí la tiene ámbito en `test_filtros_inventario_018.py`; existencias se apoya en el mapa de capacidades, en el `requiere_capacidad` de la ruta y en la prueba de `/inventario/stock`, misma capacidad). Es comportamiento previo a la 018 y no un fallo de esta feature; si el cierre quiere evidencia directa de AC-8 para ese endpoint, debe añadirse una prueba parametrizada Admin/Bodeguero.

- [x] **T10 — Suite gated PostgreSQL y frontend unit tests/build.**
  - **Archivos:** pruebas gated/backend y frontend indicadas en tareas anteriores.
  - Ejecutar gated con `$env:POSTGRES_TEST_URL = "postgresql://postgres:postgres@localhost:5433/postgres"`; configurar `$env:CHROME_BIN = "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"`; luego `cd frontend && npx ng test --watch=false --browsers=ChromeHeadless` y `npx ng build`. Verificar sin modificar `apt_erp` directamente para las pruebas temporales.
  - **AC:** AC-1…AC-9.
  - **Hecho cuando:** gated no tiene fallos ni skips por variable ausente; ng test y build verdes. **[PostgreSQL gated + ng test + ng build]**
  - **Nota de fase:** tarea de verificación, **ningún archivo de código modificado** (no se encontró defecto). (1) **Gated PostgreSQL 16** con el contenedor `compustock_db` en 5433 → `pytest -q` **1415 passed / 0 skipped / 0 failed** (714,62 s; 0 skips confirma que los 76 gated corrieron de verdad, no que la variable se ignorara). (2) **SQLite sin la variable** → **1339 passed / 76 skipped / 0 failed** (307,94 s), idéntico al cierre de T9: 1339 + 76 = 1415, así que el gated no aporta ni pierde pruebas respecto del conteo mixto. (3) **`apt_erp` intacta**: antes y después del gated coinciden `datname` (solo `apt_erp`, `postgres`, `template0/1`, sin bases `compustock_*` residuales), 5 instituciones, 1 usuario, 4 esquemas `tenant_%` y `control.version_esquema` = `014.1` con la **misma** marca `2026-10-21 00:00:32.570714` (un cambio habría movido el timestamp). (4) **Frontend**: `npx ng test --watch=false --browsers=ChromeHeadless` (Edge 155.0.0.0) → **419 total / 419 SUCCESS / 0 FAILED** en 13,878 s; `npx ng build` → **sin errores ni avisos de presupuesto**, `Initial total` **329,28 kB** crudo / **91,65 kB** transferido, `main-7QF7T5XQ.js` **9,58 kB** (mismo hash que T8, sin deriva de código entre ambas tareas), `inventario-component` lazy **35,12 kB**. Los 1415/1339/419 coinciden uno a uno con lo pactado en T5, T9 y T8, de modo que no hubo regresión ni deriva entre tareas.

- [x] **T11 — Recorrido funcional en 4200 con datos reales.**
  - **Archivos:** evidencia del feature (documentada en el cierre; no se modifica implementación salvo hallazgo aprobado).
  - Abrir frontend dev `4200` contra backend/DB QA autorizados. Recorrer Administrador (sede, departamento, combinación, indicadores, limpieza), Bodeguero (departamentos, nota, sede única), Solicitante (sin selectores), vacíos y sin sede. Si se requiere escribir para preparar QA, usar operaciones normales con datos de prueba autorizados y contrastar persistencia; no cambiar stock mediante SQL directo.
  - **AC:** AC-1…AC-8.
  - **Hecho cuando:** recorrido funcional queda registrado con evidencia reproducible y las listas/indicadores responden al contrato; no hay datos QA alterados sin evidencia/permiso. **[4200, recorrido funcional]**
  - **Nota de fase:** recorrido completo en **4200** (dev server levantado desprendido y detenido al cerrar) con sesiones **reales** de Clerk y escritura real contra PostgreSQL; evidencia en `evidencia/README.md` con **10 capturas** (`01`…`10`). **Administrador**: los dos selectores existen y solo ofrecen sedes/departamentos de INST-001; `sede_id=1` → 3 insumos con `stock_total` 48/50/0, `es_critico` y franja **3/2/1** (coincide 1:1 con el SQL de la sede); departamentos de esa sede dan el **mismo** saldo (Direccion ≡ Docencia); cambiar de sede **limpia** el departamento incompatible y la petición sale `?sede_id=2` sin el par incoherente; combinación con texto+categoría+«Solo críticos» y «Limpiar filtros» restaura el agregado 9/7/3. **Bodeguero**: sin `#filtro-sede`, con `#filtro-departamento` limitado a su sede y la **nota literal D-3**; Biblioteca ≡ Secretaria. **Solicitante**: 0 `<select>` en el DOM y **ninguna** llamada a `/inventario/ambito`. Red: `GET /inventario/ambito` y `?sede_id=…` **200**, sin 4xx/5xx. El **409 de Bodeguero sin sede no es reproducible en la UI** sin una escritura organizacional (la única identidad operativa sin sede, `camila.fernandez@losalpes.cl`, no es cuenta de prueba): se verificó por API con su sesión Clerk real (409 en ámbito y existencias, con y sin `sede_id`), más 403 de Solicitante/Superadmin, `sede_id=99999` → 200/`[]` y par incoherente → 200/`[]`. **No se modificó código ni datos de negocio**: `stock_sede` 10/534, `usuario` 10/7, `producto` 11, mapa 14 y `version_esquema 014.1` idénticos antes y después; la cuenta Administrador QA **ya existía** (no se recreó).

- [x] **T12 — Build de producción y humo 8080.**
  - **Archivos:** imagen frontend y evidencia de feature.
  - Ejecutar `docker compose -f docker-compose.yml build frontend`, luego `docker compose -f docker-compose.yml up -d frontend`; verificar vista y flujo básico en `8080`, incluyendo ruta Angular y selectores por rol.
  - **AC:** AC-9.
  - **Hecho cuando:** imagen reconstruida presenta Feature 018 y el humo en 8080 queda registrado. **[8080 tras rebuild obligatorio]**
  - **Nota de fase:** **ningún archivo de código modificado** (no se encontró defecto). `docker compose build frontend` **sin errores** (`Image evidenciasproyecto-frontend Built`, imagen `sha256:adfa0464…3ceb638`) y `up -d frontend` recreó `compustock_frontend` **healthy**; `db`/`backend` intactos. El **8080** sirve el shell SPA con **`main-7QF7T5XQ.js`** (+`styles-CJEZKEOK.css`), el **mismo hash** del build local de T8/T10, y el bundle previo `main-CVFVAEJC.js` da **404**. Deep link `/inventario` **200** por el `try_files` de nginx. Humo con MCP `chrome-devtools` (sesión Clerk compartida por `localhost`): **Administrador** (dos selectores, franja 9/7/3, `?sede_id=1 → 200` con 3 filas y franja 3/2/1), **Bodeguero** (sin `#filtro-sede`, con `#filtro-departamento` de su sede y nota D-3, `?departamento_id=6 → 200` con 5 filas) y **Solicitante** (0 `<select>`); **sin 4xx/5xx** en la carga. Evidencia en `evidencia/README.md` §11 con 4 capturas `8080-…`. El dev server de 4200 **no** quedó corriendo.

## Cierre

- [x] **T13 — Evidencia AC, stack, roadmap, memoria y coherencia.**
  - **Archivos:** `docs/spec/features/018-filtro-inventario-sede-departamento/spec.md`, `docs/spec/stack.md`, `docs/spec/roadmap.md`, `MEMORY.md`, evidencia de feature y este `tasks.md`.
  - Añadir evidencia observada por cada AC a §10 de spec; actualizar `stack.md` con operación y query aditivos, permiso/gating y contrato (precedentes 011/014); incorporar fila 018 a roadmap; resumir estado/decisiones y error a evitar en MEMORY. Ejecutar grep de coherencia en `AGENTS.md`, `MEMORY.md` y `.agents/skills/` respecto a rutas/estado, sin modificar otras rutas fuera de lo autorizado por la fase de cierre.
  - **AC:** AC-1…AC-9, cierre.
  - **Hecho cuando:** cada AC enlaza evidencia real; stack/roadmap/memoria están sincronizados; grep no descubre referencias obsoletas; todas las tareas anteriores verificadas y ambos puertos recorridos. **[cierre documental]**
  - **Nota de fase:** cierre **documental**, sin tocar `backend/` ni `frontend/`. (1) `spec.md` §10 queda con evidencia concreta por AC-1…AC-9 (nombres de test reales de `test_filtros_inventario_018.py`, `test_dto_ambito_018.py`, `test_filtros_inventario_postgres_018.py`, `roles.spec.ts`, `inventario.service.spec.ts` e `inventario.component.spec.ts`, más el contrato OpenAPI y las capturas de 4200/8080 con mención explícita de dónde la evidencia es un recorrido y no un test); el estado pasa a **Cerrada (21/Oct/2026)**. No existe `backend/tests/funcional/integracion/test_filtros_inventario_018.py`: el filtrado y los agregados se ejercen por `TestClient` (ruta→servicio), y así se documenta. (2) `stack.md` gana la subsección «Filtros organizacionales de existencias y lectura de ámbito (Feature 018)» tras la 014: matriz 60→61, capacidad `inventario` reutilizada, `sede_id` aditivo dentro de `condicion_stock`/INNER efectivo, 200/`[]` vs. 404 de recurso, y ausencia de cambios de modelo (`014.1`, 22/19). (3) `roadmap.md`: fila 018 en el índice, línea de «Siguiente feature» y cierre en el listado de Sprint 6. (4) `MEMORY.md` (49 líneas) con estado a 018, bloque «Feature 018 — decisiones clave» y el aprendizaje «filtro de lista ≠ recurso»; se retiró el bullet de estado de la 013 porque sus decisiones siguen en «Otras decisiones vigentes». (5) **Grep de coherencia** sobre `AGENTS.md`, `MEMORY.md` y `.agents/skills/`: no queda ninguna afirmación obsoleta por la 018 (AGENTS §7 cita la matriz/roles sin conteo; las skills solo nombran `permisos.py`, `ambito_service.py`, `inventario_service.py` e `inventario.component.ts`/`inventario.service.ts`, rutas que siguen vigentes; ningún archivo citado se movió ni se borró). El único matiz es la evidencia indirecta del 403 por capacidad en existencias (ver T9), documentado en §10 y no un defecto de la feature. **No se modificó ningún archivo fuera de los autorizados.**

## Enmienda post-cierre (27/Nov/2026): checkbox «Solo con stock»

> Tareas de la **§11 aprobada** (AC-10…AC-13). Solo frontend: sin backend, DDL, permisos, matriz,
> capacidades ni `stack.md`. Ejecutar en orden, una por incremento y con pruebas primero. Si el
> código contradice la §11, detenerse y elevar la duda al coordinator. Marcas: **[ng test]**,
> **[build + 4200 + 8080 + cierre documental]**.

- [x] **T14 — Frontend: control «Solo con stock», cadena de filtros y estado vacío.**
  - **Archivos:** `frontend/src/app/features/inventario/inventario.component.ts`,
    `frontend/src/app/features/inventario/inventario.component.html`,
    `frontend/src/app/features/inventario/inventario.component.spec.ts`. Sin cambios en
    `inventario.service.ts`, backend, DDL, permisos, matriz ni `stack.md`.
  - **Prueba primero (AC-10…AC-13):** visible, desmarcado y accesible para Administrador,
    Bodeguero y Solicitante; sin persistencia al remontar; marcar oculta `stock_total <= 0` sin
    refetch y sin mover la franja; desmarcar recupera; combinación con texto, categoría, críticos
    y filtros organizacionales; conteos del panel de categorías; «Limpiar filtros» desmarca y
    conserva la regla de no refetch; vacío propio con precedencia catálogo vacío > sin stock >
    genérico. Usar un fixture local `INSUMOS_CON_CERO` sin mutar `INSUMOS` ni las aserciones de
    AC-1…AC-9.
  - **Implementación:** signal `soloConStock`; predicado `stock_total > 0` dentro de
    `insumosCoincidentes` (antes de `conteoPorCategoria`); `hayFiltros` y `limpiarFiltros`;
    checkbox nativo en la plantilla con `id="solo-con-stock"`, `name`, `<label for>`,
    `focus-visible` y Tailwind; `mensajeVacio` con la precedencia de la §11. **No tocar**
    `totalCatalogo`, `totalConStock` ni `totalCriticos`.
  - **AC:** AC-10, AC-11, AC-12, AC-13.
  - **Depende de:** — (baseline `ng test` 671 SUCCESS / 44 specs).
  - **Hecho cuando:** las pruebas nuevas pasan, las 671 previas siguen verdes sin reescribir sus
    aserciones y no hay peticiones HTTP por el checkbox (`httpMock.verify` sin pendientes).
    **[ng test]**
  - **Nota de fase:** solo se tocaron los tres archivos de la tarea (`inventario.component.ts`,
    `.html`, `.spec.ts`); `inventario.service.ts`, `backend/`, `database/`, `app/core/`,
    `app/shared/` y `stack.md` quedaron intactos, y la franja sigue calculándose sobre
    `insumos()` sin cambios. **Rojas curadas:** el primer intento de `ng test` sobre el spec
    abortó el bundle con **7 TS2339** por el signal `soloConStock` aún inexistente (el
    compilador estricto no ejecuta pruebas con superficie de componente ausente, como ya
    documentó T6). Al implementar, la plantilla usó primero el snippet literal de
    `plan.md` §7.4 (`@else if (mensajeVacio(); as mensaje)`) y **Angular 18 lo rechazó en JIT**
    (*«"as" expression is only allowed on the primary @if block»*), con 56 FAILED transitorios;
    se corrigió a `@else if (mensajeVacio())` + `{{ mensajeVacio() }}`, conservando la decisión
    centralizada en el computed. **Conteos:** `npx ng test --watch=false --browsers=ChromeHeadless
    --include=…inventario.component.spec.ts` → **56/56 SUCCESS**; suite completa →
    **683 SUCCESS / 0 FAILED** (671 del baseline 013 + **12** nuevas: 3 de visibilidad por rol,
    1 de contrato/remontaje, 2 de marcar/desmarcar, 4 de combinación/panel/limpieza y 2 de vacío).
    `httpMock.match(() => true)` se afirma en 0 tras cada toggle de cliente y el `afterEach` con
    `verify({ ignoreCancelled: true })` no deja pendientes. **Decisiones no cubiertas por el plan:**
    (1) se añadió un segundo fixture local `INSUMOS_SEDE_CENTRAL_CON_CERO` además del
    `INSUMOS_CON_CERO` pedido, porque con filtro organizacional el servidor devuelve el producto
    **con fila de stock en 0** (D-9) y ese caso no es el `sedes: []` del fixture agregado;
    (2) se añadió la prueba *«Limpiar filtros» con un filtro organizacional activo desmarca «Solo
    con stock» y pide el agregado*, para cubrir la rama de refetch de AC-12 sin tocar la prueba
    existente de AC-7; (3) la prueba de no persistencia compara las claves de `localStorage`
    antes/después del toggle y remonta una instancia nueva (la URL de Karma no es la ruta de la
    app, así que no se afirma); (4) no se forzaron eventos de teclado en los specs: la activación
    por teclado del checkbox nativo se verifica en el recorrido 4200 de T15.

- [x] **T15 — Verificación, evidencia y cierre documental de la enmienda.**
  - **Archivos:** `docs/spec/features/018-filtro-inventario-sede-departamento/evidencia/README.md`
    (sección 12 nueva), `docs/spec/features/018-filtro-inventario-sede-departamento/spec.md`
    (§11.7 con la evidencia de AC-10…AC-13 y §11.8/estado de la enmienda),
    `docs/spec/roadmap.md` (solo la fila 018), `MEMORY.md` y este `tasks.md`. Sin tocar
    `plan.md`, `stack.md`, `AGENTS.md`, `.agents/skills/`, la 013, la §10 de la 018 ni
    AC-1…AC-9.
  - **Verificación:** `npx ng test --watch=false --browsers=ChromeHeadless` (0 FAILED) y
    `npx ng build`; recorrido funcional en **4200** (servidor ya levantado, **PID 22204: no
    reiniciar**) con un producto en cero visible y oculto al marcar, combinación y limpieza;
    humo en **8080** tras `docker compose -f docker-compose.yml build frontend` +
    `up -d --force-recreate frontend`; grep de coherencia sobre `AGENTS.md`, `MEMORY.md` y
    `.agents/skills/`.
  - **AC:** AC-10, AC-11, AC-12, AC-13 (verificación y cierre).
  - **Depende de:** T14.
  - **Hecho cuando:** `ng test` y `ng build` en verde, ambos puertos registrados con su evidencia
    (un producto en cero que desaparece al marcar), cada AC-10…AC-13 enlaza evidencia real en
    `evidencia/README.md`, la fila 018 de `roadmap.md` menciona la enmienda sin crear fila ni
    feature nueva, `MEMORY.md` queda actualizado y el grep no descubre referencias obsoletas. La
    018 conserva su cierre histórico del 21/Oct/2026.
    **[build + 4200 + 8080 + cierre documental]**
  - **Nota de fase:** cierre de verificación y documental. **Suites:** `npx ng test
    --watch=false --browsers=ChromeHeadless` → **683 SUCCESS / 0 FAILED**; `npx ng build` →
    **limpio**, `main-72C5Q3DY.js`, `styles-CEN4FPRR.css`, Initial **339,98 kB** crudo /
    **94,03 kB** transferido, lazy `inventario-component` **35,43 kB**. **4200:** el PID 22204
    estaba vivo y no se reinició por la tarea. Administrador (`admin020…`): checkbox desmarcado
    con `id`/`name`/`<label>`, **Tab+Espacio** con `:focus-visible` y anillo azul, combinación
    texto `toner` + categoría + críticos + «Solo con stock» → **1 fila** con panel «1 insumo» y
    sin petición nueva, vacío propio de stock («Ningún insumo con stock coincide…») y «Limpiar
    filtros» sin lectura nueva. Solicitante (`solicitante…`): **10 filas con 5 ceros → 5 filas /
    0 ceros** al marcar, franja **10 / 5 / 6** intacta y una sola `GET
    /inventario/existencias`; categoría «Limpieza» → vacío propio; recarga con el checkbox
    desmarcado. **8080:** imagen previa `8c7ca2dcee41` → build local `8b92a5b83857` →
    `up -d --force-recreate frontend`, contenedor **healthy** usando `sha256:837e4f90…`,
    `index.html` sirve `main-72C5Q3DY.js` (el bundle previo `main-7QF7T5XQ.js` da **404**) y
    humo Solicitante 10→5 con franja intacta. **Capturas:** `t15-01`…`t15-06` en `evidencia/`.
    **Incidente de entorno:** tras las capturas, el reinicio del servidor de trabajo detuvo el
    `ng serve` (PID 22204) y Docker; **no se reiniciaron** (regla de la tarea) y no hubo
    re-verificación posterior, pero las evidencias ya estaban capturadas. **Datos:** sin
    escrituras de negocio ni SQL de escritura; sin reset. **Grep:** «Solo con stock» coherente en
    spec/plan/tasks/evidencia; sin «Evidencia prevista», «en borrador» ni «ahora no se
    escriben»; la fila 92 (013) del `roadmap.md` quedó intacta. **Decisiones no cubiertas por el
    plan:** (1) el catálogo del Administrador no tiene productos en cero con los datos vigentes,
    así que el caso «en cero visible → oculto» se demuestra con el Solicitante (5 ceros en su
    ámbito) y el Administrador aporta combinación/vacío; (2) el chequeo visual opcional del
    Bodeguero quedó interrumpido por el reinicio del entorno y se acredita por los 3 casos del
    spec; (3) el caso «catálogo vacío + checkbox» solo se verifica en el spec, porque provocarlo
    en vivo exigiría vaciar el tenant; (4) se actualizó el estado de la enmienda en la cabecera
    de `spec.md` y en §11.8 para no dejar «en borrador» ni «ahora no se escriben» al cerrar.
  - **Nota de corrección post-validación (27/Nov/2026) — `VEREDICTO: APROBADO` del reviewer.**
    Se corrigieron cinco observaciones menores sin reabrir la implementación: (1) AC-10 de
    `spec.md` cita el bucle `inventario.component.spec.ts:1615-1631` y sus **3 casos** por rol, no
    un único test; (2) `plan.md` §7.4 muestra la forma válida de Angular 18
    `@else if (mensajeVacio())` + `{{ mensajeVacio() }}` (el alias `as` no se admite en
    `@else if`; ver T14); (3) `evidencia/README.md` §12.4 atribuye el **clic en la etiqueta** al
    spec (`spec.ts:1648-1656`) y deja R2 como conmutación **por teclado**; (4) §12.2 declara
    **pendiente** la verificación visual del Bodeguero por el reinicio del entorno, cubierta por
    los 3 casos del spec, sin presentarla como realizada; (5) §12.3 registra la imagen final
    **`sha256:837e4f90a775`** (creada 27/11 18:36), usada por el contenedor y sirviendo
    `main-72C5Q3DY.js`, y deja `8b92a5b83857` como **build intermedio**. Además, la fila 92 del
    `roadmap.md` (013) recibió la nota de la **enmienda 26/Nov/2026** (4 estados y retiro,
    AC-50…AC-68, cierre 27/Nov/2026; suites **2163/2287/671** con **683** vigente tras la 018;
    **`main-IRJLFDU6.js`** con **`main-72C5Q3DY.js`** vigente; delta 012 **72/74**, **25/22**,
    **`026.1`** frente a 75/77, 26/23, `026.0`), sin crear fila 028 ni alterar la evidencia
    histórica del 19/Oct y del 25/Nov.

## Matriz de trazabilidad AC ↔ tareas

| AC | Tareas |
|---|---|
| AC-1 | T1, T4, T6, T8, T9, T10, T11 |
| AC-2 | T1, T4, T6, T8, T9, T10, T11 |
| AC-3 | T1, T4, T5, T7, T9, T10, T11 |
| AC-4 | T1, T3, T4, T5, T6, T7, T8, T9, T10, T11 |
| AC-5 | T6, T7, T8, T10, T11 |
| AC-6 | T1, T4, T6, T8, T9, T10, T11 |
| AC-7 | T6, T8, T10, T11 |
| AC-8 | T1, T2, T3, T4, T6, T7, T9, T10, T11 |
| AC-9 | T1…T13 |
| AC-10 | T14, T15 |
| AC-11 | T14, T15 |
| AC-12 | T14, T15 |
| AC-13 | T14, T15 |

## Enmienda 28/Nov/2026: retiro del filtro departamental (UI y API)

> Tareas de la **§12 aprobada** (AC-14…AC-19; spec `spec.md` §12, plan `plan.md` §8). Cambio de
> backend y frontend: UI sin selector departamental ni nota D-3, API sin `departamento_id` en
> existencias y sin `departamentos` en el ámbito. Sin DDL, modelo, semilla ni versión; matriz **73**
> y OpenAPI **75** sin delta (61 es el corte histórico de la 018). `departamento_id` residual se
> ignora con 200 (D-19). Ejecutar en orden, una tarea por incremento y con pruebas primero; **cada
> tarea termina con su suite en verde, sin rojas transitorias**. Si el código contradice la §12,
> detenerse y elevar la duda al coordinator.
>
> **Tareas históricas/superadas:** **T6–T8** (frontend del selector y la nota) y **T14** (checkbox
> «Solo con stock», en su aserción departamental) quedan **históricas en lo departamental**. No se
> reabren, no se reescriben sus notas de fase y conservan su `[x]`; su cobertura departamental se
> sustituye por T16–T23 y por los AC-14…AC-19. La cobertura del checkbox AC-10…AC-13 sigue vigente.

- [x] **T16 — Backend: contrato sin departamento y pruebas SQLite/OpenAPI.**
  - **Archivos:** `backend/app/api/v1/endpoints/inventario.py`,
    `backend/app/services/inventario_service.py`, `backend/app/schemas/inventario_schema.py`,
    `backend/tests/funcional/integracion/test_filtros_inventario_018.py`,
    `backend/tests/funcional/unitarios/test_dto_ambito_018.py`, y actualización (sin ejecutar) de
    `backend/tests/funcional/sistema/test_filtros_inventario_postgres_018.py`.
  - **Prueba primero:** ámbito solo con `sedes` y sin campos departamentales; existencias sin
    `departamento_id` en firma/OpenAPI; `?departamento_id=…` residual → 200 sin efecto; DTO sin
    `DepartamentoFiltroRespuesta`; conservar roles, gating y 409. Ver rojo antes de implementar.
  - **Implementación:** retirar el query param y su paso al servicio; quitar `departamento_id` de
    `listar_existencias`, el bloque `sede_de_departamento` y la llamada a
    `validar_departamento_en_alcance` (la función **se conserva**: la usa `usuario_service`);
    conservar `sede_id` y la degradación a INNER; `obtener_ambito_inventario` devuelve solo sedes;
    `AmbitoInventarioRespuesta` solo `sedes`; eliminar `DepartamentoFiltroRespuesta`; actualizar
    `summary`/`description`. No tocar otros endpoints ni organización/usuarios/tickets.
  - **AC:** AC-15, AC-18, AC-19.
  - **Depende de:** — (§12 aprobada).
  - **Hecho cuando:** las pruebas focalizadas y `pytest` SQLite completo quedan verdes; OpenAPI no
    publica `departamento_id` ni `departamentos`; matriz 73 / OpenAPI 75 sin delta; el residual
    responde 200 igual que sin él. **[pytest SQLite + OpenAPI]**

- [x] **T17 — Frontend UI: sin selector departamental ni nota.**
  - **Archivos:** `frontend/src/app/features/inventario/inventario.component.ts`,
    `inventario.component.html`, `inventario.component.spec.ts`.
  - **Prueba primero:** Administrador con solo `#filtro-sede` (y «Todas las sedes»), ausencia de
    `#filtro-departamento` y de la nota; Bodeguero sin selectores ni tarjeta vacía; ninguna petición
    con `departamento_id`; 409 sin sede; Solicitante intacto; combinación, limpieza, vacíos y
    carga/error. Retirar o invertir las pruebas departamentales y de la nota.
  - **Implementación:** eliminar estado/métodos/constante departamentales; `filtrosOrganizacionales`
    solo con sede; tarjeta con `@if (sedeVisible() && !errorAmbito())`; conservar
    `filtrosVisibles()` para la lectura de ámbito y el aviso del 409.
  - **AC:** AC-14, AC-15, AC-16, AC-17.
  - **Depende de:** T16 (el ámbito ya no devuelve departamentos).
  - **Hecho cuando:** `npx ng test --watch=false --browsers=ChromeHeadless` queda verde, sin
    selectores departamentales ni nota en el DOM y sin `departamento_id` en las peticiones.
    **[ng test]**

- [x] **T18 — Frontend tipos y servicio: limpieza y build.**
  - **Archivos:** `frontend/src/app/shared/interfaces/index.ts`,
    `frontend/src/app/features/inventario/services/inventario.service.ts` y `.spec.ts`, y ajustes de
    tipo en el componente si el compilador los exige. `roles.ts`/`roles.spec.ts` **no se tocan**.
  - **Prueba primero:** el spec del servicio afirma que `obtenerExistencias` solo envía `sede_id` y
    que ninguna petición lleva `departamento_id`; los tipos ya no declaran `DepartamentoFiltro` ni
    `departamentos`.
  - **Implementación:** `AmbitoInventario` solo `sedes`; eliminar `DepartamentoFiltro`;
    `FiltrosExistencias` solo `sede_id`; retirar el envío de `departamento_id` del servicio.
  - **AC:** AC-16, AC-18, AC-19.
  - **Depende de:** T17 (primero se retiran los usos y después los tipos).
  - **Hecho cuando:** `ng test` y `npx ng build` quedan verdes y no quedan referencias a
    `DepartamentoFiltro`, `departamentos` ni `departamento_id` en la vista. **[ng test + ng build]**

- [x] **T19 — Verificación SQLite/OpenAPI/matriz (sin código).**
  - **Archivos:** ninguno.
  - **Verificación:** `cd backend && python -m pytest -q`; contraste de `/openapi.json` con
    `MATRIZ_PERMISOS`; comprobar 73 operaciones v1 / 75 OpenAPI, ausencia de `departamento_id` y
    `departamentos`, residual 200 y `git diff` sin cambios en `database/`, modelos ni DDL.
  - **AC:** AC-18, AC-19.
  - **Depende de:** T16 y T18.
  - **Hecho cuando:** suite verde, contrato y matriz sin delta y sin cambios de esquema; si algo
    falla, se corrige en T16/T18 y se repite. **[pytest + OpenAPI]**

- [x] **T20 — Gated PostgreSQL 16: aislamiento y contrato.**
  - **Archivos:** `backend/tests/funcional/sistema/test_filtros_inventario_postgres_018.py` (solo si
    T16 no dejó el módulo actualizado) y ejecución de la suite gated.
  - **Verificación:** `$env:POSTGRES_TEST_URL = "postgresql://postgres:postgres@localhost:5433/postgres"`;
    base desechable, nunca `apt_erp`; ámbito solo sedes, aislamiento por tenant y residual sin efecto.
  - **AC:** AC-18, AC-19.
  - **Depende de:** T16 y T19.
  - **Hecho cuando:** gated PostgreSQL queda verde y sin skips por variable ausente; `apt_erp`
    intacta. **[PostgreSQL gated]**

- [x] **T21 — Recorrido funcional 4200 (sin código).**
  - **Archivos:** evidencia del feature.
  - **Verificación:** Administrador (solo sede, combinación, limpieza, vacío), Bodeguero (sin
    selectores ni nota; 409 por API si no hay identidad sin sede verificable en la UI) y Solicitante
    (sin selectores). Red sin `departamento_id`; sin 4xx/5xx; sin escrituras de negocio.
  - **AC:** AC-14, AC-15, AC-16, AC-17.
  - **Depende de:** T18.
  - **Hecho cuando:** recorrido registrado con capturas y sin datos alterados. **[4200]**

- [x] **T22 — 8080 reconstruido y humo (sin código).**
  - **Archivos:** imagen frontend y evidencia.
  - **Verificación:** `docker compose -f docker-compose.yml build frontend` +
    `up -d frontend` (o `--force-recreate`), hash del bundle servido, deep link `/inventario` y humo
    por rol comprobando ausencia del selector departamental y de la nota.
  - **AC:** AC-19.
  - **Depende de:** T21.
  - **Hecho cuando:** imagen recreada sirve el build nuevo y el humo queda registrado. **[8080]**

- [x] **T23 — Evidencia, documentación, grep y cierre documental.**
  - **Archivos:** `docs/spec/features/018-filtro-inventario-sede-departamento/evidencia/README.md`
    (§13 nueva), `docs/spec/stack.md`, `docs/spec/roadmap.md`, `MEMORY.md`, este `tasks.md` y
    `frontend/src/testing/funcional/README.md` si cita pruebas o nombres retirados.
  - **Verificación:** mapear AC-14…AC-19 a evidencia real; actualizar `stack.md` (existencias sin
    `departamento_id`, ámbito sin `departamentos`, matriz 73/OpenAPI 75 sin delta, DDL/versión sin
    cambios); anotar la enmienda en la fila 018 de `roadmap.md` y en `MEMORY.md`; grep de coherencia
    sobre `AGENTS.md`, `MEMORY.md` y `.agents/skills/`; marcar T16–T23.
  - **AC:** AC-14, AC-15, AC-16, AC-17, AC-18, AC-19.
  - **Depende de:** T19, T20, T21 y T22.
  - **Hecho cuando:** cada AC enlaza evidencia, `stack.md`/`roadmap.md`/`MEMORY.md` están
    sincronizados, el grep no descubre referencias obsoletas y no hay cambios fuera de los archivos
    previstos. **[cierre documental]**
  - **Nota de fase:** cierre documental sin tocar código de producción. `evidencia/README.md` §13
    mapea AC-14…AC-19; `stack.md` deja el contrato sin `departamento_id`/`departamentos`, matriz
    **73**/OpenAPI **75** y DDL/versión sin cambios (**`026.1`**); `roadmap.md` (fila 018) y
    `MEMORY.md` quedan sincronizados; notas de una línea en la 002 y la 008 por los nombres
    históricos adaptados. Suites: SQLite **2321/135/0**, gated PostgreSQL **2449/7/0**, `ng test`
    **758/0**, `ng build` **348,36 kB** y **`main-XNRNNO63.js`**, imagen **`37ad86a1256e`**;
    `apt_erp` intacta (5 instituciones, 4 esquemas, `026.1`); capturas **`e018-01…e018-11`**. Sin
    cambios en `database/`, modelos, DDL, semilla ni dependencias.
  - **Corrección post-validación (29/Nov/2026) — `VEREDICTO: APROBADO` del reviewer:** ajustes
    documentales sin código ni cambios de AC: (1) `MEMORY.md` normaliza `/openapi.json` a **73/75**
    (v1/total); (2) las notas históricas de la 002 dicen «desde T16», no T18; (3) la 008 (`plan.md` y
    `tasks.md`) recibe la misma nota histórica que su `spec.md` sobre
    `test_existencias_departamento_ajeno_responde_403` (hoy **200** e igualdad con la lectura sin el
    parámetro, D-19, no 403).

### Matriz de trazabilidad AC ↔ tareas (enmienda)

| AC | Tareas |
|---|---|
| AC-14 | T17, T21 |
| AC-15 | T16, T17, T20, T21 |
| AC-16 | T17, T18, T21 |
| AC-17 | T17, T21 |
| AC-18 | T16, T18, T19, T20, T23 |
| AC-19 | T16, T17, T18, T19, T20, T21, T22, T23 |
