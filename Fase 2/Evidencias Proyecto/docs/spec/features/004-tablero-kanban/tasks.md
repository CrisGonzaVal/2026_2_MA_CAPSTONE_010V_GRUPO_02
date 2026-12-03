# Feature 004 — Tasks

**Spec:** [`spec.md`](spec.md) (aprobada) · **Plan:** [`plan.md`](plan.md)

17 tareas en orden de dependencia (T11/T12 y **T13…T17** de la enmienda §9 incluidas; la enmienda
aprobada el 02/Dic/2026 añade cinco tareas de verificación sobre las 12 históricas).
Cada casilla se marca `[x]` solo con su `Hecho cuando:` cumplido y la evidencia dejada en la
tarea; si algo falla, la casilla no se marca: se arregla o se documenta el bloqueo.

Leyenda: `[ ]` pendiente · `[x]` hecha y verificada · `[!]` bloqueada (motivo en la línea)

Comandos de verificación (AGENTS.md §5):
- Backend: `cd backend && .venv\Scripts\python.exe -m pytest` (SQLite en memoria, sin contenedor)
- Frontend: `$env:CHROME_BIN = "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"; cd frontend && npx ng test --watch=false --browsers=ChromeHeadless`

---

## T1 — Fixture canónico y tests rojos de flujo (AC-9, AC-10, AC-13, AC-14, AC-15 — red)

- [x] Crear `backend/tests/funcional/integracion/test_tablero_kanban.py` con la fixture `datos_flujo_canonico`
      (apoyada en `datos_base`, patrón de `datos_catalogo_ticket`): 4 estados en orden
      canónico `Pendiente → EnRevision → EnCurso → Cerrado` + helper local de payload.
- [x] Tests rojos: avanzar/retroceder un paso; salto, estado repetido y retroceso desde el
      terminal → 409; estado inexistente → 404; ticket inexistente → 404; ticket+estado
      inexistentes → 404 **de ticket** (orden D-8).
- [x] Línea base: la suite previa sigue en verde (`pytest` → 79 passed) con el archivo nuevo
      fallando solo donde falta implementación (no errores de imports ni fixtures).

**Hecho cuando:** los tests de transición nuevos están en rojo por comportamiento
inexistente, la suite previa queda en verde y `spec.md`/`plan.md` no divergen del código
real (contraste de supuestos).

**Evidencia (2026-10-07):** `pytest` → **4 failed, 83 passed** (87 = 79 previos + 8
nuevos; sin errores de colecta). Rojo exacto donde falta T2: salto, repetido y retroceso
desde terminal responden `200` en vez de `409`; estado inexistente revienta la FK en el
`commit` → `500` en vez de `404` (visto con `cliente_sin_excepcion`). Verde: avanzar,
retroceder, 404 de ticket y orden D-8. Frontend: `ng test` → **40 SUCCESS**.
AC cubiertos en fase red: AC-9, AC-10, AC-13, AC-14, AC-15.

## T2 — Flujo lineal y sellado en `actualizar_estado_ticket` (AC-9, AC-10, AC-13…AC-16, AC-18)

- [x] `ticket_service.py`: carga única del catálogo ordenado; 404 de ticket → 404 de estado →
      409 de flujo (mismo índice, distancia ≠ 1, terminal); sellado por `nombre.casefold()`
      solo si `fecha_cierre is None`; un solo `commit` al final.
- [x] Tests verdes de flujo, sellado (nombre en minúsculas), no sobrescritura y sellado
      inmune a reordenar/recrear el catálogo (AC-18).
- [x] `endpoints/tickets.py`: `description` de `PATCH /{ticket_id}/estado` documenta 404,
      409 y sellado; sin lógica en el endpoint.

**Hecho cuando:** `pytest` completo en verde y `grep -rn "ESTADO_CERRADO_ID" backend/app`
→ la constante sigue (su borrado es T5) pero ya no gobierna ningún comportamiento.

**Evidencia (2026-10-07):** rojo primero: `test_tablero_kanban.py` → 8 failed
(los 4 de T1 + 3 de sellado con id 3 / `CERRADO` / reentrada + 1 de OpenAPI), 5 passed.
Implementado en `actualizar_estado_ticket()` y `description` del PATCH → **`pytest` →
92 passed** (79 previos + 13 de la 004; `test_smoke` INGRESADO→CERRADO sigue verde) y
`ng test` → **40 SUCCESS**. `grep -rn "ESTADO_CERRADO_ID" backend/app` → **0**: la
constante se borró de `ticket_service.py` (plan §1, fila del archivo; el comportamiento
queda gobernado solo por `casefold()`), anticipando el grep de AC-25; solo queda el
comentario de `tests/conftest.py` (T5). Verificado también que `/openapi.json` del PATCH
menciona 404, 409 y `fecha_cierre` (test `test_el_contrato_del_patch_documenta_404_409_y_sellado`).
AC verdes: AC-9, AC-10, AC-13, AC-14, AC-15, AC-16, AC-18.

## T3 — Alta en `Cerrado` sella su fecha (AC-17)

- [x] Test rojo: `POST /tickets/` con estado `CERRADO` devuelve `fecha_cierre` con valor;
      con estado normal, `None`. Implementar en `crear_ticket()` (recuperar el estado con
      `db.get`, no solo comprobar existencia) → verde.

**Hecho cuando:** el test de AC-17 pasa y `pytest` completo queda en verde.

**Evidencia (2026-10-07):** test `test_crear_ticket_en_cerrado_sella_fecha_cierre` agregado en
`test_tablero_kanban.py` (líneas 368-383); implementado en `crear_ticket()` con `db.get(EstadoTicket, estado_id)`
y `casefold() == "cerrado"` antes del `try` → **`pytest` 93 passed** (92 previos + 1 nuevo de T3)
y `ng test` **40 SUCCESS**. AC-17 cubierto.

## T4 — `listar_tickets`: orden explícito y sin N+1 (AC-27)

- [x] Tests rojos: `GET /tickets/` ordenado `fecha_creacion DESC, ticket_id DESC` (empate
      incluido); conteo de queries con `before_cursor_execute` que **no crece** de 1 a 3
      tickets con detalles.
- [x] Implementar `select()` + `selectinload(detalles).selectinload(producto)` +
      `order_by` (plan §3.4); filtro `estado_id` con `is not None`.
- [x] `description` de `GET /tickets/` documenta el orden.

**Hecho cuando:** los tests de AC-27 pasan, el N+1 por ticket desapareció y `pytest`
completo queda en verde.

**Evidencia (2026-10-07):** rojo primero con los tests
`test_listar_tickets_ordena_por_fecha_desc_y_ticket_id_desc` y
`test_listar_tickets_no_hace_consultas_por_ticket` → `2 failed, 93 passed` (el orden salía
por rowid ascendente `[1,2,3]` en vez de `[3,2,1]`; el conteo de queries crecía `4 → 6`, no
constante). Implementado en `listar_tickets()` con `select()` +
`selectinload(Ticket.detalles).selectinload(DetalleTicket.producto)` +
`order_by(fecha_creacion DESC, ticket_id DESC)` y `estado_id is not None` → **`pytest` 95
passed** (79 previos + 16 de la 004) y `ng test` **40 SUCCESS**. El conteo de queries queda
constante (1 y 3 tickets: mismo número, ≤ 4). AC-27 cubierto. Nota: el rojo del N+1 fue
`6 vs 4` y no `7 vs 3` porque los tres tickets comparten producto y el lazy `many-to-one` se
resuelve desde el identity map; la aserción es de igualdad, así que es insensible al valor.

## T5 — Previos en verde y limpieza de comentarios (AC-25 parcial)

- [x] Verificar sin reescribir: `test_smoke`, `test_modal_ticket`, `test_transaccion_ticket`
      siguen verdes (el de smoke transiciona INGRESADO→CERRADO, adyacente en su catálogo).
- [x] Borrar `ESTADO_CERRADO_ID` y su comentario de `ticket_service.py`; reescribir los
      comentarios que fijan el id 4 en `database/02_datos_semilla.sql` (L45-48, L220-221) y
      la nota de `tests/conftest.py` (L104-107). **Ni una coma de DDL ni de datos.**

**Hecho cuando:** `grep -rn "ESTADO_CERRADO_ID" backend database` → 0; `git diff` sobre
`01_esquema.sql` y los INSERT de la semilla → vacío (solo comentarios cambiados); `pytest`
completo en verde.

**Evidencia (2026-10-07):** `grep "ESTADO_CERRADO_ID"` en `backend/app`,
`backend/tests/conftest.py` y `database` → **0 resultados** (la constante se había borrado ya
en T2; aquí cayeron los comentarios). `git diff --stat` del proyecto: solo
`backend/tests/conftest.py` (docstring de `datos_base`) y `database/02_datos_semilla.sql`
(2 bloques de comentario); `git diff -- database/01_esquema.sql` → **vacío** y el
`INSERT INTO estado_ticket (4, 'Cerrado', ...)` queda idéntico (AC-26 respetado).
`pytest` → **95 passed, 1 warning** (preexistente); los previos
`test_smoke` + `test_modal_ticket` + `test_transaccion_ticket` → **62 passed**. AC-25 parcial.

## T6 — Tablero real: carga, columnas y tarjetas (AC-1, AC-2, AC-4)

- [x] Tests rojos en `tickets.component.spec.ts`: columnas = estados del catálogo en orden,
      agrupación por `estado_id`, orden `fecha_creacion DESC` con empate por `ticket_id`,
      tarjeta con asunto/prioridad/solicitante/fechas.
- [x] `tickets.component.ts`: quitar los datos demo; cargar `catalogos` + `tickets` al
      construir el componente; `columnas` como `computed` (plan §3.6); estados de carga y
      error del tablero (§7).
- [x] `tickets.component.html`: columnas y tarjetas reales, reemplazando el bloque demo.

**Hecho cuando:** `ng test` verde con los tests de T6 y `grep -n "INGRESADO'" tickets.component.ts`
→ 0 (ningún vocabulario de muestra); el docstring de "datos de muestra" también se actualizó.

**Evidencia (2026-10-07):** rojo primero (superficie pública final con lógica vacía, para que el
rojo fuera de comportamiento y no de compilación): `ng test` → **33 FAILED, 12 SUCCESS**
(`Expected one matching request for .../tickets/catalogos, found none`). Implementado:
`cargarTablero()` con `forkJoin(obtenerCatalogos(), obtenerTickets())` en el `constructor()`,
`reintentarTablero()`, `columnas` como `computed` (una por estado en orden, incluidas vacías;
agrupación por `estado_id`; orden `fecha_creacion DESC` y empate `ticket_id DESC`), modelo
`TarjetaKanban` resuelto (asunto, prioridad tolerante a `Alta`/`Media`/`Baja` con clase neutra,
solicitante, `fechaCreacion`, `fechaCierre` solo si existe) y `DatePipe`; `abrirModal()` reutiliza
el catálogo ya cargado. Catálogo de estados vacío → `errorTablero` propio (distinto del de red).
Eliminado el tablero demo y su docstring de "datos de muestra". Verde: `ng test` → **TOTAL: 45
SUCCESS** (+5 de T6), `pytest` → **95 passed** (backend intacto). `grep` de
`INGRESADO|EN PREPARACIÓN|DESPACHADO|ENTREGADO|datos de muestra` en componente y template → **0**.
Tests reescritos por el cambio de contrato (catálogos ya no se piden solo al abrir el modal):
`no debe pedir catalogos antes de abrir el modal`, `debe pedir los catalogos al abrir el modal`,
`debe distinguir el error de catalogos del de guardado`, `debe limpiar el estado de catalogos al
reabrir el modal` y el demo `debe conservar los datos de muestra` (eliminado). AC-1, AC-2 y AC-4
cubiertos.

## T7 — Filtros, contadores y estados vacíos (AC-3, AC-5, AC-6, AC-7)

- [x] Tests rojos: filtro de prioridad; búsqueda case/acentos-insensible, con `%`/`_`
      literales y vacío = sin filtro; intersección; contadores tras filtrar; vacío con
      mensaje diferenciable del error.
- [x] Implementar señales de filtro y el filtrado dentro del `computed` de columnas
      (plan §3.5) + barra de filtros en el template.

**Hecho cuando:** `ng test` verde con los tests de AC-3, AC-5, AC-6 y AC-7.

**Evidencia (2026-10-07):** rojo primero (superficie pública con lógica vacía): `ng test` →
**7 FAILED, 45 SUCCESS**, fallos de comportamiento (`Expected null to be 1`,
`Expected 6 to be 3`, etc.). Implementado: `filtroPrioridad = signal<number|null>(null)` y
`busqueda = signal('')`; filtrado dentro del `computed` de columnas (intersección
prioridad ∧ búsqueda, plan §3.5) con `normalizar()` (`NFD` + sin diacríticos + `toLowerCase`
+ `trim`), así `%` y `_` son literales por construcción; `hayFiltros` para diferenciar el
vacío por filtros del vacío normal; barra de filtros (`<select>` "Todas las prioridades" +
`<input type="search">`) y `@empty` por columna con dos mensajes. Contadores = `tarjetas.length`
ya filtrado (AC-3). Verde: `ng test` → **TOTAL: 52 SUCCESS** (+7 de T7); `pytest` →
**95 passed** (backend intacto). AC-3, AC-5, AC-6 y AC-7 cubiertos.

## T8 — Botones de transición y movimiento con éxito (AC-9, AC-10, AC-11, AC-12, AC-19)

- [x] Tests rojos: ningún control en el estado terminal; sin "retroceder" en el primero;
      nunca se ofrecen saltos; con éxito, el `PATCH` mueve la tarjeta de columna y actualiza
      contadores sin recarga; botón deshabilitado mientras el envío está en curso.
- [x] Implementar `mover()` con `enProceso` (Set de tickets) y la visibilidad de botones
      por índice en el catálogo (plan §3.6).

**Hecho cuando:** `ng test` verde con los tests de AC-9 a AC-12 y AC-19.

**Evidencia (2026-10-07):** rojo primero (superficie pública con lógica vacía): `ng test` →
**6 FAILED, 52 SUCCESS**, todo dentro de `transiciones del tablero` y por comportamiento
(`Expected true to be false` en primer/terminal, `Expected null to be 2`, `found none` en el
`PATCH`). Implementado: `TarjetaKanban` con `puedeRetroceder` / `puedeAvanzar` /
`estadoAnteriorId` / `estadoSiguienteId` / `enProceso` resueltos por índice en el catálogo
(terminal → ningún control, AC-11; primer estado sin retroceso; ids contiguos, sin saltos,
AC-12); señal `enProceso = signal<Set<number>>` con guarda anti doble envío; `mover()` que en
`next` reemplaza el ticket con `.map` inmutable (la tarjeta cambia de columna y los contadores
se recalculan **sin** `GET /tickets/`, AC-19) y en `error` solo libera el id (la alerta y la
reconsulta son T9); `moverAnterior()`/`moverSiguiente()` para el template, botones con
`[disabled]="tarjeta.enProceso"` y `aria-label` único. Verde: `ng test` → **TOTAL: 58
SUCCESS** (+6 de T8); `pytest` → **95 passed** (backend intacto). AC-9, AC-10, AC-11, AC-12 y
AC-19 cubiertos.

## T9 — Rechazos, alerta, reconsulta y alta reflejada (AC-8, AC-20)

- [x] Tests rojos: con `409`/`404`/error de red la tarjeta **no** se mueve, aparece
      `role="alert"` y se emite la reconsulta `GET /tickets/`; el ticket creado desde el
      modal aparece sin recargar y se excluye si los filtros activos no lo admiten.
- [x] Implementar el manejo de error de `mover()` y la inserción de la respuesta de `POST`
      en `tickets()` (plan §3.6, D-7).

**Hecho cuando:** `ng test` verde con los tests de AC-8 y AC-20.

**Evidencia (2026-10-07):** rojo primero (superficie pública con lógica vacía, tras un primer
rojo de compilación por `errorMovimiento` inexistente): `ng test` → **5 FAILED, 58 SUCCESS**
(`Expected null to be 'Transición no permitida por el flujo'`, `... 'Ticket no encontrado'`,
`... 'No se pudo cambiar el estado'`, `found none` en la reconsulta y `Expected false to be
true` en los dos de AC-8). Implementado: señal `errorMovimiento` (distinta de `errorTablero`)
y rama `error` de `mover()` que fija el `detail` del backend (o un texto propio para 500/red),
libera el id y llama a `reconsultarTickets()` (solo `GET /tickets/`, sin repedir catálogos);
la tarjeta no se toca con la respuesta fallida. Alta del modal: la respuesta del `POST` se
inserta en `tickets()` con `.update` (AC-8) y el `computed` de columnas la admite o la excluye
según los filtros activos (D-6); alerta `role="alert"` en el template, sin duplicar la de alta.
Verde: `ng test` → **TOTAL: 63 SUCCESS** (+5 de T9); `pytest` → **95 passed**. Cuatro tests del
modal se ajustaron para devolver un `Ticket` completo en el `flush` del `POST` (ahora el
componente consume la respuesta íntegra). AC-8 y AC-20 cubiertos.

## T10 — Cierre: suites, recorridos y documentación (AC-21…AC-26)

- [x] **AC-21** `pytest` → verde (número final anotado) y `ng test` → `TOTAL: N SUCCESS`.
- [x] **AC-22** `npx ng build` de producción compila.
- [x] **AC-23** Recorrido en 4200 contra backend real: columnas con tickets semilla, avanzar
      y retroceder con escritura real, y el 409 de dos pestañas (spec AC-23, receta exacta).
- [x] **AC-24** `docker compose -f docker-compose.yml build frontend && up -d frontend` y
      recorrido de humo en 8080 (`AGENTS.md` §8.6).
- [x] **AC-25** Fila 004 cerrada en `roadmap.md`; `MEMORY.md` actualizado;
      `grep -rn "ESTADO_CERRADO_ID" backend frontend database MEMORY.md` → 0
      (`docs/spec/` fuera, es registro histórico).
- [x] **AC-26** `git diff` sin cambios estructurales en modelo ni datos de scripts; sin
      dependencias nuevas en `requirements.txt` ni `package.json`.
- [x] Coherencia final (`AGENTS.md` §8.7): grep de rutas citadas en `AGENTS.md`,
      `MEMORY.md` y `.agents/skills/` por la 004.

**Evidencia de cierre (2026-10-13):** AC-23: recorrido funcional en 4200 contra el backend
real, con avance y retroceso verificados por `SELECT` y 409 de dos pestañas. AC-24: 8080
tras `docker compose -f docker-compose.yml build frontend` +
`up -d --force-recreate frontend`; `up -d` solo no recreaba el contenedor porque `latest`
apuntaba a otro image ID que el contenedor vivo. AC-25: grep → 0, `MEMORY.md` actualizado y
fila 004 cerrada en `roadmap.md`. Suites finales: `pytest` → **95 passed, 1 warning
preexistente**; `ng test` → **63 SUCCESS**. Build de producción exitoso (inicial 312.80 kB,
chunk lazy 65.38 kB). AC-26: sin cambios en esquema ni dependencias; semilla solo con
cambios de comentarios. §8.7: coherencia de las rutas citadas verificada.

**Hecho cuando:** los 6 AC tienen su evidencia pegada en esta tarea, todas las casillas
anteriores están en `[x]` y ninguna ruta citada quedó obsoleta. Ese es el único momento de
marcar la fila 004 en el roadmap.

## T11 — Frontend: filtro de periodo y orden, con pruebas (AC-28, AC-29, AC-30)

**Depende de:** T10 (suites y cierre históricos en verde) y de la aprobación de `spec.md` §8.
**Archivos:** `frontend/src/app/features/tickets/tickets.component.ts`, `.html` y `.spec.ts`.
**Verificación:** `$env:CHROME_BIN = "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"; cd frontend && npx ng test --watch=false --browsers=ChromeHeadless`.

- [x] Tests rojos primero en `tickets.component.spec.ts`: reloj fijo con
      `jasmine.clock().mockDate(new Date(2026, 10, 28, 15, 0, 0))` y fixture de tickets de hoy,
      3, 10, 40 y 400 días; matriz de `todo`/`hoy`/`semana`/`mes`/`anio`, bordes exactos (inicio
      incluido, `inicio - 1 ms` excluido), sin cota superior y sin recorte por `fecha_cierre`.
- [x] Tests rojos de orden: «Más recientes» por defecto (`fecha_creacion` DESC, empate
      `ticket_id` DESC), «Más antiguos» (ASC, empate `ticket_id` ASC), dentro de cada columna y
      también en «Terminados»; cambiar solo el orden no emite peticiones ni altera contadores,
      `hayFiltros` o el vacío.
- [x] Tests rojos de combinación y alta: periodo ∧ prioridad ∧ búsqueda antes de agrupar;
      contadores `tarjetas.length`; vacío por filtros con solo el periodo activo; el `POST` con
      `fecha_creacion` actual aparece bajo cualquier periodo vigente, ordenado y sujeto a los
      otros filtros; al remontar vuelven `todo` y `recientes`.
- [x] Implementar `filtroPeriodo` y `orden` como señales, el helper puro
      `inicioDePeriodo(periodo, ahora)` y la cadena de `columnas` del plan §7.2–§7.5 (periodo
      antes de agrupar; orden después, por columna); `hayFiltros` incluye el periodo.
- [x] Plantilla: dos `<select>` nativos con `<label>` visible «Periodo» y «Orden», valores
      estables (`todo/hoy/semana/mes/anio`, `recientes/antiguos`), Tailwind y sin CSS embebido
      (plan §7.6).

**Hecho cuando:** los tests nuevos estaban en rojo antes de implementar y ahora pasan;
`tickets.component.spec.ts` queda en verde y la suite completa de `ng test` termina con
**0 FAILED**. No se reescriben AC-2, AC-6 ni AC-7. `inventario` no aplica: el cambio es solo del
tablero de tickets y su suite no se toca.

**Nota de fase (T11 ejecutada el 28/Nov/2026).** Implementado solo el tablero de tickets.
- **Archivos:** `tickets.component.ts` (tipos `PeriodoTablero`/`OrdenTablero`, helper
  `inicioDePeriodo`, señales `filtroPeriodo`/`orden`, periodo en `columnas` antes de agrupar,
  comparador por columna y `hayFiltros` con periodo), `tickets.component.html` (dos `<select>`
  con `data-testid` estable y `<label>` visible, `sm:flex-wrap` en la barra) y
  `tickets.component.spec.ts` (15 pruebas nuevas con reloj fijo y fixtures relativos).
- **Comandos y conteos:** `npx ng test --watch=false --browsers=ChromeHeadless
  --include=…tickets.component.spec.ts` → **103 SUCCESS**; suite completa → **700 SUCCESS, 0
  FAILED** (baseline 685 + 15). No se ejecutó `ng build` ni se reconstruyó 8080: T11 es
  exclusivamente de pruebas; T12 hará build y puertos.
- **Rojas curadas:** (1) la primera corrida falló por la API nueva aún inexistente
  (`filtroPeriodo`/`orden`/`inicioDePeriodo`), que era el rojo esperado; (2) tras implementar,
  dos pruebas fallaron por fixtures: la prueba del helper dejaba abiertas las dos peticiones del
  arranque y la prueba de alta conservaba `busqueda='papel'`, que excluía al ticket 101 de la
  comprobación de orden. Se corrigieron con `cargarPeriodo()` y limpiando la búsqueda antes de
  comprobar el orden.
- **Decisiones no cubiertas por el plan:** se añadieron `data-testid="filtro-periodo"` y
  `data-testid="filtro-orden"` solo para selectores de prueba estables; `cambiarPeriodo` y
  `cambiarOrden` ignoran valores fuera de los catálogos mediante `PERIODOS_TABLERO`/
  `ORDENES_TABLERO`; la barra usa `sm:flex-wrap` para no romper móvil. No se tocó
  `ticket.service.ts`, backend, `database/`, `stack.md`, la 013/018 ni el 8080.

## T12 — Verificación y evidencia de la enmienda (AC-28…AC-30)

**Depende de:** T11.
**Alcance:** verificación funcional y documental. No crea feature nueva: la 004 conserva su
cierre histórico (AC-1…AC-27 intactos) y esta enmienda se registra como adición.

- [x] `ng test` completo sin `FAILED` y `ng build` de producción compila sin errores.
- [x] Recorrido funcional en 4200 con backend real: los cinco periodos, ambos órdenes,
      combinación con prioridad y búsqueda, contadores y vacío, y un alta visible bajo un periodo
      activo.
- [x] 8080: `docker compose -f docker-compose.yml build frontend` +
      `up -d --force-recreate frontend`; humo de los dos selectores y de un periodo.
- [x] Evidencia en `docs/spec/features/004-tablero-kanban/evidencia/README.md` (nuevo): nombres
      de tests, conteos de suite, build, capturas y resultado de los dos puertos.
- [x] Fila 004 de `roadmap.md` anotada con la enmienda del 27/Nov/2026 sin borrar su cierre
      original; `MEMORY.md` actualizado; línea `Estado:` de `spec.md` actualizada a la enmienda
      aprobada/cerrada con el enlace a la evidencia; grep de coherencia de rutas y textos
      (`AGENTS.md` §8.7).
- [x] Confirmar que no se creó feature nueva, que `spec.md` §8, `plan.md` §7 y estas tareas no
      divergen del código y que `stack.md` sigue intacto.

**Hecho cuando:** los 3 AC tienen su evidencia pegada en esta tarea, todas las casillas de T11
están en `[x]`, la suite y el build están en verde, los dos puertos se recorrieron, el grep no
dejó rutas obsoletas, la línea `Estado:` refleja el cierre y la fila 004 registra la enmienda sin
reescribir su cierre.

**Nota de fase (T12 ejecutada el 28/Nov/2026).** Cierre verificado.
- **Suites/build:** spec del tablero **103 SUCCESS**; `ng test` completo **700 SUCCESS / 0
  FAILED**; `ng build` limpio, bundle **`main-K4LJUM5F.js`**, Initial **340,27 kB**.
- **4200 (Administrador):** Todo 4/3/4=11; Hoy 0/0/0 con vacío por filtros; Semana 4/1/2=7;
  Mes/Año 4/3/4=11. Orden: recientes `[2,1,3,4]` / `[11,5,6]` / `[10,9,7,8]`; antiguos
  `[4,3,1,2]` / `[6,5,11]` / `[8,7,9,10]`. Combinación Semana + Alta + «Toner» → `#2`.
- **4200 (Solicitante):** alta #12 «Cierre T12 periodo y orden» el 28/Nov 03:38; Hoy 1/0/0,
  Semana/Mes/Año/Todo 1/1/2; Terminados recientes `[10,9]` / antiguos `[9,10]`. En la vista
  institucional del Administrador, Todo/Recientes En Revisión `[12,2,1,3,4]` y Antiguos
  `[4,3,1,2,12]`.
- **8080:** imagen `sha256:f39aaf…` idéntica a la construida y recreada con
  `--force-recreate`; sirve **`main-K4LJUM5F.js`**; `main-SHBQMIGH.js`, `main-6T35N3WS.js`,
  `main-IRJLFDU6.js` y `main-72C5Q3DY.js` → 404; Solicitante Todo/Recientes 1/1/2 y
  Hoy/Antiguos 1/0/0.
- **Documentación:** `004/evidencia/README.md` §1–§7; `spec.md` AC-28…AC-30 marcados y
  `Estado:` actualizado; fila 004 del roadmap anotada; `MEMORY.md` actualizado. Capturas
  `t12-01`, `t12-02` y `t12-03`.
- **Decisiones no cubiertas por el plan:** la matriz de periodos se recorrió con Administrador
  (visión institucional de 11 pedidos) y el alta con Solicitante (rol habilitado); se capturaron
  ambos tableros y el humo 8080. No se tocó backend, `database/`, `ticket.service.ts`,
  `stack.md`, la 013/018 ni el refactor externo de la 012. No queda pendiente de T12.
- **Nota de corrección post-validación (veredicto APROBADO).** Se pulieron los cuatro
  menores detectados: (1) docstring de `tickets.component.ts` corregido —el alta inserta el
  `201` en `tickets()` sin reconsultar (AC-8), sin referencia a H-3—; (2) `tasks.md` pasa a
  **12 tareas**; (3) la matriz del Administrador queda fechada **antes del alta de #12**
  (Todo 4/3/4, Hoy 0/0/0, Semana 4/1/2) y **después** pasa a 5/3/4, 1/0/0 y 5/1/2; (4) los
  selects de periodo/orden llevan `id`/`name` (`filtro-periodo`/`periodo`,
  `filtro-orden`/`orden`) y `for` en el label, y se añadieron `id`/`name` a los campos
  preexistentes de la barra y del modal para eliminar el aviso de Chrome. Se añadió la
  prueba del **domingo 29/Nov** y del **cruce al 1/Dic** (lunes 30/Nov). Verificación:
  spec del tablero **104 SUCCESS**, suite completa **701 SUCCESS / 0 FAILED**, build
  **`main-KSHSOEG4.js`** (Initial 340,27 kB), 8080 con imagen `sha256:985ef…`, bundle
  nuevo 200, anteriores 404, selects con `id`/`name` y aviso de Chrome eliminado. Capturas
  `t12-01`…`t12-03` siguen vigentes; no cambió la funcionalidad de periodo/orden ni los AC.

---

## Enmienda §9 — alcance del tablero por sede del Bodeguero

**Spec:** `spec.md` §9 (D-13…D-20, AC-31…AC-40), **aprobada el 02/Dic/2026**. **Plan:** `plan.md` §8.
Cinco tareas (T13…T17) en orden de dependencia. Ninguna marca AC en `spec.md` hasta T17; no se
declara la enmienda cerrada antes del cierre.

Comandos de la enmienda (AGENTS.md §5):
- Frontend: `$env:CHROME_BIN = "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"; cd frontend && npx ng test --watch=false --browsers=ChromeHeadless` (añadir `--include=…tickets.component.spec.ts` en T13–T16).
- Build: `cd frontend && npx ng build`.
- Backend: `cd backend && .venv\Scripts\python.exe -m pytest`.

## T13 — Tests rojos del alcance por sede (AC-31…AC-38)

**Depende de:** aprobación de §9 (cumplida).
**Alcance:** solo `frontend/src/app/features/tickets/tickets.component.spec.ts` y la superficie
mínima del componente (`AlcanceTablero`, `calcularAlcance`, señal `alcance` y getters) para que el
rojo sea de comportamiento y no de compilación.

- [x] Crear el `describe('alcance del tablero por sede del Bodeguero (AC-31…AC-38)')` y los
      helpers `crearIdentidadBodeguero(sede_id, nombre)` y `ticketConSede(ticket, sede_id?)`.
- [x] Fixture de dos sedes: dos pedidos de la sede 1, dos de la sede 2, uno con `sede_id: null` y
      uno **sin la propiedad** (`omitir`), repartidos entre `EnRevision`, `EnCurso` y «Terminados»
      para comprobar contadores.
- [x] Casos rojos de **AC-31**: Bodeguero 1 solo ve #1/#4; no ve sede 2; contadores por columna;
      ausencia de selector de sede.
- [x] Casos rojos de **AC-32**: Bodeguero con `sede: null` y con `sede` omitida; no hay tablero ni
      barra de filtros; texto literal del aviso; no se presenta como vacío; un error de carga
      conserva mensaje y reintento.
- [x] Casos rojos de **AC-33**: Administrador ve el lote completo (incluidos `null`/`undefined`);
      Solicitante con `sede` no nula ve solo sus pedidos y no se acota; rol desconocido no activa
      alcance; sin parámetros nuevos.
- [x] Casos rojos de **AC-34**: Bodeguero excluye `sede_id: null` y la propiedad omitida; el
      Administrador los conserva.
- [x] Casos rojos de **AC-35**: intersección con prioridad, periodo y búsqueda antes de agrupar;
      contadores y vacíos; limpiar filtros de usuario no recupera otras sedes; orden de §8 sobre lo
      visible; `hayFiltros()` conserva su semántica.
- [x] Casos rojos de **AC-36**: nota literal con el nombre de la sede para el Bodeguero; ausente en
      Administrador/Solicitante; aviso sin sede; visibilidad real (no `sr-only`/`hidden`) y
      comprobación de fuente (sin `styles`/`styleUrls` ni `<style>`).
- [x] Casos rojos de **AC-37**: el doble del hub emite `pedidos`/`inventario`, se relee un lote
      mixto y solo queda la sede; se conservan filtros, orden y búsqueda; sin segunda conexión;
      carga/error intactos.
- [x] Casos rojos de **AC-38**: las dos peticiones del arranque no llevan `sede_id`,
      `institucion_id` ni cabeceras de ámbito; el alta tampoco; no se agregó endpoint/DTO.
- [x] Regresión de **D-20**: tras `identidad.set(null)` con un alcance de sede ya resuelto, el
      tablero conserva la sede; al volver una identidad de otra sede, recalcula.

**Hecho cuando:** los casos nuevos fallan por comportamiento ausente (no por imports ni
compilación), los tests previos del tablero siguen en verde y la superficie mínima no aplica todavía
el filtro ni la plantilla. Evidencia: salida de `ng test` con el conteo de rojos esperados.

**Nota de fase (T13 ejecutada el 02/Dic/2026).** Fase roja completada.
- **Archivos:** `frontend/src/app/features/tickets/tickets.component.spec.ts` (nuevo `describe`
  con 16 casos, helpers `crearIdentidadBodeguero`/`crearIdentidadBodegueroSinSede`/`ticketConSede`
  y fixtures `TICKETS_SEDE`, `TICKETS_PROPIOS`, `TICKETS_SEDE_FILTROS`) y
  `tickets.component.ts` (superficie mínima: `AlcanceTablero`, `calcularAlcance`, señal `alcance`
  en `sin-identidad`, `esBodegueroSinSede`, `nombreSede` y `mostrarTablero`). Sin cambios en
  `tickets.component.html`, `ticket.service.ts`, backend ni `database/`.
- **Comando:** `npx ng test --watch=false --browsers=ChromeHeadless
  --include=…tickets.component.spec.ts` → **16 FAILED, 123 SUCCESS** (139 = 123 previos + 16
  nuevos). Suite completa → **16 FAILED, 934 SUCCESS**; los 16 rojos son exclusivamente del bloque
  T13. Los 123 tests previos del tablero y los 934 de la suite quedan en verde.
- **Rojos por AC (16):** AC-31 «el Bodeguero con sede solo ve los pedidos de su sede»; AC-32 «el
  Bodeguero sin sede ve el aviso y ningún pedido», «el Bodeguero con la sede omitida también queda
  en el aviso» y «un error de carga conserva mensaje y reintento aunque no haya sede»; AC-33 «el
  Administrador conserva todos los pedidos de la institución», «el Solicitante con sede conserva su
  vista sin recorte por sede» y «un rol desconocido no activa el alcance del Bodeguero»; AC-34 «el
  Bodeguero excluye los pedidos con sede nula o ausente»; AC-35 «el alcance se combina con periodo,
  prioridad y búsqueda y ajusta contadores y vacío», «limpiar los filtros de usuario no amplía el
  alcance» y «el orden de §8 sigue aplicándose solo a las tarjetas visibles»; AC-36 «la nota de
  alcance muestra el nombre de la sede y solo la ve el Bodeguero»; AC-37 «el refresco del hub
  reaplica el alcance sin perder filtros»; AC-38 «el tablero no envía parámetros de sede ni de
  institución» y «el alta de pedidos tampoco envía la sede ni la institución»; D-20 «conserva el
  último alcance de sede y recalcula al volver otra sede». Todos fallan por comportamiento ausente
  (`alcance` en `sin-identidad`, columnas sin filtro, aviso/nota inexistentes), no por compilación.
- **Desviación menor:** el contraste de AC-34 «el Administrador conserva `null`/omitida» y la
  ausencia de nota en Administrador/Solicitante (AC-36) se verifican dentro de los casos de AC-33 y
  AC-36 respectivamente, para que todo el bloque nuevo quede en rojo; no se añadieron casos verdes.
  `calcularAlcance` se implementó completo en T13 (superficie mínima) y queda sin cablear a la
  señal: inicialización desde identidad, `effect` y filtro en `columnas()` son de T14.

## T14 — Implementación del alcance en el componente (AC-31, AC-33, AC-34, AC-35)

**Depende de:** T13.
**Alcance:** `tickets.component.ts` únicamente.

- [x] Declarar `AlcanceTablero` y `calcularAlcance(identidad, anterior)` según `plan.md` §8.2;
      `identidad === null` conserva el anterior; rol distinto de `Bodeguero` → `todos`; Bodeguero con
      sede → `sede`; Bodeguero sin sede → `sin-sede`.
- [x] Inicializar `alcance` con la identidad actual y declarar `autenticacion` **antes** de la
      señal; añadir el `effect` de sincronización con `allowSignalWrites: true`. No tocar el
      `effect` del `<dialog>`.
- [x] En `columnas()`, devolver `[]` para `sin-sede`/`sin-identidad` y filtrar por
      `ticket.sede_id === alcance.sede.sede_id` cuando es `sede`, **antes** del filtro de periodo,
      prioridad y búsqueda. La igualdad estricta excluye `null`/`undefined`.
- [x] Mantener `hayFiltros()` sin el alcance, los contadores como `tarjetas.length` y los mensajes
      de vacío actuales; el orden de §8 se aplica después de agrupar.
- [x] Añadir `esBodegueroSinSede`, `nombreSede` y `mostrarTablero` como `computed` derivados.
- [x] Ajustar el test existente `el Bodeguero no ve el botón de alta` si su identidad con
      `sede: null` cambia el estado de la vista; no reescribirlo si sigue verde.

**Hecho cuando:** los casos de AC-31, AC-33, AC-34 y AC-35 pasan; los de AC-32, AC-36 y AC-37
pueden seguir rojos por la plantilla/refresco; no se emite ninguna petición nueva y `hayFiltros()`
no cambia. Evidencia: `ng test --include=…tickets.component.spec.ts` con el subconjunto verde.

**Nota de fase (T14 ejecutada el 02/Dic/2026).** Alcance cableado en el componente.
- **Archivos:** solo `frontend/src/app/features/tickets/tickets.component.ts`: `autenticacion` se
  declara antes de `alcance` (se retiró la inyección duplicada de más abajo) e inicializa la señal
  con `calcularAlcance(this.autenticacion.identidad(), { tipo: 'sin-identidad' })`; `effect` de
  sincronización en el constructor con `{ allowSignalWrites: true }` (no lee `alcance()`, no escribe
  con identidad `null` y el `effect` del `<dialog>` no se tocó); `columnas()` devuelve `[]` para
  `sin-sede`/`sin-identidad` y aplica el alcance de sede por igualdad estricta **antes** del
  periodo, la prioridad y la búsqueda. Sin cambios en `tickets.component.html`,
  `ticket.service.ts`, backend ni `database/`.
- **Comandos y conteos:** `npx ng test --watch=false --browsers=ChromeHeadless
  --include=…tickets.component.spec.ts` → **4 FAILED, 135 SUCCESS** (139 = 123 previos + 16
  nuevos); suite completa → **4 FAILED, 946 SUCCESS** (950); `pytest -q` → **2575 passed, 145
  skipped** (sin cambios de producción en backend).
- **Verde:** AC-31, AC-33, AC-34, AC-35, AC-37 y AC-38, y la regresión D-20. Los 123 tests previos
  del tablero siguen verdes; `el Bodeguero no ve el botón de alta` (identidad Bodeguero con
  `sede: null`) sigue verde sin ajuste: el alcance `sin-sede` deja `columnas()` en `[]`, pero el
  caso solo comprueba la ausencia del botón de alta, que depende de `puedeCrearPedido()`.
- **Rojos esperados (4, todos por plantilla, T15):** AC-36 «la nota de alcance muestra el nombre de
  la sede y solo la ve el Bodeguero» y AC-32 «el Bodeguero sin sede ve el aviso y ningún pedido»,
  «el Bodeguero con la sede omitida también queda en el aviso» y «un error de carga conserva mensaje
  y reintento aunque no haya sede». Ningún rojo inesperado.
- **Desviaciones:** AC-37 quedó verde ya en T14 (el refresco reaplica el alcance vía `columnas()`),
  lo que la tarea permite; T16 lo revalidará con su propia suite. No se marcó ningún AC en
  `spec.md` ni se tocó la plantilla.

## T15 — Nota de sede, aviso sin sede y ocultación (AC-32, AC-36)

**Depende de:** T14.
**Alcance:** `tickets.component.html` y los casos de AC-32/AC-36; sin CSS embebido.

- [x] Añadir la nota visible solo cuando `alcance().tipo === 'sede'`:
      `Solo se muestran los pedidos de tu sede: {{ nombreSede() }}.` con `data-testid` estable.
- [x] Añadir el aviso de `sin-sede` con el texto literal de §9 y `role="status"`; **no** pintar
      tablero ni barra de filtros en ese estado.
- [x] Respetar la precedencia: `cargandoTablero` → esqueleto; `errorTablero` → alerta y reintento;
      `sin-sede` → solo aviso; `sin-identidad` → sin tablero ni filtros (defensivo); resto → nota
      (si sede), barra y tablero.
- [x] Mantener la nota/aviso como texto visible en el flujo (no `sr-only`/`hidden`/`display:none`),
      sin depender solo del color y sin controles nuevos. Sin `styles`/`styleUrls` ni `<style>`;
      solo Tailwind; sin clave nueva en `ICONOS`.
- [x] Ajustar los tests de AC-32/AC-36: visibilidad real, ausencia en Administrador/Solicitante,
      error de carga que conserva su mensaje y reintento.

**Hecho cuando:** AC-32 y AC-36 pasan; el error de carga no se sustituye por el aviso; el aviso no
se presenta como tablero vacío; la comprobación de fuente no encuentra `styles`/`styleUrls` ni
`<style>`. Evidencia: spec del tablero y `ng build` sin CSS embebido.

**Nota de fase (T15 ejecutada el 02/Dic/2026).** Nota, aviso y ocultación en la plantilla.
- **Archivos:** solo `frontend/src/app/features/tickets/tickets.component.html` (numstat final en
  `afea9b1`: +32/−1). No se
  tocó `tickets.component.ts`, `tickets.component.spec.ts`, `ticket.service.ts`, backend,
  `database/`, spec/plan, T16/T17 ni el cierre. No se agregó ninguna clave a `ICONOS`: el aviso usa
  la clave existente `alerta` con `app-icono` (decorativa, `aria-hidden`).
- **Plantilla:** tras `cargandoTablero()` y `errorTablero()` se intercalan `esBodegueroSinSede()`
  (`<div data-testid="aviso-sin-sede" role="status">` con el texto literal de D-19, sin barra ni
  tablero) y `mostrarTablero()` (nota `<p data-testid="nota-alcance-sede">` solo si
  `alcance().tipo === 'sede'`, con `{{ nombreSede() }}`; después la barra y el tablero actuales).
  `sin-identidad` cae sin rama: no pinta tablero ni filtros y no agrega aviso nuevo. El error de
  carga conserva su `role="alert"` y su botón «Reintentar». Sin `styles`/`styleUrls` ni `<style>`;
  solo clases Tailwind (nota `bg-slate-50`, aviso `bg-amber-50/text-amber-900`), texto visible en
  el flujo y portador del mensaje (no solo color), sin controles.
- **Tests:** no hubo que ajustar los casos de AC-32/AC-36 escritos en T13: la plantilla los cumple
  tal cual (texto literal, visibilidad real, ausencia en Administrador/Solicitante, error con
  mensaje y reintento y comprobación de fuente con `ɵcmp.styles` vacío y sin `<style>`).
- **Comandos y conteos:** `npx ng test --watch=false --browsers=ChromeHeadless
  --include=…tickets.component.spec.ts` → **139 SUCCESS, 0 FAILED** (antes 4 FAILED/135);
  suite completa → **950 SUCCESS, 0 FAILED**; `npx ng build` → OK sin advertencias de presupuesto
  (Initial 391,87 kB / 108,35 kB, `tickets-component` 31,04 kB, sin CSS de componente);
  `pytest -q` → **2575 passed, 145 skipped** (sin cambios de producción en backend).
- **AC cubiertos (sin marcar en `spec.md`):** AC-32 y AC-36. Verificada la precedencia: el aviso no
  sustituye al error de carga y el estado sin sede no se presenta como tablero vacío.

## T16 — Refresco 028 y no-regresión de carga/error (AC-37)

**Depende de:** T15.
**Alcance:** `tickets.component.spec.ts` y ajustes mínimos en el componente si el refresco no
reaplica el alcance.

- [x] Test con `TiempoRealServiceFalso`: emitir `pedidos`/`inventario`, responder `GET /tickets/`
      con un lote mixto y comprobar que solo quedan los de la sede, que se conservan filtros, orden
      y búsqueda, y que no hay segunda conexión.
- [x] Comprobar que el refresco silencioso no enciende `cargandoTablero`, no borra tarjetas si
      falla y no muestra pedidos de otra sede en ningún frame.
- [x] Regresión de carga/error: esqueleto, alerta y reintento siguen funcionando; el error no se
      presenta como «sin pedidos».
- [x] Regresión de D-20: identidad perdida después del montaje conserva el último alcance; al
      volver otra sede, recalcula.

**Hecho cuando:** AC-37 pasa y las pruebas existentes de carga, error y refresco siguen en verde;
no se modificó el contrato del hub ni se abrió una segunda conexión. Evidencia: salida focalizada
de `ng test`.

**Nota de fase (T16 ejecutada el 02/Dic/2026).** Refresco 028 y no-regresión verificados; solo se
endureció la cobertura, sin cambios de producción.
- **Archivos:** solo `frontend/src/app/features/tickets/tickets.component.spec.ts`. No se tocó
  `tickets.component.ts`, `tickets.component.html`, `ticket.service.ts`, backend, `database/`,
  spec/plan, T17 ni el cierre. Sin cambios de producción: `ng build` y `pytest` no se reejecutaron
  y se reutilizan los conteos de T15 (Initial 391,87 kB; `pytest` 2575 passed / 145 skipped).
- **Caso ajustado — `el refresco del hub reaplica el alcance sin perder filtros (AC-37)`:** además
  del modelo, se comprueba el **DOM** en cada frame con `a[href^="/tickets/"]`: en vuelo y tras el
  `flush` del lote mixto solo están #1/#4/#20 y nunca #2/#5/#21; se repite la comprobación en el
  frame de `inventario`; se conservan búsqueda `sede`, orden `antiguos`, periodo `todo`; una sola
  suscripción (`dominiosSuscritos.length === 1`) y dos callbacks (`suscripcionesActivas === 2`).
- **Caso nuevo — `un fallo del refresco conserva las tarjetas de la sede y no se presenta como «sin
  pedidos» (AC-37)`:** con Bodeguero de la sede 1, un `500` del refresco silencioso conserva la
  misma referencia de `tickets()`, `errorTablero` en `null`, `cargandoTablero` en `false`, sin
  esqueleto ni aviso sin sede, con #1/#4 aún en el DOM y el mismo número de vacíos de columna; no
  aparece «No se pudo cargar el tablero» ni «Ningún pedido coincide con los filtros». Una segunda
  invalidación converge y reaplica el alcance.
- **Regresión de carga/error (sin cambios, verdes en la misma suite):** `AC-29: durante la carga
  pinta el kanban de tres columnas con dos tarjetas cada una` (esqueleto), `un error de carga
  conserva mensaje y reintento aunque no haya sede (AC-32)` (alerta `role="alert"` y reintento) y
  `un fallo de la recarga conserva las tarjetas y no muestra el error global` (028).
- **Regresión D-20 (sin cambios, verde):** `conserva el último alcance de sede y recalcula al volver
  otra sede (D-20)`.
- **Comandos y conteos:** `npx ng test --watch=false --browsers=ChromeHeadless
  --include=…tickets.component.spec.ts` → **140 SUCCESS, 0 FAILED** (139 previos + 1 nuevo); suite
  completa → **951 SUCCESS, 0 FAILED** (950 previos + 1 nuevo). Ningún FAILED en el log.
- **AC cubierto (sin marcar en `spec.md`):** AC-37. `TiempoRealServiceFalso` no abrió conexión
  nueva ni se modificó el contrato del hub (sin cambios de producción).

## T17 — Contrato, suites, evidencia y cierre documental (AC-38…AC-40)

**Depende de:** T13–T16.
**Alcance:** verificación y documentación; no cambia producción salvo correcciones menores
justificadas por un AC.

- [x] **AC-38:** comprobar que `GET /tickets/` y `GET /tickets/catalogos` no reciben `sede_id`,
      `institucion_id` ni cabeceras nuevas; que el alta tampoco; que no hay endpoint/DTO nuevo y que
      matriz/OpenAPI conservan **delta 0** respecto de la línea base (hoy 77/79).
- [x] `pytest` del backend sin cambios de producción; `ng test` completo y `ng build` en verde;
      anotar conteos y bundle.
- [x] Recorrido **4200** con la base vigente, sin recrear (decisión del usuario; **AC-40 parcial
      aceptada**): Bodeguero demo de `INST-001` (Sede Maipu) → 6 tarjetas (#1, #4, #7, #8, #9, #10)
      y **2 / 1 / 3**, sin #2/#3/#5/#6; Administrador → 10 tarjetas y **4 / 3 / 3**. Los conteos
      canónicos de §9.8.1 (4 de 8 y 2/0/2; 8 y 4/2/2) exigen recrear la base y **no se ejecutaron**.
      *(Ejecutado y ratificado por el `@reviewer` el 03/Dic/2026 — ver nota de fase.)*
- [x] **8080:** `docker compose -f docker-compose.yml build frontend` + `up -d frontend`; humo del
      alcance y de la nota; sin reconstruir no se acepta.
- [x] Evidencia en `docs/spec/features/004-tablero-kanban/evidencia/enmienda-sede-bodeguero.md`
      (archivo propio, no el `README.md` de §8): tests, conteos, build, registro de 4200 y 8080
      (confirmación textual del usuario, **sin capturas**), base vigente sin recrear.
- [x] Marcar AC-31…AC-40 en `spec.md` con su evidencia y actualizar la línea `Estado:` a
      **verificada y cerrada (03/Dic/2026) con `@reviewer` APROBADO**; actualizar la fila 004 de
      `roadmap.md` y `MEMORY.md`. **Hecho (03/Dic/2026):** AC-31…AC-40 marcados; `Estado:` de
      `spec.md` y de §9 cerrados; `roadmap.md` y `MEMORY.md` actualizados; AC-40 parcial aceptada.
- [x] `grep` de coherencia (`AGENTS.md` §8.7) sobre `AGENTS.md`, `MEMORY.md` y `.agents/skills/`:
      sin rutas ni afirmaciones obsoletas. No se toca `stack.md`. **Ejecutado el 03/Dic/2026:**
      `AGENTS.md` y `.agents/skills/` sin referencias de la 004; corregida en `MEMORY.md` y
      `roadmap.md` la atribución de los 17 casos a la enmienda §9 de la 004; sin referencias de
      proyecto a la feature retirada (solo coincidencias en datos SVG de `diagram-design`).

**Hecho cuando:** AC-38, AC-39 y AC-40 tienen evidencia pegada en la tarea; las suites y el build
están en verde; 4200 y 8080 se recorrieron; la evidencia propia existe; `roadmap.md` y `MEMORY.md`
están actualizados; el grep no deja rutas obsoletas y la enmienda queda cerrada solo en ese momento.

**Nota de fase (T17 — fase documental ejecutada y cerrada el 03/Dic/2026).** **La enmienda queda
cerrada** con veredicto de `@reviewer` **APROBADO** (AC-31…AC-39 acreditados; **AC-40 parcial
aceptada** por no recrear la base, decisión del usuario).
- **AC-38 y AC-39 (automatizado, 02/Dic/2026):** matriz **77** / OpenAPI **79** (delta 0), dos casos
  de red en verde; `pytest` **2575 passed / 145 skipped / 0 failed**; `ng test` **951 SUCCESS / 0
  FAILED** (spec del tablero **140**); `ng build` limpio con Initial **391,87 kB**
  (`main-4UARFUHH.js`). Evidencia en `evidencia/enmienda-sede-bodeguero.md` §3 y §5.
- **4200 y 8080 (manual, confirmado por el usuario el 03/Dic/2026):** Bodeguero demo
  `bodeguero.test+clerk_test@example.com` (Sede Maipu) → **6 tarjetas** (#1, #4, #7, #8, #9, #10),
  contadores **2 / 1 / 3**, sin #2/#3/#5/#6 (Sede Providencia), nota «Solo se muestran los pedidos
  de tu sede: Sede Maipu» y sin selector; Administrador
  `admin020.test+clerk_test@example.com` → **10 tarjetas** y **4 / 3 / 3**, sin nota. 8080 sirvió la
  imagen reconstruida (`sha256:ef048adb…`, `main-4UARFUHH.js`; evidencia §6). Sin capturas:
  confirmación textual del usuario.
- **La base no se recreó** (decisión explícita del usuario): los conteos canónicos de §9.8.1 (4 de 8
  y 2/0/2; 8 y 4/2/2) **no se ejecutaron**; lo observado coincide exactamente con la proyección de
  §7 para la base vigente. **AC-40 queda parcial aceptada**, con los conteos reales; el `@reviewer`
  ratificó la parcial en su veredicto. Evidencia §8.
- **Documentación de cierre (03/Dic/2026):** AC-31…AC-40 marcados en `spec.md` §9 con su evidencia;
  el `Estado:` de `spec.md` (y de §9) queda en **aprobada (02/Dic/2026) y verificada y cerrada
  (03/Dic/2026) con `@reviewer` APROBADO**; T17 y el bloque «Cierre de la enmienda §9» completos;
  fila 004 de `roadmap.md` y `MEMORY.md` actualizados (incluida la atribución de los 17 casos a la
  enmienda §9 de la 004); `grep` sin referencias obsoletas.
- **Commit del cierre:** solo `.md` (esta evidencia, `spec.md`, `tasks.md`, `roadmap.md` y
  `MEMORY.md`); sin cambios de código.

## Cierre de la enmienda §9

- [x] **AC-31…AC-40** marcados en `spec.md` §9 con evidencia verificable.
- [x] **T13…T17** con todas sus casillas en `[x]` y sus `Hecho cuando:` cumplidos.
- [x] `ng test` completo, `ng build` y `pytest` en verde; conteos y bundle anotados.
- [x] Recorrido **4200** con la base vigente, sin recrear (decisión del usuario; **AC-40 parcial
      aceptada**); conteos reales 6 (2/1/3) y 10 (4/3/3) registrados.
- [x] **8080** reconstruido (`build frontend` + `up -d frontend`) y humo del alcance y la nota.
- [x] Evidencia en `evidencia/enmienda-sede-bodeguero.md` con tests y ambos puertos; **sin capturas**
      (confirmación textual del usuario, excepción aceptada).
- [x] Fila 004 de `roadmap.md` y `MEMORY.md` actualizados; enmienda registrada sin reescribir el
      cierre histórico de la 004.
- [x] `grep` de coherencia sobre `AGENTS.md`, `MEMORY.md` y `.agents/skills/` sin rutas obsoletas.
- [x] Confirmado que no se tocó API, DTO, DDL, semilla, matriz, OpenAPI, detalle, badge, hub,
      dashboard, compras ni inventario.
- [x] **Veredicto `@reviewer` (03/Dic/2026): APROBADO** — AC-31…AC-39 acreditados; AC-40 **parcial
      aceptada** (base no recreada por decisión del usuario). Enmienda cerrada documentalmente.
