# Evidencia — Enmienda §9 (Feature 004): alcance del tablero por sede del Bodeguero

**Fecha de ejecución:** 02/Dic/2026 (hora local; la imagen del frontend se terminó de
construir a las `2026-12-03T02:08:32Z`). **Recorrido manual: 03/Dic/2026.**

**Estado:** **enmienda cerrada (03/Dic/2026)** con veredicto de `@reviewer` **APROBADO**:
AC-31…AC-39 acreditados y **AC-40 parcial aceptada**. El recorrido se hizo **sin recrear la base**
(decisión explícita del usuario), así que los conteos canónicos de §9.8.1 no se ejecutaron y se
registran los conteos reales de la base vigente (§8). La evidencia es la **confirmación textual del
usuario**: **no hay capturas**. `spec.md` §9 queda **aprobada (02/Dic/2026) y verificada y cerrada
(03/Dic/2026)**; `tasks.md`, `roadmap.md` y `MEMORY.md` quedan actualizados.

## 1. Contexto

- **Spec:** `docs/spec/features/004-tablero-kanban/spec.md` §9 — enmienda post-cierre del
  02/Dic/2026, **aprobada (02/Dic/2026) y verificada y cerrada (03/Dic/2026)**, decisiones
  **D-13…D-20** y criterios **AC-31…AC-40**.
- **Plan:** `docs/spec/features/004-tablero-kanban/plan.md` §8 — inventario, señal de alcance,
  plantilla, estrategia TDD, cobertura AC → pieza y cierre.
- **Tareas:** `docs/spec/features/004-tablero-kanban/tasks.md` T13…T17. T13–T16 ya estaban
  ejecutadas; este archivo cubre lo automatizable de T17 (02/Dic/2026) y su recorrido manual
  (03/Dic/2026).
- **Naturaleza del cambio:** solo frontend. El alcance por sede es una regla de **presentación**
  sobre la respuesta que ya devuelve el servidor; no cambia API, DTO, DDL, semilla, matriz de
  autorización, OpenAPI, `stack.md`, detalle ni badge.

## 2. Alcance del diff

### 2.1 Archivos de esta enmienda

| Archivo | Cambio (numstat) | Contenido |
|---|---|---|
| `frontend/src/app/features/tickets/tickets.component.ts` | `+107 / −1` | `AlcanceTablero`, `calcularAlcance`, señal `alcance`, derivados (`esBodegueroSinSede`, `nombreSede`, `mostrarTablero`), `effect` de sincronización y filtro por sede en `columnas()` antes de periodo/prioridad/búsqueda. |
| `frontend/src/app/features/tickets/tickets.component.html` | `+32 / −1` | Nota de alcance con sede, aviso sin sede, ocultación de filtros y tablero en el estado sin sede; esqueleto, error y reintento conservados. |
| `frontend/src/app/features/tickets/tickets.component.spec.ts` | `+808 / −0` | Helper `ticketConSede`, `describe('alcance del tablero por sede del Bodeguero (AC-31…AC-38)')` con **17 casos** (16 de AC + regresión D-20). |
| `docs/spec/features/004-tablero-kanban/spec.md` | `+543 / −1` | §9 aditiva + línea `Estado:` con la aprobación. |
| `docs/spec/features/004-tablero-kanban/plan.md` | `+209 / −0` | §8 aditivo. |
| `docs/spec/features/004-tablero-kanban/tasks.md` | `+274 / −1` | Enmienda T13…T17 + cierre. |
| `docs/spec/features/004-tablero-kanban/evidencia/enmienda-sede-bodeguero.md` | nuevo | Este archivo. |

`git diff --stat -- backend database` y `git status --porcelain -- backend database` salen
**vacíos**: no hay cambios de backend ni de base de datos. Tampoco se tocaron
`ticket.service.ts`, las interfaces compartidas, la matriz, OpenAPI ni `stack.md`.

### 2.2 Cambios de la 029 ya publicados en `289f264` (no son de esta enmienda)

El cierre de la 029 (`289f264`, `feat(029): esqueletos de carga y cierre de marca`) publicó los
cambios que antes cohabitaban el working tree y que no pertenecen a esta enmienda: `MEMORY.md`,
`roadmap.md`, los documentos de `features/029-marca-e-iconografia/`, los README de
`frontend/src/testing/`, `auth.service.ts` y los specs de login/control-login, `compras/lista-ordenes/*`,
`dashboard/*`, `inventario/*`, `tickets/ticket-detalle.*` y el componente
`shared/components/esqueleto/` (antes sin trackear). Esta enmienda §9 no depende de esos cambios
salvo por el uso del esqueleto de carga ya existente.

### 2.3 Cambios de la 029 en los tres archivos de tickets (publicados en `289f264`)

La enmienda §9 se publicó en `afea9b1` (`feat(004): enmienda §9 — tablero del Bodeguero acotado a
su sede`) y los hunks de la 029 en esos tres archivos ya venían de `289f264`; no forman parte de §9:

- `tickets.component.ts`: import y registro de `EsqueletoComponent` (enmienda EC de la 029).
- `tickets.component.html`: bloque `cargandoTablero()` con `app-esqueleto variante="kanban"`.
- `tickets.component.spec.ts`: `describe('estados de carga del tablero (Feature 029, enmienda EC)')`
  (72 líneas).

Estos hunks deben atribuirse a la 029. La regla de sede no depende de ellos salvo por el uso del
esqueleto de carga ya existente. El componente no declara `styles` ni `styleUrls`, el template no
contiene `<style>` y `shared/config/iconos.ts` no se modificó (la clave `alerta` ya existía). Tras
`afea9b1` no hay cambios de código pendientes: solo quedan por commitear los `.md` del cierre
documental (esta evidencia, `spec.md`, `tasks.md`, `roadmap.md` y `MEMORY.md`).

## 3. Contrato y red (AC-38)

### 3.1 Cardinalidad de la matriz y OpenAPI — delta 0

| Comprobación | Comando | Resultado |
|---|---|---|
| Matriz central | `len(MATRIZ_PERMISOS)` desde `app.core.permisos` | **77** operaciones |
| OpenAPI de la app | `app.openapi()` | **79** operaciones en **67 paths** (65 paths `/api/v1` + `/` + `/health`) |
| OpenAPI servido por el backend en 8000 | `GET http://localhost:8000/openapi.json` | **79** operaciones |

Línea base registrada al iniciar la enmienda: **77 / 79**. No hay altas ni bajas: **delta 0**.
Como `backend/` y `database/` no tienen cambios en `afea9b1` ni en el working tree, el resultado es
estructural, no una coincidencia de conteo.

### 3.2 Operaciones de tickets

| Operación | Parámetros | Cuerpo / respuesta |
|---|---|---|
| `GET /api/v1/tickets/` | solo `estado_id` (opcional; ya existía) | `TicketRespuesta[]` |
| `GET /api/v1/tickets/catalogos` | ninguno | `CatalogosTicket` |
| `POST /api/v1/tickets/` | ninguno | `TicketCrear`; sin `sede_id` ni `institucion_id` |

`TicketRespuesta` conserva `sede_id` (publicado desde la 011) y **no** tiene `institucion_id`;
no se agregó ningún DTO, endpoint, rol, permiso ni capacidad. El alta de pedidos tampoco envía
`sede_id` ni `institucion_id`.

Roles de la matriz para estas operaciones (sin cambios): `GET /tickets/` y
`GET /tickets/catalogos` → Administrador, Bodeguero y Solicitante; `POST /tickets/` → Solicitante.

### 3.3 Pruebas de red

Casos del `describe` nuevo, en verde:

- `el tablero no envía parámetros de sede ni de institución (AC-38)`: intercepta las **dos**
  peticiones del arranque (`GET /tickets/` y `GET /tickets/catalogos`), comprueba que no hay
  `sede_id` ni `institucion_id` en `params`, que `urlWithParams === url` y que no hay cabeceras
  `X-Sede-Id` ni `X-Institucion-Id`; además verifica que no aparece una ruta nueva.
- `el alta de pedidos tampoco envía la sede ni la institución (AC-38)`: el `POST /tickets/` no
  lleva `sede_id`, `institucion_id` ni `usuario_id` en el cuerpo.

La vista de detalle y el badge de acciones pendientes no fueron modificados por esta enmienda
(sus cambios preexistentes pertenecen a otras tareas y se cubren con la suite completa).

## 4. Pruebas por AC (AC-31…AC-38)

Los nombres son los exactos de `frontend/src/app/features/tickets/tickets.component.spec.ts`.
Todos los casos se ejecutaron dos veces: en la suite completa y en el spec aislado; ambas
corridas quedaron en verde.

| AC | Caso(s) en `tickets.component.spec.ts` | Resultado |
|---|---|---|
| **AC-31** | `el Bodeguero con sede solo ve los pedidos de su sede (AC-31)` | Pasa |
| **AC-32** | `el Bodeguero sin sede ve el aviso y ningún pedido (AC-32)`; `el Bodeguero con la sede omitida también queda en el aviso (AC-32)`; `un error de carga conserva mensaje y reintento aunque no haya sede (AC-32)` | Pasan |
| **AC-33** | `el Administrador conserva todos los pedidos de la institución (AC-33)`; `el Solicitante con sede conserva su vista sin recorte por sede (AC-33)`; `un rol desconocido no activa el alcance del Bodeguero (AC-33)` | Pasan |
| **AC-34** | `el Bodeguero excluye los pedidos con sede nula o ausente (AC-34)` | Pasa |
| **AC-35** | `el alcance se combina con periodo, prioridad y búsqueda y ajusta contadores y vacío (AC-35)`; `limpiar los filtros de usuario no amplía el alcance (AC-35)`; `el orden de §8 sigue aplicándose solo a las tarjetas visibles (AC-35)` | Pasan |
| **AC-36** | `la nota de alcance muestra el nombre de la sede y solo la ve el Bodeguero (AC-36)` | Pasa |
| **AC-37** | `el refresco del hub reaplica el alcance sin perder filtros (AC-37)`; `un fallo del refresco conserva las tarjetas de la sede y no se presenta como «sin pedidos» (AC-37)` | Pasan |
| **AC-38** | `el tablero no envía parámetros de sede ni de institución (AC-38)`; `el alta de pedidos tampoco envía la sede ni la institución (AC-38)` | Pasan |
| Extra (D-20) | `conserva el último alcance de sede y recalcula al volver otra sede (D-20)` | Pasa |

**Total del describe nuevo: 17 casos verdes** (16 de AC-31…AC-38 + 1 de regresión D-20). El spec
del tablero completo ejecutó **140/140 SUCCESS** (123 previos + 17 nuevos).

Comprobaciones de fuente de AC-36: `tickets.component.ts` no declara `styles` ni `styleUrls`;
`tickets.component.html` no contiene `<style>`; `shared/config/iconos.ts` no se modificó y la
clave usada (`alerta`) ya existía. La nota y el aviso usan texto literal visible, no `sr-only`,
`hidden` ni `display:none`.

**Observación menor de fidelidad a la evidencia prevista:** el caso de AC-31 reutiliza la
fixture `TICKETS_SEDE`, que además de las dos sedes incluye un ticket con `sede_id: null` y otro
con la propiedad omitida; sus aserciones se limitan a `[1, 4]`, por lo que la exclusión de
`null`/`undefined` tiene su propio caso dedicado en AC-34. No reduce la cobertura, pero conviene
que el reviewer lo sepa al leer la evidencia prevista de §9.7.

## 5. Suites y build (AC-39)

| Verificación | Comando | Resultado exacto |
|---|---|---|
| Backend | `cd backend && .venv\Scripts\python.exe -m pytest -q` | **2575 passed, 145 skipped, 17 warnings in 594.70s (0:09:54)**, `0 failed` |
| Frontend completo | `$env:CHROME_BIN="C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"; cd frontend && npx ng test --watch=false --browsers=ChromeHeadless` | **TOTAL: 951 SUCCESS / 0 FAILED** (15.995 s) |
| Spec del tablero | `npx ng test --watch=false --browsers=ChromeHeadless --include=src/app/features/tickets/tickets.component.spec.ts` | **TOTAL: 140 SUCCESS / 0 FAILED** (9.479 s) |
| Build de producción | `cd frontend && npx ng build` | Limpio; **Initial total 391.87 kB** (108.35 kB transferidos); `main-4UARFUHH.js`, `polyfills-FFHMD2TL.js`, `styles-ROZTEXKS.css`; `Application bundle generation complete. [85.402 seconds]` |

- **pytest:** mismos conteos que la línea base (T15), sin cambios de producción en backend; los
  17 warnings son preexistentes (`StarletteDeprecationWarning` de `HTTP_422_UNPROCESSABLE_ENTITY`
  e `InsecureKeyLengthWarning` de una clave de test).
- **ng test:** 7 avisos preexistentes de specs sin `expect` (`AltaInstitucion`, `Usuarios`,
  `AdministradoresControl`, `Dashboard`, `Instituciones`, `DashboardService`, `InventarioService`)
  y los avisos del launcher de Edge (`ChromeHeadless` no se deja matar en 2 s; se envía `SIGKILL`).
  Ninguno es un fallo.
- **ng build:** sin warnings ni errores. El bundle Initial coincide con la línea base (391.87 kB).
- Los mensajes `NativeCommandError` que PowerShell muestra en las corridas son solo el tratamiento
  de `stderr` de Node/Docker, no fallos de los comandos.

## 6. Humo 8080 — imagen reconstruida

La imagen vieja servía `main-CZNKOMAE.js` (imagen `sha256:144e591a…`, creada a las
`2026-12-02T21:36:43Z`). Se reconstruyó y recreó el contenedor:

```
docker compose -f docker-compose.yml build frontend
docker compose -f docker-compose.yml up -d frontend
```

| Comprobación | Resultado |
|---|---|
| Imagen construida | `sha256:ef048adb0a9a6f13aa4f26b732107dd38630f7801c33609e0a0b115ae42567e9` (creada `2026-12-03T02:08:32Z`) |
| Imagen del contenedor | La misma `sha256:ef048adb…`; contenedor **healthy** |
| `index.html` servido | **`main-4UARFUHH.js`** (antes `main-CZNKOMAE.js`), `polyfills-FFHMD2TL.js`, `styles-ROZTEXKS.css` |
| SHA-256 de `index.html` | Host (`frontend/dist/…/index.html`) = servido por 8080 = `d83fa92f7b33ff517bbac2a9c1ab6fae49c54933e378b6b763210d2a0eb4bc64` |
| Chunk del tablero | `chunk-A4I37NGV.js`; SHA-256 del host = del nginx = `83ef4bae26d575c82d5f0e073cc206c920cf1a4f8dbcac7f9fa6a47e8ad1656f`; contiene `Solo se muestran los pedidos de tu sede`, `Tu usuario no tiene una sede asignada` y `nota-alcance-sede` |
| Rutas | `GET /` → **200**; `GET /tickets` (fallback de Angular) → **200**; `GET /main-4UARFUHH.js` → **200** |

Esto acredita que **8080 sirve el bundle nuevo** y no una caché vieja. El recorrido visual de AC-40
se ejecutó sobre esta imagen el 03/Dic/2026 (§8), sin recrear la base.

## 7. Estado de la base para el recorrido manual

Consultado con `docker exec compustock_db psql -U postgres -d apt_erp` (solo lectura; **no** se
ejecutó `down -v`, `reset-db` ni ninguna escritura).

Esquema tenant de `INST-001`: `tenant_inst_001_038aa2a9`. Tickets actuales:

| Ticket | Sede | Estado | Usuario |
|---:|---|---|---:|
| 1 | Sede Maipu | EnRevision | 2 |
| 2 | Sede Providencia | EnRevision | 5 |
| 3 | Sede Providencia | EnRevision | 3 |
| 4 | Sede Maipu | EnRevision | 2 |
| 5 | Sede Providencia | EnCurso | 3 |
| 6 | Sede Providencia | EnCurso | 1 |
| 7 | Sede Maipu | Cerrado | 4 |
| 8 | Sede Maipu | Cerrado | 6 |
| 9 | Sede Maipu | Anulado | 11 |
| 10 | Sede Maipu | EnCurso | 11 |

| Sede | EnRevision | EnCurso | Terminados | Total |
|---|---:|---:|---:|---:|
| Sede Providencia (`sede_id` 1) | 2 | 2 | 0 | 4 |
| Sede Maipu (`sede_id` 2) | 2 | 1 | 3 | 6 |

- **Total: 10 tickets** (`max ticket_id = 10`); **ningún ticket con `sede_id` nulo**.
- Token de esquema: `016.1`.
- **Residuos:** #9 (`Anulado`, Sede Maipu) y #10 (`EnCurso`, Sede Maipu), posteriores a la
  semilla canónica (que solo tiene #1…#8 en `INST-001`; los #9/#10 de la semilla pertenecen a
  `INST-002`). Sin recrear la base, el Bodeguero de Sede Maipu vería **6 tarjetas y 2 / 1 / 3**
  (no **4** y **2 / 0 / 2**) y el Administrador vería **10 y 4 / 3 / 3** (no **8** y
  **4 / 2 / 2**). La vista de `marcela.nunez` sí coincide hoy con **2 / 2 / 0**.
- **Conclusión:** los conteos canónicos de AC-40 exigen recrear la base. En el recorrido del
  03/Dic/2026 (§8) el usuario decidió no recrearla: AC-40 queda **parcial aceptada**.

Identidades de la semilla relevantes:

| Rol | `usuario_id` | Correo | Sede |
|---|---:|---|---|
| Bodeguero demo | 12 | `bodeguero.test+clerk_test@example.com` | Sede Maipu (`sede_id` 2) |
| Administrador QA | 13 | `admin020.test+clerk_test@example.com` | — |
| Administrador | 1 | `camila.fernandez@losalpes.cl` | — |
| Solicitante | 2 | `diego.munoz@losalpes.cl` | — (`sede_id` nulo; dueño de #1 y #4) |
| Bodeguero | 7 | `marcela.nunez@losalpes.cl` | Sede Providencia (`sede_id` 1) |

Los usuarios 1–16 de la base actual están en `02_datos_semilla.sql` (los 14–16 también); la
recreación conserva esas identidades. Lo que no está en la semilla de `INST-001` son los tickets
#9/#10 actuales, que son residuos de recorridos.

## 8. Recorrido manual (03/Dic/2026)

**Confirmación textual del usuario (03/Dic/2026):** recorrido ejecutado en **4200** y **8080** con
sesión real contra la base vigente de `INST-001`. **No hay capturas.** La base **no se recreó**: fue
una decisión explícita del usuario; no se ejecutaron `down -v`, `reset-db` ni escrituras.

### 8.1 Cuentas, pedidos visibles y contadores

| Puerto | Cuenta (rol) | Sede | Tarjetas visibles | Contadores EnRevision / EnCurso / Terminados | Nota de alcance | Selector de sede |
|---|---|---|---:|---|---|---|
| 4200 y 8080 | `bodeguero.test+clerk_test@example.com` (Bodeguero, usuario 12) | Sede Maipu | **6**: #1, #4, #7, #8, #9, #10 | **2 / 1 / 3** | «Solo se muestran los pedidos de tu sede: Sede Maipu» | **No** |
| 4200 y 8080 | `admin020.test+clerk_test@example.com` (Administrador, usuario 13) | — | **10**: #1…#10 | **4 / 3 / 3** | Ausente | No aplica |

- **Exclusión de otra sede:** el Bodeguero **no** vio #2, #3, #5 ni #6 (Sede Providencia). La
  columna «EnCurso» mostró solo #10; #5 y #6 no aparecieron.
- **Nota y selector:** la nota se pintó con el nombre de la sede tal como lo devuelve `/auth/me`
  («Sede Maipu», sin tilde) y la vista **no ofreció selector de sede** ni opción para ver otras.
- **Administrador:** conservó todo el lote de la institución (10 tarjetas) y **no** vio la nota de
  alcance.
- **#9 en «Terminados»:** el ticket #9 (`Anulado`) se agrupó en «Terminados» junto con #7 y #8,
  porque esa columna terminal agrupa `Cerrado` + `Anulado`; de ahí el 3 del contador.
- **No ejecutado en el recorrido:** el aviso de Bodeguero sin sede (AC-32) no se forzó y la fila del
  Solicitante `diego.munoz` no se registró en esta confirmación. Ambos se acreditan por componente
  (§9.8.2: el contraste «sin recorte por sede» del Solicitante solo se demuestra en componente).

### 8.2 La base no se recreó (decisión del usuario)

La base vigente de `INST-001` tiene **10 pedidos**: los 8 de la semilla canónica (#1…#8) más dos
residuos posteriores de recorridos, #9 (`Anulado`, Sede Maipu) y #10 (`EnCurso`, Sede Maipu). El
cuadro de §7 ya proyectaba exactamente lo observado. El usuario decidió **no recrear la base**, así
que los conteos canónicos de §9.8.1 (**4 de 8** y **2 / 0 / 2** para el Bodeguero; **8** y
**4 / 2 / 2** para el Administrador) **no se ejecutaron**.

| Rol | Proyección de §7 (base vigente) | Observado el 03/Dic/2026 |
|---|---|---|
| Bodeguero demo (Sede Maipu) | 6 tarjetas (#1, #4, #7, #8, #9, #10); 2 / 1 / 3 | **6**; **2 / 1 / 3** |
| Administrador | 10 tarjetas; 4 / 3 / 3 | **10**; **4 / 3 / 3** |

Lo observado coincide **exactamente** con la proyección de §7: la regla de sede quedó demostrada
contra datos reales (6 de 10, con las cuatro tarjetas de Providencia excluidas). Por eso **AC-40 se
registra como parcial aceptada**: el recorrido manual de los dos puertos está hecho, pero **no se
ejecutó la semilla canónica** y no se acreditan los números 4/8 y 2/0/2. Es el mismo tratamiento que
la 016 dio a sus AC-20/AC-21 parciales aceptados; el `@reviewer` lo ratificó en su veredicto
**APROBADO** (03/Dic/2026).

### 8.3 Acreditación AC-31…AC-40

| AC | Automatizado | Manual 03/Dic/2026 | Resultado |
|---|---|---|---|
| AC-31 | `el Bodeguero con sede solo ve los pedidos de su sede (AC-31)` | 6 tarjetas propias; ninguna de Providencia; sin selector | **Acreditado** |
| AC-32 | 3 casos (`sede: null`, sede omitida y error de carga con reintento) | No forzado | Acreditado por componente |
| AC-33 | 3 casos (Administrador, Solicitante y rol desconocido) | Administrador con 10 tarjetas y sin nota; Solicitante no registrado | Acreditado (componente + manual del Administrador) |
| AC-34 | `el Bodeguero excluye los pedidos con sede nula o ausente (AC-34)` con dos fixtures | Sin tickets con `sede_id` nulo en la base (§7) | Acreditado por componente |
| AC-35 | 3 casos (combinación, limpiar filtros y orden) | Sin combinación de filtros en el recorrido | Acreditado por componente |
| AC-36 | `la nota de alcance muestra el nombre de la sede y solo la ve el Bodeguero (AC-36)` + fuente sin `styles`/`<style>` | Nota visible con «Sede Maipu» en 4200 y 8080; ausente en Administrador | **Acreditado** |
| AC-37 | 2 casos (refresco del hub y fallo del refresco) | — | Acreditado por componente |
| AC-38 | 2 casos de red; matriz **77** / OpenAPI **79** (delta 0); `git diff` sin `backend/` ni `database/` | — | **Acreditado** |
| AC-39 | `ng test` **951/140 SUCCESS**; `pytest` **2575 passed / 145 skipped / 0 failed**; `ng build` **391,87 kB** | — | **Acreditado** |
| AC-40 | — | 4200 y 8080 recorridos; conteos 6 (2/1/3) y 10 (4/3/3) sobre la base **no recreada** | **Parcial aceptada** |

## 9. Coherencia documental (AGENTS.md §8.7) — cierre

`grep` del patrón `031` sobre `AGENTS.md`, `MEMORY.md`, `docs/spec/roadmap.md` y `.agents/skills/`
tras el cierre (03/Dic/2026):

- **`AGENTS.md`:** sin coincidencias. Sus menciones a matriz **77** y `/openapi.json` **79** siguen
  vigentes (delta 0 de esta enmienda).
- **`MEMORY.md` y `roadmap.md`:** corregida la atribución de los 17 casos (ahora «17 casos de la
  enmienda §9 de la 004»); sin referencias de proyecto a la feature retirada.
- **`.agents/skills/`:** solo coincidencias como subcadena de datos SVG de `diagram-design`
  (coordenadas y rutas), no documentación del proyecto.

## 10. Cierre (03/Dic/2026)

- **Veredicto `@reviewer`: APROBADO.** AC-31…AC-39 acreditados; **AC-40 parcial aceptada** por no
  recrear la base (decisión del usuario, ratificada por el reviewer).
- **Documentación cerrada:** `spec.md` §9 queda **aprobada (02/Dic/2026) y verificada y cerrada
  (03/Dic/2026)**; `tasks.md` con T17 y el bloque «Cierre de la enmienda §9» completos; fila 004 de
  `roadmap.md` y `MEMORY.md` actualizados; `grep` sin referencias obsoletas (§9).
- **Commit del cierre:** solo `.md` (esta evidencia, `spec.md`, `tasks.md`, `roadmap.md` y
  `MEMORY.md`); sin cambios de código.
- **Límite de la evidencia:** **no hay capturas**; el registro es la **confirmación textual del
  usuario**, excepción aceptada. No se ejecutaron los conteos canónicos de §9.8.1 y no se afirman
  conteos no observados.
