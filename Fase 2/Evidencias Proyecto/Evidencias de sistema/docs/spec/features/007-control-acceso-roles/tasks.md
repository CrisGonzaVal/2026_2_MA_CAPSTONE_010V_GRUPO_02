# Feature 007 — Tasks

**Spec:** [`spec.md`](spec.md) · **Plan:** [`plan.md`](plan.md)

Tareas en orden de dependencia; cada bloque debe mantener TDD para comportamiento observable. No marcar una tarea sin satisfacer `Hecho cuando:` y registrar evidencia concreta. Máximo 15 tareas. `[!]` significa bloqueada e indica el impedimento.

Verificación habitual:
- Backend: `cd backend && .venv\\Scripts\\python.exe -m pytest`
- Frontend: `$env:CHROME_BIN = "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe"; cd frontend && npx ng test --watch=false --browsers=ChromeHeadless`
- Migración: PostgreSQL 16 real; los tests SQLite en memoria no acreditan ejecución/idempotencia del DDL PostgreSQL.

---

## Bloque A — backend-authz

### T1 — Fijar política central y dependencia de autorización (AC-1, AC-9, AC-15)

- [x] Antes de implementación, escribir pruebas de dependencia para cada rol conocido, rol desconocido/ausente, autenticación ausente/inválida, rol no autorizado y autorizado; definir literal exacto de los cuatro roles y matriz operacional central conforme a D-3. Añadir la dependencia de rol basada en `get_current_user`; preservar 401 y hacer 403 para denegación autenticada. No introducir alias `Admin`.

**Hecho cuando:** pruebas prueban 401 sin sesión, 403 con sesión sin permiso, permiso concedido solo al rol/método de la matriz y rechazo de rol ausente/desconocido; la identidad Clerk se resuelve una sola vez por solicitud y pytest pasa.

### T2 — Proteger las 18 operaciones y verificar contrato HTTP/OpenAPI (AC-7…AC-10, AC-15)

- [x] Aplicar permiso explícito a todas las operaciones de la matriz D-3 (18 endpoints, incluida `/auth/me` ya autenticada y las rutas/catálogos de apoyo); añadir tests parametrizados por operación/rol para permisos y denegaciones. Declarar códigos/documentación 401/403 pertinentes y verificar `/openapi.json`; mantener health/docs públicos.

**Hecho cuando:** el inventario de rutas contrastado con la matriz no deja operaciones sin prueba/autorización; pruebas HTTP validan allow/deny por rol y `/openapi.json` refleja autenticación y errores aplicables sin alterar los contratos de respuesta existentes.

### T3 — Imponer ámbito institucional en servicios de usuarios e inventario (AC-7…AC-9, AC-15)

- [x] Escribir pruebas cruzadas de dos instituciones para Administrador, Bodeguero, Solicitante y Superadmin; aplicar derivación `usuario → departamento → institución` en `usuario_service` e `inventario_service`. Cubrir listados, existencias/stock, movimientos, institución propia, parámetro `departamento_id` ajeno con 403, relación ausente/no resoluble con 403, catálogo categoría/producto compartido y catálogo de solicitantes según rol.

**Hecho cuando:** ningún rol limitado puede leer/modificar datos institucionales ajenos ni obtiene alcance global ante vínculo faltante; Superadmin conserva alcance global; tests demuestran catálogo maestro global y filtros correctos de solicitantes.

### T4 — Imponer propiedad, atribución y ámbito institucional en tickets (AC-6…AC-9, AC-15)

- [x] Escribir pruebas de listado propio, ticket ajeno e inexistente ambos 404 para operaciones permitidas, 403 general para acciones prohibidas, creación atribuida al Solicitante aunque envíe otro `usuario_id`, y contrato `TicketCrear` con `usuario_id` obligatorio para los otros roles. Aplicar filtros al listar, validar institución de solicitantes para Administrador/Bodeguero y comprobar ámbito antes de PATCH/despacho, sin romper la transacción de despacho.

**Hecho cuando:** tests cubren lectura y mutación por id sin fuga entre instituciones, id ajeno/no existente ocultos para Solicitante, denegación sin cambios de filas y atribución correcta; tests de despacho transaccional existentes y nuevos siguen verdes.

### T5 — Restringir rol asignable en alta de usuario (AC-8, AC-10, AC-15)

- [x] Probar `POST /usuarios/` para Administrador con Bodeguero/Solicitante y con Superadmin/Administrador; verificar 403 y cero creación para los dos roles prohibidos. Probar Superadmin con los cuatro roles y límite institucional del Administrador; implementar la regla en servicio, no en el router.

**Hecho cuando:** tests HTTP/servicio verifican altas permitidas, denegaciones 403 sin mutación y no regresión del contrato de creación salvo retiro de contraseña en T7.

## Bloque B — base de datos y retiro de password

### T6 — Añadir cobertura y eliminar contraseña de modelo/contrato/fixtures (AC-12, AC-14, AC-15)

- [x] Localizar todos los usos funcionales de `usuario.password`; actualizar primero fixtures y pruebas a usuarios sin credencial local, después retirar atributo de `Usuario` y campo requerido de `UsuarioCrear`. Mantener Clerk como única autoridad, y comprobar `/auth/me`/alta de usuario sin consultar contraseña.

**Hecho cuando:** suite backend no crea ni transmite contraseña local; schema/modelo no publican ese campo y grep de runtime/tests no deja dependencia de `usuario.password` (excepto asserts/documentación intencionales de su ausencia).

### T7 — Limpiar esquema inicial, semilla y comentarios obsoletos (AC-11, AC-12)

- [x] Retirar `password` de `database/01_esquema.sql` y de columnas/valores de usuarios en `database/02_datos_semilla.sql`; corregir comentarios obsoletos de autenticación de semilla y el docstring de `TicketDespacho`. Verificar cantidad/orden de columnas y conservación de los diez usuarios/relaciones de semilla.

**Hecho cuando:** grep de esquema/semilla/modelo/schema/tests no encuentra definición ni valor de contraseña; SQL inicial sigue siendo coherente (mismo número de valores por usuario) y los comentarios descritos por AC-11 están corregidos.

### T8 — Crear y verificar migración idempotente para volúmenes existentes (AC-13, AC-16)

- [x] Añadir script SQL versionado y posterior al orden de init, que retire solo `usuario.password` de forma idempotente. Documentar en el propio script el comando reproducible con `psql`/`docker exec` y `ON_ERROR_STOP=1` para base ya inicializada. Preparar PostgreSQL 16 con usuarios, tickets/relaciones y columna; ejecutar migración, comprobar columna ausente y todos los datos/relaciones preservados, repetir y comprobar éxito. Probar también una instalación limpia.

**Hecho cuando:** evidencia contra PostgreSQL 16 confirma conservación de conteos/IDs/relaciones, eliminación de columna, segunda ejecución sin error y aplicabilidad sin depender de `/docker-entrypoint-initdb.d` en volumen preexistente.

## Bloque C — frontend-guards

### T9 — Implementar RolGuard reactivo y denegación dedicada (AC-1, AC-2, AC-4, AC-15)

- [x] Escribir tests primero para identidad cargando, rol válido permitido, rol distinto, rol ausente/desconocido, sesión Clerk inexistente y denegación a vista dedicada sin login/logout. Implementar el guard sobre identidad local de `AutenticacionService`; esperar estado de identidad sin repetir `/auth/me`; crear/usar estado de acceso denegado accesible.

**Hecho cuando:** la suite frontend demuestra espera correcta, comparación exacta, no activación ante falta de permiso, permanencia de sesión y ausencia de redirección a login en 403 de navegación; guard auth sigue redirigiendo a `/login` con retorno sin sesión.

### T10 — Configurar rutas por rol y limitar capacidades UI (AC-2…AC-5, AC-15)

- [x] Probar y aplicar roles de ruta: dashboard e inventario para los cuatro; tickets para los cuatro con capacidades según rol; administración Superadmin/Administrador. Conservar `/`→dashboard, `/login` libre y `/health` público. Ocultar/desactivar para Solicitante operaciones Kanban/estado/despacho y acceso administrativo; no tratar controles UI como autorización API.

**Hecho cuando:** tests de rutas confirman sesión+rol en las cuatro áreas, capacidades por perfil sin alias, navegación a denegación dedicada, rutas públicas intactas y las acciones no autorizadas no se ofrecen al Solicitante.

## Bloque D — regresión y cierre

### T11 — Matriz integrada, OpenAPI y suites completas (AC-1…AC-16)

- [x] Ejecutar la matriz completa de pruebas de backend por operación/rol incluyendo 401/403/404, no mutación, ámbito, filtro de solicitantes, stock global y rol asignable; ejecutar suites completas `pytest` y `ng test` con Edge/ChromeHeadless, build de producción frontend y revisar `/openapi.json`. Ejecutar grep de credenciales local y confirmar que no se añadió dependencia.

**Hecho cuando:** ambas suites y build están verdes; OpenAPI y tests fijan denegaciones y contratos pertinentes; no hay credenciales/paquetes locales residuales ni regressions del flujo Clerk, tickets, inventario o despacho.

### T12 — Recorridos funcional y de humo con roles diferenciados (AC-2…AC-10, AC-14, AC-17)

- [x] En 4200, recorrer sesión Clerk con al menos un usuario de cada rol y comprobar navegación permitida/denegada, estado dedicado, intento directo API 403, límites institucionales, propiedad de tickets, creación por Solicitante y capacidades de Bodeguero/Administrador/Superadmin. Verificar escrituras reales y ausencia de cambios ante denegación. Reconstruir frontend (`docker compose -f docker-compose.yml build frontend`, luego `up -d frontend`) y repetir en 8080 un recorrido de humo con build nuevo; incluir ruta Angular directa y flujo básico.

**Hecho cuando:** evidencia separa 4200 funcional de 8080 humo, registra versión reconstruida, perfiles probados y respuestas/resultados observables sin incluir secretos.

### T13 — Registrar evidencia por AC y actualizar coherencia documental (AC-11…AC-17)

- [x] Solo tras completar verificaciones, registrar evidencia verificable para AC-1…AC-17 en `spec.md` sin alterar requisitos; actualizar `stack.md` si el patrón de autorización se convierte en norma, `MEMORY.md` y roadmap de acuerdo al estado real. Hacer grep de coherencia sobre `AGENTS.md`, `MEMORY.md` y `.agents/skills/` por rutas/afirmaciones obsoletas; corregir únicamente las referencias confirmadas. Incluir prueba de migración y OpenAPI en evidencia.

**Hecho cuando:** cada AC tiene evidencia concreta; `pytest`, `ng test`, `/openapi.json`, PostgreSQL migration test y recorridos 4200/8080 quedan documentados; documentación/grep son coherentes y roadmap solo pasa a cerrada cuando se cumplen AGENTS.md §8.5–§8.7.

---

## Cierre de feature (AC-17)

- [x] **C1 — Suites y build:** backend `pytest`, frontend `ng test --watch=false --browsers=ChromeHeadless` (Edge configurado) y build producción completan sin fallos.
  **Hecho cuando:** se adjuntan comandos y resultados finales. → `cd backend && .venv\Scripts\python.exe -m pytest` = **377 passed, 2 warnings**; `$env:CHROME_BIN=…msedge.exe; cd frontend && npx ng test --watch=false --browsers=ChromeHeadless` = **140 SUCCESS** (Edge 155); `ng build` OK (T11, 320.55 kB) reflejado en la imagen de producción reconstruida.
- [x] **C2 — Contrato API:** comprobar `/openapi.json`, seguridad bearer, rutas protegidas y respuestas 401/403 pertinentes.
  **Hecho cuando:** evidencia identifica las operaciones y esquemas revisados. → `/openapi.json` en vivo publica `HTTPBearer` (http/bearer) y cada operación de negocio exige bearer con 401 ("Credenciales ausentes o invalidas…") y 403 ("Identidad autenticada sin el rol requerido…"); `test_permisos_endpoints.py::test_openapi_*` fija el contrato.
- [x] **C3 — Migración PostgreSQL:** verificar instalación limpia y BD existente con segunda ejecución idempotente.
  **Hecho cuando:** usuarios/relaciones permanecen y columna está ausente en ambos escenarios. → En vivo sobre `compustock_db`/`apt_erp`: `usuario` sin `password` (`usuario_id, nombre, apellido, correo, departamento_id, rol_id`) con **12 usuarios/10 tickets** intactos; re-ejecución de `99_migracion_retiro_password.sql` con `ON_ERROR_STOP=1` → `NOTICE: column "password" … does not exist, skipping`, exit 0. Instalación limpia verificada en T8.
- [x] **C4 — Recorridos:** 4200 funcional con escrituras reales y 8080 tras build + `up -d` reconstruido.
  **Hecho cuando:** evidencia de ambos puertos y de perfiles/acciones queda registrada. → T12: 4200 funcional con 4 roles (Solicitante autoatribuido, 403/404, límite institucional del Admin, denegación sin escritura); 8080 humo sobre imagen `sha256:3862981…` (2026-10-14T16:02Z); T13 confirma ruta directa `/acceso-denegado` → 200.
- [x] **C5 — Coherencia y memoria:** grep §8.7; actualizar `MEMORY.md`, `stack.md` si procede y evidencia de spec; roadmap solo al cumplir todo lo anterior.
  **Hecho cuando:** no quedan referencias obsoletas y la documentación coincide con implementación verificada. → evidencia por AC en `spec.md`; `stack.md` §5 documenta el patrón de autorización; `MEMORY.md` actualizado a post-007; grep §8.7 corregido en `AGENTS.md` y `.agents/skills/`; `roadmap.md` 007 cerrada.

### Trazabilidad AC → tareas

| AC | Tareas |
|---|---|
| AC-1 | T1, T2, T9, T10, T11 |
| AC-2 | T9, T10, T12 |
| AC-3 | T10, T12 |
| AC-4 | T9, T10, T11 |
| AC-5 | T2, T10, T11 |
| AC-6 | T2, T4, T11, T12 |
| AC-7 | T2, T3, T4, T10, T11, T12 |
| AC-8 | T2, T3, T4, T5, T11, T12 |
| AC-9 | T1, T2, T3, T4, T11 |
| AC-10 | T2, T5, T11, T12 |
| AC-11 | T7, T13 |
| AC-12 | T6, T7, T11 |
| AC-13 | T8, T11, C3 |
| AC-14 | T6, T11, T12 |
| AC-15 | T1…T11 |
| AC-16 | T8, T11, C1, C3 |
| AC-17 | T12, T13, C1…C5 |

---

## Enmienda de autoatribución de tickets (22/Oct/2026)

> Cambio único transversal coordinado por `008/tasks.md` E22-1…E22-4, en este orden: backend → frontend → regresión conjunta → verificación/cierre. Las tareas aquí documentan AC-6 actualizado y AC-18…AC-20 de 007; no reejecutar ni solapar la secuencia común.

- [x] **E22-1 — Backend común: opcionalidad y autoría de sesión** (ejecución en `008/tasks.md` E22-1).
  - **Archivos:** schema/servicio/endpoint tickets y `test_tickets_alcance.py`, `test_tickets_institucional.py`, `test_modal_ticket.py`, `test_ticket_sede_011.py`, `test_transaccion_ticket.py` según el inventario por grep.
  - Rojo: reemplazar prueba de `usuario_id` obligatorio; actualizar creación para Administrador/Solicitante/Bodeguero y solicitante ajeno; campo ausente, propio, ajeno e inexistente no cambia autor. La identidad de sesión gobierna autor/institución. Sede departamental faltante → 409 sin datos; producto ajeno conserva 404 sin parcial. No tocar casos de despacho.
  - **AC:** AC-6, AC-18, AC-20.
  - **Hecho cuando:** HTTP y OpenAPI confirman opcionalidad/ignorado sin 422/403/404 por usuario; autoría e institución de sesión son observables; matriz y Superadmin 403 idénticos.
  - **Comando:** `backend\.venv\Scripts\python.exe -m pytest backend\tests\api\test_tickets_alcance.py backend\tests\api\test_tickets_institucional.py backend\tests\api\test_modal_ticket.py backend\tests\api\test_ticket_sede_011.py backend\tests\api\test_transaccion_ticket.py -q`.

- [x] **E22-2 — Frontend común: identidad visible sin selección** (ejecución en `008/tasks.md` E22-2).
  - **Archivos:** tickets componente/template/spec e interface compartida.
  - **AC:** AC-19.
  - **Hecho cuando:** no existe control `usuario_id` ni `<select>`; se ve nombre/apellido/correo de `AutenticacionService.identidad()` sin consulta nueva ni departamento; POST omite el campo; catálogo `solicitantes` permanece para listados/detalle.
  - **Comando:** `$env:CHROME_BIN = "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"; cd frontend; npx ng test --watch=false --browsers=ChromeHeadless` (nunca `npm test`).

- [x] **E22-3 — Regresión de roles, catálogo y payloads** (ejecución en `008/tasks.md` E22-3).
  - **Archivos:** tests backend/frontend de tickets afectados.
  - Inventario del grep verificado; tests sustituidos: `test_roles_autorizados_atienden_la_identidad_de_sesion` (parametrizado por rol y por `usuario_id` omitido/propio/ajeno/inexistente), `test_administrador_crea_para_solicitante_propio_201`, `test_solicitante_crea_y_se_atribuye_su_identidad`, `test_administrador_ignora_solicitante_de_otra_institucion_y_atribuye_a_sesion`, `test_departamento_sin_sede_ignora_usuario_sede_id_y_responde_409` y `test_ticket_guarda_la_sede_del_departamento_no_la_del_usuario`; frontend: `formulario.controls.usuario_id.setValue(5)`, aserción de campo en body y pruebas de selector retiradas/reemplazadas. Conservar `test_crear_ticket_con_producto_ajeno_404_sin_parcial`, `test_crear_ticket_puebla_institucion_en_ticket_y_detalle`, pruebas del catálogo y payloads `TicketDespacho.usuario_id`.
  - **AC:** AC-6, AC-18…AC-20.
  - **Hecho cuando:** ninguna evidencia de rol atribuye alta a un usuario seleccionado y continúan verdes permisos/matriz, propiedad, catálogo de lectura, productos ajenos, sedes y despacho.
  - **Comandos:** `backend\.venv\Scripts\python.exe -m pytest`; `$env:CHROME_BIN = "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"; cd frontend; npx ng test --watch=false --browsers=ChromeHeadless`.

- [x] **E22-4 — Verificación y evidencia coordinada** (ejecución en `008/tasks.md` E22-4).
  - **AC:** AC-6, AC-18…AC-20.
  - **Hecho cuando:** evidencia actualizada bajo AC de las tres specs, suites verdes, recorrido 4200 y humo 8080 tras rebuild frontend, `/openapi.json` revisado, `MEMORY.md` actualizado, grep de coherencia y roadmap solo si corresponde tras verificación; el estado histórico Cerrada de 007 no se altera automáticamente.
  - **Comandos:** `backend\.venv\Scripts\python.exe -m pytest`; `CHROME_BIN` a Edge + `npx ng test --watch=false --browsers=ChromeHeadless`; si se valida frontend, `docker compose -f docker-compose.yml build frontend` y `docker compose -f docker-compose.yml up -d frontend`.

### Cierre de enmienda

- [x] **E22-C1 — Suites, OpenAPI y dos puertos.** **AC:** AC-6, AC-18…AC-20. **Hecho cuando:** pytest SQLite/gated requerido y ng test pasan, OpenAPI refleja `usuario_id` opcional, 4200 prueba creación real y 8080 tras rebuild prueba humo de la UI; sin `npm test`.
- [x] **E22-C2 — Evidencia y coherencia.** **AC:** AC-18…AC-20. **Hecho cuando:** evidencia observada está en las tres specs; `MEMORY.md` concisa; grep `AGENTS.md`/`MEMORY.md`/`.agents/skills/` realizado y roadmap no se cambia sin completar gates.

### Matriz de trazabilidad de enmienda AC ↔ tareas

| AC | Tareas |
|---|---|
| AC-6 actualizado | E22-1, E22-3, E22-4, E22-C1 |
| AC-18 | E22-1, E22-3, E22-4, E22-C1, E22-C2 |
| AC-19 | E22-2, E22-3, E22-4, E22-C1, E22-C2 |
| AC-20 | E22-1, E22-3, E22-4, E22-C1, E22-C2 |

---

## Enmienda de alta reservada al Solicitante (26/Nov/2026)

> Tareas de la enmienda aprobada en `spec.md` (D-11…D-18, AC-21…AC-34). Nomenclatura
> `E26N` = enmienda del 26/Nov, para no confundirla con la Feature 026. Orden de dependencia:
> harness → matriz/contrato → sesión e institución → transcripciones → suites → frontend →
> documentación → cierre. No existe feature 028.

- [x] **E26N-1 — Harness de identidad mutable y cliente Solicitante.**
  - **Archivos:** `backend/tests/conftest.py`; ajustes mínimos en `_soporte_sede_011.py` solo si
    se reutiliza su patrón.
  - **Pruebas primero:** un test de humo del harness (primer caso de
    `test_alta_solo_solicitante_007.py` o un archivo hermano) que cree con
    `actuar_como("Solicitante")` y luego lea/apruebe con `actuar_como("Administrador")` usando
    el mismo `cliente`.
  - `_cliente_de_prueba` recibe `identidad_actual = {"actual": ...}` y overridea
    `get_current_user` con `lambda: identidad_actual["actual"]`; guarda y **restaura** los
    overrides que instala (no `clear()`). `cliente` conserva su firma y su valor por defecto
    Administrador; `cliente_sin_excepcion` comparte el contenedor. Fixture `actuar_como(rol)` y
    conveniencia `cliente_solicitante`.
  - `identidad_persistida(datos_base, rol)` garantiza de forma idempotente: Administrador = Ana;
    Bodeguero y Solicitante persistidos en `datos_base["departamento_id"]`; reutiliza el rol
    Solicitante si `dos_instituciones` ya lo creó. La sede **no** se autoasigna: la resuelve
    cada suite con `asegurar_sede_de_departamento`.
  - **AC:** habilita AC-21…AC-33 (sin AC propio).
  - **Hecho cuando:** un mismo test alterna Solicitante → Administrador/Bodeguero sin recrear
    el cliente ni pisar overrides; la suite existente sigue verde sin cambiar sus expectativas;
    no hay usuario/rol nuevo en `datos_base` para todas las suites.
  - **Comando:** `cd backend && .venv\Scripts\python.exe -m pytest -q`.

- [x] **E26N-2 — Matriz, contrato y docstring del alta (AC-21…AC-25, AC-28, AC-29).**
  - **Archivos:** `backend/app/core/permisos.py`, `backend/app/api/v1/endpoints/tickets.py`,
    `backend/app/services/ticket_service.py`, `backend/tests/funcional/integracion/test_alta_solo_solicitante_007.py` (nuevo).
  - **Rojo:** pruebas de AC-21 (201 Solicitante con autoría/institución/sede/`Pendiente`/
    historial; `usuario_id` ignorado; 422/404/409), AC-22/AC-23 (403 Admin/Bodeguero con
    payload válido y cero filas en ticket/detalle/historial), AC-24 (payload JSON parseable
    inválido → 403; Solicitante → 422), AC-25 (Superadmin 403), AC-28 (capacidad apagada y
    rehabilitada).
  - **Verde:** fila `("POST", "/api/v1/tickets/")` a `frozenset({_SOLICITANTE})`; retirar
    `_ESCRITURA_TICKETS`; actualizar la descripción del endpoint (solo descripción) y el
    docstring de `crear_ticket`. Sin comprobación de rol en el servicio, sin 409 en
    `responses`, sin cambio de `response_model`/201/dependencias. Para AC-28, reutilizar el
    patrón `_sembrar_contexto_capacidades` de `test_ciclo_vida_confirmacion_013.py` y usar su
    correo de contexto en la identidad del Solicitante; si se comparte, moverlo a
    `_soporte_ciclo_vida_013.py`.
  - **AC:** AC-21, AC-22, AC-23, AC-24, AC-25, AC-28, AC-29.
  - **Hecho cuando:** las pruebas nuevas pasan; la matriz sigue con 75 operaciones; el
    decorador conserva 201/401/403/404/422 y el 409 solo en la descripción; ningún otro rol
    crea tickets.
  - **Comando:** `cd backend && .venv\Scripts\python.exe -m pytest tests/funcional/integracion/test_alta_solo_solicitante_007.py -q`.

- [x] **E26N-3 — Sesión e institución inactiva (AC-26, AC-27).**
  - **Archivos:** `backend/tests/no_funcional/seguridad/test_institucion_inactiva_012.py` (dos
    casos nuevos al final).
  - **Pruebas primero:** 401 sin `Authorization` y con Bearer inválido/expirado; con institución
    inactiva (`_preparar(activo=False)`), Administrador y Bodeguero → 403 por matriz, Solicitante
    → 401 del contexto de tenant; sin filas. Usar `TestClient(app)` real con overrides de
    `get_db`/`get_current_user`; la identidad del Solicitante usa el correo mapeado en
    `_preparar` (`u.inst01@compustock.cl`). No usar el `cliente` que inyecta identidad para el
    401.
  - **AC:** AC-26, AC-27.
  - **Hecho cuando:** ambos códigos se observan con la app real y el endpoint de alta; no se
    reordena ninguna dependencia ni se cambia la autenticación.
  - **Comando:** `cd backend && .venv\Scripts\python.exe -m pytest tests/no_funcional/seguridad -q`.

- [x] **E26N-4 — Seis transcripciones de la matriz y correlación (AC-29, AC-33).**
  - **Archivos:** `test_permisos.py`, `test_permisos_008.py`, `test_permisos_010.py`,
    `test_permisos_012.py`, `test_permisos_endpoints.py`,
    `test_ciclo_vida_autorizacion_013.py`, `test_correlacion_024.py`.
  - Añadir la restricción documentada `("POST", "/api/v1/tickets/") -> {"Solicitante"}` con el
    patrón de `RESTRINGIDAS_013`; en `test_permisos_endpoints.py` actualizar `MATRIZ_D3` (los
    casos permitidos/denegados se regeneran) y en `test_permisos_008.py` documentar la excepción
    a `OPERACIONES_AJUSTADAS`, ajustar `CASOS_AJUSTADOS` (Admin/Bodeguero 403, Solicitante 200)
    y excluir el alta de `test_administrador_conserva_las_escrituras_institucionales`. En
    `test_correlacion_024.py`, esperar 403 y conservar las aserciones del log.
  - **AC:** AC-29, AC-33.
  - **Hecho cuando:** las seis transcripciones reflejan el alta solo para Solicitante sin
    borrar operaciones ni rebajar conteos; `test_permisos_008` conserva las demás operaciones
    ajustadas; la suite de permisos y correlación pasa.
  - **Comando:** `cd backend && .venv\Scripts\python.exe -m pytest tests/no_funcional/seguridad tests/funcional/integracion/test_ciclo_vida_autorizacion_013.py -q`.

- [x] **E26N-5 — Suites de altas vivas con cliente Solicitante (AC-21, AC-30, AC-33).**
  - **Archivos:** `humo/test_smoke.py`, `e2e/test_transaccion_ticket.py`,
    `integracion/test_modal_ticket.py`, `integracion/test_tablero_kanban.py`,
    `e2e/test_despacho_transaccional.py`, `integracion/test_ciclo_vida_alta_inicial_013.py`,
    `integracion/test_ciclo_vida_historial_013.py`,
    `e2e/test_flujo_aprobacion_entrega_013.py`, `integracion/test_ticket_proceso_013.py`,
    `integracion/test_ticket_sede_011.py`, `integracion/test_historial_movimientos.py`,
    `integracion/test_validacion_entradas_027.py`, `integracion/test_tickets_alcance.py`,
    `integracion/test_tickets_institucional.py`.
  - Cambiar solo las altas a `actuar_como("Solicitante")`/`cliente_solicitante`; conservar las
    operaciones con Administrador/Bodeguero (aprobación, despacho, rechazo, `PATCH`) y las
    aserciones de propiedad/ámbito. Añadir `asegurar_sede_de_departamento` donde falte.
  - **AC:** AC-21, AC-30, AC-33.
  - **Hecho cuando:** las 14 suites pasan sin que ninguna alta use Administrador/Bodeguero; la
    cobertura de autoatribución queda en el Solicitante; no se borran casos de 404/409/422 ni de
    propiedad.
  - **Comando:** `cd backend && .venv\Scripts\python.exe -m pytest tests/funcional -q`.

- [x] **E26N-6 — Fixtures históricos de autoría Admin/Bodeguero (AC-31, AC-33).**
  - **Archivos:** `test_ciclo_vida_confirmacion_013.py` (referencia), suites que necesiten un
    ticket histórico; `test_alta_solo_solicitante_007.py` para AC-31.
  - Sembrar por ORM (`Ticket`, `DetalleTicket`, `HistorialTransicionTicket`) los tickets con
    autor Administrador/Bodeguero que prueban AC-31/AC-43; no crearlos con el alta del
    Solicitante ni reasignar autores.
  - **AC:** AC-31, AC-33.
  - **Hecho cuando:** los escenarios históricos conservan su autor y ciclo de vida; ningún
    fixture se convirtió en alta de Solicitante; cobertura 021 y Compras no se tocaron.
  - **Comando:** `cd backend && .venv\Scripts\python.exe -m pytest tests/funcional/integracion/test_ciclo_vida_confirmacion_013.py tests/funcional/integracion/test_alta_solo_solicitante_007.py -q`.

- [x] **E26N-7 — Frontend: espejo y comentarios (AC-32, AC-34).**
  - **Archivos:** `frontend/src/app/core/auth/roles.ts`, `roles.spec.ts`,
    `frontend/src/app/features/tickets/tickets.component.ts`, `tickets.component.spec.ts`.
  - Solo comentarios y títulos: dejar de decir «demo/presentación» o «la API sigue admitiendo a
    los tres roles». **No** añadir guarda de apertura, no tocar template ni servicio.
  - **AC:** AC-32, AC-34.
  - **Hecho cuando:** el botón sigue visible solo al Solicitante, oculto a Admin/Bodeguero; el
    modal y el body sin `usuario_id` no cambian; `ng test` verde.
  - **Comando:** `$env:CHROME_BIN = "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"; cd frontend; npx ng test --watch=false --browsers=ChromeHeadless`.

- [x] **E26N-8 — Documentación y coherencia (AC-34).**
  - **Archivos:** `docs/spec/features/012-gestion-administrativa/diseno-tecnico.md`,
    `docs/spec/roadmap.md`, `MEMORY.md`; nota de la 003 ya presente.
  - Anotar/superar la transcripción de la 012; registrar la enmienda en la fila/estado de la 007
    sin anunciar la 028; sustituir en `MEMORY.md` la nota de demo y la mención «028–029».
  - **AC:** AC-34.
  - **Hecho cuando:** grep en `docs/`, `backend/` y `frontend/` sin afirmaciones vigentes de que
    el alta admite tres roles o que la restricción es solo presentación; no hay feature 028.
  - **Comando:** `rg -n "sigue admitiendo|tres roles|solo presentación|demo 25/Nov|028" docs backend frontend`.

- [x] **E26N-9 — Cierre: suites, contrato y dos puertos (AC-21…AC-34).**
  - **Hecho cuando:** `pytest` y `ng test` verdes; `/openapi.json` publica 75 operaciones v1/77
    totales, la descripción del alta nombra al Solicitante y declara 201/401/403/404/422 (409
    solo en descripción); 4200 con Solicitante creando y Admin/Bodeguero recibiendo 403 sin
    perder tablero/detalle; 8080 reconstruido (`docker compose -f docker-compose.yml build frontend`
    + `up -d frontend`) con humo de la vista; evidencia AC-21…AC-34 registrada sin inventar
    observaciones; grep de coherencia ejecutado.
  - **AC:** AC-21…AC-34.
  - **Comando:** `cd backend && .venv\Scripts\python.exe -m pytest`; frontend con `CHROME_BIN` a
    Edge y `npx ng test --watch=false --browsers=ChromeHeadless`; nunca `npm test`.
  - **Corrección post-validación (26/Nov/2026, tras veredicto CAMBIOS NECESARIOS):**
    (a) comentario de `backend/app/core/permisos.py` alineado con D-13/AC-24 —403 de matriz con
    JSON **parseable** y posible 422 de JSON malformado antes de las dependencias—; la fila y el
    comportamiento no cambian. (b) La imagen anterior era del **25/Nov 18:02 -03**, previa a los
    archivos del 26/Nov 03:57: se reconstruyó **sin caché** (`build --no-cache frontend` +
    `up -d --force-recreate frontend`); imagen nueva **2026-11-26T17:43:22Z = 14:43 -03**,
    contenedor `healthy`, bundle **`main-GULMVWMA.js`** (mismo hash: el delta de UI eran solo
    comentarios) y humo 8080: Admin/Bodeguero sin «+ Crear pedido» y POST real **403** con tablero
    y detalle operativos; Solicitante con botón, modal «Solicitante (sesión)» sin `usuario_id` y
    POST **201** (#12: autor 11/Paula Rojas, `Pendiente`, sede 2, 1 detalle y 1 historial).
    (c) Suites de la corrección: focal `test_alta_solo_solicitante_007.py` **41 passed**,
    `tests/no_funcional/seguridad` **463 passed** y `ng test` **639 SUCCESS**.

### Trazabilidad de la enmienda AC ↔ tareas

| AC | Tareas |
|---|---|
| AC-21 | E26N-1, E26N-2, E26N-5, E26N-9 |
| AC-22 | E26N-1, E26N-2, E26N-9 |
| AC-23 | E26N-1, E26N-2, E26N-9 |
| AC-24 | E26N-2, E26N-9 |
| AC-25 | E26N-2, E26N-9 |
| AC-26 | E26N-3, E26N-9 |
| AC-27 | E26N-3, E26N-9 |
| AC-28 | E26N-2, E26N-9 |
| AC-29 | E26N-2, E26N-4, E26N-9 |
| AC-30 | E26N-5, E26N-9 |
| AC-31 | E26N-2, E26N-6, E26N-9 |
| AC-32 | E26N-7, E26N-9 |
| AC-33 | E26N-1, E26N-4, E26N-5, E26N-6, E26N-9 |
| AC-34 | E26N-7, E26N-8, E26N-9 |

---

## Enmienda de lectura por sede y departamento (03/Dic/2026)

> Tareas de la enmienda **aprobada** en `spec.md` (D-19…D-31, AC-35…AC-53). Nomenclatura
> `E03D` = enmienda del 03/Dic, para no confundirla con la Feature 003. Es backend-only:
> sin DDL, matriz, número de OpenAPI, DTO, semilla, modelo ni frontend de producción. Cada
> tarea es una sesión de `@implementer`; no se marca hasta cumplir `Hecho cuando:`.

- [x] **E03D-1 — Fixtures de dos sedes/dos departamentos y pruebas rojas de ambos alcances**

- **Depende de:** spec aprobada (03/Dic/2026).
- **Alcance:** en `test_tickets_alcance.py`, ampliar `ambito_tickets` con una **segunda sede de
  `INST-001`** para AC-36/37/38 y un **segundo departamento de `INST-001`** para AC-44; añadir
  casos rojos de Bodeguero (sede propia/otra/nula, sin sede, institución no resoluble,
  detalle/historial/rechazo) y de Solicitante (departamento propio/otro/institución, colega en
  detalle/historial, escritura de colega 404 sin mutar, sin departamento 403 en
  lista/badge/catálogo/detalle/historial/escrituras, catálogo de departamento). Ajustar
  `test_bodeguero_lista_solo_su_institucion` para pasar `sede_id` o sustituirlo por AC-35.
  Añadir los casos rojos de badge en `test_acciones_pendientes_016.py`, de orden del retiro en
  `test_retiro_sede_013.py` y de catálogo en `test_modal_ticket.py`/`test_tickets_institucional.py`.
  No tocar producción.
- **AC:** AC-35…AC-53 (fase roja).
- **Hecho cuando:** los casos nuevos fallan por la razón esperada, el diff es solo de tests y
  cada caso tiene su AC; se registra la línea base de la suite.
- **Evidencia:** línea base focal medida el 03/Dic/2026 antes de esta tarea (cinco archivos):
  **107 passed**; la suite completa de referencia del 02/Dic era **2575 passed / 145 skipped**.
  Fase roja ejecutada el 03/Dic/2026 con `pytest -q` sobre los cinco archivos: **17 failed /
  124 passed**. Los 17 rojos fallan por comportamiento ausente (ninguno por import, sintaxis o
  fixture): AC-35 (`test_bodeguero_lista_solo_los_tickets_de_su_sede_ac_35`,
  `..._excluye_tickets_con_sede_nula_...`, `..._estado_no_amplia_el_alcance_...`,
  `test_bodeguero_sin_sede_lista_vacia_sin_fallback_ac_35_ac_39`), AC-36
  (`test_bodeguero_detalle_de_otra_sede_404_ac_36`), AC-37
  (`test_bodeguero_historial_de_otra_sede_404_ac_37`), AC-38
  (`test_bodeguero_rechazo_de_otra_sede_404_sin_mutar_ac_38`), AC-39
  (`test_bodeguero_sin_sede_detalle_historial_rechazo_404_ac_39`), AC-44
  (`test_solicitante_lista_todos_los_tickets_de_su_departamento_ac_44` y
  `..._excluye_otros_departamentos_e_instituciones_ac_44`), AC-45
  (`test_solicitante_detalle_de_su_departamento_200_ac_45`), AC-46
  (`test_solicitante_historial_de_su_departamento_200_ac_46`), AC-48
  (`test_catalogo_solicitante_incluye_su_departamento_ac_48` en `test_tickets_alcance.py`,
  `test_modal_ticket.py` y `test_tickets_institucional.py`) y AC-50
  (`test_solicitante_sin_departamento_403_en_lectura_ac_50` y
  `..._403_en_escrituras_sin_mutar_ac_50`). Los casos de badge 016 (`AC-41/AC-49`), de orden
  del retiro 013 (`AC-39`) y de institución no resoluble, sede propia 200, 404 de otra
  institución y escrituras del dueño/colega son regresiones verdes: el comportamiento ya
  existía y protegen la implementación de E03D-2…E03D-4. `ticket_despacho_ajeno` recibió
  `sede_id` igual a la del Bodeguero para que el 404 de AC-51 se acredite por institución y no
  por la futura precondición de sede del retiro. `git diff --stat`: solo los cinco archivos de
  tests indicados; sin cambios de producción. La regresión de todo
  `tests/funcional/integracion` deja **17 failed / 1424 passed / 5 skipped**: únicamente los 17
  rojos previstos, sin romper ningún caso existente.

- [x] **E03D-2 — Helpers de colección: sede del Bodeguero, departamento y catálogo del Solicitante**

- **Depende de:** E03D-1.
- **Alcance:** `_acotar_consulta_tickets` con `Ticket.sede_id == usuario.sede_id` para Bodeguero
  (sin sede → conjunto vacío, nunca `IS NULL`) y join al autor +
  `Usuario.departamento_id == identidad.usuario.departamento_id` para Solicitante;
  `_acotar_consulta_solicitantes` por departamento para Solicitante, incluyendo todos los roles;
  `_institucion_para_acciones` conserva el 403 sin departamento. Sin cambios para Administrador
  ni Superadmin.
- **AC:** AC-35, AC-41, AC-44, AC-48, AC-49, AC-50.
- **Hecho cuando:** listado, badge y catálogo focales pasan; Bodeguero sin sede devuelve `[]`/0
  con institución resoluble; Solicitante sin departamento recibe 403, no 200 vacío; no se usa
  `== None` ni `None == None`.
- **Evidencia:** implementado en `backend/app/services/ticket_service.py`:
  `_acotar_consulta_tickets` filtra al Bodeguero por
  `Ticket.sede_id == identidad.usuario.sede_id` (con `institucion_id` resuelto antes,
  para conservar el 403 sin institución) y al Solicitante por join al autor
  (`Ticket.usuario_id == Usuario.usuario_id`) + `Usuario.departamento_id`; sin
  sede/departamento devuelve un predicado imposible (`false`), nunca `IS NULL`.
  `_acotar_consulta_solicitantes` devuelve al Solicitante todos los usuarios de su
  departamento (cualquier rol) con la misma guardia; Administrador y Bodeguero
  conservan su catálogo institucional. `_institucion_para_acciones` y
  `_institucion_efectiva` no cambian y siguen produciendo el 403 del Solicitante sin
  departamento. Revisión de SQL compilado (PostgreSQL): Bodeguero con sede →
  `JOIN usuario/departamento … AND ticket.sede_id = 2`; Bodeguero sin sede y
  Solicitante sin departamento → `WHERE false`; Solicitante con departamento →
  `JOIN usuario … WHERE usuario.departamento_id = 1`; catálogo análogo; sin
  `IS NULL`/`= NULL`/`IS NOT NULL` en ningún caso. `pytest` focal (cuatro archivos):
  **10 failed / 126 passed** — verdes los 15 casos nominales de E03D-2: AC-35 (4),
  AC-41 (3), AC-44 (2), AC-48 (4), AC-49 (2) y la parte de lista/badge/catálogo de
  AC-50; siguen rojos los 8 casos
  de detalle/historial/rechazo/escrituras de E03D-3/E03D-4 (AC-36, AC-37, AC-38,
  AC-39, AC-45, AC-46 y los dos de AC-50) y los 2 históricos de «solo sus
  tickets»/«solo su identidad», cuya reescritura a departamento pertenece a E03D-6.
  Suite completa: **10 failed / 2599 passed / 145 skipped**, exactamente esos 10
  rojos, sin regresiones. Ajuste de fixtures exigido por el fail-closed, sin cambiar
  aserciones: `test_retiro_revierte_todo_si_el_commit_falla` y
  `test_bodeguero_y_superadmin_no_pueden_editar_ac_16[Bodeguero]` pasan `sede_id` al
  cliente de lectura posterior. Sin cambios de matriz (77), DTO, OpenAPI, DDL ni
  frontend.

- [x] **E03D-3 — Helper de ticket con modo lectura/escritura, sede/departamento y 403 antes de mutar**

- **Depende de:** E03D-2.
- **Alcance:** `_verificar_alcance_de_ticket` con `modo` explícito `lectura|escritura` y default
  `escritura`; detalle/historial pasan lectura; editar/anular/confirmar usan escritura. Bodeguero:
  otra sede o `sede_id` nulo → 404; institución no resoluble con sede → 403. Solicitante: lectura
  por departamento actual del autor (colega → 200; otro departamento/institución → 404);
  escritura por dueño (colega → 404 sin mutar); sin departamento → 403 antes de propiedad,
  estado o mutación. Un id inexistente conserva 404 porque la carga precede al helper.
  `_respuesta_ticket_con_proceso` y `confirmar_entrega` conservan/adelantan el 403 sin dejar
  commit seguido de 403. El retiro comprueba la sede localmente antes del helper y conserva
  sus 409/404 en el orden de la 013.
- **AC:** AC-36, AC-37, AC-38, AC-39, AC-45, AC-46, AC-47, AC-50, AC-51.
- **Hecho cuando:** detalle/historial/rechazo/escrituras focales pasan; el retiro sin sede sigue
  en 409 y el de otra sede en 404; un id inexistente sigue 404; no hay mutación en 403/404.
- **Evidencia:** implementado solo en `backend/app/services/ticket_service.py`.
  `_verificar_alcance_de_ticket` recibe `modo` (`lectura|escritura`, default `escritura`) y
  resuelve la institución del Solicitante con `alcance_institucional` antes de propiedad/estado
  (403 de D-31 con el mismo detalle de lista/badge/catálogo); en lectura compara
  `Usuario.departamento_id` del autor por `ticket.usuario_id` (autor inexistente/sin
  departamento u otro departamento → 404; colega → 200) y en escritura exige
  `ticket.usuario_id == identidad.usuario.usuario_id` (colega → 404). Bodeguero: sin
  `usuario.sede_id` → 404, institución no resoluble con sede → 403, ticket de otra institución →
  404 y `ticket.sede_id` nulo o distinto → 404. Administrador/Superadmin conservan su rama.
  `obtener_ticket_detalle` y `obtener_historial_ticket` pasan `modo="lectura"`; el resto usa el
  default. En `registrar_retiro_ticket` las comprobaciones locales de sede (nula → 409, otra →
  404) se movieron antes del helper para no alterar el orden 013. `pytest -q` focal de
  `test_tickets_alcance.py`, `test_retiro_sede_013.py`, `test_ciclo_vida_edicion_013.py` y
  `test_ciclo_vida_confirmacion_013.py`: **2 failed / 95 passed**, exactamente los dos
  históricos de E03D-6 (`test_solicitante_lista_solo_sus_tickets` y
  `test_catalogo_solicitante_solo_su_identidad`); los 8 rojos de detalle/historial/rechazo/sin
  sede/sin departamento/escrituras quedaron verdes, el retiro conserva 409/404 y el id
  inexistente 404. Suite completa: **6 failed / 2603 passed / 145 skipped**; además de los dos
  históricos, cuatro casos quedan para el ajuste de expectativas de E03D-6 porque sus fixtures
  usan Bodeguero sin `usuario.sede_id` o un «ajeno» del mismo departamento:
  `test_alta_solo_solicitante_007.py::test_ticket_historico_de_autor_bodeguero_conserva_su_autoria_ac_31`,
  `test_ciclo_vida_autorizacion_013.py::test_solicitante_lee_su_detalle_y_no_el_ajeno_ac_19`,
  `test_ciclo_vida_autorizacion_013.py::test_administrador_y_bodeguero_leen_el_detalle_de_su_institucion_ac_19[bodeguero]`
  y `test_ciclo_vida_historial_013.py::test_anulacion_y_rechazo_suman_exactamente_una_fila_ac_9[rechazo]`.
  Sin cambios de DTO, matriz, OpenAPI, DDL, frontend ni descripciones. `ng test` (Edge headless):
  **951 SUCCESS**, sin cambios de producción en el frontend.

- [x] **E03D-4 — Rechazo, retiro y badge 016: integración de regresiones**

- **Depende de:** E03D-3.
- **Alcance:** `_cambiar_a_anulado` aplica la sede del Bodeguero antes de estado/motivo (otra
  sede o nula → 404 sin mutar); `registrar_retiro_ticket` conserva el 409/404 de la 013 con
  las comprobaciones locales de sede antes del helper; `contar_acciones_pendientes` y
  `_calcular_accion_pendiente` siguen contando solo al Solicitante dueño y sin departamento
  responden 403. No cambiar la matriz.
- **AC:** AC-38, AC-39, AC-49.
- **Hecho cuando:** los cuatro casos de `test_retiro_sede_013.py` siguen verdes; el rechazo de
  otra sede/nula no muta; el badge del Solicitante no cuenta colegas; sin departamento → 403.
- **Evidencia:** **sin cambios de producción**: E03D-3 ya dejó cubierto el alcance y esta tarea
  solo acredita la regresión. `pytest -q` focal de `test_retiro_sede_013.py`,
  `test_acciones_pendientes_016.py` y `test_ciclo_vida_historial_013.py`: **1 failed / 40
  passed**; el único rojo es el histórico de E03D-6
  `test_anulacion_y_rechazo_suman_exactamente_una_fila_ac_9[rechazo]` (fixture con Bodeguero
  sin `usuario.sede_id` en `datos_013`). Verdes los cinco casos de
  `test_retiro_sede_013.py` (propia → 200, otra sede → 404 idéntico, sin sede del actor → 409
  antes del ticket, ticket sin sede → 409, actor sin sede antes que el ticket ajeno → 409),
  los 26 del badge 016 (incluidos `test_badge_solicitante_solo_sus_confirmaciones_ac_49`,
  `test_solicitante_no_dueno_no_cuenta`,
  `test_bodeguero_no_cuenta_el_pedido_de_otra_sede`,
  `test_bodeguero_no_cuenta_un_ticket_sin_sede_ac_41`,
  `test_bodeguero_sin_sede_no_cuenta_con_institucion_resoluble_ac_41`,
  `test_solicitante_sin_departamento_403_en_badge_ac_49` y la matriz en **77**) y el resto
  del historial. Acreditación puntual del rechazo AC-38/AC-39 en `test_tickets_alcance.py`
  (6 passed): `test_bodeguero_rechazo_de_su_sede_en_revision_200_ac_38`,
  `test_bodeguero_rechazo_de_otra_sede_404_sin_mutar_ac_38` (otra sede, `EnCurso` de otra
  sede y `sede_id` nulo → 404 sin estado, historial ni avisos),
  `test_bodeguero_sin_sede_detalle_historial_rechazo_404_ac_39`,
  `test_bodeguero_sin_sede_retiro_conserva_409_y_otra_sede_404_ac_39`, más el badge AC-49
  (dueño 1, colega no suma) y el 403 sin departamento. `_cambiar_a_anulado` mantiene
  `_verificar_alcance_de_ticket` justo después de cargar y antes de resolver estados/motivo;
  `registrar_retiro_ticket` conserva las comprobaciones locales de sede antes del helper; la
  matriz pura del badge sigue exigiendo `ticket.usuario_id == identidad.usuario.usuario_id`.
  Suite completa: **6 failed / 2603 passed / 145 skipped**, los mismos 6 rojos conocidos (2
  históricos y 4 fixtures de E03D-6), sin rojos nuevos ni cambios de matriz, DTO, OpenAPI,
  DDL, frontend ni descripciones. `ng test` (Edge headless): **951 SUCCESS**, sin cambios de
  frontend.

- [x] **E03D-5 — Descripciones OpenAPI, docstrings y contrato sin cambios**

- **Depende de:** E03D-2 y E03D-3.
- **Alcance:** actualizar solo descripciones de `GET /tickets/`, `GET /tickets/{id}`,
  `GET /tickets/{id}/historial`, `GET /tickets/catalogos`, `POST /tickets/{id}/rechazo` y
  `GET /tickets/acciones-pendientes`; actualizar docstrings de `_acotar_consulta_tickets`,
  `_verificar_alcance_de_ticket`, `listar_tickets`, `contar_acciones_pendientes` y
  `obtener_ticket_detalle` (y `_acotar_consulta_solicitantes` si conserva la semántica vieja).
  Sin rutas, parámetros, DTO, códigos ni operaciones nuevas.
- **AC:** AC-42, AC-52.
- **Hecho cuando:** OpenAPI sigue en 77/79; las descripciones reflejan sede/departamento/dueño;
  no hay diff de DTO/matriz; `test_permisos_endpoints.py` y el contrato pasan.
- **Evidencia:** `/openapi.json` cargado desde `app.openapi()`: **67 paths / 79
  operaciones / 77 v1**, delta 0; sin rutas, parámetros, `response_model`, DTO ni códigos
  nuevos (el diff de `tickets.py` solo toca cadenas `description`). Descripciones
  actualizadas: `GET /tickets/` (Bodeguero solo su sede, Administrador su institución,
  Solicitante su departamento, sin sede/departamento fail-closed y 403 de D-31),
  `GET /tickets/{id}` y `/{id}/historial` (lectura por sede/departamento, 404 de
  ocultamiento y escrituras del Solicitante solo del dueño), `GET /tickets/catalogos`
  (`solicitantes` del Solicitante por departamento; institucional para
  Administrador/Bodeguero), `POST /tickets/{id}/rechazo` (Bodeguero de la sede; otra,
  nula o sin sede → 404 sin mutar) y `GET /tickets/acciones-pendientes` (badge del
  Bodeguero por sede y del Solicitante solo sus confirmaciones; sin departamento 403).
  Docstrings en `ticket_service.py`: `_acotar_consulta_tickets`,
  `_acotar_consulta_solicitantes`, `listar_tickets`, `contar_acciones_pendientes` y
  `obtener_ticket_detalle`; `_verificar_alcance_de_ticket` y `registrar_retiro_ticket`
  ya estaban alineados por E03D-2/E03D-3 y se conservan. `pytest -q
  tests/no_funcional/seguridad` (incluye `test_permisos_endpoints.py`, que vive en esa
  carpeta, no en `tests/funcional/integracion/`): **555 passed**, idéntico a la línea
  base previa. Suite completa: **6 failed / 2603 passed / 145 skipped**, los mismos 6
  rojos conocidos de E03D-6. Sin cambios de tests, frontend, DDL ni semilla.

- [x] **E03D-6 — Regresión backend amplia y ajuste de expectativas históricas**

- **Depende de:** E03D-5.
- **Alcance:** ejecutar la suite completa; ajustar `test_solicitante_lista_solo_sus_tickets` y
  `test_catalogo_solicitante_solo_su_identidad` a departamento; reescribir
  `test_ciclo_vida_autorizacion_013.py::test_solicitante_lee_su_detalle_y_no_el_ajeno_ac_19`
  para que el «ajeno» sea de otro departamento y el colega del mismo sea 200; conservar
  `test_acciones_pendientes_016.py::test_solicitante_no_dueno_no_cuenta`, las escrituras de
  no-dueño en 404, la matriz 77/79 y los casos de 013/016/018. No borrar cobertura.
- **AC:** AC-35…AC-52.
- **Hecho cuando:** `pytest` completo verde; no quedan tests que afirmen «solo sus tickets» o
  «solo su identidad» para el Solicitante; los conteos 77/79 se conservan.
- **Evidencia:** `pytest -q` completo del 03/Dic/2026: **2611 passed / 145 skipped / 0 failed**
  (la línea base con 6 rojos pasa a verde; el total sube en 2 por los casos de AC-42).
  Los dos históricos del Solicitante se **renombraron y reescribieron** sin borrar cobertura:
  `test_solicitante_lista_su_departamento_y_no_tickets_ajenos` afirma el conjunto de su
  departamento (propios, colega y Administrador del departamento, cualquier rol) y excluye otro
  departamento, otra institución y el ajeno con la misma sede; `test_catalogo_solicitante_solo_su_departamento`
  afirma los tres usuarios del departamento y excluye otro departamento e institución.
  `test_ciclo_vida_autorizacion_013.py::test_solicitante_lee_su_detalle_y_no_el_ajeno_ac_19`
  reescrito: el Administrador del **mismo** departamento es **200** en detalle e historial y un
  usuario sembrado en un **segundo departamento de INST01** responde **404** idéntico en ambas
  lecturas. Los tres casos restantes recibieron `sede_id` coherente sin cambiar su intención:
  `_cliente_bodeguero` de `test_ciclo_vida_autorizacion_013.py` y de
  `test_ciclo_vida_historial_013.py` pasa `datos["sede_id"]` (lectura de institución y una sola
  fila en rechazo) y `test_alta_solo_solicitante_007.py` asigna
  `autor.usuario.sede_id = sede["sede_id"]` al Bodeguero histórico. Se conservan
  `test_acciones_pendientes_016.py::test_solicitante_no_dueno_no_cuenta`, las escrituras de
  no-dueño en 404, los casos de 013/016/018 y los conteos de matriz. **AC-42:** se agregaron
  `test_permisos.py::test_matriz_de_permisos_sin_cambio_77_ac_42` (matriz **77** y las seis
  filas de lectura/rechazo con sus roles intactos) y
  `test_permisos_endpoints.py::test_openapi_descripciones_de_lectura_por_sede_y_departamento_ac_42`
  (67 paths / **79** operaciones / **77** v1; `GET /tickets/` solo con `estado_id`; descripciones
  de lista, detalle, historial, catálogo, rechazo y badge con sede/departamento/dueño; `TicketCrear`
  y `TicketEditar` sin `sede_id`, `departamento_id` ni `institucion_id`). `pytest -q
  tests/no_funcional/seguridad`: **557 passed** (555 + 2). Contrato recalculado desde
  `app.openapi()`: **67 paths / 79 operaciones / 77 v1**, delta 0; `permisos.MATRIZ_PERMISOS`
  **77**. Diff de producción de esta tarea: **vacío** (los cambios de `tickets.py` y
  `ticket_service.py` son de E03D-2…E03D-5); solo tests, `tasks.md` y las referencias de
  `spec.md` a los dos casos renombrados (AC-6/AC-9 e «Impacto en pruebas del Solicitante»).
  Sin cambios de frontend, DDL, semilla, DTO ni descripciones.

- [x] **E03D-7 — Regresión frontend sin cambios de producción**

- **Depende de:** E03D-6.
- **Alcance:** ejecutar `ng test` completo y `ng build` como regresión; comprobar que
  `ticket-detalle.component.spec.ts` conserva «Solicitante no dueño: ninguna acción» y
  «Cerrado · Solicitante no dueño»; el tablero del Solicitante no agrega filtro ni nota nueva.
  Si una prueba revela un hueco de ocultación, detenerse y consultar antes de tocar producción.
- **AC:** AC-47, AC-52.
- **Hecho cuando:** `ng test` verde, `ng build` limpio y `git diff` de `frontend/src` de
  producción vacío (solo specs si hiciera falta).
- **Evidencia:** `ng test` completo del 03/Dic/2026 (Edge vía `CHROME_BIN`,
  `--watch=false --browsers=ChromeHeadless`): **951 SUCCESS / 0 failed** en 37,05 s,
  idéntico a la línea base; Karma solo emite avisos `has no expectations` en cinco specs
  preexistentes, sin fallo. `npx ng build` (producción por defecto) limpio en 41,7 s, sin
  warnings ni errores de presupuesto: **Initial total 391,87 kB** (108,35 kB gzip),
  **`main-4UARFUHH.js`** (34,62 kB / 8,47 kB), `polyfills-FFHMD2TL.js` (34,52 kB /
  11,28 kB) y `styles-ROZTEXKS.css` (28,79 kB / 4,83 kB), los mismos hashes del cierre de
  la 004 §9. `ticket-detalle.component.spec.ts` conserva los dos casos, con título
  extendido: «EnRevision · Solicitante no dueño: ninguna acción y la nota explica el rol»
  (cero botones de acción y la nota del rol) y «Cerrado · Solicitante no dueño: sin
  acciones y la nota pide la confirmación del dueño» (cero botones), ambos sobre `esDueno`.
  El tablero del Solicitante no añade filtro ni nota: `calcularAlcance` solo acota al rol
  exacto `Bodeguero` y `nota-alcance-sede` se pinta únicamente con
  `alcance().tipo === 'sede'`; «el Solicitante con sede conserva su vista sin recorte por
  sede (AC-33)» y los casos de `nota-alcance-sede` nula lo afirman. `git status --
  frontend` y `git diff --stat -- frontend/src`: **vacíos** (ni producción ni specs;
  `dist/` y `.angular/` son artefactos ignorados). Sin cambios visuales: el recorrido
  4200/8080 corresponde a E03D-8. Sin desviaciones y sin huecos de ocultación detectados.

- [x] **E03D-8 — Manual con semilla recreada y evidencia**

- **Depende de:** E03D-7.
- **Alcance:** recrear la semilla (`down -v` + `up -d` o `reset-db`); 4200 con Bodeguero Maipú
  (usuario 12: #1/#4/#7/#8, `/tickets/2` 404), Administrador (#1…#8) y Solicitante del
  departamento 6 (usuario 11/16: #8, detalle 200 sin acciones de dueño, nombre del autor en el
  tablero, #1…#7 fuera). 8080 backend-only: no rebuild de frontend si no hay diff; humo de
  `/tickets` y URL directa, documentando imagen/bundle y la decisión. Crear
  `evidencia/enmienda-lectura-tickets.md` con suites, contrato, manual y limitaciones.
- **AC:** AC-43, AC-53.
- **Hecho cuando:** el manual se ejecuta con semilla recreada; la evidencia registra comandos,
  resultados y límites; no se inventan capturas ni observaciones; 8080 queda documentado.
- **Evidencia:** [`evidencia/enmienda-lectura-tickets.md`](evidencia/enmienda-lectura-tickets.md).
  Base recreada el 03/Dic/2026 con `down -v` + `up -d`; `INST-001` pasó de 10 a **8 tickets**
  (ids 1–8; #8 = usuario 6, dep. 6 Biblioteca, Sede Maipu) y los cuatro contenedores quedaron
  `healthy`. 4200 se levantó con `npx ng serve --port 4200` (PID 11824); 8080 sirve la imagen
  **`sha256:ef048adb0a9a…`** y el bundle **`main-4UARFUHH.js`**, sin rebuild porque
  `git status --porcelain -- frontend/src` está vacío y el backend se actualiza por volumen.
  Recorrido con sesiones Clerk reales (tarjeta prebuilt, «Email code» y `424242`):
  **Bodeguero** (usuario 12) #1/#4/#7/#8 con la nota «Solo se muestran los pedidos de tu sede:
  Sede Maipu», `/tickets/2` 404 y `/tickets/1` 200; **Administrador** #1…#8, `/tickets/2` 200 y
  sin nota; **Solicitante** (usuario 11, dep. 6) solo #8, autor «Vargas, Andres», `/tickets/8`
  200 sin acciones visibles de editar/anular/confirmar entrega. El mismo humo se repitió en 8080
  (lista y URL directa) con idénticos resultados. Sin capturas ni observaciones inventadas; sin
  escrituras (la base siguió con 8 tickets). Contrato en vivo **67 paths / 79 operaciones /
  77 v1**. No se marcan AC ni se cierra la enmienda (E03D-9).

- [x] **E03D-9 — Cierre documental y coherencia**

- **Depende de:** E03D-8.
- **Alcance:** al ejecutar el cierre, registrar la evidencia de AC-35…AC-53 en `spec.md` sin
  alterar requisitos; actualizar la fila de la 007 en `roadmap.md` y `MEMORY.md`; mantener la
  nota de la 004 §9.9; grep de coherencia sobre `AGENTS.md`, `MEMORY.md`, `.agents/skills/`,
  `stack.md` y las specs. No cerrar la enmienda hasta que suites, contrato, manual y evidencia
  estén completos.
- **AC:** AC-42, AC-52, AC-53.
- **Hecho cuando:** cada AC tiene evidencia; roadmap/MEMORY reflejan el cierre real; el grep no
  deja afirmaciones obsoletas; `stack.md` no requiere cambio (el 403 por ámbito no resoluble se
  conserva).
- **Evidencia:** AC-35…AC-53 marcados `[x]` en `spec.md` con evidencia verificable (AC-42 de
  contrato y AC-53 manual); referencia obsoleta de AC-7 corregida a los casos de AC-35
  (`test_bodeguero_lista_solo_su_institucion` retirado en E03D-1) y notas de nombres definitivos
  en "Casos previstos"; fila 007 de `roadmap.md` y `MEMORY.md` actualizadas con
  «implementada y recorrida; pendiente @reviewer»; nota de la 004 §9.9 conservada (solo se
  actualizó su estado); `stack.md` revisado sin cambio (§5 conserva el 403 de ámbito no
  resoluble). Grep de coherencia ejecutado sobre `AGENTS.md`, `MEMORY.md`, `.agents/skills/`,
  `roadmap.md` y specs 004/007 (resultado en §Cierre de la enmienda, C5). Suites no
  reejecutadas: se reutilizan **2611 passed / 145 skipped / 0 failed**, `ng test` **951** y
  build **391,87 kB** de E03D-6/E03D-7. `git diff --check` limpio y diff solo documental.

### Cierre de la enmienda

- [x] **C1 — AC y evidencia:** AC-35…AC-53 con evidencia verificable en `spec.md`, sin marcar
  antes de ejecutar las pruebas.
  → AC-35…AC-53 marcados tras E03D-1…E03D-8, con tests, evidencia de contrato y manual; sin
  alterar requisitos ni textos históricos.
- [x] **C2 — Suites:** `pytest` SQLite (y gated PostgreSQL existente si se ejecuta), `ng test`
  completo y `ng build` en verde.
  → `pytest` **2611 passed / 145 skipped / 0 failed** (E03D-6); gated PostgreSQL no ejecutado en
  esta enmienda (sin DDL); `ng test` **951 SUCCESS / 0 failed** y `ng build` **391,87 kB**
  (`main-4UARFUHH.js`) (E03D-7). No reejecutadas en E03D-9.
- [x] **C3 — Contrato:** `/openapi.json` 77/79, descripciones actualizadas, sin DTO/DDL nuevos.
  → `app.openapi()` y el endpoint en vivo: 67 paths / **79** operaciones / **77** v1; matriz
  **77**; descripciones de lista, detalle, historial, catálogo, rechazo y badge actualizadas en
  E03D-5; `TicketCrear`/`TicketEditar` sin campos de ámbito.
- [x] **C4 — Manual:** 4200/8080 con semilla recreada y evidencia propia; 8080 backend-only
  documentado.
  → [`evidencia/enmienda-lectura-tickets.md`](evidencia/enmienda-lectura-tickets.md): semilla
  recreada (8 tickets), 4200 y 8080 con Bodeguero/Administrador/Solicitante; 8080 con la imagen
  `ef048adb0a9a` y `main-4UARFUHH.js`, **sin rebuild** por ser backend-only; sin capturas.
- [x] **C5 — Documentación:** `roadmap.md`, `MEMORY.md`, nota de la 004 §9.9 y grep de
  coherencia; `stack.md` sin cambios si la regla 403 se conserva.
  → `roadmap.md` y `MEMORY.md` con «implementada y recorrida; pendiente @reviewer»; 004 §9.9
  conservada y solo con su estado actualizado; `stack.md` revisado sin cambio (§5 conserva el
  403 de ámbito no resoluble). Grep: sin referencias a una feature inexistente en
  `AGENTS.md`/`MEMORY.md`/`.agents/skills/`/`roadmap.md`/004/007; las menciones de la 029 a una
  feature posterior «en curso» y de 008/informe 027 a tests retirados son históricas y quedan
  fuera de esta enmienda. Corregidas en 007 la fila de AC-7 y el «Impacto en pruebas
  existentes».
- [x] **C6 — Estado:** la enmienda solo pasa a cerrada cuando C1…C5 estén completos y el
  `@reviewer` valide; hasta entonces sigue aprobada y pendiente.
  → **Cerrada (04/Dic/2026)** con veredicto de `@reviewer` **APROBADO**: 19/19 AC con evidencia,
  **17 plenamente acreditados** y **AC-40/AC-43 parciales aceptados, no bloqueantes** (AC-40 por
  regresión; AC-43 con el usuario 11, dep. 6, en lugar de `diego.munoz`). Suites, contrato y
  manual quedan registrados en C1…C5 y en
  [`evidencia/enmienda-lectura-tickets.md`](evidencia/enmienda-lectura-tickets.md).

### Trazabilidad AC-35…AC-53

| AC | Tareas |
|---|---|
| AC-35 | E03D-1, E03D-2, E03D-6 |
| AC-36 | E03D-1, E03D-3, E03D-6 |
| AC-37 | E03D-1, E03D-3, E03D-6 |
| AC-38 | E03D-1, E03D-3, E03D-4, E03D-6 |
| AC-39 | E03D-1, E03D-3, E03D-4, E03D-6 |
| AC-40 | E03D-3, E03D-6 |
| AC-41 | E03D-2, E03D-4, E03D-6 |
| AC-42 | E03D-5, E03D-9 |
| AC-43 | E03D-8 |
| AC-44 | E03D-1, E03D-2, E03D-6 |
| AC-45 | E03D-1, E03D-3, E03D-6 |
| AC-46 | E03D-1, E03D-3, E03D-6 |
| AC-47 | E03D-1, E03D-3, E03D-6, E03D-7 |
| AC-48 | E03D-1, E03D-2, E03D-6 |
| AC-49 | E03D-1, E03D-2, E03D-4, E03D-6 |
| AC-50 | E03D-1, E03D-3, E03D-4, E03D-6 |
| AC-51 | E03D-3, E03D-6 |
| AC-52 | E03D-5, E03D-6, E03D-7, E03D-9 |
| AC-53 | E03D-8, E03D-9 |
