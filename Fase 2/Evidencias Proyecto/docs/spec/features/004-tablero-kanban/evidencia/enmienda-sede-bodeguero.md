# Evidencia — Enmienda §9 (Feature 004): alcance del tablero por sede del Bodeguero

**Fecha de ejecución:** 02/Dic/2026 (hora local; la imagen del frontend se terminó de
construir a las `2026-12-03T02:08:32Z`).

**Estado:** fase **automatizada de T17** ejecutada. Este archivo **no cierra la enmienda**:
`tasks.md` **no** marca T17, `spec.md` **no** marca AC-31…AC-40, `roadmap.md` y `MEMORY.md` no se
tocaron, y el **recorrido manual 4200/8080 de AC-40 sigue pendiente** de que el usuario lo
ejecute. No se inventan resultados manuales.

## 1. Contexto

- **Spec:** `docs/spec/features/004-tablero-kanban/spec.md` §9 — enmienda post-cierre del
  02/Dic/2026, **aprobada**, decisiones **D-13…D-20** y criterios **AC-31…AC-40**.
- **Plan:** `docs/spec/features/004-tablero-kanban/plan.md` §8 — inventario, señal de alcance,
  plantilla, estrategia TDD, cobertura AC → pieza y cierre.
- **Tareas:** `docs/spec/features/004-tablero-kanban/tasks.md` T13…T17. T13–T16 ya estaban
  ejecutadas; esta fase cubre únicamente lo automatizable de T17.
- **Naturaleza del cambio:** solo frontend. El alcance por sede es una regla de **presentación**
  sobre la respuesta que ya devuelve el servidor; no cambia API, DTO, DDL, semilla, matriz de
  autorización, OpenAPI, `stack.md`, detalle ni badge.

## 2. Alcance del diff

### 2.1 Archivos de esta enmienda

| Archivo | Cambio (numstat) | Contenido |
|---|---|---|
| `frontend/src/app/features/tickets/tickets.component.ts` | `+109 / −2` | `AlcanceTablero`, `calcularAlcance`, señal `alcance`, derivados (`esBodegueroSinSede`, `nombreSede`, `mostrarTablero`), `effect` de sincronización y filtro por sede en `columnas()` antes de periodo/prioridad/búsqueda. |
| `frontend/src/app/features/tickets/tickets.component.html` | `+38 / −2` | Nota de alcance con sede, aviso sin sede, ocultación de filtros y tablero en el estado sin sede; esqueleto, error y reintento conservados. |
| `frontend/src/app/features/tickets/tickets.component.spec.ts` | `+880 / −0` | Helper `ticketConSede`, `describe('alcance del tablero por sede del Bodeguero (AC-31…AC-38)')` con **17 casos** (16 de AC + regresión D-20). |
| `docs/spec/features/004-tablero-kanban/spec.md` | `+543 / −1` | §9 aditiva + línea `Estado:` con la aprobación. |
| `docs/spec/features/004-tablero-kanban/plan.md` | `+209 / −0` | §8 aditivo. |
| `docs/spec/features/004-tablero-kanban/tasks.md` | `+274 / −1` | Enmienda T13…T17 + cierre. |
| `docs/spec/features/004-tablero-kanban/evidencia/enmienda-sede-bodeguero.md` | nuevo | Este archivo. |

`git diff --stat -- backend database` y `git status --porcelain -- backend database` salen
**vacíos**: no hay cambios de backend ni de base de datos. Tampoco se tocaron
`ticket.service.ts`, las interfaces compartidas, la matriz, OpenAPI ni `stack.md`.

### 2.2 Cambios preexistentes en el working tree (no son de esta enmienda)

El working tree ya traía cambios sin commitear de otras tareas/features. Por contenido y fecha
(preceden a la aprobación de §9 y a T13):

- `MEMORY.md` (02/Dic 19:05), `docs/spec/roadmap.md` (18:55) y
  `docs/spec/features/029-marca-e-iconografia/{spec,plan,tasks}.md` (19:05–19:06).
- `frontend/src/testing/README.md` y `frontend/src/testing/funcional/README.md` (18:55; conteo de
  specs de la 029).
- `frontend/src/app/core/services/auth.service.ts`, `features/auth/login.component.spec.ts`,
  `features/control/control-login.component.spec.ts`, `features/compras/lista-ordenes/*`,
  `features/dashboard/*`, `features/inventario/*` y `features/tickets/ticket-detalle.*`
  (18:55; enmienda EC de esqueletos y trabajos de iconografía/autenticación).
- **No trackeados:** `frontend/src/app/shared/components/esqueleto/` (creado 15:53–15:59; la
  enmienda §9 lo consume vía `tickets.component.ts`, pero **no lo creó**) y
  `docs/spec/features/031-filtro-tickets-sede-bodeguero/spec.md` (**0 bytes**, creado 18:18;
  no se tocó).

### 2.3 Cambios cohabitando los tres archivos de tickets (029, no 004 §9)

Los tres archivos de tickets están sin commitear y contienen, además de §9:

- `tickets.component.ts`: import y registro de `EsqueletoComponent` (enmienda EC de la 029).
- `tickets.component.html`: bloque `cargandoTablero()` con `app-esqueleto variante="kanban"`.
- `tickets.component.spec.ts`: `describe('estados de carga del tablero (Feature 029, enmienda EC)')`
  (72 líneas al final).

Estos hunks **no** forman parte de la enmienda §9 y deben atribuirse a la 029. La regla de sede
no depende de ellos salvo por el uso del esqueleto de carga ya existente. El componente no declara
`styles` ni `styleUrls`, el template no contiene `<style>` y `shared/config/iconos.ts` no se
modificó (la clave `alerta` ya existía).

## 3. Contrato y red (AC-38)

### 3.1 Cardinalidad de la matriz y OpenAPI — delta 0

| Comprobación | Comando | Resultado |
|---|---|---|
| Matriz central | `len(MATRIZ_PERMISOS)` desde `app.core.permisos` | **77** operaciones |
| OpenAPI de la app | `app.openapi()` | **79** operaciones en **67 paths** (65 paths `/api/v1` + `/` + `/health`) |
| OpenAPI servido por el backend en 8000 | `GET http://localhost:8000/openapi.json` | **79** operaciones |

Línea base registrada al iniciar la enmienda: **77 / 79**. No hay altas ni bajas: **delta 0**.
Como `backend/` y `database/` no tienen cambios en el working tree, el resultado es estructural,
no una coincidencia de conteo.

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

Esto acredita que **8080 sirve el bundle nuevo** y no una caché vieja. **No acredita todavía el
recorrido visual de AC-40**: eso lo debe ejecutar el usuario con sesión real y base recreada.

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
- **Conclusión:** el recorrido manual de AC-40 exige recrear la base. Esta fase **no** lo hizo.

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

## 8. Pendiente: recorrido manual 4200/8080

**Precondición inexcusable:** recrear la base con la semilla canónica. Borra datos y volumen:

```
docker compose -f docker-compose.yml down -v
docker compose -f docker-compose.yml up -d
```

(alternativa en Windows: `reset-db.cmd` / `reset-db.ps1`). Esperar a que `db`, `backend` y
`frontend` estén *healthy*. La imagen de 8080 ya está reconstruida en esta fase; si no se vuelve
a tocar el frontend, **no hace falta reconstruirla otra vez**. El `4200` se levanta con
`cd frontend && npm start`.

Pasos y conteos esperados (semilla canónica):

1. **Bodeguero demo** `bodeguero.test+clerk_test@example.com` (Sede Maipu):
   - ve **#1, #4, #7 y #8** (4 de los 8 pedidos de la institución);
   - contadores **2 / 0 / 2** (EnRevision / EnCurso / Terminados);
   - **no** ve #2, #3, #5 ni #6; la columna «EnCurso» queda vacía;
   - ve la nota «Solo se muestran los pedidos de tu sede: Sede Maipu.» (sin tilde en «Maipu») y
     ningún selector de sede.
2. **Administrador** (`admin020.test+clerk_test@example.com`, o Camila Fernández):
   - ve **#1…#8** (8 tarjetas) y contadores **4 / 2 / 2**;
   - no ve la nota de alcance.
3. **Solicitante** `diego.munoz@losalpes.cl` (dueño de #1 y #4):
   - ve **#1 y #4**; no se recorta por sede y no ve la nota.
   - Si su identidad Clerk no existe en el entorno, la fila se declara **no ejecutada**; no se
     inventa la cuenta.
4. **`marcela.nunez`** (usuario 7, Bodeguero, Sede Providencia), **solo si su identidad Clerk
   existe**:
   - ve **#2, #3, #5 y #6**; contadores **2 / 2 / 0**; nota con «Sede Providencia».
   - Si no existe, la fila se declara **no ejecutada** y se acredita por componente.
5. **8080:** repetir el humo con las mismas sesiones: el alcance y la nota deben verse igual que
   en 4200. La imagen ya sirve `main-4UARFUHH.js` y el chunk con la regla de sede (ver §6).

**Registro pendiente en este archivo:** tabla de pedidos visibles y contadores por rol, capturas
o anotación del aviso si se fuerza el estado sin sede, y confirmación de que 8080 se recorrió
después de la recreación de la base. Nada de eso se ha ejecutado en esta fase.

## 9. Lo que falta para cerrar la enmienda (no ejecutado aquí)

- Ejecutar el recorrido manual de §8 y anexar sus resultados a este archivo.
- Marcar T17 y el bloque «Cierre de la enmienda §9» en `tasks.md`.
- Marcar AC-31…AC-40 en `spec.md` §9 con la evidencia y actualizar la línea `Estado:` a
  **cerrada** solo si todo está verde.
- Actualizar la fila 004 de `roadmap.md` y `MEMORY.md`.
- Ejecutar el `grep` de coherencia de `AGENTS.md` §8.7 sobre `AGENTS.md`, `MEMORY.md` y
  `.agents/skills/`.
- Resolver, fuera de esta enmienda, los cambios preexistentes del working tree que hoy
  cohabitan los archivos de tickets (029 EC), el componente sin trackear `shared/components/esqueleto/`
  y el `spec.md` vacío de `031-filtro-tickets-sede-bodeguero/`; el diff de §9 queda acotado a lo
  listado en §2.1.
