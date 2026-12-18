# Tareas — Feature 016: Notificaciones in-app y acción pendiente en la tarjeta

**Feature:** `016-notificaciones-in-app/`
**Spec:** [spec.md](spec.md) — aprobada (29/Nov/2026), **27 AC**; enmienda AC-27 (30/Nov/2026)
**Plan:** [plan.md](plan.md) — aprobado (29/Nov/2026); enmienda AC-27 (30/Nov/2026)
**Hito:** 2 — 11/Dic/2026

> **Enmienda AC-27 (30/Nov/2026).** La 016 está implementada hasta T14 y T15 preparada. Se agregan
> **T16** (backend: count + matriz/OpenAPI), **T17** (frontend: servicio + badge) y **T18**
> (evidencia/8080/reviewer). El orden de ejecución es **T1–T14 → T16 → T17 → T18 → T15**; T15
> conserva su número histórico y es el cierre final. No se marca `[x]` en lo no verificado.

> **Granularidad.** La feature toca DDL, backend, frontend y **27 AC**. Con la enmienda AC-27 son
> **18 tareas (T1–T18)**, una por llamada de `@implementer`. T1–T6 forman el **corte vertical**
> (alta → aviso en la campana del Admin → marcar leída → contador 0). T7–T9 completan el catálogo;
> T10–T12 la acción y el frontend; T13–T14 el contrato y los gated; T16–T18 la enmienda AC-27; y
> T15 es el cierre final **después de T18**. Si el coordinador necesita más granularidad, T7 se
> puede partir en T7a (edición) y T7b (aprobación/retiro/confirmación/cambio de estado) sin cambiar
> la spec ni el orden.

## Convenciones

- Cada tarea escribe **primero** la prueba que falla (TDD) y deja en verde el grupo que toca.
- No se relaja un test existente para que pase. Si una expectativa cambia (p. ej. 73 → 76), se
  actualiza el número y se justifica en la tarea y en la evidencia.
- No se añaden dependencias. No se toca la 028, los scripts de `database/` fuera de T1 ni
  `MEMORY.md` antes de T15. `database/README.md` se cierra en T1 y se verifica en T15.
- Cada tarea termina con `pytest` del grupo tocado (o `ng test` para frontend) y un resumen breve
  en la respuesta del implementador.
- Los nombres de archivo y las rutas siguen `docs/spec/stack.md` y `AGENTS.md` §6.

## Orden crítico

```text
T1 → T2 → T3 → T4 → T5 → T6   [corte vertical]
                         └→ T7 → T8 → T9 → T10 → T11 → T12 → T13 → T14
                                                                      └→ T16 → T17 → T18 → T15 [cierre final]
```

T1–T3 son el cuello de botella. T6 es el primer hito demostrable en 4200. T14 (gated) y T15
(8080/documentación) no se adelantan. T15 se ejecuta **después de T18**; la numeración se conserva
para no renumerar las tareas ya implementadas.

---

## T1 — DDL, modelo, semilla y versión `016.1`

**ACs:** AC-1, AC-2.
**Depende de:** nada.
**Estimación:** 1,0 jornada.

**Objetivo:** crear `notificacion` en `control` y en la plantilla tenant, con las columnas, FKs,
checks e índices de §7 de la spec; subir el token a `016.1`, los conteos a 26/23 y el modelo a 22
entidades; dejar la semilla vacía.

**Archivos:**
- `database/01_esquema.sql` (tabla en `control`, plantilla tenant, índices, conteos 26/23).
- `database/02_datos_semilla.sql` (guardia, Fase 3, `v_version_objetivo = '016.1'`).
- `backend/app/core/config.py` (`VERSION_ESQUEMA_OBJETIVO = "016.1"`).
- `backend/app/models/notificacion.py` (nuevo) y `backend/app/models/__init__.py`.
- `database/README.md` (26/23, 22 entidades, `016.1`).
- `backend/tests/funcional/sistema/test_instalacion_limpia_postgres.py` (conteos y versión).
- `backend/tests/funcional/sistema/test_notificaciones_postgres_016.py` (nuevo, primera parte).

**Pruebas primero (TDD):**
- Actualizar `test_instalacion_limpia_postgres.py`: 26 tablas en `control`, 23 por tenant,
  `VERSION_ESQUEMA_OBJETIVO == "016.1"`, `notificacion` en ambos.
- Nuevo gated: columnas, FKs compuestas, checks, índices y tabla vacía en control/tenant.
- SQLite: `Notificacion` registrada en `Base.metadata` y el modelo importable.

- [x] **Hecho cuando:** `docker compose -f docker-compose.yml down -v` + `up -d` arranca sin error;
`control` tiene 26 tablas y cada tenant 23; `version_esquema` vale `016.1` en ambos; la tabla está
vacía; el gated de instalación limpia y el de esquema están en verde.

---

## T2 — Schemas y servicio de notificaciones (escritura y lectura base)

**ACs:** AC-8, AC-9 (base), AC-10, AC-18 (base), AC-22 (paginación).
**Depende de:** T1.
**Estimación:** 1,0 jornada.

**Objetivo:** crear los DTOs y el servicio con el catálogo cerrado, la resolución de destinatarios,
la exclusión del actor, la deduplicación, la composición de textos y el listado/contadores.

**Archivos:**
- `backend/app/schemas/notificacion_schema.py` (nuevo).
- `backend/app/services/notificacion_service.py` (nuevo).
- `backend/tests/funcional/unitarios/test_notificaciones_016.py` (nuevo).
- `backend/tests/funcional/integracion/test_notificaciones_creacion_016.py` (nuevo, base).

**Pruebas primero (TDD):**
- Unitarias: los 9 tipos del catálogo; `MarcarLeidaSolicitud` rechaza `false`/extra; textos
  derivados con actor, asunto, estado y `detalle`; `esperar_stock` no es acción.
- Integración: `crear_evento` inserta una fila por destinatario, excluye al actor, deduplica,
  respeta el dueño Solicitante y el Bodeguero de la sede; no hace `commit`.
- Listado: orden `fecha_creacion DESC, notificacion_id DESC`, `limite`/`desplazamiento`,
  `total`/`no_leidas`, filtro por usuario.

- [x] **Hecho cuando:** las unitarias y la integración base están verdes; `crear_evento` no confirma la
transacción; un `flush` fallido propaga la excepción; el catálogo del código coincide con el
`CHECK` del DDL.

---

## T3 — Endpoints, matriz, capacidad y OpenAPI

**ACs:** AC-3, AC-4, AC-5, AC-6, AC-7, AC-22.
**Depende de:** T2.
**Estimación:** 1,0 jornada.

**Objetivo:** exponer `GET /notificaciones/`, `PATCH /notificaciones/{id}` y
`PATCH /notificaciones/leidas` con el contrato, la matriz y la capacidad `tickets`.

**Archivos:**
- `backend/app/api/v1/endpoints/notificaciones.py` (nuevo).
- `backend/app/api/v1/api.py`.
- `backend/app/core/permisos.py` (tres filas, matriz 76).
- `backend/app/core/capacidades.py` (tres asociaciones a `tickets`).
- `backend/tests/funcional/integracion/test_notificaciones_api_016.py` (nuevo).
- `backend/tests/no_funcional/seguridad/test_notificaciones_seguridad_016.py` (nuevo, base).
- `backend/tests/funcional/unitarios/test_contrato_024.py` (75/73 → 78/76, si se toca en esta
  tarea; el resto se actualiza en T13).

**Pruebas primero (TDD):**
- `GET`: 200, orden, `limite` 1–50/20, `desplazamiento`, 422, 401, 403 Superadmin, 403 capacidad.
- `PATCH /{id}`: 200, sella `fecha_lectura`, idempotente, 404 ajeno/inexistente, 422 por `false` o
  campo extra.
- `PATCH /leidas`: 200, `actualizadas`, `no_leidas` real posterior, idempotente, sin cuerpo.
- Aislamiento por usuario y tenant; `?usuario_id`/`?institucion_id` ignorados.
- `/openapi.json`: 78 entradas, 76 v1 y las tres rutas; contrato por operación.

- [x] **Hecho cuando:** los tres endpoints responden según §8 de la spec; la matriz tiene 76 filas; el
mapa de capacidad tiene las tres rutas en `tickets`; el Superadmin recibe 403; el OpenAPI publica
78/76; la seguridad base está verde.

---

## T4 — Alta: primera notificación y corte backend

**ACs:** AC-8, AC-9, AC-10.
**Depende de:** T3.
**Estimación:** 0,5 jornada.

**Objetivo:** que `POST /tickets/` cree `pedido_creado` para los Administradores de la institución
en la misma transacción, sin cambiar el `201`.

**Archivos:**
- `backend/app/services/ticket_service.py` (`crear_ticket`).
- `backend/tests/funcional/integracion/test_notificaciones_creacion_016.py` (caso alta).
- `backend/tests/funcional/integracion/test_alta_*` (si alguna aserción de filas cambia).

**Pruebas primero (TDD):**
- Alta con dos Administradores → dos filas `pedido_creado`; el Solicitante actor no recibe.
- Alta con un fallo forzado antes del `commit` → ninguna fila.
- El `201` conserva su contrato y el read model; el `detalle` es nulo.

- [x] **Hecho cuando:** la prueba de alta está verde; el `POST /tickets/` sigue devolviendo 201 y las
filas aparecen antes del `commit`; el test de rollback no deja notificaciones.

---

## T5 — Frontend: interfaces y `NotificacionService`

**ACs:** AC-14 (base), AC-16, AC-17.
**Depende de:** T3.
**Estimación:** 1,0 jornada.

**Objetivo:** crear el servicio root de la campana con señales, GET/PATCH, agrupación de la 028 y
estados; añadir las interfaces del contrato.

**Archivos:**
- `frontend/src/app/shared/interfaces/index.ts` (`Notificacion`, respuestas,
  `Ticket.accion_pendiente`).
- `frontend/src/app/core/services/notificacion.service.ts` (nuevo).
- `frontend/src/app/shared/utils/fecha-relativa.ts` (nuevo) y su spec.
- `frontend/src/app/core/services/notificacion.service.spec.ts` (nuevo).

**Pruebas primero (TDD):**
- `GET` con `limite`/`desplazamiento`, señales `noLeidas`/`total`/`notificaciones`.
- `PATCH` de una y todas; el badge se fija al `no_leidas` del servidor (incluido >0).
- 403 → `estado = 'oculta'` sin error visible; `degradado`/`conectado` desde `alEstado`.
- `alCambio(['pedidos','inventario'])` agenda **un** GET con el agrupador (250 ms/1 s);
  `alResincronizar` relee; `detener` cancela y no deja suscripciones.
- `cargarMas` usa el desplazamiento actual; error de red deja `error` y permite reintentar.

- [x] **Hecho cuando:** el spec del servicio está verde; no se abre `EventSource` ni una segunda
conexión; el agrupador evita una petición por frame; `oculta` se activa con 403.

---

## T6 — Campana, panel `<dialog>` y corte vertical en 4200

**ACs:** AC-14, AC-15, AC-17, AC-20 (base).
**Depende de:** T4 y T5.
**Estimación:** 1,5 jornadas.

**Objetivo:** montar la campana en el shell institucional con badge, panel modal, lista, marcar
una/todas y navegación; verificar el corte alta → aviso → lectura → contador 0.

**Archivos:**
- `frontend/src/app/shared/components/campana-notificaciones/` (nuevo: `.ts`, `.html`, `.spec.ts`).
- `frontend/src/app/app.component.html`.
- `frontend/src/app/app.component.ts` (`mostrarCampana`, URL/rol).
- `frontend/src/app/app.component.spec.ts`.

**Pruebas primero (TDD):**
- La campana aparece para Administrador, Bodeguero y Solicitante; no para Superadmin ni en
  `/control`.
- `showModal()` se invoca; `Esc`, backdrop y botón cierran; el foco vuelve a la campana.
- Badge 0 oculto, `99+` desde 100, `aria-live`; lista con no leídas destacadas; vacío/cargando/error.
- Clic en ítem marca leída y navega; «Marcar todas» usa el `no_leidas` real; «Cargar más».
- `app.component.spec.ts` no deja peticiones pendientes de la campana (doble o `flush`).

- [x] **Hecho cuando:** el spec de la campana y el del shell están verdes; en 4200 (backend de T4) un
alta del Solicitante aparece en la campana del Admin, se marca leída y el contador baja a 0; el
panel no queda recortado por el shell.
  - **Estado (29/Nov/2026) — completada con el recorrido manual en 4200.** Campana y panel
    implementados y verdes: `campana-notificaciones.component.spec.ts` **22 SUCCESS** y
    `app.component.spec.ts` **41 SUCCESS**; suite completa **811 SUCCESS / 0 failed**; `ng build`
    limpio (Initial 364,91 kB). `showModal()` en top layer, foco inicial y retorno a la campana,
    `Esc`/backdrop/botón, badge 0/99+, `aria-live`, marcar una/todas con el `no_leidas` real,
    «Cargar más», vacío/cargando/error y pausa por hub degradado están cubiertos por spec. El
    arranque y la parada del servicio viven en la shell (no en el componente): si el componente
    llamara a `detener()` al desmontarse por `oculta`, el estado volvería a `inactivo` y lo
    remontaría en un ciclo de peticiones. **Recorrido confirmado por el usuario el 29/Nov/2026 en
    4200:** el alta del Solicitante apareció en la campana del Admin, la lectura funcionó y el
    contador bajó a 0; el panel no quedó recortado por el shell. No se inicia T7 en esta tarea.

---

## T7 — Ciclo de vida restante: edición, aprobación, retiro, confirmación y cambio de estado

**ACs:** AC-8, AC-9, AC-10, AC-24.
**Depende de:** T4.
**Estimación:** 1,0 jornada.

**Objetivo:** crear las notificaciones de las cinco mutaciones restantes del pedido, con la
audiencia y la exclusión del actor de §5/§9 de la spec.

**Archivos:**
- `backend/app/services/ticket_service.py` (`editar_ticket`, `aprobar_ticket`,
  `registrar_retiro_ticket`, `confirmar_entrega_ticket`, `actualizar_estado_ticket`).
- `backend/tests/funcional/integracion/test_notificaciones_creacion_016.py`.
- `backend/tests/funcional/integracion/test_ciclo_vida_*` (si alguna aserción cambia).

**Pruebas primero (TDD):**
- Edición: Admin edita → dueño; Solicitante edita → Admin(s); actor excluido; Bodeguero no; dos
  ediciones legítimas.
- Aprobación: dueño + Bodeguero de la sede; sin Bodeguero, no crea fila.
- Retiro: dueño + Admin(s); actor Bodeguero excluido.
- Confirmación: Admin(s) + Bodeguero(s); actor Solicitante excluido.
- Cambio de estado: dueño + Bodeguero + Admin no actor; el actor Admin excluido.
- Todas: antes del `commit`, sin filas en 409/422.

- [x] **Hecho cuando:** las cinco pruebas parametrizadas están verdes; cada mutación deja exactamente
las filas esperadas; el actor no aparece; el bus falso no altera el resultado.
  - **Estado (29/Nov/2026):** las cinco mutaciones llaman a `crear_evento` antes del `commit` con el
    tipo y el actor de la identidad; sin identidad no crean filas (TD-3).
    `test_notificaciones_creacion_016.py` **55 passed** (23 casos nuevos de T7): edición Admin → dueño
    y Solicitante → Admin(s) con el actor excluido y el Bodeguero fuera, dos ediciones legítimas sin
    dedupe; aprobación → dueño + Bodeguero de la sede (sin Bodeguero en la sede no crea fila de
    Bodeguero); retiro → dueño + Admin(s) con el Bodeguero actor excluido; confirmación → Admin(s) +
    Bodeguero(s) con el Solicitante actor excluido; cambio de estado → dueño + Bodeguero + Admin no
    actor. Rollback forzado antes del `commit`, 409 y 422 sin filas; el bus falso (sano o caído) no
    altera la respuesta ni las filas. Suite backend **2442 passed / 140 skipped / 0 failed**. No se
    modificó ningún `test_ciclo_vida_*`: sus aserciones no cuentan notificaciones. No se inicia T8.

---

## T8 — Anulación, rechazo y devolución de stock que desbloquea

**ACs:** AC-9, AC-10, AC-25, AC-26.
**Depende de:** T7.
**Estimación:** 1,0 jornada.

**Objetivo:** implementar la matriz de anulación/rechazo por estado de origen y el
`pedido_desbloqueado` de la devolución de stock de un `Cerrado → Anulado`.

**Archivos:**
- `backend/app/services/ticket_service.py` (`_cambiar_a_anulado`,
  `_anular_retiro_administrativo`, `_devolver_stock_de_anulacion`).
- `backend/tests/funcional/integracion/test_notificaciones_anulacion_016.py` (nuevo).
- `backend/tests/funcional/integracion/test_notificaciones_creacion_016.py` (si comparte
  fixtures).

**Pruebas primero (TDD):**
- `EnRevision`: anula el dueño → solo Admin; anula el Admin → solo dueño; rechaza el Bodeguero →
  dueño + Admin; **nunca** Bodeguero.
- `Cerrado`: anula el Admin → dueño + Bodeguero de la sede; `detalle` con el motivo; actor
  excluido.
- `EnCurso` → 409 sin filas; `rechazo` sobre `Cerrado` → 409 sin filas.
- Devolución que cubre otros `EnCurso` → `pedido_desbloqueado` para sus dueños en la misma
  transacción; sin cobertura, ninguna fila; el stock y la auditoría no cambian.

- [x] **Hecho cuando:** la matriz por estado y actor está verde; los 409 no dejan filas; la devolución
que desbloquea crea las filas de los otros pedidos y no toca la lógica de stock.
  - **Estado (29/Nov/2026):** `_cambiar_a_anulado` (rama `EnRevision`) y
    `_anular_retiro_administrativo` (rama `Cerrado`) llaman a `crear_evento` con
    `pedido_anulado`/`pedido_rechazado`, el estado de origen y `detalle=motivo` antes del
    `commit`; `_devolver_stock_de_anulacion` simula la cobertura antes/después del `flush()` y
    llama a `crear_desbloqueos` solo para los **otros** `EnCurso` que pasan a cubiertos.
    `test_notificaciones_anulacion_016.py` **13 passed**: `EnRevision` (dueño → Admin(s);
    Admin → dueño + Admin(s) no actor; rechazo Bodeguero → dueño + Admin; rechazo Admin →
    dueño + Admin(s)), `Cerrado` (dueño + Admin(s) + Bodeguero(s) de la sede, motivo en
    `detalle` y en el mensaje de la campana), `EnCurso` anulación/rechazo y rechazo sobre
    `Cerrado` y confirmación previa → 409 sin filas, devolución con cobertura (una fila por
    `(pedido, dueño)`, nunca el pedido anulado ni un Bodeguero/Admin), sin cobertura (cero
    filas de desbloqueo) y rollback forzado antes del `commit` (sin avisos, sin `ENTRADA`,
    sin cambio de estado y sin fila `stock_sede` creada). El Bodeguero nunca es destinatario
    en `EnRevision`. Con dos Administradores, el no actor sigue recibiendo (spec §5
    «Administrador(es)»/AC-25, ya fijado por T7); la tarea decía «solo el dueño» asumiendo un
    único Admin. Suite backend **2455 passed / 140 skipped / 0 failed** (+13). No se modificó
    ningún test de 013/020/021/028. No se inicia T9.

---

## T9 — Desbloqueo por recepción, entrada manual y exclusión de OC

**ACs:** AC-9, AC-10, AC-23.
**Depende de:** T2 y T8.
**Estimación:** 1,0 jornada.

**Objetivo:** crear `pedido_desbloqueado` solo para los dueños cuando una recepción de OC o una
entrada manual cubre pedidos; no crear nada por emisión/facturación/cancelación de OC.

**Archivos:**
- `backend/app/services/compra_service/recepcion.py`.
- `backend/app/services/inventario_service.py` (`_registrar_movimiento_por_sede`).
- `backend/app/services/ticket_service.py` (si la devolución comparte el helper).
- `backend/tests/funcional/integracion/test_notificaciones_desbloqueo_016.py` (nuevo).

**Pruebas primero (TDD):**
- Recepción que desbloquea N pedidos de M dueños → una fila por `(pedido, dueño)`; el Bodeguero
  actor y otros Bodegueros no reciben.
- Entrada manual `ENTRADA` que cubre → filas de los dueños; `SALIDA` no calcula ni crea.
- Emisión, facturación y cancelación de OC → cero filas; no existe `pedido_cobertura`.
- La publicación 028 sigue después del `commit`; el bus falso no cambia la respuesta.

- [x] **Hecho cuando:** las pruebas de recepción, entrada manual y OC están verdes; el fan-out es por
`(pedido, dueño)`; ningún Bodeguero recibe `pedido_desbloqueado`; los imports diferidos no rompen
la colección de `pytest`.
  - **Estado (29/Nov/2026):** `recepcionar_orden_compra` llama a
    `notificacion_service.crear_desbloqueos` con los tickets de `desbloqueados_ids` **dentro** del
    bloque que ya calcula la cobertura y **antes** de `_confirmar` (misma transacción); solo los
    dueños Solicitantes reciben y sin identidad no crea filas (TD-3).
    `_registrar_movimiento_por_sede` simula la cobertura **antes** de mutar el saldo y solo para
    `ENTRADA` con actor, hace `flush()`, simula otra vez, filtra los que pasan a cubiertos y llama a
    `crear_desbloqueos` antes del `commit`; una `SALIDA` no calcula. La simulación se reutiliza con
    `compra_service.calcular_cobertura_tickets` mediante el import diferido `_cobertura_de_la_sede`
    (TD-11: `compra_service.recepcion` importa `inventario_service`), sin tocar `ticket_service` ni
    la devolución de T8. No se crea ningún aviso por emisión/facturación/cancelación de OC y no
    existe el tipo `pedido_cobertura`. `test_notificaciones_desbloqueo_016.py` **9 passed**:
    recepción de 3 pedidos de 2 dueños → una fila por `(pedido, dueño)` con el Bodeguero actor y los
    demás Bodegueros fuera; recepción sin desbloqueo → cero filas; `ENTRADA` manual que cubre →
    dueños; entrada sin cobertura nueva → cero filas; `SALIDA` con espía que falla si se calcula la
    cobertura → 201 sin filas; emisión/facturación/cancelación → cero filas y `pedido_cobertura`
    ausente del catálogo y de la tabla; publicación de la 028 con un único sobre
    (`recepcion`, dueños desbloqueados) después del `commit`; fallo forzado del aviso → 500, rollback
    del stock/estado y **cero** sobres; bus caído → 200 y filas persistidas. Suite backend
    **2464 passed / 140 skipped / 0 failed** (+9). No se modificó ningún test de 020/021/028. No se
    inicia T10.

---

## T10 — `accion_pendiente` en el backend

**ACs:** AC-12, AC-6 (capacidad).
**Depende de:** T3.
**Estimación:** 1,0 jornada.

**Objetivo:** añadir el campo aditivo a `TicketRespuesta` y calcularlo con la matriz de §6 en
listado, detalle, `201` y campana, respetando `kanban`/`tickets`.

**Archivos:**
- `backend/app/schemas/ticket_schema.py`.
- `backend/app/core/capacidades.py` (`CapacidadesAccion`).
- `backend/app/api/dependencies.py` (`get_capacidades_accion`).
- `backend/app/services/ticket_service.py` (función pura y cálculo en lote).
- `backend/app/api/v1/endpoints/tickets.py` (pasar las capacidades).
- `backend/app/services/notificacion_service.py` (usar el cálculo en lote en el `GET`).
- `backend/tests/funcional/integracion/test_accion_pendiente_016.py` (nuevo).

**Pruebas primero (TDD):**
- Admin + `EnRevision` + `kanban` → `aprobar`; `kanban` apagada → `None`; ticket de otra
  institución → `None`.
- Bodeguero + `EnCurso` + stock + misma sede → `retirar`; sin stock → `esperar_stock`; otra sede o
  `kanban` apagada → `None`.
- Solicitante dueño + `Cerrado` sin confirmar + `tickets` → `confirmar_entrega`; `tickets` apagada
  → `None`; no dueño → `None`.
- El `201` lo calcula; listado y detalle lo exponen; no cambia estado, stock ni confirmación.
- La campana devuelve el campo por ítem con la misma regla.

- [x] **Hecho cuando:** la matriz completa está verde; `/openapi.json` expone el campo; con `kanban`
apagada la campana sigue y solo el campo pasa a `None`.
  - **Estado (29/Nov/2026):** `TicketRespuesta.accion_pendiente` (heredado por el detalle),
    `CapacidadesAccion` frozen (`kanban`, `tickets`) y `get_capacidades_accion` (una lectura de
    `control` por petición, default encendidas si el contexto no resuelve). `ticket_service`:
    `_calcular_accion_pendiente` puro con la matriz exacta de §6 y
    `calcular_acciones_para_tickets` en lote (institución una vez + proceso/stock/confirmación/
    gestores en bloque; sin N+1). `listar_tickets`, `obtener_ticket_detalle`,
    `_respuesta_ticket_con_proceso` y el `201` calculan el campo; `tickets.py` inyecta las
    capacidades en listado, alta, detalle y las mutaciones que devuelven read model (aprobación y
    confirmación). La campana (`GET /notificaciones/`) pasa las capacidades y calcula el campo por
    ítem con la misma regla; `marcar_leida` conserva su contrato. `_acotar_consulta_tickets`
    reutiliza la institución ya resuelta para no duplicar la consulta fija (los topes de no-N+1 de
    `test_tablero_kanban.py` y `test_ticket_proceso_013.py` siguen en 12/15). Nuevo
    `test_accion_pendiente_016.py` **21 passed**: Admin `EnRevision`+`kanban` → `aprobar`, `kanban`
    apagada y ticket de otra institución → `None`; Bodeguero `EnCurso` con stock → `retirar`, sin
    stock → `esperar_stock`, otra sede/`kanban` apagada → `None`; Solicitante dueño `Cerrado` sin
    confirmar → `confirmar_entrega`, `tickets` apagada/no dueño/ya confirmado → `None`; listado y
    detalle lo exponen sin cambiar estado, stock ni confirmación; el `201` HTTP lo incluye (`None`
    para el Solicitante dueño) y el read model del `201` con identidad Admin calcula `aprobar` o
    `None` con `kanban` apagada; la campana por ítem, con `kanban` apagada y sin N+1 (1 aviso vs 3
    con el mismo número de consultas); OpenAPI en los tres DTOs. Se actualizó **solo** la aserción
    de T4 que esperaba `None` en la campana del Admin (`test_notificaciones_creacion_016.py`),
    porque T10 ya calcula la acción; T3 no se tocó. Suite backend
    **2485 passed / 140 skipped / 0 failed** (+21). No se inicia T11.

---

## T11 — Insignia de acción en la tarjeta

**ACs:** AC-13.
**Depende de:** T10.
**Estimación:** 0,5 jornada.

**Objetivo:** presentar `accion_pendiente` en la tarjeta con color + texto + icono accesible, sin
convertir `esperar_stock` en una acción.

**Archivos:**
- `frontend/src/app/features/tickets/tickets.component.ts`.
- `frontend/src/app/features/tickets/tickets.component.html`.
- `frontend/src/app/features/tickets/tickets.component.spec.ts`.

**Pruebas primero (TDD):**
- `aprobar` → ámbar, «Pendiente de tu aprobación», icono; `retirar` → verde, «Pendiente de
  retiro»; `confirmar_entrega` → azul, «Pendiente de confirmar entrega»; `esperar_stock` → neutro,
  «Esperando stock»; `None` → sin insignia.
- `descripcionAccesible` incluye la frase; el icono es `aria-hidden`; el color no es el único
  indicador.
- Un refresh de la 028 con el mismo ticket actualiza la insignia sin recargar.

- [x] **Hecho cuando:** los specs de la tarjeta están verdes y el tablero no cambia su estructura ni sus
3 columnas.
  - **Estado (29/Nov/2026):** `TarjetaKanban` expone `accionPendiente`, `textoAccion`,
    `claseAccion` e `iconoAccion`, resueltos desde `ticket.accion_pendiente` con un mapa cerrado
    (`PRESENTACION_ACCION`): `aprobar` → ámbar/«Pendiente de tu aprobación»/⏳, `retirar` →
    verde/«Pendiente de retiro»/📦, `confirmar_entrega` →
    azul/«Pendiente de confirmar entrega»/✅ y `esperar_stock` → neutro/«Esperando stock»/⏱ (con
    `esAccion: false`, así que la descripción accesible lo rotula «Estado de stock» y no «Acción
    pendiente»). `descripcionAccesible` añade la frase y el `aria-label` del enlace la hereda; un
    valor fuera del contrato omite la insignia en vez de inventar una acción. El template inserta la
    insignia después de la etiqueta de proceso, con texto visible y el icono en un `span
    aria-hidden="true"`, así que el color es refuerzo y no el único indicador. `None` no pinta
    insignia. Los 8 casos nuevos de `tickets.component.spec.ts` cubren los cuatro valores, la
    ausencia con `None`, la frase en `descripcionAccesible`/`aria-label`, la posición tras la etapa,
    las 3 columnas de `data-testid="tablero-pedidos"` y un refresco `inventario` de la 028 que
    actualiza la insignia del mismo ticket sin recargar catálogos ni duplicar la tarjeta. Suite
    frontend **819 SUCCESS / 0 failed** (+8) y `ng build` limpio (Initial total 365,08 kB). No se tocó
    backend, `NotificacionService`, la campana, el panel, `app.component` ni el detalle. Queda para
    el recorrido de cierre (T15/AC-13) la comprobación visual de la insignia en 4200/8080 con los
    tres roles; no bloquea T11. No se inicia T12.
  - **Ajuste visual (29/Nov/2026):** la insignia de acción (`aprobar`, `retirar`,
    `confirmar_entrega`) pasa a una **franja de color a todo el ancho en la parte superior de la
    tarjeta**, antes de la prioridad y del asunto, para separarla de «En revisión»; conserva
    `claseAccion`, el icono `aria-hidden`, el texto visible y `data-testid="insignia-accion"`.
    `esperar_stock` sigue como insignia neutra pequeña después de la etiqueta de proceso
    (`data-testid="insignia-estado-stock"`) y `None` no pinta nada. `descripcionAccesible` no
    cambia. Se actualizó la prueba de posición (la franja es la primera hija del enlace y precede a
    prioridad/asunto; la neutra va después de la etapa y no lleva el tratamiento de franja):
    `tickets.component.spec.ts` **120 SUCCESS**, suite frontend **835 SUCCESS / 0 failed** y
    `ng build` limpio (Initial total 368,52 kB). AC-13 no cambia; T6 quedó entonces pendiente y se cerró después con su recorrido en 4200.

---

## T12 — Frontend completo: dos pestañas, estados y accesibilidad

**ACs:** AC-14, AC-15, AC-16, AC-17, AC-20 (base).
**Depende de:** T5, T6, T11.
**Estimación:** 1,0 jornada.

**Objetivo:** cerrar los bordes de la campana y del panel: dos pestañas, degradado/recuperado,
oculta, foco, teclado, móvil, contraste y ausencia de segunda conexión.

**Archivos:**
- `frontend/src/app/core/services/notificacion.service.spec.ts`.
- `frontend/src/app/shared/components/campana-notificaciones/campana-notificaciones.component.spec.ts`.
- `frontend/src/app/app.component.spec.ts`.
- `frontend/src/testing/funcional/README.md` (índice).
- Ajustes mínimos en los componentes si un test destapa un borde.

**Pruebas primero (TDD):**
- Dos pestañas: marcar en una fija el badge al `no_leidas` del servidor; la otra se reconcilia en
  `alResincronizar`/foco; marcar dos veces no duplica.
- `estado`: `degradado` muestra «Actualizaciones en pausa»; `conectado` recupera y resincroniza;
  `oculta` no pinta la campana; 403 de `tickets` no muestra error.
- Panel: foco atrapado/devuelto, `Esc`, backdrop, `aria-live`, contraste, móvil.
- Inspección de red: una sola conexión SSE y GET agrupados.
- `src/testing/funcional/README.md` incluye los nuevos specs y el total de casos.

- [x] **Hecho cuando:** `ng test` verde; los cinco estados del servicio tienen spec; el panel cumple
foco/teclado/móvil; no se abre una segunda conexión; el índice de pruebas queda actualizado.
  - **Estado (29/Nov/2026):** panel con dos pestañas `role="tablist"`/`tab`/`tabpanel` («Todas» con
    el `total` y «No leídas» con el `no_leidas` del servidor), roving `tabindex`, flechas/Home/End
    con foco, filtrado local de la página y vacío propio por pestaña; el badge y «Marcar todas»
    siguen fijándose al `no_leidas` real (incluido >0 por concurrencia) y repetir no duplica.
    Foco atrapado reforzado en el `<dialog>` (Tab/Shift+Tab en los extremos), retorno a la campana,
    `Esc`/backdrop/botón, `aria-live` del contador, contraste con texto/punto/peso además del color,
    cabecera truncada y pestañas desplazables sin desbordar en móvil. `degradado` muestra el aviso
    sin bloquear y `conectado` lo retira y resincroniza; la shell mantiene la campana en degradado y
    la oculta con 403 de `tickets` sin error visible. Sin segunda conexión: ni `EventSource` ni
    `fetch` propios ni arranque del hub; la campana solo consume `TiempoRealService` y el agrupador.
    Specs: `notificacion.service.spec.ts` **22** (5 nuevos, con dos pestañas y los cinco estados),
    `campana-notificaciones.component.spec.ts` **30** (8 nuevos: pestañas, teclado, foco, aria-live,
    contraste, móvil y pausa), `app.component.spec.ts` **44** (3 nuevos). Suite frontend
    **835 SUCCESS / 0 failed** (+16); `ng build` limpio (Initial total 368,30 kB).
    `src/testing/funcional/README.md` pasa a **49 archivos / 835 casos** e incluye
    `notificacion.service`, `campana-notificaciones` y `fecha-relativa` (el chequeo del índice da 0).
    Queda para T15/AC-20 la comprobación visual de las pestañas en 8080; la de 4200 se confirmó al
    cerrar T6. No se inicia T13.

---

## T13 — Aserciones 73/75, versiones y no regresión del contrato

**ACs:** AC-6, AC-19.
**Depende de:** T3, T10.
**Estimación:** 0,5 jornada.

**Objetivo:** actualizar todas las aserciones absolutas de matriz/OpenAPI y los hardcodes de
versión, y confirmar que la suite existente no regresa.

**Archivos (mínimo; completar con el grep):**
- `backend/tests/funcional/integracion/test_alta_solo_solicitante_007.py`.
- `backend/tests/funcional/integracion/test_ciclo_vida_autorizacion_014.py`.
- `backend/tests/funcional/unitarios/test_contrato_024.py`.
- `backend/tests/funcional/integracion/test_filtros_inventario_018.py`.
- `backend/tests/funcional/integracion/test_detalle_producto_019.py`.
- `backend/tests/funcional/integracion/test_compras_endpoints_020.py`.
- `backend/tests/funcional/integracion/test_cobertura_021.py`.
- `backend/tests/no_funcional/seguridad/test_permisos_endpoint_028.py`.
- `backend/tests/no_funcional/seguridad/test_permisos_retiro_013.py`.
- `backend/tests/funcional/integracion/test_ciclo_vida_aprobacion_013.py`,
  `test_ciclo_vida_confirmacion_013.py`, `test_contrato_usuarios_suministros_012.py`.
- `backend/tests/funcional/sistema/test_instalacion_limpia_postgres.py`,
  `test_validacion_entradas_postgres_027.py`, `test_cobertura_postgres_021.py`,
  `test_catalogo_retiro_postgres_013.py`, `test_metricas_024.py`.

**Pruebas primero (TDD):** el propio cambio de expectativa es la prueba; ejecutar el archivo
afectado antes y después.

- [x] **Hecho cuando:** `grep` de `== 73`, `== 75`, `026.1` y `21 entidades` no deja ninguna aserción
vigente sin actualizar; `pytest` de los grupos tocados está verde; `/openapi.json` publica 78/76.
  - **Estado (29/Nov/2026):** barrido completo de `backend/tests/`. T3 ya había actualizado los
    **21 archivos** con cardinalidades al dejar la suite verde (matriz **76**, OpenAPI **78/76**,
    **26/23** tablas, `016.1`, **22** entidades); T13 revisó ese diff (sin aserciones relajadas) y
    corrige los tres hardcodes narrativos que seguían vigentes: cabecera de
    `test_filtros_inventario_018.py` (§25-28, 73/75 → 76/78), `test_correlacion_024.py` (§4-7,
    75/73 → 78/76 con la 016) y `test_validacion_entradas_postgres_027.py` (§6, «conteos de la 026»
    → conteos vigentes 26/23 y `016.1`). **Grep final:** `== 73`, `026.1`, `21 entidades`,
    `25 tablas` y `22 tablas` → 0; `== 75` → 3, todos justificados: stock 50+25 en
    `test_smoke.py` y `test_publicacion_inventario_028.py`, y `len(previas) == 75` en
    `test_filtros_inventario_018.py` (76 menos la operación de la 018). Las secuencias `73 -> 76`
    que quedan son deltas históricos documentados. **Contrato vivo:** `app.openapi()` **78**
    entradas / **76** v1, `MATRIZ_PERMISOS` **76**, `VERSION_ESQUEMA_OBJETIVO` **`016.1`**; gated
    de instalación limpia confirma **26** en `control` y **23** por tenant. Suite backend **2485
    passed / 140 skipped / 0 failed** (línea base intacta) y grupos tocados **322 passed / 22
    skipped**; gated PostgreSQL con `POSTGRES_TEST_URL` sobre el contenedor `db` (5433, bases
    temporales) **22 passed** (`test_instalacion_limpia_postgres`, `test_validacion_entradas_
    postgres_027`, `test_cobertura_postgres_021`, `test_catalogo_retiro_postgres_013`). Sin
    cambios en `frontend/`, producción ni lógica. Fuera de alcance (T15): el docstring de
    `app/services/control_service.py:547` aún dice «las 22 tablas del tenant». No se inicia T14.
  - **Nota de enmienda AC-27 (30/Nov/2026):** los conteos **76/78** de esta tarea son el estado
    previo a la enmienda; **T16** los actualiza a **77/79** con las aserciones de matriz/OpenAPI.
    No se reescribe el registro histórico de T13.

---

## T14 — Gated PostgreSQL/Redis, concurrencia y bus caído

**ACs:** AC-1, AC-2, AC-4, AC-7, AC-11, AC-18, AC-19.
**Depende de:** T1–T13.
**Estimación:** 0,5 jornada.

**Objetivo:** acreditar en PostgreSQL real lo que SQLite no puede: FKs/checks/índices, aislamiento
multi-tenant, concurrencia de «marcar todas» y persistencia con el bus caído.

**Archivos:**
- `backend/tests/funcional/sistema/test_notificaciones_postgres_016.py` (completar).
- `backend/tests/no_funcional/seguridad/test_notificaciones_seguridad_016.py` (completar).
- `backend/tests/funcional/integracion/test_notificaciones_creacion_016.py` (bus falso).
- Tests gated existentes que se vean afectados.

**Pruebas primero (TDD):**
- Instalación limpia 26/23/`016.1`; FKs compuestas, checks e índices en `pg_indexes`/
  `information_schema`; tabla vacía en control.
- Dos tenants: un id de otro tenant no existe; el listado y el marcado no cruzan.
- Concurrencia: una inserción entre el `UPDATE` de «marcar todas» y el `count` deja `no_leidas > 0`;
  el badge se fija a ese valor.
- Bus simulado caído: la mutación confirma y la fila persiste; la respuesta no cambia.
- Sin endpoint de borrado; la lista pagina más de una página.

- [x] **Hecho cuando:** `POSTGRES_TEST_URL` y `REDIS_TEST_URL` (si están definidos) ejecutan los gated en
verde; sin las variables, se omiten sin romper; la concurrencia y el aislamiento quedan
acreditados.
  - **Estado (29/Nov/2026):** T14 completa los tres archivos de prueba sin tocar producción,
    `database/`, modelos, `VERSION_ESQUEMA_OBJETIVO` ni `frontend/` (sin `ng test`: no hay cambio
    de UI). **Gated PostgreSQL** (`tests/funcional/sistema/test_notificaciones_postgres_016.py`,
    de 5 a **10 tests**): instalación limpia **26 tablas en `control` / 23 por tenant**, token
    **`016.1`** y `notificacion` presente y vacía en ambos; PostgreSQL **rechaza al insertar** tipo
    fuera del catálogo, anulación/rechazo sin `detalle`, `leida` sin `fecha_lectura`,
    `fecha_lectura < fecha_creacion`, usuario/actor inexistente, pedido de otro tenant (FK
    compuesta) e institución de otro tenant, y acepta las filas válidas; **dos tenants** (INST-001
    e INST-002): el listado de cada uno solo trae sus tickets, un id que solo existe en el otro
    tenant responde el **404** oculto en `marcar_leida` y «marcar todas» deja intacta la fila no
    leída del otro esquema; **concurrencia determinista** con `event.listen(db, "after_commit")`:
    un aviso insertado y confirmado en una segunda sesión exactamente entre el `UPDATE` y el
    `count` de `marcar_todas` devuelve `actualizadas=3` y **`no_leidas=1`** (no 0), el `GET`
    posterior devuelve el mismo `1` y `total=4` (el badge se fija al contador real); **paginación**
    con 25 avisos → `limite=20`/`desplazamiento=0` trae 20 y `desplazamiento=20` trae 5, con
    `total=25`, `no_leidas=25`, orden `fecha_creacion DESC` y páginas disjuntas. La estructura de
    FKs compuestas, checks e índices (`information_schema`/`pg_indexes`) sigue cubierta por los
    tests de T1 del mismo módulo. **Bus caído:** el fake de T7–T9 ya acreditaba que la mutación
    conserva su respuesta y sus filas con el bus sano o caído; el caso que faltaba se añade en
    `test_notificaciones_creacion_016.py`
    (`test_con_el_bus_caido_la_campana_relee_el_aviso_confirmado`): tras la aprobación con
    `ConnectionError` el bus no publica nada y el `GET /notificaciones/` del dueño devuelve el
    `pedido_aprobado` persistido (`no_leidas=1`, `leida=false`), que es el camino de relectura de
    AC-11. **Sin borrado:** `test_notificaciones_seguridad_016.py` fija la superficie real del
    router montado en memoria en exactamente `GET /notificaciones/`,
    `PATCH /notificaciones/leidas` y `PATCH /notificaciones/{id}`. **Comandos y conteos:** suite
    SQLite sin variables `2487 passed / 145 skipped / 0 failed` (línea base 2485 + 2 tests nuevos;
    +5 gated omitidos); con `POSTGRES_TEST_URL` el gated de la 016 da **10 passed** y junto a
    `test_instalacion_limpia_postgres.py` **18 passed**; con `REDIS_TEST_URL` el gated de la 028
    (`test_bus_eventos_redis_028.py`, base 15) da **4 passed** (la 016 no añade dependencia de
    Redis: el bus caído se acredita con el fake y se cita el gated existente). Sin las variables
    los gated se omiten sin romper. No se detectó ningún bug de producción. No se inicia T15.

---

## T16 — Backend: contador de acciones pendientes y contrato 77/79

**ACs:** AC-27 (y los conteos de AC-6/AC-19).
**Depende de:** T10, T14 (implementadas).
**Estimación:** 0,5 jornada.

**Objetivo:** exponer `GET /api/v1/tickets/acciones-pendientes` con `{total}` reutilizando
`accion_pendiente` en lote, y dejar la matriz en **77** y `/openapi.json` en **79**.

**Archivos:**
- `backend/app/schemas/ticket_schema.py` (`AccionesPendientesRespuesta`).
- `backend/app/services/ticket_service.py` (`contar_acciones_pendientes`).
- `backend/app/api/v1/endpoints/tickets.py` (ruta estática antes de `/{ticket_id}`).
- `backend/app/core/permisos.py` (una fila nueva).
- `backend/app/core/capacidades.py` (asociación a `tickets`).
- `backend/tests/funcional/integracion/test_acciones_pendientes_016.py` (nuevo).
- Aserciones de matriz/OpenAPI de T13 y `test_accion_pendiente_016.py`.

**Pruebas primero (TDD):**
- Administrador `EnRevision` + `kanban` → cuenta; `kanban` apagada → 0.
- Bodeguero `EnCurso` + stock + misma sede → cuenta; sin stock (`esperar_stock`) → no; otra sede
  → no.
- Solicitante dueño `Cerrado` sin confirmar + `tickets` → cuenta; confirmado/no dueño → no.
- Cuenta **tickets**, no notificaciones; `{total}` sin ids/asuntos; no 404/422.
- 401 sin sesión; 403 Superadmin; 403 `tickets` apagada; ruta estática antes de `/{ticket_id}`.
- Sin N+1 (número de consultas fijo); matriz **77**, OpenAPI **79/77**; actualizar 76/78 y el
  `len(previas) == 75` de `test_filtros_inventario_018.py` a 76.

- [x] **Hecho cuando:** el endpoint responde 200/401/403 con `{total}` correcto por rol/estado/
  sede/stock/capacidad; no hay N+1; la matriz publica 77 y `/openapi.json` 79/77; `pytest` del grupo
  está verde.
  - **Estado (30/Nov/2026):** `AccionesPendientesRespuesta {total}` (aditivo, sin tocar
    `TicketRespuesta`), `ticket_service.contar_acciones_pendientes(db, identidad, capacidades)` que
    reutiliza `_acotar_consulta_tickets` y `calcular_acciones_para_tickets` (proceso en lote, sin
    N+1), y `GET /api/v1/tickets/acciones-pendientes` declarado **antes** de `GET /{ticket_id}` con
    `requiere_operacion`, `requiere_capacidad("GET", ...)`, `get_capacidades_accion` y
    `get_db_negocio`. Filtra candidatos por rol/estado sin join duplicable (`Ticket.estado.has`)
    y cuenta solo `aprobar`/`retirar`/`confirmar_entrega`; `esperar_stock` y `None` no cuentan y
    no se usan `no_leidas` ni la tabla de notificaciones. Matriz **77** (fila para Administrador,
    Bodeguero y Solicitante; Superadmin 403), capacidad `tickets` y `/openapi.json` **79/77**
    (DTO con solo `total`, sin 404/422). `test_acciones_pendientes_016.py` **21 passed**: por rol/
    estado/stock/sede/`kanban`/`tickets`, confirmado/no dueño, avisos que no cuentan, cuerpo
    `{total}`, parametros de alcance ignorados, 401/403, ruta estática, sin N+1, matriz y OpenAPI.
    Se actualizaron las aserciones absolutas 76/78 de T13 y de los modulos de 007/012/013/014/018/
    019/020/021/024/028 a **77/79** (incluido `len(previas) == 75` → **76** en
    `test_filtros_inventario_018.py`); `test_accion_pendiente_016.py` no requirió cambios (no
    asevera cardinalidades) y sigue verde. Suite backend **2508 passed / 145 skipped / 0 failed**
    (línea base 2487 + 21). Sin frontend, sin `database/`, sin modelos, sin cambios de estado/stock/
    notificaciones y sin T17. No se inicia T17.

---

## T17 — Frontend: `AccionesPendientesService` y badge en «Pedidos»

**ACs:** AC-27.
**Depende de:** T16.
**Estimación:** 0,5 jornada.

**Objetivo:** mostrar el número de tickets accionables en el ítem «Pedidos», con actualización por
el hub de la 028 y sin una segunda conexión.

**Archivos:**
- `frontend/src/app/core/services/acciones-pendientes.service.ts` (nuevo) y su spec.
- `frontend/src/app/app.component.ts` / `.html` / `.spec.ts`.
- `frontend/src/app/shared/interfaces/index.ts` (respuesta `{total}`).
- `frontend/src/testing/funcional/README.md` (índice).

**Pruebas primero (TDD):**
- `GET /tickets/acciones-pendientes`; señales `total`, `cargando`, `error`, `oculto`.
- Badge con 0 oculto, `99+` desde 100, `aria-label`/`aria-live`; tres roles; no Superadmin ni
  `/control`; barra expandida y colapsada sin desbordar.
- 403 de `tickets` → `oculto` y sin badge, sin error visible.
- `pedidos`/`inventario`/`alResincronizar` con el agrupador 250 ms/1 s; una sola conexión SSE; sin
  polling ni `EventSource`; `iniciar`/`detener`.

- [x] **Hecho cuando:** `ng test` verde; el badge cumple 0/99+/ARIA/roles; el `GET` se agrupa y no
  abre una segunda conexión; `app.component.spec` cubre la barra colapsada.
  - **Estado (30/Nov/2026):** `AccionesPendientesService` (root) con señales `total`, `cargando`,
    `error` y `oculto`, `obtener()`/`iniciar()`/`detener()` y
    `GET /tickets/acciones-pendientes`; `total` es siempre el valor del servidor y `0` se conserva
    oculto en el badge. 401/403 (capacidad `tickets` apagada o sin sesión) → `oculto`, `total=0` y
    sin error visible, y un `obtener()` posterior no consulta; `detener()` cancela el agrupador y
    las suscripciones y limpia el estado para la sesión siguiente. `iniciar()` se engancha a
    `alCambio(['pedidos','inventario'])` y `alResincronizar` con `crearRefrescoAgrupado`
    (250 ms/1 s): una ráfaga de tres frames produce un solo GET, el tope de 1 s se respeta y no hay
    polling; no arranca el hub, no usa `EventSource` ni `fetch` propia (una sola conexión SSE).
    `AccionesPendientesRespuesta {total}` vive en `shared/interfaces` (aditivo, sin tocar la campana).
    Shell: badge en el ítem «Pedidos» para Administrador/Bodeguero/Solicitante (no Superadmin ni
    `/control`), `0` oculto, `99+` desde 100, `aria-label` del enlace con el número real
    («Pedidos: N acciones pendientes» / «1 acción pendiente»), número visual `aria-hidden` y región
    `aria-live="polite"`. Con la barra expandida va tras el texto; con la barra colapsada se ancla
    al icono en absoluto, sin cambiar el `w-20` del `aside` ni el `py-3` del ítem (`min-w-0`,
    `shrink-0`, `whitespace-nowrap`). La shell inicia/detiene el servicio una vez con la sesión y en
    `ngOnDestroy` (también al cerrar sesión), sin duplicar la campana ni el hub. Specs:
    `acciones-pendientes.service.spec.ts` **16** (nuevo) y `app.component.spec.ts` **57** (13
    nuevos); suite frontend **864 SUCCESS / 0 failed** (+29); `ng build` limpio (Initial total
    **372,32 kB**). `src/testing/funcional/README.md` pasa a **50 archivos / 864 casos** (chequeo del
    índice: 0). No se tocó backend, `database/`, `spec.md` ni `plan.md`. Queda para T18 la
    verificación visual en 4200/8080 con los tres roles y la barra colapsada. No se inicia T18.

---

## T18 — Evidencia, 8080 y preparación de `@reviewer` (AC-27)

**ACs:** AC-27 (apoyo a AC-20/AC-21).
**Depende de:** T16, T17.
**Estimación:** 0,5 jornada.

**Objetivo:** acreditar el contador de acciones en 4200 y 8080, anexar la evidencia y preparar el
paquete de validación para `@reviewer`.

**Archivos:**
- `docs/spec/features/016-notificaciones-in-app/evidencia/README.md` (anexo AC-27).
- Capturas/consola de 4200 y 8080 (sin secretos).
- `docs/spec/features/016-notificaciones-in-app/spec.md` §14 (evidencia de AC-27, solo tras
  verificar).

**Pruebas / verificación:**
- `pytest` (SQLite y gated), `ng test`, `ng build`; `/openapi.json` **79/77** y matriz **77**.
- **4200:** badge de «Pedidos» con los tres roles; 0 oculto; cambia al aprobar/retirar/confirmar;
  no cuenta `esperar_stock`; no abre una segunda conexión; barra colapsada.
- **8080:** reconstruir `frontend` y `up -d --force-recreate frontend`; humo del badge, campana,
  panel y SSE; verificar el hash del bundle.
- Preparar la lista AC-1…AC-27 para `@reviewer`; no marcar `[x]` hasta que valide.

- [x] **Suites automatizadas (30/Nov/2026):** SQLite **2508 passed / 145 skipped / 0 failed**
  (639,09 s); gated PostgreSQL **18 passed** (10 de la 016 + 8 de instalación limpia, 134,51 s);
  gated Redis de la 028 **4 passed** (2,19 s); `ng test` **864 SUCCESS / 0 failed** (15,60 s);
  `ng build` limpio (`main-XN5BDYWJ.js`, **Initial 372,32 kB**, 24,53 s); módulo de la enmienda
  `test_acciones_pendientes_016.py` **21 passed**; specs aislados `acciones-pendientes.service`
  **16** y `app.component` **57**.
- [x] **Contrato y esquema:** `/openapi.json` **79** operaciones (**77** v1 + `/` + `/health`),
  **65** rutas v1 y `GET /api/v1/tickets/acciones-pendientes` publicada; `MATRIZ_PERMISOS` **77**;
  token **`016.1`**, `control` **26** / cuatro tenants **23**, `control.notificacion` con **0**
  filas. Verificado en el backend de Compose y en la BD viva.
- [x] **Evidencia AC-27 anexada:** `evidencia/README.md` §1, §2, §3, §4 (fila AC-27), §5, §6.1, §7,
  §8, §9, §10, §11 y anexo **§12** (endpoint, semántica, matriz 77/OpenAPI 79, badge, tests T16/T17,
  suites, imagen/bundle y confirmación manual del 30/Nov/2026). `spec.md` §14 queda con los **27 AC**
  en `[x]` tras el veredicto y su evidencia vive en el README.
- [x] **8080 reconstruido:** imagen **`bf14c06cfe29`** (antes `71c2d2c8efa1`), contenedor
  **healthy**; bundle **`main-XN5BDYWJ.js`** (34.306 bytes, sha256 `0da35847…93cf7`) idéntico al
  build del host; `GET /` sirve el índice nuevo; `GET /api/v1/tickets/acciones-pendientes` **sin
  token** → **401** a través de nginx; configuración de la 028 intacta.
- [x] **4200 del badge (confirmado por el usuario, 30/Nov/2026):** los tres roles, `0` oculto,
  cambio al accionar (aprobar/retirar/confirmar) y barra colapsada; campana/panel, lectura y franja
  de color. `99+`/ARIA/`esperar_stock`/segunda conexión no se desglosaron en el reporte y quedan
  cubiertos por `app.component.spec.ts`, `acciones-pendientes.service.spec.ts` y
  `test_acciones_pendientes_016.py`. Sin capturas.
- [x] **8080 autenticado (confirmado por el usuario, 30/Nov/2026):** badge, campana/panel, lectura y
  franja de color con la imagen **`bf14c06cfe29`** y el bundle **`main-XN5BDYWJ.js`**; el SSE de
  8080 ya estaba acreditado por el cierre de la 028. Sin capturas.
- [x] **Paquete de `@reviewer`:** lista AC-1…AC-27 preparada y **validada por el coordinador**:
  **`VEREDICTO: APROBADO`** (30/Nov/2026), sin bloqueantes.
- [x] **Hecho cuando:** la evidencia de AC-27 está anexada; 4200 y 8080 muestran el badge correcto;
  `/openapi.json` 79/77 y matriz 77; el paquete de reviewer cubre AC-1…AC-27.
  - **Estado (30/Nov/2026):** T18 **completada** (automatizado + **4200/8080 confirmados por el
    usuario** + **`@reviewer` APROBADO**). No se tocó `backend/app/`, `frontend/src/`, `database/`,
    modelos ni `VERSION_ESQUEMA_OBJETIVO`; solo build, evidencias y documentación.

---

## T15 — Cierre final: 4200/8080, documentación, evidencia y deuda

> **Orden de ejecución:** T15 va **después de T18**. Conserva su número histórico; su bloque se
> mantiene al final para que el cierre sea el último paso.

**ACs:** AC-19, AC-20, AC-21, AC-22, AC-27 (y evidencia de todos los AC).
**Depende de:** T1–T14 y T16–T18.
**Estimación:** 1,0 jornada.

**Objetivo:** cerrar la feature con las suites en verde, el recorrido en los dos puertos, la
documentación sincronizada y la evidencia, incluida la enmienda AC-27.

**Archivos:**
- `docs/spec/features/016-notificaciones-in-app/evidencia/README.md` (nuevo).
- `docs/spec/stack.md` (verificar §1.3/§1.4; sin reescribir la 028).
- `AGENTS.md` §4 (26/23, `016.1`) y §7 (22 entidades).
- `docs/spec/roadmap.md` (fila 016 y «Siguiente feature»; `[x]` solo al cerrar).
- `database/README.md` (si T1 no lo dejó completo).
- `docs/spec/deuda-tecnica.md` (DT-20: retención sin job/borrado; DT-21: observaciones del `@reviewer`).
- `MEMORY.md` (estado, decisiones y aprendizajes; solo al cierre).

**Pruebas / verificación:**
- `pytest` (SQLite), gated PostgreSQL, gated Redis; `ng test` y `ng build`.
- `down -v` + `up -d` y arranque limpio 26/23/`016.1`.
- **4200:** recorrido con los tres roles: alta → campana del Admin; aprobación → Bodeguero; retiro
  → dueño; confirmación → Admin/Bodeguero; anulación y rechazo; desbloqueo por recepción, entrada
  manual y devolución; marcar una/todas; panel; color; dos pestañas; **badge de «Pedidos»** con
  0/99+, roles y barra colapsada.
- **8080:** `docker compose -f docker-compose.yml build frontend` +
  `up -d --force-recreate frontend`; humo de campana, panel, SSE, color y **badge de acciones**;
  verificar el hash del bundle. Se reconstruye **después de T18** y otra vez al cierre.
- `/openapi.json` **79/77** y matriz **77** (AC-27); `016.1`, 26/23 y 22 entidades no cambian.
- `grep` de coherencia de rutas, 25/22, 21 entidades, `026.1`, 73/75/76/78 y de la campana/badge.

- [x] **Suites automatizadas (pre-enmienda, 29/Nov/2026):** SQLite **2487 passed / 145 skipped / 0 failed**; gated
  PostgreSQL **10** de la 016 + **8** de instalación limpia = **18 passed**; gated Redis de la 028
  **4 passed**; `ng test` **835 SUCCESS / 0 failed**; `ng build` limpio (`main-KWTJV6FR.js`,
  Initial **368,52 kB**).
- [x] **Contrato y esquema (pre-enmienda):** `/openapi.json` **78/76**, matriz **76**, `control`
  **26** / tenant **23**, token **`016.1`** y `control.notificacion` vacía. **La enmienda AC-27
  deja el contrato final en 79/77 y matriz 77; se verifica en el ítem siguiente.**
- [x] **Documentación y evidencia (pre-enmienda):** `evidencia/README.md` creada; `stack.md`
  §1.3/§1.4 verificados; `AGENTS.md` §3/§4/§7; `roadmap.md` en `[!]`; `database/README.md`;
  `deuda-tecnica.md` (DT-20); `MEMORY.md`; skills y docstring `control_service.py` corregidos;
  test de cierre de la 028 estabilizado (solo margen de prueba, sin cambio de producción).
- [x] **4200 (pre-enmienda):** campana, panel, lectura, contador a 0, dos pestañas, insignia/franja
  y ajuste visual confirmados por el usuario (T6).
- [x] **Contrato final AC-27:** `/openapi.json` **79/77**, matriz **77** y las aserciones de T13
  actualizadas; `GET /tickets/acciones-pendientes` en 200/401/403. Verificado en T16/T18.
- [x] **Documentación/evidencia AC-27:** anexo en `evidencia/README.md` (§4 y §12) y `roadmap.md`
  con la enmienda; `spec.md` §14 con AC-27 en `[x]` y su evidencia en el README.
- [x] **8080 AC-27:** imagen **`bf14c06cfe29`** healthy, bundle **`main-XN5BDYWJ.js`** y humo
  confirmado por el usuario el **30/Nov/2026** (badge, campana/panel, lectura y franja de color);
  el SSE de 8080 ya se acreditó en el cierre de la 028.
- [x] **Validación AC por AC de `@reviewer`:** AC-1…AC-27 con **`VEREDICTO: APROBADO`**
  (30/Nov/2026); **25 acreditados** y **AC-20/AC-21 parciales aceptados**, sin bloqueantes.
- [x] **Hecho cuando:** todas las casillas de `tasks.md` están marcadas; cada AC de `spec.md` §14
  (AC-1…AC-27) tiene su evidencia; las suites y los dos puertos están verdes; `stack.md`,
  `AGENTS.md`, `roadmap.md`, `database/README.md`, `deuda-tecnica.md` y `MEMORY.md` no tienen
  conteos ni rutas obsoletas; la evidencia está enlazada.
  - **Cierre (30/Nov/2026):** `@reviewer` emitió **`VEREDICTO: APROBADO`** sobre **AC-1…AC-27**,
    sin bloqueantes. **Excepciones aceptadas:** sin capturas; test 028 `+11 → +12` (solo prueba);
    T14 sin gated nuevo para el contador; **DT-20** (retención); `AGENTS.md` sin 77/79 hasta este
    cierre (ya añadido); `tenant_inst_001` con **5 avisos** del recorrido manual. Las
    **observaciones no bloqueantes** quedan registradas como **DT-21** en
    `docs/spec/deuda-tecnica.md`. La feature queda **cerrada** y se marca `[x]` en `roadmap.md`.

---

## Resumen de esfuerzo

| Tarea | Jornadas | Camino crítico |
|---|---|---|
| T1 | 1,0 | Sí |
| T2 | 1,0 | Sí |
| T3 | 1,0 | Sí |
| T4 | 0,5 | Sí |
| T5 | 1,0 | Sí |
| T6 | 1,5 | Sí |
| T7 | 1,0 | Sí |
| T8 | 1,0 | Sí |
| T9 | 1,0 | Sí |
| T10 | 1,0 | Sí |
| T11 | 0,5 | Sí |
| T12 | 1,0 | No (puede solaparse con T8–T10) |
| T13 | 0,5 | Sí |
| T14 | 0,5 | Sí |
| T16 | 0,5 | Sí (enmienda AC-27) |
| T17 | 0,5 | Sí (enmienda AC-27) |
| T18 | 0,5 | Sí (enmienda AC-27) |
| T15 | 1,0 | Sí (cierre final, después de T18) |
| **Total** | **15,0** | |

**Calendario:** 9 jornadas hábiles hasta el 11/Dic. El alcance completo no entra con un solo
implementador; ver `plan.md` §9.3. La enmienda AC-27 suma **1,5** jornadas (T16–T18) y deja el total
en **15,0**; T15 se ejecuta después de T18. La decisión (extender el Hito, paralelizar o enmienda
de spec) se toma el **4/Dic**, con el corte vertical T1–T6 verde. No se recorta ningún AC sin
re-aprobación.
