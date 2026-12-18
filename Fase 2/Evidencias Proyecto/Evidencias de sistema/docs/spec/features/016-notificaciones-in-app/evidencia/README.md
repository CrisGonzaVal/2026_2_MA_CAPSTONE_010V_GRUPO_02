# Evidencia — Feature 016: Notificaciones in-app y acción pendiente en la tarjeta

**Feature:** `016-notificaciones-in-app/`
**Spec:** [../spec.md](../spec.md) · **Plan:** [../plan.md](../plan.md) · **Tareas:** [../tasks.md](../tasks.md)
**Estado (30/Nov/2026):** **cerrada**; **27 AC** (AC-1…AC-27) con **`@reviewer`: `VEREDICTO:
APROBADO`** (25 acreditados y **AC-20/AC-21 parciales aceptados**, sin bloqueantes). La feature se
marca `[x]` en `roadmap.md` y `spec.md` §14 queda con los 27 AC en `[x]`. Confirmada en **4200** y
**8080** por el usuario el 30/Nov/2026. La evidencia por AC está en §4 y el cierre en §13.

## 1. Resumen y decisiones clave

La 016 añade un **buzón personal y persistente** de los cambios de pedido que involucran a cada
usuario, el contador de no leídas, la campana con su panel y una señal de **acción pendiente** en
la tarjeta.

- **Entidad persistente, no lista derivada.** `Notificacion` es la **22.ª entidad de dominio**;
  la tabla `notificacion` existe en cada esquema tenant y, por paridad estructural, en `control`
  (vacía). Una fila por destinatario y mutación.
- **Creación en la misma transacción.** `notificacion_service.crear_evento(...)` se invoca antes
  del `commit` de cada mutación; si la mutación revierte o responde 409/422 no queda fila. La
  publicación SSE de la 028 sigue **después** del `commit`, best-effort y fail-open. El bus caído
  no borra ni retrasa el aviso.
- **Catálogo cerrado de nueve tipos** (`pedido_creado`, `pedido_editado`, `pedido_aprobado`,
  `pedido_retirado`, `pedido_confirmado`, `pedido_anulado`, `pedido_rechazado`,
  `pedido_cambio_estado`, `pedido_desbloqueado`) con **fan-out por rol, sede y dueño**, **actor
  excluido** y deduplicación por mutación. No hay unicidad global `(tipo, ticket, usuario)`.
- **Texto derivado en lectura.** La fila guarda el hecho y el motivo (`detalle` obligatorio en
  anulación/rechazo); título y mensaje se componen con el ticket, el actor y el estado.
- **Tres endpoints personales.** `GET /api/v1/notificaciones/` (200/401/403/422),
  `PATCH /api/v1/notificaciones/{id}` (200/401/403/404/422) y
  `PATCH /api/v1/notificaciones/leidas` (200/401/403). El contador es del servidor; «marcar
  todas» devuelve el **`no_leidas` real posterior**, no un 0 fijo.
- **Campana y panel.** La campana aparece en la cabecera institucional para Administrador,
  Bodeguero y Solicitante; no para Superadmin ni en `/control`. El panel es un `<dialog>` con
  `showModal()` (top layer), dos pestañas («Todas»/«No leídas»), foco atrapado/devuelto,
  `Esc`/backdrop, badge 0/99+, `aria-live`, «Cargar más» y estados vacío/cargando/error.
- **Sin canal nuevo.** La campana consume el hub de la 028 (`alCambio(['pedidos','inventario'])`,
  `alResincronizar`, `alEstado`) y el agrupador 250 ms/1 s; no abre `EventSource` ni una segunda
  conexión. `estado` cubre `inactivo`, `cargando`, `conectado`, `degradado` y `oculta`.
- **`accion_pendiente` en servidor.** Campo aditivo de `TicketRespuesta` (el detalle lo hereda)
  con valores cerrados `aprobar`, `retirar`, `esperar_stock`, `confirmar_entrega` o `None`;
  respeta la capacidad de la mutación (`kanban`/`tickets`). La tarjeta lo presenta con **franja de
  color + texto + icono** (el color no es el único indicador) y `esperar_stock` como estado
  neutro, no como acción.
- **Contador de acciones en «Pedidos» (AC-27, D-16).** `GET /api/v1/tickets/acciones-pendientes`
  devuelve `{total}`: cuenta **tickets** accionables (`aprobar`/`retirar`/`confirmar_entrega`), no
  avisos ni no leídas, y **excluye** `esperar_stock` y `None`. El badge del menú (0 oculto, `99+`,
  `aria-label`/`aria-live`, expandida/colapsada) se actualiza con el hub de la 028 y el agrupador,
  sin segunda conexión ni polling.
- **Sin dependencias nuevas, sin migraciones y sin tocar la lógica ni el contrato de la 028.**
  El esquema se reconstruye con `down -v` + `up -d`; el token objetivo es **`016.1`**, el DDL
  queda en **26/23** tablas y el modelo en **22 entidades**. Solo se estabilizó el margen de una
  prueba de tiempo de la 028 (ver §8), sin cambio de producción.

## 2. Suites, build e imagen (30/Nov/2026, cierre de T18)

| Suite | Comando | Resultado real |
|---|---|---|
| Backend SQLite (suite completa) | `cd backend && .venv\Scripts\python.exe -m pytest -q` | **2508 passed / 145 skipped / 0 failed**, 639,09 s |
| Gated PostgreSQL 16 — 016 + instalación limpia | `$env:POSTGRES_TEST_URL="postgresql://postgres:postgres@localhost:5433/postgres"; pytest tests/funcional/sistema/test_notificaciones_postgres_016.py tests/funcional/sistema/test_instalacion_limpia_postgres.py -q` | **18 passed** (**10** de la 016 + **8** de instalación limpia), 134,51 s |
| Gated Redis — bus de la 028 | `$env:REDIS_TEST_URL="redis://127.0.0.1:6380/15"; pytest tests/no_funcional/rendimiento/test_bus_eventos_redis_028.py -q` | **4 passed**, 2,19 s |
| Frontend | `$env:CHROME_BIN="…msedge.exe"; npx ng test --watch=false --browsers=ChromeHeadless` | **864 SUCCESS / 0 failed** (Edge 158.0.0.0, 15,60 s) |
| Build de producción | `cd frontend && npx ng build` | **limpio**, 24,53 s; `main-XN5BDYWJ.js`, **Initial total 372,32 kB** |
| Imagen 8080 | `docker compose -f docker-compose.yml build frontend` + `up -d --force-recreate frontend` | imagen **`bf14c06cfe29`**, contenedor **healthy**, bundle **`main-XN5BDYWJ.js`** |

**Cifras anteriores a la enmienda AC-27 (29/Nov/2026), conservadas como línea base:** backend
**2487/145/0**, gated PostgreSQL **18** (215,07 s), gated Redis **4**, `ng test` **835 SUCCESS**,
`ng build` `main-KWTJV6FR.js` con **Initial 368,52 kB**, `/openapi.json` **78/76**, matriz **76**,
imagen **`71c2d2c8efa1`** y bundle **`main-KWTJV6FR.js`**. T16 sumó el módulo de integración del
contador (**+21** casos, base SQLite **2508**); T17 sumó **+29** casos de frontend (base **864**) y
**+3,80 kB** de Initial; T18 reconstruyó la imagen con ese código.

**Casos backend de la 016 en SQLite (187):**

| Módulo | Casos |
|---|---|
| `tests/funcional/unitarios/test_notificaciones_016.py` | 22 |
| `tests/funcional/integracion/test_notificaciones_api_016.py` | 29 |
| `tests/funcional/integracion/test_notificaciones_creacion_016.py` | 56 |
| `tests/funcional/integracion/test_notificaciones_anulacion_016.py` | 13 |
| `tests/funcional/integracion/test_notificaciones_desbloqueo_016.py` | 9 |
| `tests/funcional/integracion/test_accion_pendiente_016.py` | 21 |
| `tests/funcional/integracion/test_acciones_pendientes_016.py` | 21 |
| `tests/no_funcional/seguridad/test_notificaciones_seguridad_016.py` | 16 |
| **Total SQLite** | **187** |

Los **10** gated de PostgreSQL viven en `test_notificaciones_postgres_016.py`; los **4** de Redis
son del bus ya existente de la 028 (la 016 no añade dependencia de Redis y acredita el bus caído
con un doble). Los 145 skipped de la suite SQLite son los módulos gated sin variables de entorno.

**Frontend:** la suite pasa de **758** (cierre de la 028) a **864 SUCCESS** (**835** antes de la
enmienda); **+29** son de AC-27 (`acciones-pendientes.service.spec.ts` **16** y `app.component.spec.ts`
**57**, que incluye los 13 casos del badge). Los specs pre-enmienda de la feature son
`notificacion.service.spec.ts` (**22**), `campana-notificaciones.component.spec.ts` (**30**),
`fecha-relativa.spec.ts` y los casos añadidos a `app.component.spec.ts` y
`tickets.component.spec.ts` (**120**). El índice `src/testing/funcional/README.md` queda en
**50 archivos / 864 casos**.

**Bundle servido por 8080:** comprobado en el sistema de archivos del contenedor
(`/usr/share/nginx/html/main-XN5BDYWJ.js`, **34.306 bytes**, sha256
`0da3584732753171157361b29f748c414169774359fb0d00b7370c622bf93cf7`) y en el `index.html` servido;
`GET /` devuelve el `main-XN5BDYWJ.js`. El build del host (`frontend/dist/frontend-app/browser/`)
produce el **mismo** archivo y el mismo sha256: el hash es determinista. La imagen anterior era
**`71c2d2c8efa1`** (bundle `main-KWTJV6FR.js`).

## 3. Contrato y gobierno

| Comprobación | Resultado real (30/Nov/2026, tras T16/T18) |
|---|---|
| `/openapi.json` | **79 operaciones** (77 v1 + `GET /` + `/health`); **65** rutas v1 |
| Rutas de la 016 | `GET /api/v1/notificaciones/`, `PATCH /api/v1/notificaciones/{notificacion_id}`, `PATCH /api/v1/notificaciones/leidas` y `GET /api/v1/tickets/acciones-pendientes` (AC-27) |
| Códigos por operación | `GET /notificaciones/` **200/401/403/422**; `PATCH /{id}` **200/401/403/404/422**; `PATCH /leidas` **200/401/403**; `GET /tickets/acciones-pendientes` **200/401/403** (sin 404 ni 422) |
| `MATRIZ_PERMISOS` | **77** operaciones; las tres rutas de la campana y el contador → `{Administrador, Bodeguero, Solicitante}`; Superadmin **403** |
| Capacidades | las tres rutas de la campana y el contador → capacidad **`tickets`**; el conjunto cerrado de 7 no cambia; `accion_pendiente` respeta `kanban`/`tickets` |
| Esquema | token **`016.1`**, **26** tablas en `control`, **23** por tenant, **22** entidades de dominio (sin cambios por AC-27) |
| Comprobación viva en la BD de Compose | `control` **26**, los cuatro tenants **23**, `version_esquema` **`016.1`**; `control.notificacion` con **0** filas |
| Dependencias | sin cambios en `requirements.txt` ni `package.json` |

**Valores superados por la enmienda AC-27:** `/openapi.json` **78/76** y matriz **76** eran el
estado pre-enmienda (T13); AC-27 los deja en **79/77** y **77**. El resto de la tabla no cambia.

## 4. Cobertura AC-1…AC-27

Leyenda: **A** = acreditado por tests automatizados; **A+M** = tests + recorrido manual confirmado
por el usuario; **M** = manual/documental; **Parcial** = falta una parte declarada.

**Veredicto `@reviewer` (30/Nov/2026): `APROBADO`.** **25 AC acreditados** y **AC-20/AC-21
parciales aceptados** (sin capturas y sin desglose manual completo; cubiertos por los 187 tests
backend, los 864 de frontend y la inspección viva en 8080). Detalle en §13.

| AC | Evidencia | Estado |
|---|---|---|
| **AC-1** | Gated `test_instalacion_limpia_postgres.py` y `test_notificaciones_postgres_016.py` (26 en `control`, 23 por tenant, `016.1`, `notificacion` vacía en ambos); `VERSION_ESQUEMA_OBJETIVO = "016.1"`; verificación viva en Compose; `database/README.md` | A |
| **AC-2** | Gated de esquema: columnas, FKs compuestas, checks de tipo/detalle/lectura/fechas e índices en `information_schema`/`pg_indexes`; modelo `Notificacion` y `TIPOS_NOTIFICACION` | A |
| **AC-3** | `test_notificaciones_api_016.py` (200, orden `fecha_creacion DESC, notificacion_id DESC`, `limite` 1–50/20, `desplazamiento`, 422/401, DTO con `accion_pendiente`); panel en 4200 | A+M |
| **AC-4** | `test_notificaciones_api_016.py` (200, sella `fecha_lectura`, idempotencia, 404 ajeno/inexistente, 422 por `false`/extra); lectura en 4200 | A+M |
| **AC-5** | `test_notificaciones_api_016.py` (200, `actualizadas`, contador real, idempotencia, sin cuerpo); concurrencia gated (inserción entre `UPDATE` y `count` → `actualizadas=3`, `no_leidas=1`) | A |
| **AC-6** | `test_notificaciones_seguridad_016.py` (403 Superadmin, capacidad `tickets`, aislamiento), contrato **79/77**, matriz **77** (valores 78/76 y 76 superados por AC-27) y aserciones absolutas actualizadas | A |
| **AC-7** | `test_notificaciones_seguridad_016.py` (dos usuarios) y gated de dos tenants (id ajeno → 404 oculto, «marcar todas» no cruza); parámetros de ámbito ignorados | A |
| **AC-8** | `test_notificaciones_creacion_016.py`, `_anulacion_016.py` y `_desbloqueo_016.py`: filas antes del `commit`, rollback forzado, 409/422 sin filas, publicación 028 después | A |
| **AC-9** | Los tres módulos de creación por mutación y estado de origen (alta, edición, aprobación, retiro, confirmación, anulación/rechazo, cambio de estado, recepción, entrada manual, devolución); textos derivados y `detalle` | A (recorrido de los tres roles no reportado completo) |
| **AC-10** | Tests de fan-out: actor excluido, una fila por `(pedido, dueño)`, Bodeguero que recepciona/entra no recibe, dos ediciones legítimas sin dedupe global | A |
| **AC-11** | `test_notificaciones_creacion_016.py::test_con_el_bus_caido_la_campana_relee_el_aviso_confirmado` (mutación confirmada, fila persistida, `GET` posterior la devuelve) y fake de bus sano/caído de T7–T9 | A |
| **AC-12** | `test_accion_pendiente_016.py` (Admin `EnRevision`+`kanban` → `aprobar`; Bodeguero con/sin stock, sede y capacidad; Solicitante dueño `Cerrado` → `confirmar_entrega`; `201`, listado, detalle y campana; no muta estado/stock/confirmación); insignia vista en 4200 | A+M |
| **AC-13** | `tickets.component.spec.ts` (franja/texto/clases/icono `aria-hidden`/`descripcionAccesible` para los cuatro valores, `None` sin insignia, refresco 028, 3 columnas); franja y ajuste visual confirmados en 4200 | A+M |
| **AC-14** | `notificacion.service.spec.ts` y `app.component.spec.ts` (visibilidad por rol, ausencia en Superadmin/`/control`, 403 `tickets` → `oculta`, badge 0/99+, `aria-live`, una sola conexión, agrupador); campana vista en 4200 | A+M |
| **AC-15** | `campana-notificaciones.component.spec.ts` (30: `showModal`, foco atrapado/devuelto, `Esc`/backdrop, pestañas, estados, «Cargar más», navegación, móvil, contraste); panel confirmado en 4200 | A+M |
| **AC-16** | `notificacion.service.spec.ts` (22: dos pestañas, badge fijado al `no_leidas` del servidor, idempotencia, cinco estados) + concurrencia gated; dos pestañas confirmadas en 4200 | A+M |
| **AC-17** | `notificacion.service.spec.ts` (cinco estados y `alEstado`), `app.component.spec.ts` (hub 028, sin `EventSource`), pruebas con hub falso; `degradado`/`recuperado` cubiertos | A |
| **AC-18** | `test_notificaciones_seguridad_016.py` (aislamiento por usuario/tenant, sin PII en logs, superficie sin borrado) | A |
| **AC-19** | Suites **2508/145/0**, gated **18** y **4**, `ng test` **864**, `ng build` limpio (372,32 kB), `/openapi.json` **79/77** y matriz **77** (cifras vigentes tras AC-27); sin dependencias nuevas; sin regresiones en 028/tablero/detalle/dashboard/shell | A |
| **AC-20** | **4200 (29/Nov/2026):** campana, panel, lectura, contador a 0, dos pestañas, insignia/franja y ajuste visual. **4200 y 8080 (30/Nov/2026, confirmado por el usuario):** badge de «Pedidos» con los tres roles, `0` oculto, cambio al accionar y barra colapsada; campana/panel, lectura y franja de color. **8080:** imagen **`bf14c06cfe29`** healthy con el bundle **`main-XN5BDYWJ.js`** | **A+M** |
| **AC-21** | `stack.md` §1.3/§1.4 verificados; `AGENTS.md` §3/§4/§7 (con el contador y 77/79); `roadmap.md` fila 016 en `[x]`; `database/README.md`; `deuda-tecnica.md` (DT-20/DT-21); `MEMORY.md`; este README; grep de coherencia. Contrato vigente **79/77** y matriz **77** (AC-27) | M (parcial aceptado; `@reviewer` APROBADO) |
| **AC-22** | `test_notificaciones_seguridad_016.py` fija la superficie en exactamente `GET /notificaciones/`, `PATCH /notificaciones/leidas` y `PATCH /notificaciones/{id}`; gated de paginación con 25 avisos (20 + 5); **DT-20** | A |
| **AC-23** | `test_notificaciones_desbloqueo_016.py` (emisión/facturación/cancelación de OC → cero filas; `pedido_cobertura` ausente; solo recepción/entrada/devolución crean `pedido_desbloqueado`) | A |
| **AC-24** | `test_notificaciones_creacion_016.py` (Admin edita → dueño; Solicitante edita → Admin(s); actor excluido; Bodeguero fuera; dos ediciones legítimas) | A |
| **AC-25** | `test_notificaciones_anulacion_016.py` (13: `EnRevision` dueño+Admin sin Bodeguero; `Cerrado` dueño+Admin+Bodeguero de la sede; actores excluidos; 409 sin filas) | A |
| **AC-26** | `test_notificaciones_anulacion_016.py` (`Cerrado → Anulado` con devolución que cubre otros `EnCurso` → `pedido_desbloqueado` a sus dueños en la misma transacción; sin cobertura, cero filas; stock/auditoría intactos) | A |
| **AC-27** | `test_acciones_pendientes_016.py` (**21**: por rol/estado/stock/sede/propiedad/`kanban`/`tickets`, `esperar_stock` y `None` fuera, avisos que no cuentan, `{total}` sin ids, alcance ignorado, 401/403/Superadmin, ruta estática, sin N+1, matriz 77/OpenAPI 79); `acciones-pendientes.service.spec.ts` (**16**) y `app.component.spec.ts` (**57**, badge 0/99+/ARIA/roles/colapsada/agrupador/sin segunda conexión); contrato **79/77** y matriz **77**. **4200 y 8080 confirmados por el usuario el 30/Nov/2026** (badge con los tres roles, `0` oculto, cambio al accionar y barra colapsada); el detalle de `99+`/ARIA/`esperar_stock`/segunda conexión queda acreditado por los specs | **A+M** |

## 5. Gated PostgreSQL/Redis (T14)

- **Instalación limpia y esquema:** 26 tablas en `control`, 23 por tenant, token `016.1` y
  `notificacion` presente y vacía en ambos. PostgreSQL rechaza al insertar tipo fuera del catálogo,
  anulación/rechazo sin `detalle`, `leida` sin `fecha_lectura`, `fecha_lectura < fecha_creacion`,
  usuario/actor inexistente, pedido de otro tenant (FK compuesta) e institución de otro tenant;
  acepta las filas válidas.
- **Dos tenants:** el listado de cada uno solo trae sus tickets; un id que solo existe en el otro
  tenant responde **404** oculto en `marcar_leida`, y «marcar todas» deja intacta la fila no leída
  del otro esquema.
- **Concurrencia determinista:** una inserción confirmada entre el `UPDATE` y el `count` de
  `marcar_todas` devuelve `actualizadas=3` y **`no_leidas=1`**; el `GET` posterior devuelve `1` y
  `total=4`. El badge se fija al contador real.
- **Paginación:** 25 avisos → `limite=20`/`desplazamiento=0` trae 20 y `desplazamiento=20` trae 5,
  con `total=25`, `no_leidas=25`, orden `fecha_creacion DESC` y páginas disjuntas.
- **Redis:** el gated del bus de la 028 sigue en **4 passed**; la 016 no añade dependencia de Redis
  y el bus caído se acredita con el fake (AC-11).
- **Sin gated nuevo en la enmienda AC-27:** el contador no toca DDL ni transacciones nuevas; su
  aislamiento por institución/sede/propiedad y su contrato se cubren en SQLite con
  `test_acciones_pendientes_016.py` (21 casos, incluida la comprobación de que el número de consultas
  no crece con los tickets). No se creó deuda por no añadir un gated de PostgreSQL para el conteo.

## 6. Recorrido en 4200 (confirmado por el usuario, 29/Nov/2026)

El usuario confirmó en **4200**, con sesión real y escritura contra la BD:

- la **campana** en la cabecera institucional;
- el **panel** (sin recorte por el shell);
- la **lectura** de un aviso y el **contador a 0**;
- las **dos pestañas** («Todas»/«No leídas»);
- la **insignia de acción en la tarjeta** (franja superior de color) y su **ajuste visual**
  («quedó mejor»).

**No hay capturas nuevas** y no se reportó en esta pasada el ciclo completo de los tres roles
(aprobación → Bodeguero, retiro → dueño, confirmación, anulación/rechazo, desbloqueos). Esa
cobertura queda acreditada por los tests de §4 y por el recorrido que el usuario confirmó; la
validación AC por AC de `@reviewer` decidirá si alguna fila manual requiere precisión adicional.

### 6.1 Badge de «Pedidos» y recorrido de AC-27 en 4200 — confirmado por el usuario (30/Nov/2026)

El usuario confirmó el **30/Nov/2026** en **4200**, con sesión real y escritura contra la BD, el
badge de «Pedidos» y el recorrido de la feature. Lo reportado:

- [x] El ítem «Pedidos» muestra el badge para **Administrador**, **Bodeguero** y **Solicitante**.
- [x] Con **`0`** el badge queda **oculto**.
- [x] El número **cambia al accionar** (aprobar/retirar/confirmar la entrega).
- [x] La **barra colapsada** con el badge quedó confirmada.
- [x] **Campana/panel**, **lectura** con el contador y **franja de color** de la tarjeta siguen
      funcionando.

**No desglosado en el reporte manual** (y por tanto **no marcado como verificado a mano**): el
`99+`, el `aria-label`/`aria-live`, la ausencia del badge en Superadmin/`/control`, la exclusión de
`esperar_stock` y la inspección de red sin segunda conexión. Esos bordes quedan acreditados por
`app.component.spec.ts` (**57**), `acciones-pendientes.service.spec.ts` (**16**) y
`test_acciones_pendientes_016.py` (**21**). **No hay capturas** de este recorrido.

## 7. 8080 — reconstruido en T18 y confirmado por el usuario (30/Nov/2026)

La imagen se reconstruyó el **30/Nov/2026** (después de T16/T17) con
`docker compose -f docker-compose.yml build frontend` y el contenedor se recreó con
`docker compose -f docker-compose.yml up -d --force-recreate frontend`:

- imagen **`bf14c06cfe29`** (`evidenciasproyecto-frontend:latest`, manifest
  `sha256:bf14c06cfe293217eb1eeb8698c794c4e44fe96427b419009ad75eea33296014`; la anterior era
  **`71c2d2c8efa1`**);
- `docker inspect compustock_frontend` resuelve la misma imagen y el contenedor está **healthy**;
- el bundle servido es **`main-XN5BDYWJ.js`** (**34.306 bytes**, sha256
  `0da3584732753171157361b29f748c414169774359fb0d00b7370c622bf93cf7`) y el `index.html` del
  contenedor lo referencia; el build del host genera el mismo hash, así que la imagen no quedó
  desfasada;
- con **Initial 372,32 kB** del build de producción;
- `GET http://localhost:8080/` responde **200** y sirve el `index.html` nuevo;
- `GET http://localhost:8080/main-XN5BDYWJ.js` responde **200** con 34.306 bytes;
- `GET http://localhost:8080/api/v1/tickets/acciones-pendientes` **sin token** responde **401** a
  través de nginx (la ruta existe y está protegida), igual que `GET /api/v1/notificaciones/`
  (**401**). No se tocó la configuración de la 028 (`location = /api/v1/eventos/`, buffering y
  timeouts intactos).

**Confirmación del usuario (30/Nov/2026):** con sesión real en **8080**, sobre la imagen
**`bf14c06cfe29`** y el bundle **`main-XN5BDYWJ.js`**, funcionan el **badge de «Pedidos»**, la
**campana/panel**, la **lectura** con su contador y la **franja de color** de la tarjeta. No se
desglosaron `99+`/ARIA ni una inspección de red; esos bordes quedan acreditados por los specs. El
**SSE** de 8080 ya estaba acreditado por el cierre de la **028** y no se re-verificó en este humo.
**No se registran capturas.**

- [x] Badge de «Pedidos» con los tres roles en 8080 (confirmado).
- [x] Campana/panel, lectura y franja de color en 8080 (confirmado).

**Estado:** `[x]` humo autenticado confirmado el 30/Nov/2026.

## 8. Deuda y limitaciones

- **DT-20 — retención sin job ni borrado.** No hay `DELETE`, archivo ni job de retención; la lista
  se pagina y el `total` es visible. La política de limpieza queda abierta con datos de uso. No se
  duplica en ningún otro documento.
- **Sin canal nuevo.** La campana solo consume el hub de la 028; no hay dominio `notificaciones`,
  `EventSource` propio ni segunda conexión.
- **T13/T14 sin bugs de producción.** El único hallazgo de T13 era el docstring de
  `backend/app/services/control_service.py` («22 tablas del tenant»); se corrigió a **23** y es
  solo comentario, sin cambio de lógica. T14 no detectó defectos.
- **Test 028 flaky estabilizado (T15).** `test_eventos_endpoint_028.py::
  test_el_flujo_se_cierra_en_exp_menos_el_margen` calculaba `exp = int(time.time()) + 11` con
  margen de 10 s, dejando ~1 s que el arranque de `TestClient` podía consumir; falló de forma
  intermitente (3 veces en las corridas de T15). Se amplió el margen **solo en la prueba** a
  `+12` (ventana ~2 s, <5 s que exige la aserción), sin tocar la lógica, la configuración ni el
  contrato de la 028. Tras el ajuste, la prueba pasa 3/3 y la suite completa queda verde. Es una
  desviación declarada: no se modificó producción de la 028.
- **T18 no abre deuda nueva:** es evidencia, suites, build e imagen; no cambia `backend/app/`,
  `frontend/src/`, `database/`, modelos ni `VERSION_ESQUEMA_OBJETIVO`. El badge no añade tabla,
  entidad, versión ni dependencia (D-16).
- **La 016 está cerrada** (30/Nov/2026): `@reviewer` validó **AC-1…AC-27** con **APROBADO**; 4200
  y 8080 fueron confirmados por el usuario el 30/Nov/2026.
- La lógica, la configuración y el contrato de la 028 no se modificaron; solo se estabilizó el
  margen de una prueba de tiempo de la 028 (ver arriba). El tablero, el detalle, el dashboard, el
  shell, `frontend/src/` y `database/` no se modificaron en T15.

## 9. Reproducción

```powershell
# Backend (SQLite, sin contenedores)
cd backend
.venv\Scripts\python.exe -m pytest -q

# Gated PostgreSQL (bases temporales; nunca toca apt_erp)
$env:POSTGRES_TEST_URL = "postgresql://postgres:postgres@localhost:5433/postgres"
.venv\Scripts\python.exe -m pytest tests/funcional/sistema/test_notificaciones_postgres_016.py tests/funcional/sistema/test_instalacion_limpia_postgres.py -q

# Gated Redis (exige terminar en /15; usar 127.0.0.1, no localhost)
$env:REDIS_TEST_URL = "redis://127.0.0.1:6380/15"
.venv\Scripts\python.exe -m pytest tests/no_funcional/rendimiento/test_bus_eventos_redis_028.py -q

# Frontend
cd ..\frontend
$env:CHROME_BIN = "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
npx ng test --watch=false --browsers=ChromeHeadless
npx ng build

# 8080 (reconstruir siempre antes de verificar)
cd ..
docker compose -f docker-compose.yml build frontend
docker compose -f docker-compose.yml up -d --force-recreate frontend

# Contrato
curl.exe -s http://localhost:8000/openapi.json
curl.exe -s -o NUL -w "%{http_code}" http://localhost:8080/api/v1/notificaciones/

# Contador AC-27: 401 sin token a través de nginx y 200 con sesión
curl.exe -s -o NUL -w "%{http_code}" http://localhost:8080/api/v1/tickets/acciones-pendientes

# Módulo de la enmienda AC-27 (21 casos)
cd backend
.venv\Scripts\python.exe -m pytest tests/funcional/integracion/test_acciones_pendientes_016.py -q

# La imagen y el bundle que sirve 8080
docker compose -f docker-compose.yml images frontend
docker exec compustock_frontend sh -c "grep -o 'main-[A-Z0-9]*\.js' /usr/share/nginx/html/index.html"
```

## 10. Documentación sincronizada y grep de coherencia (T15/T18)

| Documento | Cambio / verificación |
|---|---|
| `docs/spec/stack.md` §1.3/§1.4 | Verificado: §1.4 describe entidad/tabla, columnas, FKs/checks/índices, `016.1`, el **contador de acciones y el badge del menú (AC-27)**, la matriz **77**/OpenAPI **79** y la justificación; §1.3 conserva la narrativa de la 028 sin reescribirla. |
| `AGENTS.md` §3 | Bullet de **notificaciones in-app** con los tres endpoints, el **contador de acciones** (`GET /api/v1/tickets/acciones-pendientes`), el badge de «Pedidos», la tabla `notificacion` y **77/79**. |
| `AGENTS.md` §4 | `notificaciones` en `app/api/v1/endpoints/`; **contador de acciones y badge** de «Pedidos»; `database/` en **26** en `control` / **23** por tenant, token **`016.1`**, matriz **77**/OpenAPI **79**. |
| `AGENTS.md` §7 | **22 entidades de dominio** (incluida `notificacion`), sin cambiar las prohibiciones ni las reglas. |
| `docs/spec/roadmap.md` | Fila 016 en **`[x]` Cerrada (30/Nov/2026)** con 27 AC y `@reviewer` APROBADO; «Siguiente feature» = **015**; el bullet del Sprint 7 en `[x]`. |
| `database/README.md` | Verificado: **26/23**, **22 entidades**, token **`016.1`**, `notificacion` vacía y guardia fail-closed. |
| `docs/spec/deuda-tecnica.md` | **DT-20** (retención sin job/borrado) y **DT-21** (observaciones no bloqueantes del reviewer); fecha de revisión 30/Nov/2026. |
| `MEMORY.md` | **016 cerrada** (30/Nov/2026): 27 AC, `@reviewer` APROBADO, suites **2508/864**, contrato **79/77** y matriz **77**, imagen **`bf14c06cfe29`** y bundle **`main-XN5BDYWJ.js`**, badge/campana/franja confirmados, DT-20/DT-21 y **015** como siguiente. |
| `tasks.md` | **0 casillas `[ ]`**: T15 y T18 `[x]`, incluida la validación de `@reviewer`; nota del veredicto y de las excepciones. |
| `.agents/skills/` | `sdd-workflow` y `fastapi-pydantic-v2` en **22 entidades** con `notificacion`; sin rutas rotas ni conteos obsoletos. |
| `backend/app/services/control_service.py` | Docstring **22 → 23** tablas del tenant (solo comentario). |
| `docs/spec/features/016-notificaciones-in-app/evidencia/README.md` | Anexo **§12** (AC-27) y **§13** (veredicto, tabla final, excepciones y observaciones). |

**Grep final (30/Nov/2026):** `AGENTS.md` contiene `notificaciones` en §3 y §4, **22 entidades** en
§3/§7, **26/23** + `016.1` y **77/79** en §4; `.agents/skills/` afirma **22 entidades** con
`notificacion` y no conserva 21 entidades; no quedan afirmaciones vigentes de 25/22, 21 entidades ni
`026.1` fuera de las notas históricas de `stack.md`. En `MEMORY.md` y en este README, la única
mención a 76/78 es la línea base pre-enmienda, marcada como tal. La 016 está **`[x]`** en
`roadmap.md` y la **015** es la siguiente.

## 11. Estado de cierre

- **T6:** `[x]`, con el recorrido de 4200 confirmado por el usuario.
- **T16/T17:** `[x]`; contador backend y badge frontend implementados y verdes.
- **T18:** `[x]` (automatizado + **4200/8080** + **`@reviewer` APROBADO**).
- **T15:** `[x]`; **0 casillas `[ ]`** en `tasks.md`.
- **Roadmap:** fila 016 en **`[x]` Cerrada (30/Nov/2026)**; «Siguiente feature» = **015**.
- **Spec:** `spec.md` §14 con los **27 AC en `[x]`** y estado «cerrada (30/Nov/2026); validación
  `@reviewer`: APROBADO».
- **Siguiente paso:** **015** (informes PDF/Excel). La deuda abierta vive en
  `docs/spec/deuda-tecnica.md` (DT-20/DT-21 y las excepciones de la 016).

## 12. Anexo AC-27 — contador de acciones en «Pedidos» (T18, 30/Nov/2026)

### 12.1 Endpoint y semántica

`GET /api/v1/tickets/acciones-pendientes` responde **200** con
`AccionesPendientesRespuesta {total: int}`. Cuenta **tickets** que requieren una acción del usuario
autenticado, **no** notificaciones ni avisos no leídos; no expone ids, asuntos ni datos de pedidos.

| Rol | Cuenta | Capacidad |
|---|---|---|
| Administrador | Tickets `EnRevision` de su institución (`aprobar`) | `kanban` |
| Bodeguero | Tickets `EnCurso` con `stock_disponible = true`, de su sede (`retirar`) | `kanban` |
| Solicitante dueño | Tickets `Cerrado` sin confirmar la entrega (`confirmar_entrega`) | `tickets` |

- **Excluye** `esperar_stock` (estado neutro) y `None`.
- **Alcance:** el de `GET /tickets/` (institución, sede del Bodeguero y propiedad del Solicitante);
  los parámetros de ámbito enviados por el cliente se ignoran.
- **Errores:** **401** sin sesión; **403** para Superadmin, rol fuera de la matriz o capacidad
  `tickets` apagada; **no** tiene 404 ni 422. Con `kanban` apagada el endpoint sigue en **200** y solo
  desaparecen las acciones de Administrador/Bodeguero.
- **Ruta estática** declarada antes de `GET /tickets/{ticket_id}`.
- **Eficiencia:** una consulta de candidatos acotada + `calcular_acciones_para_tickets` en lote; el
  test fija que el número de consultas no crece con el número de tickets (sin N+1).
- **Implementación (T16):** `AccionesPendientesRespuesta` en `backend/app/schemas/ticket_schema.py`,
  `ticket_service.contar_acciones_pendientes`, ruta en `tickets.py`, una fila nueva en
  `MATRIZ_PERMISOS` (77) y la asociación a `tickets` en `MAPA_OPERACION_CAPACIDAD`. `TicketRespuesta`
  y el contrato de la campana no cambian.

### 12.2 Frontend — badge del menú

`AccionesPendientesService` (root, T17) expone `total`, `cargando`, `error` y `oculto`, con
`obtener()`/`iniciar()`/`detener()`. Un **401/403** deja `oculto` y el badge no se pinta, sin error
visible; `0` no pinta badge y desde **100** muestra **`99+`**.

- **Ubicación:** ítem «Pedidos» del `nav`, para Administrador/Bodeguero/Solicitante; nunca Superadmin
  ni `/control`.
- **Accesibilidad:** `aria-label` del enlace con el número real («Pedidos: N acciones pendientes» /
  «1 acción pendiente»), número visual `aria-hidden` y región `aria-live="polite"`.
- **Layout:** expandida, el badge va tras el texto; colapsada, se ancla al icono en absoluto sin
  cambiar el `w-20` del `aside` ni el `py-3` del ítem.
- **Actualización:** hub de la 028 con `alCambio(['pedidos','inventario'])` y `alResincronizar`,
  agrupador **250 ms/1 s**; sin `EventSource`, sin segunda conexión y sin polling. `iniciar()`/
  `detener()` viven en la shell (una vez con la sesión y en `ngOnDestroy`).
- **Independencia:** no modifica `NotificacionService`; campana y badge comparten hub y agrupador,
  pero cada uno tiene su `GET` y su estado.

### 12.3 Pruebas de la enmienda

| Módulo | Casos | Cubre |
|---|---|---|
| `backend/tests/funcional/integracion/test_acciones_pendientes_016.py` | **21** | Por rol/estado/stock/sede/propiedad/`kanban`/`tickets`; `esperar_stock` y `None` fuera; avisos que no cuentan; `{total}` sin ids; alcance ignorado; 401/403/Superadmin; ruta estática; sin N+1; matriz 77 y OpenAPI 79 |
| `frontend/src/app/core/services/acciones-pendientes.service.spec.ts` | **16** | `GET`, señales, 401/403 → `oculto`, agrupador 250 ms/1 s, `detener`, sin segunda conexión |
| `frontend/src/app/app.component.spec.ts` | **57** (13 nuevos) | Badge 0/99+/ARIA, tres roles, no Superadmin ni `/control`, barra colapsada, agrupador y ausencia de segunda conexión |

`pytest` del módulo: **21 passed**. Specs aislados: **16 SUCCESS** y **57 SUCCESS**. Suite completa:
backend **2508 passed / 145 skipped / 0 failed**; frontend **864 SUCCESS / 0 failed**.

### 12.4 Contrato, suites e imagen

| Comprobación | Resultado real |
|---|---|
| `/openapi.json` | **79** operaciones (77 v1 + `/` + `/health`); **65** rutas v1; `GET /api/v1/tickets/acciones-pendientes` publicada |
| `MATRIZ_PERMISOS` | **77** filas; la nueva operación → `{Administrador, Bodeguero, Solicitante}`; Superadmin **403** |
| Esquema | **`016.1`**, 26/23 tablas, 22 entidades; sin DDL, modelo ni semilla nuevos |
| Backend SQLite | **2508 passed / 145 skipped / 0 failed** |
| Gated PostgreSQL | **18 passed** (10 de la 016 + 8 de instalación limpia) |
| Gated Redis (028) | **4 passed** |
| `ng test` | **864 SUCCESS / 0 failed** |
| `ng build` | limpio; `main-XN5BDYWJ.js`, **Initial 372,32 kB** |
| Imagen 8080 | **`bf14c06cfe29`**, contenedor **healthy**, bundle **`main-XN5BDYWJ.js`**; 401 del endpoint sin token a través de nginx |

### 12.5 Confirmación manual y validación `@reviewer`

- [x] **4200 (30/Nov/2026):** badge de «Pedidos» con los tres roles, `0` oculto, cambio al accionar
      y barra colapsada; campana/panel, lectura y franja de color (§6.1).
- [x] **8080 (30/Nov/2026):** badge, campana/panel, lectura y franja de color con la imagen
      **`bf14c06cfe29`** y el bundle **`main-XN5BDYWJ.js`** (§7).
- [x] **`@reviewer`:** validación AC por AC de **AC-1…AC-27** → **`VEREDICTO: APROBADO`**
  (30/Nov/2026); 25 acreditados y AC-20/AC-21 parciales aceptados (§13).

**Sin capturas.** El detalle de `99+`/ARIA/`esperar_stock`/sin segunda conexión no se desglosó en el
recorrido manual y queda acreditado por los tests (§12.3).

## 13. Validación `@reviewer` y cierre (30/Nov/2026)

**`VEREDICTO: APROBADO`** sobre **AC-1…AC-27**, sin bloqueantes. **25 AC acreditados** y
**AC-20/AC-21 parciales aceptados**: no hay capturas ni desglose manual completo; se aceptan porque
los cubren los **187 tests backend**, los **864 de frontend** y la inspección viva del reviewer en
**8080**. `spec.md` §14 queda con los 27 AC en `[x]`; `tasks.md` queda sin casillas `[ ]`; la fila
016 del roadmap pasa a **`[x]` Cerrada (30/Nov/2026)**.

### 13.1 Tabla final de AC

| Resultado | AC | Base de la aceptación |
|---|---|---|
| **Acreditados (25)** | AC-1…AC-19, AC-22…AC-27 | Tests automatizados citados en §4 y §12.3 + recorrido de 4200/8080 |
| **Parciales aceptados (2)** | **AC-20** (recorrido y humo) y **AC-21** (documentación) | Sin capturas y sin desglose manual completo; cubiertos por los 187 tests backend, 864 de frontend y la inspección viva del reviewer en 8080 |

### 13.2 Excepciones aceptadas

- **Sin capturas** de 4200/8080.
- **Test 028 `+11 → +12`:** ampliación del margen **solo en la prueba** de cierre de la 028; sin
  cambio de producción.
- **T14 sin gated nuevo para el contador:** el endpoint no toca DDL ni transacciones nuevas; su
  aislamiento y su no-N+1 se cubren en SQLite (`test_acciones_pendientes_016.py`, 21 casos).
- **DT-20:** retención sin job ni borrado (deuda declarada).
- **`tenant_inst_001` con 5 avisos** generados por el recorrido manual; no son semilla ni backfill.
- **`AGENTS.md` sin 77/79** durante la implementación: brecha menor, cerrada en este cierre.

### 13.3 Observaciones no bloqueantes (DT-21)

Registradas en `docs/spec/deuda-tecnica.md` como **DT-21**, sin duplicar DT-20:

1. `NotificacionService.detener()` no limpia las señales (`noLeidas`, `total`, `notificaciones`).
2. `PATCH /notificaciones/{id}` devuelve `accion_pendiente = None`.
3. El título de `pedido_aprobado` al Bodeguero dice siempre «Pendiente de retiro» aunque no haya
   stock.
4. El filtro de sede del Bodeguero se aplica en la matriz pura, no en SQL.
5. El `GET /notificaciones/` hace dos `count(*)` (contador y `total`).

**Cierre:** la imagen **`bf14c06cfe29`** y el bundle **`main-XN5BDYWJ.js`** (372,32 kB) son los
verificados en 8080; suites **2508 passed / 145 skipped / 0 failed**, gated **18 + 4**, `ng test`
**864**, OpenAPI **79/77**, matriz **77**, 26/23 tablas, 22 entidades y `016.1`. **Sin capturas.**
