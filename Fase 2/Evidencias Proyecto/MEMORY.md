# MEMORY.md — Diario del Proyecto
Memoria entre sesiones. Máximo ~50 líneas: resume lo útil y elimina lo que ya no aporte.

## Estado actual
- Features **000…014 y 016…029 cerradas** salvo **015** (informes), pendiente y siguiente. **Hito 2:** 11/Dic/2026.
- **016 cerrada (30/Nov/2026):** **27 AC** con **`@reviewer` APROBADO** (25 acreditados; AC-20/AC-21 parciales aceptados). Tabla `notificacion` (**22.ª entidad**), **26/23** tablas, token **`016.1`**; tres endpoints personales, campana `<dialog>` con dos pestañas, `accion_pendiente` en la tarjeta y badge de «Pedidos» (`GET /tickets/acciones-pendientes`, matriz **77**/OpenAPI **79**).
- **Suites (30/Nov/2026):** backend SQLite **2508 passed / 145 skipped / 0 failed**; gated PostgreSQL **18** (10 + 8); gated Redis **4**; `ng test` **906 SUCCESS / 0 failed**; `ng build` limpio, `main-MHRH5WL5.js`, Initial **391,32 kB**.
- **4200/8080 (confirmado por el usuario):** badge de «Pedidos», campana/panel, lectura y franja de color. Imagen 8080 **`bf14c06cfe29`**, bundle **`main-XN5BDYWJ.js`**; el contador sin token → **401** por nginx. Sin capturas (excepción aceptada).
- **Base consolidada:** `database/` solo `01_esquema.sql` (26 en `control` + 23 por tenant) y `02_datos_semilla.sql` (token `016.1`, guardia fail-closed). Sin migraciones: reset `down -v` + `up -d`.
- **028 cerrada el 28/Nov/2026:** SSE `GET /api/v1/eventos/` + bus Redis; 4200/8080; excepciones DT-17/DT-18/DT-19.
- **029 (marca e iconografía) CERRADA (02/Dic/2026; AC-1…AC-39, T1–T21):** `@ng-icons/core@31.4.0` + `@ng-icons/lucide@31.4.0`; `iconos.ts` (33 claves) único importador, `marca.ts` única fuente de rutas, wrappers `app-icono`/`app-marca`; paleta `#1a5296`/`#f7faff`, Clerk con `colorPrimary '#1a85b3'` y `logoBox` oculto (spec §13.14), favicon blanco; `app-esqueleto` en cinco vistas; sidebar con isotipo directo sobre `slate-950` (sin badge blanco, spec §13.15). **Suite 951 SUCCESS / 0 failed (54 specs; 17 casos extra de la 031 en curso sobre los 934 del cierre EC)**, `tsc` verde, build **`main-4UARFUHH.js`** **391,87 kB**; 8080 con imagen **`ef048adb0a9a`**, bundle servido y chunk de login con `#1a85b3`/`logoBox`; cinco esqueletos en 8080 como Administrador, 320/1024/1366 sin overflow, 0 enfocables y movimiento reducido. **AC-1…AC-21 validados por el usuario.** La enmienda EC vive en la 029; no hay feature aparte.
- **Enmiendas 018 y 013 cerradas** (28/27-Nov-2026); **012** con 3 pestañas (Sedes, Departamentos, Usuarios) y sin `departamento_encargado`.
- **Limpieza de lenguaje visible (30/Nov/2026, sin SDD por indicación del usuario):** descripciones y etiquetas de negocio sin FastAPI/PostgreSQL, Clerk, tenant, esquema, «servidor» ni D-10; panel técnico del Superadmin intacto; detalles de error del backend neutralizados. `pytest` **2508/145** (+36 focalizados), `ng test` **906**, build `main-MHRH5WL5.js` (**391,32 kB**); 8080 reconstruido y chunks nuevos verificados byte a byte. Pendiente: recorrido visual del usuario.
- **Ajuste cosmético del login (02/Dic/2026, sin SDD por indicación del usuario):** se oculta el logo de Clerk dentro de la tarjeta (`logoBox: { display: 'none' }`); la marca visible queda solo fuera. Botón primario con el azul intermedio del logo (`colorPrimary: '#1a85b3'`, blanco por defecto). Los textos de Clerk se dejan en inglés: se descartó `@clerk/localizations`. `ng test` **906 SUCCESS** + **28** focalizados; 4200/8080 verificados, build `main-D5N37BYW.js` (**391,34 kB**).

## Decisiones vigentes (016/028/026/025/024/021/020)
- **016:** notificación persistente por usuario; una fila por mutación y destinatario; actor excluido; fan-out por rol/sede/dueño; textos derivados; `accion_pendiente` en servidor con `kanban`/`tickets`; contador real post-commit; panel `<dialog>` top layer; reutiliza el hub 028 sin dominio nuevo; retención sin job (**DT-20**). **AC-27:** el badge de «Pedidos» cuenta **tickets** accionables (`aprobar`/`retirar`/`confirmar_entrega`) con endpoint propio `{total}`, no avisos ni `esperar_stock`; matriz **77**/OpenAPI **79**; agrupador de la 028, sin segunda conexión.
- **016 — excepciones aceptadas:** sin capturas; test 028 `+11 → +12` (solo prueba); T14 sin gated nuevo para el contador; **DT-20** (retención); `tenant_inst_001` con **5 avisos** del recorrido manual. Observaciones no bloqueantes en **DT-21**: señales sin limpiar en `detener()`, `accion_pendiente` en el `PATCH`, título al Bodeguero sin stock, filtro de sede en la matriz pura (no SQL) y doble `count` del GET.
- **Saldo vigente = `stock_sede`**; `movimiento_inventario.stock_sede_id` es `NOT NULL` y la tabla `inventario` se retiró en la 026.
- **Normalización = `lower(trim(...))`**; el RUT compara forma canónica y **B2 responde 409**, no 500.
- **025:** ventana fija 60 s / 120 IP, fail-open, Redis efímero en `127.0.0.1:6380`. **024:** `/health` liveness, `/ready` con `NullPool` y `/metrics` por red.
- **021:** `orden_compra_ticket` por `(OC, pedido, producto)`; `base = max(0, solicitado - plan_previo - entregado)`. **020:** proveedor global con réplica del mismo id; el Bodeguero queda en `Facturada` + su sede.
- **028:** SSE de invalidación, sobre interno no serializado, publicación tras commit con best-effort; una conexión por pestaña. **Deuda abierta:** DT-17 (TestClient bufferiza), DT-18 (versión de tenant), DT-19 (lectura post-commit), DT-20 (retención), DT-21 (observaciones de la 016) y R-05 (SSE sin métricas).
- **029:** `@ng-icons` 31.4.0 fijado (la 36 exige Angular ≥22); `@lucide/angular` descartado porque su `track … ?? $index` rompe en Angular 18.2.14 (`ReferenceError: tmp_4_0`); `provideIcons(ICONOS)` local, iconos decorativos 16/20/28, paleta `#1a5296`/`#f7faff`, Clerk con `APARIENCIA_INICIO_SESION` (`w-full`, `colorPrimary '#1a85b3'`, `logoBox` oculto), favicon con fondo blanco y convención en `stack.md` §1.5 + `AGENTS.md` §6. **La enmienda de esqueletos vive en la 029 §13, no en una feature aparte.**

## Aprendizajes y errores a evitar
- **8080 es una imagen congelada:** reconstruir (`build frontend` + `up -d --force-recreate`) y comparar ID/hash; el `index.html` puede venir cacheado.
- **Notificaciones:** se crean antes del `commit`; si la inserción falla, revierte la mutación completa (riesgo aceptado). El actor nunca recibe; el Bodeguero que recepciona o registra la entrada de desbloqueo tampoco.
- **Campana:** el servicio se arranca y detiene en la shell, no en el componente (un `detener()` al ocultarse provocaría un bucle). El panel exige `showModal()` (top layer) para no quedar recortado por `contain:paint`.
- **`TestClient` 1.7 bufferiza SSE:** los tests usan flujos acotados; nginx necesita `location = /api/v1/eventos/` con `proxy_buffering off`.
- **`<select>` con ids numéricos:** `[ngValue]` y un caso DOM con `change`. **Specs Angular:** con `provideRouter([])` el click de un `routerLink` no actualiza `router.url`.
- **Sesión equivocada en PostgreSQL:** un endpoint de tenant con la sesión de `control` da 401/403 que SQLite oculta.
- **Gated** (`POSTGRES_TEST_URL` / `REDIS_TEST_URL`): SQLite no valida esquemas ni carreras. En Windows usar `127.0.0.1:6380`, no `localhost` (`::1`).
- **Edge:** `CHROME_BIN` + `--watch=false --browsers=ChromeHeadless`; nunca `npm test`. **MCP locales:** `mcp.timeout.startup = 120000`.
- **Test flaky 028:** el cierre `exp - 10 s` con `int(time.time()) + 11` dejaba ~1 s y el arranque de `TestClient` podía consumirlo; se amplió a `+12` **solo en la prueba** (sin cambio de producción).
- **Lucide en Angular 18.2:** `@lucide/angular` 1.84.0 falla al renderizar (`tmp_4_0`); `@ng-icons` 31.4.0 evita el patrón y se renderiza en Karma y en el build.

## Próximos pasos
- **016 cerrada** el 30/Nov/2026 con `@reviewer` **APROBADO**; no se reabre sin spec.
- **029:** **cerrada** el 02/Dic/2026 (AC-1…AC-39, T1–T21; 4200/8080 confirmados). La enmienda EC vive en la 029; **sin feature aparte**.
- **015** (informes PDF/Excel) es la siguiente. **Hito 2:** 11/Dic/2026. La deuda vive en `docs/spec/deuda-tecnica.md`.
