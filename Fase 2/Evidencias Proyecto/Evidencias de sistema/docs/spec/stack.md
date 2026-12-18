# Constitución: Stack Tecnológico y Reglas de Arquitectura

## Precedencia de la norma

Todo lo que sigue es norma. Si el código actual no la cumple, la norma gana: se corrige el código, no al revés. La migración de estructura está especificada en `docs/spec/features/001-reestructuracion-modular/`.

## 1. Componentes del Stack (estado actual)
- **Frontend SPA**: Angular 18.2+, TypeScript 5.5, Tailwind CSS 3.4 (Standalone Components, Signals).
- **Backend API**: Python 3.10+, FastAPI, Pydantic v2, SQLAlchemy 2.0 con psycopg2 (síncrono).
- **Base de Datos Relacional**: PostgreSQL 16, codificación UTF-8. Docker Compose: puerto local 5433, contenedor 5432, base por defecto `apt_erp`.
- **Identidad**: Clerk (Feature 006, Release 2.0). El frontend administra la sesión con
  `@clerk/clerk-js` (UI prebuilt embebida) y presenta el token vigente como Bearer; FastAPI
  valida el JWT de sesión por JWKS de `CLERK_ISSUER` (`core/security.py`) y consulta el
  Backend API de Clerk con `CLERK_SECRET_KEY` para obtener el correo primario verificado y
  vincularlo a un `usuario` local. Config en `backend/app/core/config.py`
  (`CLERK_PUBLISHABLE_KEY`, `CLERK_SECRET_KEY`, `CLERK_ISSUER`). No existe emisión ni
  aceptación de JWT local HS256.
- **Entorno de Contenedores**: Docker Compose levanta `db`, `backend` (puerto 8000) y `frontend` (puerto 8080). pgAdmin no está implementado.

### 1.1 Frontera operativa (Feature 024)

La superficie operativa del backend es deliberadamente pequeña y separada del contrato de
negocio. Norma desde la Feature 024:

- **`/health` es *liveness*.** Responde 200 `{"status": "healthy"}` aunque la base esté
  detenida, no exige Bearer y sigue documentado en `/openapi.json` sin `security`.
- **`/ready` es *readiness*.** Responde 200 `{"status": "ready"}` o 503
  `{"status": "not_ready"}`; el 503 no filtra detalles del motor ni el nombre de la base. Usa
  un motor dedicado con `NullPool`, `connect_timeout=1` y `statement_timeout=1500 ms`.
  Queda fuera de OpenAPI (`include_in_schema=False`) y de `MATRIZ_PERMISOS`.
- **`/metrics` es de Prometheus, no de la aplicación.** Expone seis familias con
  `prometheus-client` y un `CollectorRegistry` propio, no se autoinstrumenta, no lleva PII
  (etiqueta `route` como plantilla, nunca el id real) y queda fuera de OpenAPI, de la matriz
  y del borde. Se protege **por red**, no por rol: nginx responde 404 en `/metrics`.
- **Logging de petición.** Formato JSON con la biblioteca estándar (`LOG_FORMAT=json|text`,
  `LOG_LEVEL`); cada petición emite una sola línea con `X-Request-ID` correlacionado y la
  plantilla de ruta, sin token, correo, query string ni `set-cookie`. uvicorn arranca con
  `--no-access-log` para no duplicar la línea.
- **CORS por entorno.** `ALLOWED_ORIGINS` (default `http://localhost:4200` y
  `http://localhost:8080`) con credenciales; métodos exactos `GET, POST, PUT, PATCH, DELETE,
  OPTIONS` y cabeceras exactas `Authorization, Content-Type, Accept`. Sin comodines y sin
  arranque con la lista vacía.
- **Borde nginx.** Proxy de `/api/` al backend, `limit_req` 10 r/s con `burst=20 nodelay`,
  `limit_conn` 20 y 429 JSON con `detail`; `Access-Control-Allow-Origin` solo se refleja en
  esa respuesta de límite, nunca en el resto.
- **API por mismo origen.** `URL_API` vale `/api/v1`: en desarrollo `npm start` proxifica
  `/api` con `frontend/proxy.conf.json` (`angular.json` → `serve.options.proxyConfig`) y en
  8080 el tráfico pasa por nginx. `localhost:8000` no es URL base de la SPA.

### 1.2 Límite de tasa distribuido (Feature 025)

El borde nginx de la 024 corta ráfagas por conexión, pero no conoce la identidad del cliente
ni comparte estado entre réplicas del backend. La 025 añade un límite **por IP** dentro de la
aplicación, con estado en Redis y **fail-open**. Norma desde la Feature 025:

- **Alcance.** Todo `/api/v1/*` por IP de cliente. Detrás de nginx la IP real llega en
  `X-Real-IP` y solo se acepta con `LIMITE_TASA_CONFIAR_PROXY=true` (true en Compose); en
  desarrollo se usa el par TCP del `scope`. `X-Forwarded-For` **no** se lee nunca.
- **Ventana fija** de `LIMITE_TASA_VENTANA_SEGUNDOS` (default 60) anclada al primer acierto,
  con `LIMITE_TASA_MAX_PETICIONES` (default 120) por IP. El script Lua hace `INCR`, `PTTL` y
  `PEXPIRE` en una sola operación atómica, así que varios procesos comparten el contador sin
  carreras; la clave es `compustock:limite:<ip>` y la IP **solo** vive ahí (no se registra, no
  se etiqueta y no viaja en la respuesta).
- **429 propio.** JSON con el mismo `detail` que nginx, más `Retry-After`, `X-RateLimit-Limit`,
  `X-RateLimit-Remaining: 0` y `X-RateLimit-Reset`. Conserva `X-Request-ID` (observabilidad
  por fuera) y `Access-Control-Allow-Origin` cuando el origen está permitido (CORS por
  fuera). Un 429 de nginx **no** lleva `X-RateLimit-*`: eso distingue el origen del rechazo.
- **Preflight fuera del presupuesto.** Un `OPTIONS` con `Origin` y
  `Access-Control-Request-Method` lo corta CORS antes del limitador.
- **Fail-open con alerta.** Cualquier error de Redis (conexión, tiempo, respuesta inesperada o
  cota dura de 0,5 s con `asyncio.wait_for`) deja pasar la petición, incrementa
  `resultado="error"` y emite un `WARNING` `limite_tasa_degradado` como máximo cada 10 s con
  `request_id` y `error_type`, sin IP, host, mensaje ni traza. `/ready` sigue midiendo solo la
  base: Redis caído no saca la API de rotación.
- **Métrica.** `compustock_rate_limit_requests_total{resultado}` con `permitida`, `limitada` y
  `error`; los 429 se registran como `route="rate_limited"`. Es la sexta familia de `/metrics`.
  Las métricas son **por proceso**: el estado del límite es compartido, los contadores no.
- **Configuración.** `REDIS_URL` (default `redis://127.0.0.1:6380/0`; en Compose
  `redis://redis:6379/0`), `LIMITE_TASA_HABILITADO` (default `true`),
  `LIMITE_TASA_MAX_PETICIONES`, `LIMITE_TASA_VENTANA_SEGUNDOS` y
  `LIMITE_TASA_CONFIAR_PROXY` (default `false`). Un máximo o una ventana ≤ 0, o una URL que no
  sea `redis://`/`rediss://` con el limitador encendido, impiden arrancar.
- **Redis efímero.** `redis:7.2-alpine` en Compose, sin persistencia (`--save ""`,
  `--appendonly no`), `--maxmemory 64mb` con `allkeys-lru`, `/data` en tmpfs y puerto publicado
  solo en `127.0.0.1:6380`. El backend no declara `depends_on` hacia Redis: el fail-open exige
  arrancar aunque Redis no esté.
- **Frontera con nginx.** Son capas complementarias y se suman: nginx limita 10 r/s *antes* de
  tocar el backend y la app limita 120/min por IP. El límite de la app no reemplaza al borde ni
  al revés; el texto del 429 es idéntico para que el cliente no distinga la capa.

### 1.3 Actualización en tiempo real (Feature 028)

Las vistas dejan de ser una fotografía: un canal **SSE** de una sola vía avisa de que un dato
quedó obsoleto y el cliente relee por los GET existentes. Norma desde la Feature 028:

- **Canal y endpoint.** `GET /api/v1/eventos/` (barra final canónica) mantiene el flujo abierto
  con `Content-Type: text/event-stream; charset=utf-8`, `Cache-Control: no-store` y
  `X-Accel-Buffering: no`; emite `listo` al confirmar la suscripción, `cambio` por mutación
  confirmada, `estado` (`degradado`/`recuperado`) y el comentario `: latido` cada
  `TIEMPO_REAL_LATIDO_SEGUNDOS` (25 s, rango 1–30). No emite `id:` ni `retry:` y el
  `Last-Event-ID` entrante se ignora. Es la única operación de `/openapi.json` cuyo 200 es
  `text/event-stream` y, por tanto, la única **sin `response_model` JSON** (excepción explícita de
  `AGENTS.md` §6): el cuerpo es un flujo, y la excepción se documenta en la descripción y en la
  respuesta 200.
- **Evento de invalidación, no de datos.** El frame solo lleva `dominios`, `motivo` y `estado`;
  nunca asunto, cantidades, stock, correo, institución ni identificadores de recurso o usuario.
  El cliente relee `GET /tickets/`, `GET /tickets/{id}`, `GET /tickets/{id}/historial` y
  `GET /dashboard/`, con refresco agrupado (250 ms de silencio, 1 s de espera máxima, un
  refresco en vuelo y uno pendiente), silencioso y sin perder filtros, orden, búsqueda, scroll,
  pestaña ni diálogo abierto.
- **Sobre interno frente a frame.** El mensaje del bus (`SobreEvento`: institución, dominios de
  origen, motivo y `usuario_ids` de los dueños) es metadato de enrutamiento y **nunca se
  serializa**. El suscriptor construye el frame por conexión en el orden institución →
  audiencia de dueño de `pedidos` → visibilidad por rol/capacidad → marca `dashboard`. Una
  recepción que desbloquea N pedidos publica **un** sobre y cada conexión recibe como máximo un
  frame por evento (fan-out por conexión, no un mensaje por dueño).
- **Aislamiento.** La institución sale solo de la identidad (mapa de control); `?institucion_id`,
  `?sede_id`, `?usuario_id` y `?dominios` no existen y se ignoran. Un evento de `pedidos` llega
  a Administrador y Bodeguero de la institución y al Solicitante **dueño** del pedido; otro
  Solicitante no lo recibe. `compras` solo llega a Administrador y Bodeguero. La matriz central
  registra la operación para los tres roles institucionales (Superadmin **403**) y la
  visibilidad de cada dominio se resuelve por evento: no se crea una octava capacidad.
- **Marca `dashboard`.** Cuando un dominio de origen `pedidos` o `inventario` no es visible pero
  la conexión tiene la capacidad `dashboard`, el servidor lo sustituye por la marca sintética
  `dashboard` con `motivo: "cambio"`: el dashboard se refresca sin nombrar el dominio ni el
  motivo ocultos. La marca solo invalida el dashboard, nunca el tablero ni el detalle.
- **Bus Redis efímero.** El reparto entre procesos usa Pub/Sub del Redis de la 025 en el canal
  `compustock:eventos:<institucion_id>`, con publicador síncrono y suscriptor
  `redis.asyncio`. Un hub en memoria no es autoridad: con dos workers, una mutación en uno llega
  a las conexiones del otro. No hay persistencia, `Last-Event-ID` ni reproducción; cada apertura
  resincroniza por GET.
- **Publicación después del commit, best-effort y fail-open.** Toda mutación confirmada de
  negocio —ciclo de vida del pedido, movimiento manual de stock y emisión, facturación,
  cancelación y recepción de OC— **intenta** publicar después del `commit`; una mutación
  rechazada o revertida no publica. Las mutaciones de catálogo, administración y organización
  quedan fuera. Pub/Sub no confirma entrega: un evento perdido se recupera
  en la siguiente apertura, la vuelta a foco o la relectura. Un fallo del bus no cambia el
  status, el cuerpo ni la transacción de la mutación, y `/ready` sigue midiendo solo la base.
- **Cota de publicación.** El intento tiene una espera máxima de **0,5 s**
  (`socket_timeout`), sin reintento; agotada, el evento se descarta y la respuesta confirmada
  sigue su curso. La suscripción degradada mantiene el HTTP abierto con `estado: degradado` y
  retroceso interno 1/2/4/8/10 s.
- **Vida de la conexión.** Se cierra en
  `min(exp - MARGEN_RELOJ_SEGUNDOS, ahora + VIDA_MAXIMA_CONEXION_SEGUNDOS)`: la expiración sale
  del token de Clerk ya validado (10 s de margen) y la vida máxima es 300 s por defecto. El
  cliente reabre con un token vigente, se reevalúan institución y capacidades y resincroniza; no
  reintenta ante 401/403. La conexión no retiene una sesión del pool: el contexto es inmutable y
  la sesión se cerró antes de la espera.
- **Una conexión por pestaña.** `TiempoRealService` es un hub raíz que consume el flujo con
  `fetch` + `ReadableStream` (no `EventSource`, que no admite el Bearer) y lo comparten tablero,
  detalle y dashboard. Retroceso 1/2/4/8/16/30 s con jitter, mínimo de 30 s entre aperturas,
  respeto de `Retry-After`; una pestaña oculta no refresca y al volver a foco resincroniza una
  vez. El Bearer viaja solo en `Authorization`, nunca en URL, cookie ni `localStorage`.
- **Límite de tasa y borde.** La apertura cuenta como **una petición** del límite de 120/min por
  IP de la 025; reconectar no lo agota. nginx publica `location = /api/v1/eventos/` con
  `proxy_buffering off`, `proxy_cache off`, timeouts de 3600 s y los mismos `limit_req`/
  `limit_conn` de la 024; el proxy de desarrollo de Angular entrega el flujo sin búfer ni ajuste
  adicional.
- **Interruptor y observabilidad.** `TIEMPO_REAL_HABILITADO` (default `true`) apaga el canal:
  responde **503** con `detail`, no abre flujo ni toca el bus, y la app sigue operando. La
  evidencia es una línea JSON `compustock.tiempo_real` con `request_id`, `route`, `resultado`
  (`abierta`, `cerrada`, `degradada`, `recuperada`) y `motivo`, sin PII; **no se añade una
  familia de métricas** y `/metrics` no expone SSE (limitación aceptada).
- **Sin DDL ni dependencias.** No hay tablas, columnas, entidades ni migraciones: token
  **`026.1`**, **25** tablas en `control`, **22** por tenant y **21** entidades de dominio. Se
  reutilizan `redis==8.1.0` (cliente) y `redis:7.2-alpine` (servidor) de la 025; el frontend usa
  APIs nativas. **Es el estado en el cierre de la 028**; la Feature 016 (§1.4) añade
  `notificacion` y deja las cifras vigentes en **26/23**, **22** entidades y **`016.1`**. La
  narrativa de esta sección no cambia.

### 1.4 Notificaciones in-app (Feature 016)

La campana de avisos personales es el registro persistente de los cambios de pedido que involucran
a cada usuario; el SSE de la 028 sigue siendo la señal de invalidación. Norma desde la Feature 016:

- **Entidad y tabla.** `Notificacion` es la **22.ª entidad de dominio**. La tabla `notificacion` se
  crea en cada esquema tenant y, por paridad estructural del DDL canónico, en `control` (vacía,
  sin datos operativos). Una fila por destinatario y mutación; no es una lista derivada.
- **Columnas.** `notificacion_id` (PK identity), `institucion_id` (`VARCHAR(20)`, FK a
  `institucion`; ancla de la FK compuesta), `usuario_id` (FK a `usuario`; destinatario),
  `ticket_id`, `tipo` (`VARCHAR(40)` con `CHECK` de los nueve tipos del catálogo),
  `actor_usuario_id` (FK a `usuario`, **NOT NULL**: toda acción tiene actor), `detalle`
  (`VARCHAR(500)` nullable; motivo obligatorio en anulación/rechazo), `leida`
  (`BOOLEAN NOT NULL DEFAULT FALSE`), `fecha_creacion` (`TIMESTAMP NOT NULL DEFAULT
  CURRENT_TIMESTAMP`) y `fecha_lectura` (`TIMESTAMP` nullable).
- **Restricciones.** FK compuesta `(institucion_id, ticket_id) → ticket (institucion_id,
  ticket_id)` (destino ya único por la 008): un aviso no apunta a un pedido de otra institución.
  `CHECK` del `tipo`; `CHECK` de `detalle` en anulación/rechazo; coherencia
  `leida`/`fecha_lectura`; `fecha_lectura >= fecha_creacion`.
- **Índices.** `(usuario_id, leida, fecha_creacion DESC, notificacion_id DESC)` para el contador
  y la lista no leída; `(usuario_id, fecha_creacion DESC, notificacion_id DESC)` para la lista
  paginada; `(institucion_id, ticket_id)` para el lado referenciante de la FK compuesta y las
  lecturas por pedido.
- **Aislamiento.** La tabla vive en el tenant; `institucion_id` se deriva del ticket; el listado y
  el marcado filtran por `usuario_id` de la identidad. Un id de otro tenant no existe en el
  esquema; no hay FK cross-schema. El Superadmin no tiene notificaciones.
- **Versión y conteos.** El DDL pasa a **26 tablas en `control` / 23 por tenant**; el modelo a
  **22 entidades de dominio**; el token objetivo a **`016.1`** (`VERSION_ESQUEMA_OBJETIVO`,
  `01_esquema.sql`, `02_datos_semilla.sql`, `database/README.md` y los tests de instalación
  limpia). La semilla deja la tabla vacía; no hay backfill de eventos anteriores.
- **Sin migración.** La base se reconstruye con `down -v` + `up -d`; no hay script incremental ni
  migración de datos.
- **Sin dependencias nuevas.** Se usan los modelos, servicios y endpoints existentes; el frontend
  usa `HttpClient` y el hub de la 028.
- **Por qué una tabla propia y no derivar del historial.** El estado de lectura es por usuario, el
  contador es una consulta y el aviso debe sobrevivir a la desconexión. `historial_transicion_ticket`
  no registra «leída por este usuario», no cubre el desbloqueo por entrada manual (no escribe una
  transición de estado) y sus destinatarios se reconstruirían a posteriori. Una tabla de leídas +
  derivación seguiría necesitando tabla y añadiría dos fuentes que se desincronizan. La tabla es la
  fuente única del aviso personal y la base de la campana.
- **Contador de acciones y badge del menú (AC-27).** `GET /api/v1/tickets/acciones-pendientes`
  devuelve `{total}` con los **tickets** que requieren una acción del usuario según la matriz de
  `accion_pendiente`: Administrador `EnRevision` con `kanban`; Bodeguero `EnCurso` con stock, su sede
  y `kanban`; Solicitante dueño `Cerrado` sin confirmar con `tickets`. Excluye `esperar_stock` y
  `None`, no cuenta avisos ni no leídas y responde 200/401/403. El shell muestra el badge en
  «Pedidos» (0 oculto, `99+`, `aria-label`/`aria-live`, expandida/colapsada) y lo refresca con el hub
  y el agrupador de la 028, sin segunda conexión ni polling. La matriz queda en **77** y
  `/openapi.json` en **79**.
- **Narrativa de la 028.** No se reescribe: el SSE sigue siendo una señal de invalidación sin
  persistencia; la 016 agrega el registro personal, el contador y la campana.

### 1.5 Marca e iconografía (Feature 029)

La identidad visual del frontend se resuelve con **dos catálogos y dos wrappers**: ningún componente
de las features importa la librería de iconos ni escribe rutas de assets. Norma desde la Feature 029,
**«iconos y marca solo vía catálogo + wrapper»**:

- **Dependencia única.** `@ng-icons/core@31.4.0` (MIT) + `@ng-icons/lucide@31.4.0` (ISC), versiones
  **exactas** (`--save-exact`); su única transitiva es `tslib`, ya presente. La v36 de `@ng-icons`
  exige Angular ≥22 y el proyecto está en Angular 18.2.14, por eso se fija la 31.4.0. **Nota
  histórica:** `@lucide/angular@1.84.0` se descartó porque su plantilla usa `track … ?? $index` y el
  compilador de Angular 18.2.14 genera un temporal fuera de alcance (`ReferenceError: tmp_4_0`); no
  se instala `lucide-angular` ni Material.
- **Catálogo de iconos.** `shared/config/iconos.ts` es el **único archivo** que importa
  `@ng-icons/core` y `@ng-icons/lucide`. Exporta `ICONOS` (mapa cerrado de **33 claves semánticas**,
  `as const satisfies Parameters<typeof provideIcons>[0]`), `NombreIcono = keyof typeof ICONOS` y
  reexporta `NgIcon` y `provideIcons`. Dos claves pueden compartir definición (`retirar`/`retirado` →
  `lucidePackage`; `confirmar`/`exito`/`aprobado` → `lucideCircleCheck`) sin colapsar el significado.
- **Wrapper `app-icono`.** `shared/components/icono/icono.component.ts`, standalone y `OnPush`:
  `nombre: NombreIcono` obligatorio, `tamano` (20 por defecto) y `grosor` (2 por defecto); host
  `inline-flex shrink-0` con `data-icono="<clave>"` y `aria-hidden="true"`; pinta
  `<ng-icon [name] [size]="tamano() + 'px'" [strokeWidth]>`. El registro `provideIcons(ICONOS)` es
  **local del wrapper**, no global; no existe un segundo mapa de iconos ni `provideLucideIcons`.
- **Catálogo de marca y wrapper.** `shared/config/marca.ts` es la única fuente de rutas (`isotipo`,
  `logotipo-negativo`, `logo-completo`, `logo-completo-azul`; relativas a la raíz servida,
  `marca/...`); los assets viven en `frontend/public/marca/` y los favicons en `frontend/public/`.
  `app-marca` exige `variante: VarianteMarca` y `alt: string` (`''` si es decorativa), pinta un `img`
  con `h-full w-auto max-w-full object-contain` y deja el tamaño a clases del host (`h-9`, `h-6`,
  `h-28`). En el sidebar, el wordmark lleva `[alt]="titulo"` al expandir y el isotipo `[alt]="titulo"`
  al colapsar: un solo nombre accesible por unidad.
- **Escala y accesibilidad.** Escala cerrada **16/20/28 px** con trazo **2**; el color viene de
  `currentColor` (el wrapper no fija `fill` ni `color`). Los iconos son **decorativos**:
  `aria-hidden="true"` en el host y en el `<ng-icon>`; el significado vive en el texto visible o en
  el `aria-label` del control. No se dimensionan iconos con `text-*`.
- **Regla de consumo.** Un icono nuevo se agrega **primero** al catálogo `ICONOS` y a la tabla de la
  spec §6.5, y después se consume con `<app-icono>`. Las features **nunca** importan
  `@ng-icons/core`/`@ng-icons/lucide`, importan iconos sueltos ni escriben rutas de marca
  (`marca/*.svg` o `public/marca`): solo usan `app-icono` y `app-marca`. Un rediseño se resuelve en
  los catálogos y los wrappers, no en las vistas.

### 1.6 UI responsive del shell (Feature 031)

La shell autenticada es responsive con **Tailwind 3.4 y capacidades nativas del navegador**, sin
librerías de UI ni `karma.conf.js`. Norma desde la Feature 031:

- **Tramos y estados.** Móvil (< 768 px): panel cerrado y fuera del flujo, que se abre como
  `<dialog>` modal con `showModal()` (top layer) y se cierra por fondo, Escape, botón o navegación;
  tablet (768–1023 px): barra compacta de 80 px que se expande a 256 px en el flujo; escritorio
  (≥ 1024 px): expandida por defecto y colapsable. **Sin persistencia:** cada carga arranca en el
  estado de su tramo y, dentro del mismo tramo, se respeta el toggle.
- **Una sola navegación.** `AppComponent` define marca, `<nav>`, identidad y cierre en un
  `ng-template`; el `<aside>` (tablet/escritorio) o el `<dialog>` (móvil) es solo el contenedor.
  Los badges de contexto viven en la cabecera en tablet/escritorio y en el pie del panel en móvil.
- **Tramo con `matchMedia`.** Dos consultas, `(min-width: 768px)` y `(min-width: 1024px)`;
  `tramo` es un `signal` y `aplicarTramo()` fija `sidebarAbierto`/`panelMovilAbierto`. La suite usa
  el doble `src/testing/match-media-falso.ts`, nunca el viewport de Karma.
- **Altura y contenido.** Shell y diálogo usan `h-screen supports-[height:100dvh]:h-dvh` (respaldo
  `vh`); el `main` scrollea internamente con `p-4 md:p-6` y bloquea su scroll mientras el panel está
  abierto.
- **Accesibilidad.** El disparador es el único control del menú lateral con `aria-expanded` en
  móvil; el cierre no lo lleva y la campana de la 016 conserva el suyo. Foco atrapado con
  `shared/utils/foco-dialogo.ts`, foco inicial/retorno, objetivos de 44×44 y
  `motion-reduce:transition-none`.
- **Sesión y hub SSE.** La shell inicia el hub de tiempo real (`TiempoRealService`) solo para
  Administrador, Bodeguero y Solicitante fuera de `/control`, con sesión e identidad disponible, y
  lo detiene al cerrar sesión o al pasar a una superficie que no aplica. El **Superadmin no abre**
  `GET /api/v1/eventos/`: no tiene tenant y el endpoint respondería 403 (Feature 028 §1.3).
- **Sin dependencias.** No se agrega `@angular/cdk` ni ningún kit; `package.json` y el lockfile no
  cambian. Las vistas solo reciben clases de layout (`min-w-0`, `overflow-x-auto`, `flex-wrap`,
  `grid-cols-1`) y conservan tablas, textos, roles y contratos.

## 2. Estructura de Directorios (Definitiva)

> **Nota de migración**: el código actual está en fase de migración a esta estructura, que es la normativa desde hoy (AGENTS.md describe la nueva estructura).

> **Nota de vigencia — base consolidada (actualizada 29/Nov/2026, Feature 016):** `database/`
> se mantiene en dos scripts puros. El estado **vigente tras la Feature 016** es `control` con
> **26 tablas** y **23 tablas de negocio** por tenant, token **`016.1`**, y
> `departamento_encargado` ya **no existe**: la **enmienda funcional de la Feature 012** la retiró
> de `control` y de la plantilla tenant, junto con sus 5 filas de semilla, su modelo, sus 3
> operaciones y su vista. La capacidad `gestion_organizacional` se conserva para sedes,
> departamentos y usuarios, y el modelo pasa a **22 entidades de dominio** (incluye
> `Notificacion`), sin tabla auxiliar. En el cierre de la 028 eran 25/22, `026.1` y 21; la
> diferencia es la tabla `notificacion` de la 016 (§1.4). **No hay migraciones**: los cambios de
> esquema se resuelven recreando el volumen (`docker compose down -v` + `up -d`), nunca
> actualizando in situ. La tabla `inventario` se retiró en la 026 (el saldo vigente es `stock_sede`
> y la auditoría es `movimiento_inventario`, cuyo destino es `stock_sede_id` obligatorio). Las
> menciones a migraciones, constructores de tenants, a los conteos anteriores (27/24, 22/19 y los
> previos a la 016), al «modelo de 12 entidades» y a `departamento_encargado` como «única tabla
> auxiliar» que aparecen más abajo son **históricas** de las features 008–028 y quedan superadas
> por esta nota.

Para lograr un proyecto verdaderamente modular, escalable y mantenible, la estructura de carpetas debe seguir principios de arquitectura limpia (Clean Architecture) en el backend y diseño guiado por el dominio (Domain-Driven Design - DDD) en el frontend.

Aquí tienes la estructura profesional definitiva, adaptada exactamente a FastAPI y Angular 18+ (Standalone).

### 1. Estructura Raíz del Proyecto
Esta es la vista global dentro de tu carpeta Fase 2/Evidencias Proyecto/. Aísla los documentos de entrega, la infraestructura, la documentación técnica y las dos aplicaciones.

```text
Evidencias Proyecto/
├── Evidencias de documentación/   # Documentos de entrega (informes, fichas, evaluaciones)
└── Evidencias de sistema/         # Proyecto (código, base de datos y documentación técnica)
    ├── docker-compose.yml         # Orquestador de servicios (DB, Backend, Frontend)
    ├── .env                       # Variables de entorno globales (oculto en git)
    ├── docs/
    │   └── spec/                  # Metodología SDD (Constitution, Features, Tasks)
    ├── database/                    # Dos scripts; initdb los corre en orden alfabético
    │   ├── 01_esquema.sql           # control + un tenant por institución (DDL)
    │   └── 02_datos_semilla.sql     # Semilla QA + reparto a tenants + mapa + versión
    ├── backend/                   # 🐍 Entorno FastAPI
    └── frontend/                  # 🅰️ Entorno Angular 18
```

### 2. Estructura del Backend (FastAPI + SQLAlchemy)
En FastAPI, la mejor forma de escalar es separar los endpoints (controladores) de la lógica de negocio (servicios). Esto evita que los archivos de rutas se vuelvan gigantescos.

```text
backend/
├── requirements.txt
├── Dockerfile
├── tests/                     # Suite de pruebas automatizadas (pytest)
│   ├── conftest.py            # Fixtures de pruebas (DB en memoria, cliente de prueba)
│   └── api/                   # Pruebas de endpoints
└── app/
    ├── __init__.py
    ├── main.py                # Punto de entrada (instancia de FastAPI y CORS)
    │
    ├── core/                  # Configuraciones globales y seguridad
    │   ├── config.py          # Variables de entorno (Pydantic Settings)
    │   └── security.py        # Validación del JWT de sesión de Clerk (JWKS) y consulta al Backend API
    │
    ├── db/                    # Persistencia
    │   └── database.py        # Configuración de SQLAlchemy (Engine, SessionLocal)
    │
    ├── models/                # 🗄️ Modelos de Base de Datos (SQLAlchemy)
    │   ├── __init__.py        # Importa todos los modelos para que Alembic/Base los detecte
    │   ├── institucion.py
    │   ├── usuario.py
    │   ├── producto.py
    │   └── ticket.py
    │
    ├── schemas/               # 📦 DTOs (Pydantic) para validación de In/Out
    │   ├── usuario_schema.py  # Ej: UsuarioCreate, UsuarioResponse
    │   ├── producto_schema.py
    │   └── ticket_schema.py
    │
    ├── services/              # 🧠 Lógica de Negocio (Transacciones ACID)
    │   ├── auth_service.py    # Resuelve la identidad de Clerk y la vincula al usuario local (Feature 006)
    │   ├── ticket_service.py  # Descuenta stock, cambia estados, etc.
    │   ├── usuario_service.py # Alta de usuarios y validación de correo duplicado
    │   └── inventario_service.py
    │
    └── api/                   # 🌐 Capa de Rutas (Endpoints)
        ├── dependencies.py    # Inyecciones (ej: get_db, get_current_user)
        └── v1/
            ├── api.py         # Une todos los routers de v1 (APIRouter principal)
            └── endpoints/     # Controladores ligeros
                ├── auth.py
                ├── usuarios.py
                ├── inventario.py
                └── tickets.py
```

**Regla de oro del Backend**: El router en `api/v1/endpoints/tickets.py` solo recibe la petición HTTP, valida con schemas y llama a `services/ticket_service.py`. Todo el procesamiento complejo y las consultas a la base de datos se hacen en el servicio.

#### Servicios grandes: paquete con fachada (Feature 023)

Un servicio de `backend/app/services/` se convierte en **paquete con fachada** solo cuando su tamaño
deja de ser mantenible en un archivo y sus casos de uso ya están separados con claridad. El patrón
se estrenó con `compra_service` y no autoriza a partir servicios pequeños ni a introducir capas
nuevas:

```text
backend/app/services/compra_service/
├── __init__.py      # fachada: reexporta la API y declara __all__
├── _comun.py        # constantes, DTO, helpers, carga y proyección de OC
├── necesidades.py   # simulación y consolidado de necesidades
├── cobertura.py     # preview y cobertura greedy de pedidos
├── proveedores.py   # catálogo global y réplica tenant
├── ordenes.py       # ciclo de la OC
└── recepcion.py     # recepción ACID y desbloqueo
```

- **La ruta de import no cambia.** Los consumidores siguen usando
  `from app.services import compra_service`; `__init__.py` reexporta los 14 símbolos públicos,
  `SimulacionTicketProducto` y `_simular_claves`, y `__all__` los enumera.
- **El grafo interno es acíclico y la fachada es la única raíz.** `_comun` no importa módulos de
  flujo; `proveedores` y `necesidades` dependen de `_comun`; `cobertura` de `necesidades`;
  `ordenes` de `_comun`, `necesidades` y `proveedores`; `recepcion` de `_comun` y `cobertura`.
  Ningún módulo importa la fachada.
- **Sin cambio de comportamiento.** Los cuerpos se mueven verbatim y la deduplicación posterior
  se limita a helpers internos (`_opciones_orden`, `_validar_entrada_orden`). La suite de
  caracterización y el contrato HTTP son la garantía.
- **Costura privada excepcional.** `_simular_claves` se conserva en
  `necesidades.py` y se reexporta porque `ticket_service` y
  `tests/funcional/integracion/test_cobertura_021.py` lo consumen como `compra_service._simular_claves`; es una
  excepción documentada, no una invitación a exportar privados nuevos.

#### Autorización por rol (Feature 007)

La autorización por rol es **norma** desde la Feature 007 y separa la frontera de seguridad
(backend) de la navegación (frontend). Es el patrón a seguir para cualquier operación nueva:

- **Política central.** `backend/app/core/permisos.py` define los cuatro literales de rol
  (`RolConocido`: `Superadmin`, `Administrador`, `Bodeguero`, `Solicitante`; `Admin` es solo
  abreviatura documental, sin alias runtime) y `MATRIZ_PERMISOS`, un mapa explícito
  `(MÉTODO, ruta) → roles permitidos`. Una operación ausente de la matriz **no concede**
  permiso a nadie.
- **Dependencia por operación.** Cada endpoint declara su permiso con
  `requiere_operacion(metodo, ruta)` o `requiere_roles(...)` desde
  `backend/app/api/dependencies.py`. La dependencia reutiliza `get_current_user` (la
  identidad Clerk se resuelve una sola vez por solicitud): sesión ausente o inválida
  conserva el **401**; identidad autenticada sin el rol requerido obtiene **403**; un rol
  ausente, vacío o desconocido nunca concede. `respuestas_de_autorizacion()` publica 401 y
  403 en `/openapi.json` sin alterar el `response_model` de éxito.
- **Alcance de datos en servicios, no en routers.** La regla por objeto/institución vive en
  `backend/app/services/ambito_service.py`: deriva la institución por
  `usuario.departamento_id → departamento.institucion_id`. Un ámbito no resoluble para un rol
  limitado responde **403** (nunca se eleva a global); solo `Superadmin` es global. Los
  servicios reciben la identidad ya resuelta, no flags de confianza del cliente. El catálogo
  maestro de producto/categoría y el `stock_total` de `GET /tickets/catalogos` permanecen
  globales en 007; su particionamiento es la Feature 008.
- **Navegación en el frontend.** `frontend/src/app/core/guards/role.guard.ts` (`RolGuard`,
  standalone) espera la identidad de `AutenticacionService` sin repetir `/auth/me` y compara
  el rol exacto; `frontend/src/app/core/auth/roles.ts` es la única fuente de roles de ruta y
  capacidades. La denegación navega a `/acceso-denegado` y no cierra sesión ni manda a
  `/login`. El guard es navegación, **no** la frontera de seguridad: la autorización real es
  la API (un cliente puede llamarla sin Angular).

#### Read models de consulta (Feature 002)

Un schema Pydantic con `model_config = ConfigDict(from_attributes=True)` sirve para
serializar **una** entidad ORM. En cuanto la consulta cruza tablas y agrega, ese schema
miente: Pydantic busca los campos en el objeto y no los encuentra.

El patrón que usa `listar_existencias()` en `inventario_service.py`:

- El schema de salida **no** lleva `from_attributes`. Lo arma el service a mano.
- **Una** consulta con `select()` de estilo Core, con los onclause **explícitos**
  (`join` / `outerjoin` con la condición a la vista): al elegir columnas sueltas no hay
  entidad en el `FROM` desde la que SQLAlchemy deduzca el join.
- La fila es la **unidad de información** (una sede), así que se agrupa en Python con un
  `dict` por clave primaria, en vez de con `GROUP BY`. `dict` conserva el orden de
  inserción, con lo que el `ORDER BY` de SQL se propaga solo al arma
  `list(acumuladores.values())`.
- Un filtro que dependa del agregado (`solo_criticos` sobre `stock_total`) **no** puede ir
  en el `WHERE`: se aplica en Python después de agrupar. La base de datos acota por texto,
  categoría y sede; solo el agregado se resuelve en memoria, sobre un conjunto ya acotado.

Es el patrón a seguir para cualquier consulta de lectura que no sea "una tabla, una fila".

#### Variante: catálogo multi-lista (Feature 003)

`obtener_catalogos()` en `ticket_service.py` devuelve cuatro listas en un solo DTO, y ahí
el patrón anterior se abre en dos:

- **Una consulta por lista, no un `UNION`.** Los cuatro conjuntos no comparten clave y un
  `UNION` obligaría a castear filas de 3 columnas a 5. Cada lista usa la técnica que le
  corresponde: las dos de entidad son `select(Modelo)` con `.scalars()`, y las dos que
  cruzan tablas son `select()` de columnas con `.mappings()` para validar el DTO desde dict.
- **Aquí sí hay `GROUP BY`, agrupando por clave primaria** (`Producto.producto_id`), porque
  el agregado es una sola columna y no hace falta acumular en Python. Las columnas del
  `group_by` tienen que listar **todas** las del `SELECT`: PostgreSQL 16 lo exige y SQLite es
  más laxo, así que un `group_by` incompleto pasa la suite en memoria y revienta en el
  contenedor.
- **`outerjoin` + `func.coalesce(func.sum(...), 0)`** cuando el DTO declara `NOT NULL` y la
  fila puede no existir: un producto sin filas en `inventario` sale en `0`, no en `None`.
- **El orden de las listas es parte del contrato**, no un detalle: los desplegables del
  frontend muestran los estados en el orden del flujo (D-4 de la 003). Ordenar por
  `estado_id` da el primero del flujo; ordenar por nombre daría otro.
  *Enmienda 05/Nov/2026 (013, AC-27):* el **estado inicial del alta ya no se deriva de
  `estados[0]`**. Backend y frontend lo resuelven por **nombre canónico** (`Pendiente`) y el
  backend responde **409** si el `estado_id` recibido no es ese; el orden del catálogo
  conserva su papel de presentación, no de regla. *Enmienda 26/Nov/2026 (013, §10.7):* el
  nombre canónico vigente es **`EnRevision`**; `Pendiente` deja de existir y la resolución por
  nombre se conserva.

#### Variante: dashboard consolidado con secciones por rol (Feature 009)

`obtener_dashboard_analitico()` en `dashboard_service.py` reúne en **una sola lectura**
varios KPI (escalares), un listado derivado y una actividad acotada, con autorización por
operación y secciones desactivables por rol:

- **Una consulta por sección**, no una por métrica: los KPI escalares son `select(func.count())`
  / `func.coalesce(func.sum(...), 0)` (agregados en SQL) y las listas son una proyección con
  joins explícitos; así el número de consultas es constante y no hay N+1.
- **La autorización va en la operación** (matriz central), pero **qué sección de datos se
  ensambla lo decide el servicio**: un booleano de contrato (`actividad_disponible`) expresa
  la sección no disponible para un rol sin conceder ni ampliar permiso sobre otro endpoint
  (el Solicitante sigue con 403 en `/inventario/movimientos`).
- **La regla de negocio se reutiliza como predicado puro** (`es_stock_critico`) evaluado por
  **fila** de `stock_sede`, no sobre un agregado; el DTO expone `total_alertas == len(alertas)`.
- **Filas con atribución institucional** (`institucion_id`/`nombre`) sin fundir homónimos.
  Desde la **017** el **Superadmin no tiene dashboard**: `GET /dashboard/` responde **403** y su
  superficie es `/control/*`. La **009 §10** acota además al **Bodeguero** a su sede y al
  **Solicitante** a su departamento (tickets del departamento actual del autor) y a la sede de este
  (stock/alertas, `total_departamentos=1`, sin actividad; **403** sin departamento y **409** si el
  departamento no tiene sede); el **Administrador** conserva la institución. El alcance se deriva
  solo de la identidad y de la sesión del tenant, nunca de parámetros del cliente.

#### Modelo relacional y particionamiento por institución (Feature 008)

La Feature 007 dejó el catálogo maestro (`categoria`, `producto`) y el `stock_total` de
`/tickets/catalogos` como excepción global. La Feature 008 los particiona por institución
sobre el **mismo modelo de 12 entidades 3NF**: no se crean entidades ni relaciones de
dominio nuevas; solo se añaden atributos de pertenencia y claves/restricciones compuestas
en tablas existentes. Esta es la justificación que exige `AGENTS.md` §7 antes de alterar
modelos, DDL o el esquema de datos.

**Pertenencia institucional explícita y derivada**

- `categoria.institucion_id` y `producto.institucion_id` (`VARCHAR(20)`, `NOT NULL`, FK a
  `institucion`) hacen que cada registro del catálogo pertenezca a una sola institución
  (D-1). Dos instituciones pueden repetir `nombre_cat`/`nombre`: son filas independientes y
  sus identificadores no sirven para acceder a la otra (AC-1, AC-2).
- `inventario.institucion_id` se **deriva del departamento** y la mantiene el servicio
  (D-2); no es un ámbito independiente que pueda contradecir al departamento.
  `ticket.institucion_id` se deriva del solicitante (`usuario → departamento → institucion`)
  y `detalle_ticket.institucion_id`, del ticket. Son anclas institucionales para las claves
  compuestas, con valores mantenidos por el servicio.
- `rol`, `prioridad` y `estado_ticket` **no** reciben pertenencia: siguen globales y
  compartidos por todas las instituciones (D-5, AC-3). `institucion`, `departamento`,
  `usuario`, `categoria`, `producto`, `inventario`, `movimiento_inventario`, `ticket` y
  `detalle_ticket` quedan aislados directa o transitivamente (`movimiento_inventario` lo
  hereda por su `inventario_id`, sin columna nueva; es auditoría inmutable).
  **⚠ Superado por la Feature 010:** la globalidad de `rol`, `prioridad` y `estado_ticket`
  (D-5) queda **invertida** —desde la Feature 010 se replican por esquema— y el aislamiento
  deja de ser particionamiento lógico sobre tablas compartidas para pasar a esquemas
  PostgreSQL separados. El particionamiento por institución de las nueve entidades restantes
  se conserva como **defensa en profundidad**. Ver
  §"Multi-tenant por esquemas PostgreSQL: control y tenants (Feature 010)".

**Claves simples conservadas y claves compuestas como destinos**

Se conservan las PK simples actuales (`categoria_id`, `producto_id`, `departamento_id`,
`ticket_id`, `inventario_id`, …): los identificadores públicos no cambian y los contratos
existentes siguen válidos. La pertenencia se garantiza con claves únicas compuestas que
sirven de destino a FK compuestas, de modo que PostgreSQL rechace asociaciones cruzadas:

| Tabla | Clave única compuesta | Para qué |
|---|---|---|
| `categoria` | `(institucion_id, categoria_id)` | destino de la FK producto→categoría |
| `producto` | `(institucion_id, producto_id)` | destino de inventario→producto y detalle→producto |
| `departamento` | `(institucion_id, departamento_id)` | destino de inventario→departamento |
| `ticket` | `(institucion_id, ticket_id)` | destino de detalle→ticket |

**Relaciones compuestas que el esquema hace cumplir**

- `producto (institucion_id, categoria_id) → categoria (institucion_id, categoria_id)`:
  un producto solo puede apuntar a una categoría de su misma institución. Sustituye a la FK
  simple `producto.categoria_id → categoria.categoria_id`, que queda subsumida.
- `inventario (institucion_id, departamento_id) → departamento (institucion_id, departamento_id)`
  **y** `inventario (institucion_id, producto_id) → producto (institucion_id, producto_id)`:
  como `inventario.institucion_id` es única por fila, ambas FK obligan a que el departamento
  y el producto del inventario compartan institución; no hay vía para un inventario con
  producto ajeno (AC-2, AC-4). Se mantiene además la FK a `institucion` y la unicidad
  `(departamento_id, producto_id)` existente.
- `detalle_ticket (institucion_id, ticket_id) → ticket (institucion_id, ticket_id)` y
  `detalle_ticket (institucion_id, producto_id) → producto (institucion_id, producto_id)`:
  el detalle queda anclado a la institución de su ticket y obligado a un producto de esa
  misma institución (AC-4). La coherencia del `ticket.institucion_id` con la institución del
  solicitante la valida el servicio en la transacción de alta (AC-11), porque la institución
  del usuario se deriva de su departamento y **no se duplica en `usuario`**, que no se
  modifica en esta feature.

Se descarta confiar solo en filtros de Python: dejaría una vía para insertar referencias
cruzadas fuera del servicio. También se descarta duplicar el nombre como clave o cambiar las
PK, porque rompería la integridad y la compatibilidad de identificadores.

**Compatibilidad y migración**

- `database/01_esquema.sql` pasa a crear el modelo particionado para instalaciones nuevas;
  `database/02_datos_semilla.sql` siembra al menos dos instituciones con catálogo y stock
  homónimos y distintos (AC-1, AC-20).
- Las bases existentes se actualizan con
  `database/98_migracion_particionamiento_institucional.sql`, **idempotente y no
  destructivo**: infiere la institución de cada categoría/producto legado a partir de
  inventario y de detalle/ticket/usuario/departamento, y **aborta sin cambios** identificando
  el registro si la pertenencia es ambigua (AC-14). Preserva IDs, usuarios, tickets,
  detalles, stock y movimientos, y una segunda ejecución no altera datos operativos (AC-15).
  El prefijo `98_` corre antes de `99_migracion_retiro_password.sql`, que no se renombra.
- Las PK simples intactas mantienen la compatibilidad de identificadores en la API. Las
  lecturas globales de Superadmin ganan atribución explícita de institución sin fusionar
  registros de instituciones distintas (AC-8).
- La suite SQLite funciona pero no acredita claves/restricciones compuestas ni la migración;
  esas semánticas se verifican contra PostgreSQL 16 (AC-18).

#### Multi-tenant por esquemas PostgreSQL: control y tenants (Feature 010)

La Feature 008 particionó por institución **sobre tablas compartidas** con `institucion_id`
y claves compuestas. La Feature 010 mueve la frontera: cada institución pasa a un **esquema
PostgreSQL propio** dentro de la misma base `apt_erp`, y aparece un **esquema global de
control** que resuelve la identidad antes de abrir cualquier sesión de negocio. Esta sección
es la justificación que exige `AGENTS.md` §7 ("no alterar el modelo de 12 entidades 3NF sin
justificación aprobada en `stack.md`") y se redacta **antes** de tocar modelos, DDL o base,
conforme al prerrequisito de la Feature 010. La aprobación explícita de este cambio es la
que desbloquea las tareas T2…T10 de esa feature.

**Qué no cambia (modelo de dominio invariante)**

- Se conservan las **mismas doce entidades 3NF** del DDL canónico `database/01_esquema.sql`:
  mismas tablas, columnas, PK, claves únicas compuestas, FK, `CHECK`s y valores por defecto.
  Ninguna entidad de dominio se elimina, se fusiona ni se reasigna.
- Se conservan las **nulabilidades** acordadas: `usuario.departamento_id NOT NULL` y
  `departamento.institucion_id NOT NULL` siguen siendo `NOT NULL`. La identidad global del
  Superadmin no introduce excepciones de nulabilidad (ver más abajo).
- Se conserva `institucion_id` y las claves compuestas de la Feature 008 dentro de cada
  tenant como **defensa en profundidad** (D-3): el aislamiento de esquema es la primera
  frontera y las restricciones locales la segunda.

**1. Esquemas por institución y esquema de control**

- Cada institución habita un **esquema tenant** distinto dentro de una única base física
  `apt_erp`; se mantiene **una sola conexión y un solo pool** (D-1). No se crea una base,
  instancia ni pool por institución.
- El **esquema de control** es global y no es el tenant de ninguna institución concreta.
  Contiene el registro fuente de verdad de instituciones, la identidad/rol Superadmin, el
  mapa de resolución y las estructuras auxiliares de esta sección.
- **Por qué:** satisface el requisito de separación física por institución sin multiplicar
  bases ni pools, y fija un punto único y global donde resolver la identidad antes de
  cualquier operación de negocio.

**2. Institución espejo en cada esquema tenant**

- El DDL canónico tiene **seis FK locales hacia `institucion`**: `departamento`,
  `categoria`, `producto`, `inventario`, `ticket` y `detalle_ticket`. Para aplicar ese DDL
  **sin cambios** en cada esquema, cada tenant **replica una fila `institucion`** —la fila
  espejo— de la institución registrada en control.
- La **fuente de verdad** del registro institucional permanece en control (D-5): el espejo
  tenant es una copia local que satisface las FK del esquema, no la autoridad del ciclo de
  vida global. Los cambios del registro canónico se reflejan en el espejo correspondiente.
- **No hay FK cross-schema.** Se descarta declarar en los tenants una FK hacia la
  `institucion` de control: PostgreSQL no admite FK entre esquemas de forma portable/estable
  y, sobre todo, acoplaría cada esquema tenant al esquema de control, contradiciendo el
  aislamiento y la independencia de aprovisionamiento y migración de cada institución.
- **Por qué:** replicar la fila conserva el DDL canónico idéntico por esquema y sus seis FK
  locales, sin introducir referencias entre esquemas.

**3. Catálogos replicados por tenant (inversión de la norma de Feature 008)**

- **Norma anterior (Feature 008, D-5):** `rol`, `prioridad` y `estado_ticket` son catálogos
  **globales y compartidos** por todas las instituciones; `02_datos_semilla.sql` los siembra
  una sola vez sin `institucion_id`.
- **Norma desde la Feature 010:** esos tres catálogos se **replican en cada esquema tenant**
  con sus valores funcionales requeridos. El **`rol` del Superadmin vive en control**, junto
  a la identidad global.
- **Por qué la inversión:** con un esquema por institución, `usuario → rol`, y
  `ticket → prioridad` / `ticket → estado_ticket`, son relaciones que deben resolverse
  **localmente** dentro del esquema del tenant. Mantener un catálogo global obligaría a FK
  cross-schema (descartado en el punto 2) o a referencias colgantes. Replicar catálogos
  pequeños de cardinalidad fija es más simple, mantiene el DDL autocontenido por esquema y
  permite que cada institución evolucione sus valores sin afectar a las demás. El orden del
  flujo de `estado_ticket` sigue siendo parte del contrato (Feature 003, D-4).
- **Alcance de la inversión:** es exactamente esta; el resto de la norma de la Feature 008
  (columnas de pertenencia, claves compuestas, migración `98_`) se conserva.

**4. Mapa `correo → esquema` en control**

- Estructura persistente **nueva** `mapa_usuario_esquema` en el esquema de control. Es
  **auxiliar al modelo de dominio**: no es una de las doce entidades 3NF ni participa de sus
  relaciones; existe para la resolución previa a la sesión tenant.
- Propiedades: `correo` como **clave primaria** (una identidad local no apunta a más de un
  esquema; una fila por usuario), `institucion_id` con FK al registro de control,
  `nombre_esquema` generado/validado en servidor **sin** restricción de unicidad en la base, y
  `activo` (solo asociaciones activas resuelven). Cubre a **todos** los usuarios locales
  migrados, no solo al Superadmin.
- **Por qué el `nombre_esquema` no lleva unicidad de base.** El mapa tiene una fila **por
  usuario** (clave primaria `correo`). Todos los usuarios de una misma institución comparten
  el mismo esquema, así que `nombre_esquema` se repite legítimamente entre sus filas; una
  restricción `UNIQUE (nombre_esquema)` impediría mapear más de un usuario por institución y
  contradiría AC-10 (el mapa debe cubrir a **todos** los usuarios migrados — en la semilla
  real, los 7 usuarios de `INST-001`). La unicidad estaba pensada para sostener la invariante
  "dos instituciones no comparten esquema", pero esa invariante **no es una propiedad
  relacional del mapa** y por tanto no se puede imponer con una restricción en esta tabla.
- **Cómo se garantiza la invariante sin la restricción.** El nombre de esquema es
  **determinista a partir del ID canónico de institución** (`tenant_service.
  nombre_esquema_para_institucion`) y **nunca es input del cliente**: se genera y valida en
  servidor. Dos instituciones con IDs distintos producen nombres distintos (el sufijo estable
  del SHA-256 evita colisiones), y la operación de aprovisionamiento rechaza explícitamente la
  reutilización de un esquema ya tomado (`_reservar_control`/`_mapa_por_nombre_esquema`). La
  garantía es, por tanto, **por derivación en servidor**, no por una restricción de base que
  no puede sostenerse con un mapa por usuario.
- **Por qué:** el correo primario verificado de Clerk es la única entrada confiable del
  cliente; se necesita un punto global, fuera de los tenants, que traduzca correo a esquema
  antes de consultar datos de negocio. Mover la invariante de esquema a la clave de correo
  permite mapear a todos los usuarios sin renunciar a la separación entre instituciones.

**5. `version_esquema` por tenant**

- Estructura persistente **nueva** por cada esquema tenant, con **exactamente una fila
  vigente** (`version_id` PK, `version` texto no vacío, `actualizada_en` timestamp). Tampoco
  es una entidad de dominio: es una marca de control de versión del DDL.
- La versión objetivo es una constante de despliegue (`VERSION_ESQUEMA_OBJETIVO`, inicial
  `010.1`) compartida por el código que resuelve y el procedimiento de migración. La
  comparación es de igualdad exacta; diferente, ausente, duplicada, futura o ilegible
  **deniega cerrado** y el tenant no se enruta.
- **Por qué:** un valor de versión solo sirve como control de seguridad si **determina el
  comportamiento observable de enrutamiento**. Permite distinguir un tenant completo y
  compatible de uno parcial, y es el checkpoint de idempotencia de bootstrap, migración y
  aprovisionamiento.

**6. `schema_translate_map` como selección de esquema por ejecución**

- El esquema efectivo se selecciona con **`schema_translate_map` de SQLAlchemy**, aplicado al
  contexto/ejecución de cada sesión, con el nombre de esquema procedente **únicamente** del
  registro de control y validado contra una allowlist de nombres generados. El modelo usa un
  esquema lógico común traducido al esquema tenant; las operaciones de control usan un
  contexto de control separado. El `schema_translate_map` **no** se muta en el `Engine`
  compartido ni se comparte una `Session` entre solicitudes.
- **Alternativa descartada: `search_path`.** Cambiar `search_path` deja **estado mutable
  asociado a la conexión**; al devolverse la conexión al pool y reciclarse en otra petición,
  ese estado se **filtra** entre tenants. Limpiarlo en un `finally` puede fallar ante
  excepciones, rollback o desconexión. `schema_translate_map` mantiene la elección en la
  ejecución ORM/Core y evita que el estado de la conexión del pool sea autoridad de tenant.
- Al cerrar cada petición se cierra la `Session` y su transacción y la conexión vuelve al
  pool **sin ningún `SET search_path`** ni estado de tenant persistente.

**7. Identidad global del Superadmin en control, con las mismas tablas 3NF**

- El esquema de control contiene el **mismo modelo 3NF** que un tenant: una institución
  administrativa (p. ej. «CompuStock SaaS»), un departamento administrativo y sus filas
  `usuario` y `rol`; la identidad del Superadmin vive ahí.
- Se mantienen `usuario.departamento_id` y `departamento.institucion_id` como `NOT NULL`: la
  identidad global se representa con las **mismas relaciones 3NF**, sin crear entidades
  paralelas ni excepciones de nulabilidad.
- El `rol` del Superadmin reside en el `rol` de control y se consulta en control; **nunca se
  enruta como usuario tenant**.

**8. Convivencia con Docker, semilla destructiva y migración explícita**

- `database/01_esquema.sql` sigue siendo el **DDL canónico** de doce tablas, base para
  bootstrap/control y para construir cada tenant. `database/02_datos_semilla.sql` **conserva
  su carácter destructivo** (`TRUNCATE … RESTART IDENTITY`) únicamente como **semilla QA de
  instalación limpia o reset expresamente autorizado**; debe abortar antes del primer
  truncado si detecta datos, mapeos o versión que indiquen base existente.
- El montaje de `./database` en `/docker-entrypoint-initdb.d` **solo se ejecuta al crear un
  volumen vacío**; en un volumen existente initdb no vuelve a correr. Por eso la migración de
  la base real **no puede** depender del initdb.
- La **migración** de la base `apt_erp` existente es un **script operacional explícito**,
  ejecutado con `psql` y `ON_ERROR_STOP=1` sobre respaldo/ventana de mantenimiento, **fuera
  del montaje automático de initdb**, que **nunca ejecuta la semilla destructiva**. Es
  transaccional por fase, idempotente por comparación de versión y **no renombra ni reordena**
  `98_migracion_particionamiento_institucional.sql` ni `99_migracion_retiro_password.sql`.
- **Por qué:** separa tres situaciones que no comparten flujo —instalación limpia, volumen ya
  inicializado y migración en sitio— y garantiza que la semilla no pueda truncar datos
  operativos, mapeos o tenants aprovisionados.

**Estructuras auxiliares frente al modelo de dominio**

`mapa_usuario_esquema` y `version_esquema` son **estructuras auxiliares** de control y de
tenant respectivamente: viven fuera del modelo de 12 entidades 3NF y no alteran sus
relaciones ni nulabilidades. La aprobación de esta sección cubre su creación en DDL y en
modelos, conforme al prerrequisito de la Feature 010.

#### Evolución del modelo organizacional e inventario por sede (Feature 011)

La Feature 011 supera explícitamente la afirmación de la sección “Multi-tenant por esquemas
PostgreSQL (Feature 010)” que establece que se conservan las mismas doce entidades 3NF y que
ninguna entidad de dominio se elimina, fusiona o reasigna. La nueva granularidad operativa
del inventario es `(sede_id, producto_id)`: el stock por sede sustituye el saldo operativo
por departamento de `inventario`, y el total institucional se deriva exclusivamente como
suma de los saldos por sede. No se mantienen saldos operativos departamentales o
institucionales independientes.

El modelo de dominio pasa de doce a catorce entidades: se incorporan `sede` y `stock_sede`.
`departamento_encargado` es una tabla puente auxiliar de asociación, comparable a
`mapa_usuario_esquema`, y no se cuenta como entidad de dominio (retirada por la enmienda 012
del 27/Nov/2026; ver la sección correspondiente de este documento). Se agregan
`departamento.sede_id` y `usuario.sede_id` como referencias nullable con precondiciones
operativas; `ticket.sede_id` nullable conserva la instantánea de sede de tickets nuevos y
permite representar tickets legados; y `movimiento_inventario.stock_sede_id` nullable
identifica movimientos nuevos contra stock por sede. Las columnas y restricciones compuestas
locales deben impedir asociaciones incoherentes dentro del tenant, sin FK cross-schema.

**Nota histórica:** las menciones al «modelo de 12 entidades 3NF» que aparecen en las
justificaciones de las Features 008 y 010 (§2 de este documento) y en el comentario del árbol
de `database/` (§1) son **históricas**: describen el estado vigente hasta la Feature 010 y
quedan **superadas** por esta sección, que fija el modelo de dominio en **14 entidades** (más
`departamento_encargado` auxiliar, hoy retirada). Se conservan sin reescribir por trazabilidad de las
justificaciones aprobadas.

Las filas legadas de `inventario` referenciadas por `movimiento_inventario.inventario_id` se
conservan sin modificación, al igual que sus claves y todos los movimientos históricos.
`inventario.ubicacion` queda como dato legado y no se traslada automáticamente a
`sede.direccion`. Los movimientos nuevos de negocio y consolidación referencian
`stock_sede_id`; para esos movimientos `inventario_id` queda nulo, mientras los movimientos
históricos conservan su `inventario_id`.

La migración crea sedes deterministas por tenant y asigna departamentos mediante
round-robin estable por `departamento_id`. Antes de cambiar cada tenant mide por producto la
suma de las filas departamentales; después exige que la suma de stock por sede sea
exactamente ese valor. Para cada `(sede, producto)`, el saldo inicial debe ser igual a la
suma de sus movimientos nuevos de consolidación `ENTRADA`. Cualquier discrepancia aborta sin
declarar éxito. La consolidación se audita con movimientos nuevos y nunca reescribe ni borra
movimientos históricos.

La unicidad operativa es una fila por `(sede_id, producto_id)`. `stock_minimo` y criticidad
se evalúan por sede. Los KPI de `GET /dashboard/` conservan las fórmulas y semántica de
Feature 009, aplicadas a la nueva granularidad por sede y al alcance por rol de la 009 §10
(Bodeguero por sede; Solicitante por departamento y por la sede de este), sin consultar cifras
departamentales legadas de stock. `GET /inventario/existencias` expone sede y saldo; los endpoints
de consulta no leen ni exponen las filas legadas de `inventario`.

La asignación departamento-sede y usuario Bodeguero-sede se almacena en referencias
nullable; la obligatoriedad es operativa, no `NOT NULL`: las operaciones que dependan de una
asignación faltante se rechazan. Cada ticket nuevo almacena en `ticket.sede_id` una
instantánea al crearse y el retiro usa esa sede aun si el departamento cambia luego.
Tickets y movimientos históricos no se redirigen. Un tenant recién aprovisionado recibe
automáticamente “Sede Central”; el CRUD administrativo de sedes permanece en Feature 012.

El token objetivo de DDL pasa a `011.1`. Bootstrap/aprovisionamiento, control y cada tenant
deben recibir estructura compatible; el routing compara igualdad exacta y deniega cerrado
ante versión diferente, ausente, incompleta o duplicada. La migración de instalaciones
existentes es explícita, transaccional/idempotente según sus checkpoints y no usa la semilla
destructiva.

**Por qué:** el inventario debe representar la bodega física compartida por los departamentos
de una sede y no puede seguir fingiendo una granularidad departamental que el dominio ya no
usa; al mismo tiempo, la auditoría histórica permanece íntegra y el saldo institucional sigue
siendo una derivación, no una segunda fuente de verdad. Esta es la justificación que exige
`AGENTS.md` §7 antes de tocar modelos, DDL o migraciones, y la aprobación de este apartado es
el prerrequisito de implementación de la Feature 011.

#### Gestión del ciclo de vida institucional y capacidades funcionales (Feature 012)

La Feature 012 agrega `control.institucion.activo` como estado de ciclo de vida del registro institucional canónico. La fila de control es la fuente de verdad; `mapa_usuario_esquema.activo` conserva exclusivamente el significado de asociación local correo-esquema y no se reutiliza para suspender una institución. La resolución de identidad consulta `control.institucion.activo` antes de comprobar versión o seleccionar el tenant: una institución inactiva no resuelve a su esquema y las operaciones de negocio de sus identidades locales deniegan con 401. Reactivar restaura el routing solo si el tenant ya cumple la versión objetivo. La desactivación no borra la institución, el tenant, sus mapas, datos ni historial.

La Feature 012 incorpora además `funcion_institucion`, estructura auxiliar únicamente en `control`, con una fila por pareja `(institucion_id, funcion)`, FK local a la institución, estado `habilitada` explícito y unicidad de la pareja. No es entidad de dominio, permiso de usuario, capacidad de rol ni catálogo configurable. El conjunto cerrado de identificadores es `catalogo`, `inventario`, `tickets`, `kanban`, `dashboard` y `gestion_organizacional`; no se crea una tabla de catálogo ni se infiere disponibilidad a partir de roles o datos existentes. Las capacidades deshabilitadas se aplican como gating backend 403 adicional a la matriz central, que permanece como autoridad independiente de rol. La fila de capacidad no concede permisos ni elimina información al deshabilitar.

En instalaciones nuevas, `database/01_esquema.sql`, `database/02_datos_semilla.sql` cuando corresponda y `database/03_construir_tenants_011.sql` (o su constructor vigente) deben crear el atributo/auxiliar solo en control y aprovisionar para cada institución las seis capacidades inicialmente habilitadas. En instalaciones existentes, una migración operacional idempotente bajo `database/migraciones/` añade `activo` con valor inicial compatible, crea las seis filas habilitadas por institución y eleva la versión de control/tenants conforme al procedimiento aprobado, sin semilla destructiva ni pérdida de datos. El espejo tenant de `institucion` permanece limitado a `institucion_id` y `nombre`; `activo` y `funcion_institucion` nunca se copian al tenant.

**Por qué:** el estado canónico permite suspender y reactivar una institución en el punto global que precede al routing, sin confundir institución con asociación individual. La tabla auxiliar hace persistente y auditable la disponibilidad de las seis funciones por tenant, separándola de autorización por rol y del modelo de negocio. Ambos cambios se justifican como ampliación del esquema de control y estructuras auxiliares, no como nuevas entidades de dominio tenant; deben existir en el DDL, modelo, aprovisionamiento, migración y routing antes de habilitar su uso.

La Feature 012 agrega además un estado lógico `activo` a las tablas tenant `sede` y `departamento` (`BOOLEAN NOT NULL DEFAULT TRUE`), porque los criterios aprobados exigen mostrar y alternar el estado activo/inactivo de sedes y departamentos (AC-6/AC-11) y hoy ninguna de esas entidades porta un estado. Marcar `activo = FALSE` es una **desactivación lógica reversible**: la fila, sus claves, sus dependencias y su historial permanecen intactos y la reactivación consiste en reponer el valor, nunca en recrear el registro. El estado del **usuario local** se mantiene en `mapa_usuario_esquema.activo` (la asociación local correo-esquema) y **no** recibe una columna nueva en `usuario`. El DDL de instalación nueva, el constructor de tenants y el modelo ORM materializan `sede.activo` y `departamento.activo`; una instalación existente los recibe por la migración operacional de la 012 con valor inicial compatible y sin pérdida de datos.

**Por qué:** `sede` y `departamento` son entidades tenant cuya vigencia operativa es un atributo propio del dominio organizacional, no una propiedad del esquema de control; añadirlo como estado lógico evita el borrado físico, conserva la trazabilidad histórica ya exigida por el proyecto y mantiene el ciclo de vida institucional (control) diferenciado del ciclo de vida de cada entidad organizacional. No se introduce entidad nueva de dominio —`activo` es una columna de tablas existentes— y el repliegue de una desactivación no depende de reconstruir datos, sino de reponer el estado, por lo que la operación es reversible y auditable.

#### Ciclo de vida del ticket: estado `Anulado` e historial de transiciones (Feature 013)

La Feature 013 añade a cada catálogo `estado_ticket` replicado por tenant (sección «Multi-tenant por esquemas PostgreSQL: control y tenants (Feature 010)», punto 3 de este §2) una quinta fila canónica, `Anulado`, alcanzable **solo** por anulación (dueño Solicitante o Administrador de la institución) o rechazo (Bodeguero o Administrador), ambos con motivo obligatorio. `Cerrado` y `Anulado` pasan a ser los dos estados terminales, reconocidos por su **nombre canónico** y no por su posición ordinal: el cambio de estado del flujo lineal no puede llevar **a** `Anulado` ni salir **de** él; `Anulado` queda fuera de la secuencia lineal de la Feature 004 y un ticket nacido en ese estado se rechaza en el alta. El estado es de **presencia obligatoria en toda instalación**: la semilla de instalación nueva lo siembra, el constructor de tenants lo replica en cada esquema y una migración operacional idempotente bajo `database/migraciones/` lo añade a las bases existentes junto con el resto de cambios de esta sección, elevando el token de versión de control y de cada tenant a `013.1` (mismo procedimiento de las 011/012). El catálogo permanece sin CRUD, como el resto de estados.

**Enmienda 05/Nov/2026 (AC-27 de la 013): el alta nace siempre en `Pendiente`.** El estado inicial ya no lo elige el cliente: `POST /tickets/` conserva `estado_id` obligatorio y debe transportar el id del estado `Pendiente` —resuelto por **nombre canónico**, nunca por posición del catálogo—, y cualquier otro estado (o un catálogo sin `Pendiente`) responde **409** antes de escribir. Queda derogada la admisión de `Cerrado` en el alta y su sellado de `fecha_cierre` (004 AC-17): `Cerrado` solo se alcanza por el despacho transaccional de la 005, de modo que `fecha_cierre` conserva un único significado. En la interfaz el estado se muestra como dato fijo y la prioridad arranca en `Media` por nombre canónico, editable. La regla no añade DDL, semilla, migración ni operaciones a la matriz.

La Feature 013 crea además `historial_transicion_ticket`, una tabla de historial **por esquema tenant** (y, por paridad estructural del DDL canónico, también en el esquema de control, que conserva sus tablas de ticket vacías como el resto del modelo 3NF): una fila por transición del ciclo de vida, con `historial_transicion_id` (PK), `ticket_id` (FK local a `ticket`), `estado_origen_id` (FK a `estado_ticket`, **nulo solo en la fila de creación**), `estado_destino_id` (FK a `estado_ticket`), `usuario_id` (FK a `usuario`, el actor), `fecha_transicion` (marca de tiempo) y `motivo` (`VARCHAR(500)` nullable — la escala de la descripción del ticket; la anulación y el rechazo lo exigen no vacío). Es **inmutable y de solo lectura por API**: no existe operación pública de creación, edición ni borrado fuera de las transiciones mismas, y cada fila se escribe en **la misma transacción** que el cambio de estado que representa (`constitucion.md` §3). No lleva columna `institucion_id`: su aislamiento es el de su esquema tenant, con la misma defensa que `movimiento_inventario` (anclado por su ticket, que ya porta la institución), sin duplicar un ancla que la composición local ya garantiza.

**El historial es la 15.ª entidad de dominio, no una estructura auxiliar.** El modelo pasa de **14 a 15 entidades de dominio** (más `departamento_encargado`, que sigue siendo el único puente auxiliar). El criterio que lo separa de las auxiliares es el mismo con que la 011 contó `movimiento_inventario` como entidad: el historial **es un hecho de negocio** (quién movió un ticket, cuándo, de qué estado a qué estado y por qué), sostiene la Trazabilidad Absoluta del `constitucion.md` §2 sobre el ciclo de vida del ticket, participa en relaciones reales (FK a `ticket`, `usuario` y `estado_ticket`) y es **visible para el usuario** a través de una operación pública de la API. Las auxiliares existentes no cumplen ninguno de esos rasgos: `departamento_encargado` es un puente de asociación sin atributos propios, `mapa_usuario_esquema` y `version_esquema` son infraestructura de enrutamiento y control de versión invisibles al negocio, y `funcion_institucion` es una bandera de disponibilidad. Clasificarla como auxiliar obligaría a justificar por qué una tabla de negocio consultable por API queda fuera del modelo de dominio, y a explicar el doble rasero con `movimiento_inventario`.

**Por qué no se sella `fecha_cierre` en la anulación (D-5 de la 013):** `fecha_cierre` conserva su significado vigente de la 004/005 —cierre por despacho, estado `Cerrado`— y sellarla en una anulación haría que "fecha de cierre" signifique dos cosas distintas (entregado vs. cancelado), rompería la regla "todo ticket en `Cerrado` tiene fecha" y deformaría cualquier lectura derivada de esa columna. Un ticket anulado queda con `fecha_cierre` **nula**; la fecha exacta de su anulación vive en la fila del historial (actor, instante y motivo), que desde esta feature es la fuente de verdad del ciclo de vida completo. Tampoco se agrega una segunda columna de fecha al ticket: sería redundante con el historial, que ya registra el instante de cada transición, y crear dos columnas de cierre con semánticas rivales replicaría exactamente la ambigüedad que se evita al no sellar la vigente.

**Por qué el token de versión sube a `013.1`:** la comparación de enrutamiento es de igualdad exacta contra `VERSION_ESQUEMA_OBJETIVO` (punto 5 de la sección de la Feature 010 en este §2) y su propósito es deniegar en cerrado a un tenant cuyo DDL no coincide con el que el código espera. La 013 cambia el DDL de cada tenant de dos formas observables —una fila nueva en `estado_ticket` y una tabla nueva `historial_transicion_ticket`—: un tenant que quedara en `012.1` rechazaría anulaciones (catálogo sin `Anulado`) o fallaría al registrar transiciones (tabla ausente), que es exactamente el desajuste que el control de versión existe para impedir. Por eso el objetivo sube de `012.1` a `013.1` en la constante de despliegue, en el constructor y en la migración operacional, con la misma verificación fail-closed (una sola fila vigente por esquema; diferente, ausente, duplicada o ilegible deniega cerrado).

**Compatibilidad y migración:** el DDL de instalación nueva (`database/01_esquema.sql` y el constructor de tenants vigente) crea `historial_transicion_ticket` y siembra `Anulado`; las bases existentes reciben ambos por una migración operacional explícita e idempotente bajo `database/migraciones/` (token `013.1`), transaccional, sin semilla destructiva y sin pérdida de datos. Las transiciones ocurridas antes de esta feature **no se migran ni reconstruyen**: la 005 declaró que no persiste autoría y fabricar filas inventaría trazabilidad; las instalaciones existentes quedan con el historial de cada ticket vacío o desde su primera transición posterior. La suite SQLite funciona pero no acredita replicación por esquema ni el token de versión; esas semánticas se verifican contra PostgreSQL 16 en los tests gated.

**Por qué:** el negocio necesita responder "¿quién movió este ticket, cuándo y por qué?" y hoy solo existe el estado actual; un único estado terminal `Anulado` con motivo en el historial absorbe anulación y rechazo sin partir el vocabulario del tablero, y el historial inmutable cumple la Trazabilidad Absoluta sin deformar `fecha_cierre` ni la auditoría de inventario (la anulación no mueve stock). Esta es la justificación que exige `AGENTS.md` §7 antes de tocar modelos, DDL, semilla, constructor o migraciones, y la aprobación de este apartado es el prerrequisito de implementación de la Feature 013. La aprobación eleva el conteo de `AGENTS.md` §7 a **15 entidades de dominio**; actualizar esa cifra y `MEMORY.md` corresponde al cierre de la feature (grep de coherencia, `AGENTS.md` §8.7).

**Enmienda 26/Nov/2026 (catálogo de cuatro estados y retiro).** El catálogo `estado_ticket` replicado por tenant pasa a **cuatro filas** —`EnRevision`, `EnCurso`, `Cerrado` y `Anulado`—: `Pendiente` desaparece y su nombre canónico es `EnRevision`, que es el estado inicial del alta (`POST /tickets/` con ese `estado_id`, resuelto por nombre; cualquier otro responde **409**). La secuencia lineal es `EnRevision → EnCurso → Cerrado`; `Anulado` queda fuera y sigue siendo terminal. El **retiro** (antes «despacho») lo registra solo el **Bodeguero de la sede del pedido**: rebaja `stock_sede` con una `SALIDA` por detalle, fija `cantidad_entregada`, sella `fecha_cierre` y escribe la fila `EnCurso → Cerrado`, todo en una transacción ACID; la observación de cada `SALIDA` es «Salida por retiro del ticket #…». `Cerrado` deja de ser terminal absoluto: solo el **Administrador** puede anularlo (`Cerrado → Anulado`) **mientras el Solicitante no haya confirmado la entrega**, devolviendo el stock con una `ENTRADA` por detalle con `cantidad_entregada > 0`, reseteando las cantidades entregadas, dejando `fecha_cierre` nula y escribiendo la fila del historial con actor y motivo, en una sola transacción con bloqueo del ticket y de las filas `stock_sede`. La confirmación del Solicitante dueño sigue siendo el acuse `Cerrado → Cerrado` (sin cambiar estado, `fecha_cierre`, stock ni movimientos) y es **final**: una vez confirmada, la anulación responde **409** sin efectos. `Anulado` no tiene salida y el `PATCH /estado` de legado sigue bloqueando entrar o salir de `Cerrado` y de `Anulado`; el retiro y el registro manual de movimientos (`POST /inventario/movimientos`) son solo del Bodeguero. Sin DDL ni migración: siguen **26/23** tablas, **21** entidades y el token `026.0` en el momento de esta enmienda (la enmienda posterior de la 012, ya implementada, los llevó a 25/22 y `026.1`). La 021 conserva su regla: solo `EnCurso` participa en la simulación, no se crea un estado «recibido» y la devolución es stock, no demanda. La base se reconstruye con `down -v` + `up -d`.

**Superación (26/Nov/2026).** Quedan superadas, en lo que contradicen esta enmienda: las menciones a `Pendiente` como estado existente (incluida la enmienda del 05/Nov/2026 de esta sección), la «quinta fila» del catálogo y su token `013.1`, la terminalidad absoluta de `Cerrado` (incluida la ausencia de salida administrativa), la ruta `/despacho` y los nombres `TicketDespacho`/`despachar_ticket` como contrato vigente, y la etiqueta «Despachado». La historia de la 004/005/013 se conserva como registro; el contrato vigente es el de la §10 de la 013.

#### Proyección del ciclo de invitaciones y evidencia administrativa (Feature 017)

La Feature 017 amplía `control.mapa_usuario_esquema` con `estado_invitacion`, `invitacion_id`, `invitacion_expira_en` e `invitacion_aceptada_en`. `estado_invitacion` admite `pendiente`, `aceptada`, `revocada` y `expirada`; este último se deriva únicamente de `invitacion_expira_en`. `invitacion_id` identifica la invitación en Clerk. La aceptación se registra mediante una escritura condicional en el primer login con correo primario verificado y asociación local activa. El estado de invitación es una proyección persistida: los listados no consultan Clerk, no exponen URLs y presentan los estados legados o desconocidos como `no disponible`. El indicador `mapa_usuario_esquema.activo` conserva por separado el estado de la asociación local.

La Feature 017 incorpora además `control.registro_motivo_constancia`, una estructura auxiliar de control para evidencia recuperable de mutaciones administrativas y fallos de compensación. Registra actor, usuario objetivo cuando exista, institución, acción, código y texto del motivo cuando corresponda, fecha/hora e identificador idempotente. Admite constancias de compensación de invitación fallida y de fallo al persistir un motivo; la constancia de invitación fallida conserva `invitacion_id`, el instante y el resultado del intento de revocación, nunca la URL. La estructura no tiene endpoint lector en la Feature 017. Se conserva para su posible lectura en una futura feature de bitácora de motivos, aún sin numerar, que definirá la política de retención antes de exponerla.

Estas dos estructuras viven **solo en `control`**: sus columnas y tabla no se copian a los esquemas tenant ni modifican las relaciones o nulabilidades del modelo canónico. Son estructuras auxiliares de gobierno y resolución, no entidades de dominio. Por tanto, la Feature 017 no altera las **15 entidades de dominio** ni `departamento_encargado`, que continúa siendo una tabla auxiliar de asociación.

La instalación limpia debe materializar ambos cambios mediante `database/01_esquema.sql` y `database/02_datos_semilla.sql`, y las pruebas gated de esquema e instalación limpia deben verificar su estructura en control y su ausencia en los tenants. Conforme a AGENTS.md §8.8, la base se reconstruye recreando el volumen; no se crean migraciones.

**Por qué:** el estado persistido de invitación evita consultas vivas a Clerk en listados y permite marcar la aceptación a partir de un login verificado. El registro auxiliar conserva evidencia e idempotencia para cambios que abarcan confirmaciones tenant y control sin una transacción distribuida, y permite localizar invitaciones huérfanas sin almacenar enlaces. Ambas estructuras apoyan el gobierno y el enrutamiento SaaS, pero no describen hechos del dominio de inventario, tickets u organización; mantenerlas en control evita añadir tablas o atributos de identidad a cada tenant y preserva intacto el modelo canónico.

#### Ciclo de vida del catálogo: estados reversibles e historiales (Feature 014)

La Feature 014 incorpora el atributo lógico `activo` a las entidades tenant `producto` y `categoria`. Ambos nacen activos en instalaciones limpias y las transiciones activo/inactivo son reversibles. La desactivación no elimina las entidades ni altera stock, movimientos o detalles de tickets; el catálogo operativo omite productos inactivos y productos cuya categoría está inactiva. El estado de categoría solo puede pasar a inactivo sin productos activos vinculados; un producto solo se puede desactivar con saldo cero en `stock_sede` (la tabla `inventario` es legado congelado y no participa en esa regla). La creación vigente de producto en categoría inactiva se rechaza y un producto activo no puede quedar bajo categoría inactiva.

La feature crea dos tablas de historial de negocio tenant, una para transiciones de producto y otra para transiciones de categoría. Cada fila referencia directamente el recurso de su tipo, el actor persistido, instante, estado anterior/nuevo y motivo libre obligatorio de hasta 500 caracteres. Cada escritura de estado y su fila de historial se confirman o revierten juntas; la lectura es inmutable y exclusiva del Administrador Institucional de su tenant. Por paridad estructural del DDL canónico, las dos tablas existen también en `control`, que no recibe registros operativos de estas transiciones.

**Son la 16.ª y 17.ª entidades de dominio** (historial de producto e historial de categoría), no auxiliares: cada una registra hechos de negocio con actor, tiempo, estados y motivo, mantiene relación verificable con el recurso correspondiente y se consulta por API. Separarlas evita una referencia polimórfica a dos tablas distintas que no podría verificarse con una FK ordinaria. El modelo canónico pasa de 15 a 17 entidades de dominio (más `departamento_encargado`, auxiliar). El DDL pasa de 20 a **22 tablas en control** y de 17 a **19 tablas por tenant**; la semilla de instalación limpia inicializa productos/categorías como activos y la versión objetivo sube de `013.1` a **`014.1`**. La aprobación de esta justificación precede a cambios de modelos y DDL conforme a AGENTS.md §7.

**Por qué:** el estado explícito evita que artículos retirados permanezcan disponibles para nuevas solicitudes, mientras que los dos historiales preservan quién cambió la disponibilidad, cuándo y por qué sin romper referencias ni la auditoría de stock. La paridad de esquema garantiza que cada tenant enrutado puede ejecutar las operaciones con estructura compatible.

#### Filtros organizacionales de existencias y lectura de ámbito (Feature 018)

La Feature 018 **no alteró el modelo de datos, el DDL ni la versión de esquema**: en su cierre seguía en **17 entidades de dominio** (más `departamento_encargado` auxiliar), 22 tablas en `control`, 19 por tenant y token **`014.1`**. Fue una ampliación **aditiva de contrato**, no de entidades. La enmienda 28/Nov/2026 (§12) tampoco cambia DDL, modelo, semilla ni versión: el baseline vigente es **21 entidades de dominio**, **25 tablas en `control`**, **22 por tenant** y token **`026.1`**.

Sobre la matriz central de autorización (`backend/app/core/permisos.py`) se añade **una sola** operación: `GET /api/v1/inventario/ambito` → `{Administrador, Bodeguero}`. La cardinalidad pasó de **60 a 61 operaciones**; las 60 previas conservan exactamente sus roles y ninguna se retira. La operación nueva se ata a la capacidad institucional ya existente **`inventario`** en `backend/app/core/capacidades.py`, de modo que una institución con `inventario` apagada recibe **403** en la lectura de ámbito, además del gating preexistente de `GET /inventario/existencias`. El conjunto cerrado de seis capacidades de la Feature 012 no cambia. La enmienda 28/Nov/2026 no altera la matriz ni las capacidades: el total vigente es **73 operaciones v1** (**75** OpenAPI) y la operación de ámbito conserva `{Administrador, Bodeguero}` con gating `inventario`.

El contrato de `GET /api/v1/inventario/existencias` se amplió con el parámetro de consulta opcional **`sede_id`** (`int | None`). Tras la enmienda 28/Nov/2026 (D-17) es el **único filtro organizacional**: `departamento_id` se retiró de la firma, del servicio, de la documentación y de OpenAPI. `sede_id` se incorpora al predicado de `stock_sede` **antes del `outerjoin`** y, cuando está presente, exige `stock_sede_id.is_not(None)`, degradando el `outerjoin` a `INNER` efectivo. No se hace un `db.get(Sede, sede_id)` previo: un identificador ausente del esquema del actor —incluido el de otro tenant— es un filtro de lista que responde **200 con `[]`**. Esto **no** contradice el **404** de `GET /inventario/stock?sede_id=…` (Feature 011 AC-3): allí se consulta un recurso individual, aquí se filtra una lista.

La semántica del filtro departamental de la 011 quedó **retirada** por la enmienda 28/Nov/2026 (D-17/D-19): `departamento_id` ya no selecciona la sede del departamento ni filtra la lista; un valor residual se ignora y responde **200** con la misma lectura que sin el parámetro, nunca **422**. Nunca se creó ni expuso saldo departamental: `stock_sede` sigue siendo la única fuente de saldo operativo.

La operación de ámbito responde exclusivamente opciones de filtro: sedes activas (`sede_id`, `sede_nombre`). Tras la enmienda ya no devuelve `departamentos` ni existe `DepartamentoFiltroRespuesta`. No incluye usuarios, tickets, productos, stock ni agregados. Para el Administrador cubre su institución; para el Bodeguero, su sede asignada, o **409** si no tiene sede. El frontend decide la visibilidad de la lectura de ámbito con el helper `puedeVerFiltrosInventario` en `frontend/src/app/core/auth/roles.ts` (solo presentación; la API sigue siendo la frontera de seguridad).

**Por qué:** el Administrador necesita acotar la lectura a una sede y el Bodeguero conserva el agregado de la suya que fija el servidor, sin una granularidad que el dominio no posee; el Bodeguero no tiene acceso a las lecturas organizacionales de `/organizacion/*`, y una operación mínima con los mismos roles de negocio y la capacidad `inventario` aporta las opciones sin abrir datos de administración. Reutilizar `inventario` mantiene el catálogo cerrado de capacidades, y el parámetro de filtro dentro de `condicion_stock` preserva el aislamiento por esquema sin un lookup que revelaría la existencia de una sede ajena.

**Enmienda 28/Nov/2026 (spec §12, AC-18).** Retiro deliberado y *breaking* de la semántica departamental: existencias solo con `sede_id`, ámbito solo con `sedes`. Sin altas ni bajas en la matriz (**73** v1 / **75** OpenAPI), sin cambios de DDL, modelo, semilla ni versión (**`026.1`**). El frontend alinea `AmbitoInventario` (solo `sedes`), elimina `DepartamentoFiltro` y deja `FiltrosExistencias` solo con `sede_id`; conserva los roles, el gating, el 409 y las sedes activas.

#### Detalle de producto por alcance (Feature 019)

La Feature 019 **no altera el modelo de datos, el DDL ni la versión de esquema**: sigue en **17 entidades de dominio** (más `departamento_encargado` auxiliar), 22 tablas en `control`, 19 por tenant y token **`014.1`**. Como la 018, es una ampliación **aditiva de contrato**.

Sobre la matriz central (`backend/app/core/permisos.py`) se añade **una sola** operación: `GET /api/v1/inventario/existencias/{producto_id}` → `{Administrador, Bodeguero, Solicitante}` (`_LECTURA_NEGOCIO`). La cardinalidad pasa de **61 a 62 operaciones**; las 61 previas conservan exactamente sus roles y ninguna se retira, y Superadmin sigue fuera (403 por matriz, antes de inspeccionar el producto). La operación se ata en `backend/app/core/capacidades.py` a la capacidad institucional ya existente **`inventario`**; con `inventario` apagada responde **403**, incluso si `catalogo` está habilitada. El conjunto cerrado de seis capacidades de la 012 no cambia.

El contrato es `ProductoDetalleRespuesta` (`backend/app/schemas/inventario_schema.py`): `producto_id`, `nombre`, `descripcion`, `unidad_medida`, `stock_minimo`, `categoria_id`, `categoria_nombre`, `categoria_activa`, `activo`, `institucion_id`, `stock_total`, `es_critico` y `sedes` (cada una con `SedeExistenciaRespuesta`: sede, nombre y existencia), ordenadas por `(sede_nombre, sede_id)` ascendente. `stock_total` es la suma de las sedes devueltas y `es_critico` se evalúa solo sobre ellas (`stock_actual <= stock_minimo`), incluido el vacío evaluado contra saldo cero. `producto_id` e `institucion_id` viajan en el contrato pero no se presentan en la UI.

**Coexistencia con la lectura solo-catálogo.** `GET /inventario/productos/{producto_id}` (capacidad **`catalogo`**) devuelve únicamente el producto y se conserva intacta; el detalle nuevo usa **`inventario`** y devuelve producto más stock. Son operaciones distintas con gating independiente; abrir el detalle desde «Gestión del catálogo» no exige `catalogo`.

**Consulta acotada, sin filtros de lista.** El servicio `obtener_detalle_producto` resuelve `alcance_institucional` y la sede del rol **antes** de buscar el producto, de modo que la precedencia observable es 401 → 403 matriz → 403 capacidad → 403 institución → **409** sede operativa no resoluble → **404** recurso inexistente/ajeno/retirado → 200. El ámbito es el completo del rol y **no** hereda filtros de la lista: Administrador, todas las filas `stock_sede` de su institución; Bodeguero, su sede asignada; Solicitante, la sede de su departamento. Una sola proyección con `select()`/joins explícitos y `.mappings()` lee **solo `stock_sede`** (nunca `inventario` legado), **sin filtrar `Sede.activo`**: las filas de sedes inactivas aparecen y suman, y una sede asignada inactiva se resuelve y responde **200**. Un producto visible sin filas dentro del ámbito responde **200** con `sedes: []` y total cero. No hay escritura ni ruta de mutación.

**Frontend.** La ruta hija `path: ':productoId'` vive en `frontend/src/app/features/inventario/inventario.routes.ts` (espejo de `:ticketId`), bajo `AutenticacionGuard` + `RolGuard` con `ROLES_INVENTARIO`; el componente es `producto-detalle.component` (standalone, OnPush, signals, solo Tailwind). El nombre del producto enlaza al detalle desde «Existencias» para todos los roles y desde «Gestión del catálogo» solo para Administrador; el enlace de Gestión lleva `?tab=gestion`, y «Volver al inventario» restaura esa pestaña de origen. El query param es solo navegación: no concede visibilidad ni cambia la autorización.

**Por qué:** el detalle explica el agregado de las listas sin ampliar la feature al gobierno del producto ni a la auditoría de stock; mantener `inventario` para la lectura operativa de existencias deja el ciclo de vida del catálogo bajo `catalogo`, y calcular total/criticidad sobre las sedes devueltas evita exponer saldos fuera del ámbito del rol.

#### Reabastecimiento externo y compras (Feature 020)

La Feature 020 incorpora el flujo de abastecimiento externo (*Procure-to-Stock-to-Desk*): detección de necesidades por sede, catálogo global de proveedores, orden de compra, factura del proveedor y recepción física con incremento transaccional de existencias. Añade **cuatro entidades de dominio** y el modelo canónico pasa de **17 a 21 entidades de dominio** (más `departamento_encargado`, que sigue siendo el único puente auxiliar):

- **`proveedor`** — `proveedor_id` (identity en `control`, PK simple en el tenant), `rut` único, `razon_social`, `nombre_fantasia`, `giro`, `correo`, `telefono` y `activo`. Es la **única estructura compartida** entre `control` y los tenants.
- **`orden_compra`** — `orden_compra_id` identity, `numero_oc` único (nulo mientras está en `Borrador`), `institucion_id`, `sede_id`, `proveedor_id`, `estado` (`Borrador`, `Emitida`, `Facturada`, `Recibida`, `Cancelada`), `total`, `motivo_cancelacion`, `cancelado_por_usuario_id`, `fecha_creacion`, `fecha_emision`, `fecha_recepcion` y `fecha_cancelacion`. Declara `UNIQUE (orden_compra_id, proveedor_id)` e `UNIQUE (institucion_id, orden_compra_id)`.
- **`detalle_orden_compra`** — líneas de la OC con `cantidad_solicitada > 0` y `precio_unitario >= 0`, FK compuesta a `orden_compra(institucion_id, orden_compra_id)` y a `producto(institucion_id, producto_id)`, y `UNIQUE (orden_compra_id, producto_id)`.
- **`factura_compra`** — `orden_compra_id` único, `proveedor_id`, `numero_factura`, `fecha_factura`, `monto_total > 0`, `observaciones` y `fecha_registro`; `UNIQUE (proveedor_id, numero_factura)` y FK compuesta `(orden_compra_id, proveedor_id)` a la OC.

El DDL pasa de **22 a 26 tablas en `control`** y de **19 a 23 tablas por tenant**. Las cuatro tablas existen también en `control` por paridad estructural del DDL canónico, pero solo `control.proveedor` conserva datos: es el catálogo global compartido. `control.orden_compra`, `control.detalle_orden_compra` y `control.factura_compra` permanecen vacías y la Fase 3 de la semilla las vacía; **`control.proveedor` no se vacía**, porque borrarlo eliminaría el catálogo de todas las instituciones. La topología QA siembra tres proveedores en `control` y los replica a cada tenant.

**Proveedor global sin FK cross-schema.** `control.proveedor` es la fuente de verdad del catálogo y la réplica de cada tenant usa el **mismo `proveedor_id` entero**, sin identidad propia. La correspondencia es determinista e idempotente y la `orden_compra` del tenant referencia una réplica local con FK ordinaria. Al crear o editar una OC, el servicio valida el proveedor activo en una **sesión de control** (`crear_sesion_control`) y hace *upsert* de la réplica en la sesión tenant antes de confirmar la OC. El Administrador Institucional lee y escribe el catálogo global y replica en su tenant; el Superadmin solo opera `control` y **no** replica. No hay transacción distribuida entre esquemas: una réplica sin uso es inofensiva.

**Séptima capacidad `compras` y matriz 62 → 72.** La Feature 020 amplía explícitamente el conjunto cerrado de capacidades de la Feature 012 de seis a siete identificadores: se agrega `compras` al `CHECK` de `control.funcion_institucion`, a `CAPACIDADES` y a la semilla (28 filas = 4 instituciones × 7). La capacidad se aplica como gating 403 adicional a las **diez** operaciones nuevas de la matriz central (`backend/app/core/permisos.py`), que pasa de **62 a 72**; las 62 previas conservan exactamente sus roles y ninguna se retira. El Superadmin no se gatea por capacidad porque no tiene tenant, y su acceso a compras se limita a listar y crear proveedores en `control`: no crea, edita, emite, factura, recepciona ni consulta necesidades de una institución (403 por matriz).

**`stock_disponible` calculado, sin columna ni estado nuevo.** La disponibilidad de stock de un ticket es una **propiedad calculada** de `TicketDetalleRespuesta` en `GET /api/v1/tickets/{ticket_id}`; no se agrega columna al DDL ni se cambia el estado del ticket. El cálculo es una **asignación greedy determinista por producto**: solo participan tickets en estado `EnCurso` de la sede del ticket —`EnRevision` aún no está aprobado y los terminales `Cerrado`/`Anulado` quedan fuera—, ordenados por `prioridad_id` ascendente (Alta=1, Media=2, Baja=3), luego `fecha_creacion` ascendente y `ticket_id` ascendente (FIFO). Un ticket se considera cubierto solo si **todos** sus detalles caben en el saldo remanente; si no cabe, no consume stock y se evalúa el siguiente. La simulación no reserva stock. La recepción reutiliza exactamente la misma función: compara cobertura antes y después del incremento y, por cada ticket que pasa de no cubierto a cubierto, inserta una fila en `historial_transicion_ticket` con `estado_origen_id = estado_destino_id = EnCurso`, actor el Bodeguero y motivo de desbloqueo. El estado del ticket y `fecha_cierre` no se tocan, y no se crea tabla de notificaciones: el aviso al Solicitante es el badge derivado de `stock_disponible`.

**Recepción y excepción acotada de producto inactivo.** La recepción es una confirmación simple sin cantidades en el cuerpo: el backend usa `detalle_orden_compra.cantidad_solicitada`. En una única transacción bloquea la OC (`SELECT FOR UPDATE`), ordena los detalles por `producto_id`, bloquea producto y `stock_sede`, incrementa o crea la fila de stock y escribe un `movimiento_inventario` tipo `ENTRADA` con `stock_sede_id` y una glosa no vacía que cita OC, factura y Bodeguero. `movimiento_inventario` **no** recibe columna de autor: el actor viaja en `observacion` y el DDL de esa tabla no cambia. La creación, edición y emisión de una OC exigen productos activos; si un producto se desactiva **después** de la emisión y antes de la recepción, la recepción **sí** se registra, porque la mercadería ya fue despachada y la Trazabilidad Absoluta exige reflejarla. El producto sigue inactivo y el endpoint genérico `POST /inventario/movimientos` conserva su **409** para productos inactivos: la excepción vive solo en `compra_service`.

**Número de OC sin carrera.** `numero_oc = OC-{AÑO}-{orden_compra_id:06d}` se deriva del identity al emitir y se respalda con `UNIQUE`. No se usa `SELECT MAX + 1`, que no bloquea filas inexistentes y obliga a manejar colisiones. Mientras la orden está en `Borrador`, `numero_oc` es nulo.

La versión objetivo sube de `014.1` a **`020.1`** porque el DDL cambia de forma observable en `control` y en cada tenant (cuatro tablas nuevas y una séptima fila de capacidad). La comparación de enrutamiento sigue siendo de igualdad exacta y deniega cerrado ante versión ausente, distinta, duplicada o ilegible. La instalación limpia materializa todo en `database/01_esquema.sql` y `database/02_datos_semilla.sql`; conforme a AGENTS.md §8.8 la base se reconstruye recreando el volumen y no se crean migraciones. Las pruebas gated de PostgreSQL 16 verifican los conteos 26/23, las 28 filas de capacidad, los tres proveedores por esquema, la versión `020.1`, las FK compuestas y la concurrencia de la recepción; la suite SQLite no acredita esquemas ni concurrencia.

**Por qué:** el flujo de compras cierra el ciclo que hoy termina en el retiro y que no tenía forma de reponer stock, y lo hace sin romper el aislamiento multi-tenant ni el modelo canónico. El proveedor es un catálogo realmente global —una institución no debe duplicar RUT ni datos de contacto— y la réplica con el mismo ID evita una FK cross-schema prohibida sin inventar una segunda identidad. `stock_disponible` como propiedad calculada evita una columna derivada que se desincronice y un estado nuevo que rompa el tablero Kanban de la 004/005; la fila de historial con el mismo estado origen y destino es el único registro posible del desbloqueo sin deformar el ciclo de vida. La excepción de producto inactivo es deliberadamente estrecha: la mercadería ya recibida no puede desaparecer de la auditoría, pero el endpoint genérico conserva la regla de la 014. Esta es la justificación que exige `AGENTS.md` §7 antes de tocar modelos, DDL o semilla, y la aprobación de este apartado es el prerrequisito de implementación de la Feature 020. La aprobación eleva el conteo de `AGENTS.md` §7 a **21 entidades de dominio**, el DDL a **26/23 tablas** y el token a **`020.1`**; sincronizar esas cifras en `AGENTS.md` y `MEMORY.md` corresponde al cierre de la feature (AGENTS.md §8.7).

#### Cobertura automática de pedidos por órdenes de compra (Feature 021)

La Feature 021 cierra el eslabón que la 020 dejaba implícito: una necesidad agregada por `(sede, producto)` no decía **qué pedidos** la componían ni qué pedido quedaba cubierto por cada orden de compra. Añade **una entidad de dominio** y el modelo canónico pasa de **21 a 22 entidades de dominio** (más `departamento_encargado`, que sigue siendo el único puente auxiliar):

- **`orden_compra_ticket`** — plan congelado de cobertura. `orden_compra_ticket_id` identity, `institucion_id`, `orden_compra_id`, `ticket_id`, `producto_id`, `cantidad_asignada > 0`, `cantidad_faltante >= 0` y `fecha_asignacion`. Declara `UNIQUE (orden_compra_id, ticket_id, producto_id)`, FK compuesta `(institucion_id, orden_compra_id) → orden_compra`, FK compuesta `(orden_compra_id, producto_id) → detalle_orden_compra`, FK compuesta `(institucion_id, ticket_id) → ticket` y FK compuesta `(institucion_id, producto_id) → producto`. Una fila por `(OC, pedido, producto)` con unidades asignadas; varias OC pueden cubrir el mismo pedido/producto y un pedido puede quedar cubierto solo parcialmente.

El DDL pasa de **26 a 27 tablas en `control`** y de **23 a 24 tablas por tenant**. La tabla existe en `control` por paridad estructural y permanece vacía; la Fase 3 de la semilla la vacía antes de `detalle_orden_compra`, `ticket` y `producto`. `historial_transicion_ticket` gana la columna nullable `orden_compra_id INTEGER` con FK a `orden_compra`, agregada por `ALTER TABLE` después de crear la OC porque el historial se crea antes en el DDL. La versión objetivo sube de `020.1` a **`021.1`**.

**Necesidad neta parcial, sin reserva de stock.** Para cada `(sede, producto)` y cada pedido `EnCurso`, ordenados por `prioridad_id ASC`, `fecha_creacion ASC` y `ticket_id ASC`, el cálculo es:

```
plan_previo      = Σ cantidad_asignada de OC Emitida + Facturada
base             = max(0, solicitado - plan_previo - entregado)
stock_cubierto   = min(base, stock_restante)
necesidad_neta   = base - stock_cubierto
asignada         = min(necesidad_neta, cantidad_oc_restante)
faltante         = necesidad_neta - asignada
```

El stock físico se reparte **parcialmente** entre pedidos, a diferencia de la simulación todo-o-nada de `stock_disponible` de la 020, que no se modifica. Las OC `Recibida` **no** se restan como `plan_previo` porque su cantidad ya está en `stock_actual`; las `Cancelada` se excluyen de la cobertura activa y el pedido vuelve a ser asignable. La compra que excede la necesidad neta es reposición de stock mínimo y no genera fila. La simulación no reserva stock y es idempotente.

**Plan congelado al emitir.** Al emitir una OC, el servicio bloquea los pedidos `EnCurso` de la sede que demandan los productos de la OC (`SELECT ... FOR UPDATE`, solo PostgreSQL), ejecuta la simulación y persiste una fila por pedido con `cantidad_asignada > 0` en la misma transacción que asigna `numero_oc`, `fecha_emision` y el estado `Emitida`. El plan **no se recalcula** al facturar, recepcionar, cerrar o cancelar: es una foto de la intención al emitir, y la lectura viva de la cadena del pedido usa las asignaciones activas. `GET /compras/ordenes` expone el plan; `GET /compras/necesidades` anida los pedidos de cada necesidad y agrega `stock_comprometido` (OC `Emitida` + `Facturada`) y `stock_borrador` (OC `Borrador`, que no descuenta), con `sugerido = max(0, stock_minimo + demanda_tickets - stock_actual - stock_comprometido)`.

**Matriz 72 → 73, sin capacidad nueva.** Se añade una sola operación, `POST /api/v1/compras/cobertura/preview`, autorizada solo al Administrador Institucional y gateada por la capacidad `compras` ya existente; el conjunto cerrado de siete capacidades de la 012/020 no cambia. El preview simula la asignación sin persistir ni reservar, responde 404 para sede o producto ajeno, 409 para producto inactivo o repetido y 422 para cuerpo inválido, y con el mismo estado devuelve exactamente las cantidades que persistiría la emisión. La matriz central (`backend/app/core/permisos.py`) pasa de **72 a 73**; las 72 previas conservan sus roles.

**Auditoría de la recepción sin estado nuevo.** La recepción de la 020 conserva su lógica ACID: incrementa `stock_sede`, escribe movimientos `ENTRADA` y, por cada pedido que pasa a cubierto, inserta una fila `EnCurso → EnCurso`. La Feature 021 llena `orden_compra_id` **solo** en esas filas de desbloqueo y lo expone junto con `numero_oc` en el historial. El pedido sigue en `EnCurso` con su badge de stock; `Cerrado` sigue siendo el estado del retiro y no se agrega un estado de «recibido». La cadena por producto del detalle (`Solicitado → Comprado → Recibido → Entregado → Faltante`) es una lectura derivada, no una tabla nueva.

**Una sede por OC.** Cada orden de compra pertenece a una sola sede y solo cubre pedidos `EnCurso` de esa sede; los traspasos entre sedes quedan fuera de alcance. Un pedido sin sede o de otra sede no participa en la simulación y no recibe filas de plan.

**Renombrado de copia visible (V-1…V-4).** La SPA deja de mostrar «ticket» en su copia visible: el menú `Tickets` pasa a **Pedidos**, el título «Sistema de Tickets» a **Estados de pedidos**, la opción «Necesidades» a **Compras** y la capacidad `Tickets` de Control a **Pedidos**. Los estados se presentan con palabras separadas (`EnCurso → En Curso`, `EnRevision → En Revisión`) mediante el helper `frontend/src/app/shared/utils/etiqueta-estado.ts`. Es un cambio **solo de presentación**: no toca rutas (`/tickets`), API, tablas, columnas, permisos, capacidades ni el valor persistido `tickets`; los mensajes canónicos del backend se conservan como contrato.

**Por qué:** el Administrador no puede decidir una compra mirando solo la demanda agregada; necesita saber qué pedidos la componen, asignarlos al emitir y seguir el avance por producto sin inventar un estado nuevo que rompa el Kanban. Una sola tabla puente con la cantidad asignada y el faltante congela la intención para auditar «planificado vs real», permite cobertura parcial y conserva la cancelación como historia sin replanificar en silencio. Reutilizar la capacidad `compras` y una única operación de lectura mantiene el contrato acotado, y el renombrado visible alinea el lenguaje del negocio con «pedido» sin romper ninguna ruta ni identificador. Esta es la justificación que exige `AGENTS.md` §7 antes de tocar modelos, DDL o semilla, y su aprobación eleva el conteo de `AGENTS.md` §7 a **22 entidades de dominio**, el DDL a **27/24 tablas** y el token a **`021.1`**; sincronizar esas cifras en `AGENTS.md` y `MEMORY.md` corresponde al cierre de la feature (AGENTS.md §8.7).

**Enmienda 18/Nov/2026 (Feature 026): salud del esquema BD.** El modelo canónico pasa de 22 a **21 entidades de dominio** al retirar la tabla `inventario`; se conservan `stock_sede` (saldo vigente) y `movimiento_inventario` (auditoría, con `stock_sede_id NOT NULL` y sin `inventario_id`). El DDL pasa de **27 a 26 tablas en `control`** y de **24 a 23 tablas por tenant**. Se agregan **15 índices P0** por esquema (más los 2 P0 heredados de la 021) y **6 unicidades B2**: checks K-01…K-04, la unicidad parcial U-06 y las unicidades funcionales U-01…U-05 con normalización y respuesta **409**; U-07 (`UNIQUE ((true))` sobre `version_esquema`) es un helper **solo de PostgreSQL**, aplicado en caliente por `control_service`. La semilla conserva **14 `stock_sede`** (10 en INST-001 + 4 en INST-002) y **3 `movimiento_inventario`** coherentes, con saldos 45 (producto 5, stock 8) y 12 (producto 9, stock 9). El token de versión sube de `021.1` a **`026.0`**. Se mantienen todas las FKs y joins del modelo vigente —la única FK retirada es la de `movimiento_inventario` hacia `inventario`, que muere con la tabla—; no hay triggers, stored procedures ni cursores. Esta es la justificación que exige `AGENTS.md` §7 antes de tocar modelos, DDL o semilla, y su aprobación deja `AGENTS.md` §7 en **21 entidades de dominio**, el DDL en **26/23 tablas** y el token en `026.0`.

**Enmienda 27/Nov/2026 (Feature 012, implementada): retiro de `departamento_encargado`.** La enmienda funcional de la Feature 012 **retiró** por completo el concepto de encargado de departamento: elimina `control.departamento_encargado` y su `CREATE` en el template tenant, sus **5** filas de semilla, el modelo, los DTO `EncargadoCrear`/`EncargadoRespuesta`, las funciones de servicio (`_consulta_encargados`, `listar_encargados`, `asociar_encargado`, `retirar_encargado`), las **3** operaciones de API (`GET`/`POST`/`DELETE` de `/organizacion/departamentos/{departamento_id}/encargados`), sus entradas de matriz y de capacidad, la vista `Encargados`, su ruta, su pestaña, sus tipos y sus pruebas. No se conserva tabla de archivo ni histórico: los datos son semilla QA y la base se reconstruye. La capacidad `gestion_organizacional` se conserva para sedes, departamentos y usuarios; la matriz pasa de **75 a 72** operaciones v1 y `/openapi.json` de **77 a 74** totales (72 v1 + `GET /` + `/health`). La baja de usuario deja de responder **409** por ser encargado y conserva las demás dependencias (último Administrador activo, etc.). El DDL **pasó de 26 a 25 tablas en `control`** y **de 23 a 22 por tenant**, el modelo se mantiene en **21 entidades de dominio** (la tabla auxiliar no era entidad) y el token **subió de `026.0` a `026.1`**. La revisión `026.1` sigue la convención `NNN.x` de la feature que cambió el esquema por última vez (026); la 027 no lo cambió y `028.0` exigiría una Feature 028 que esta enmienda no crea. No hay migración: el volumen se recrea (`down -v` + `up -d`). `departamento_encargado` **dejó de ser** la única tabla auxiliar; las menciones históricas a esa condición, a 26/23 y a `026.0` quedan superadas por esta enmienda. La aprobación de esta justificación fue el prerrequisito de implementación conforme a `AGENTS.md` §7; sincronizar `AGENTS.md` §4/§7, `MEMORY.md`, `database/README.md`, las skills, los diagramas y el informe corresponde al cierre. **Estado (27/Nov/2026): implementada y verificada** — `control` con **25** tablas, cada tenant con **22**, token **`026.1`**, `departamento_encargado` ausente (tabla, secuencia e índices), matriz **72** y `/openapi.json` **74**; evidencia en `docs/spec/features/012-gestion-administrativa/evidencia/README.md`.

### 3. Estructura del Frontend (Angular 18 Standalone)
En Angular moderno (sin NgModules), la clave es el agrupamiento por Características (Features). Esto facilita el Lazy Loading (carga perezosa) y hace que la aplicación escale sin que el código se enrede.

```text
frontend/
├── package.json
├── tailwind.config.js         # Configuración de Tailwind CSS
├── angular.json
├── public/                    # Assets estáticos (favicon, imágenes, íconos)
└── src/
    ├── main.ts                # Inicialización de Angular Standalone
    ├── index.html
    ├── styles.scss            # Estilos globales y capas de Tailwind
    └── app/
        ├── app.component.ts   # Componente raíz (<router-outlet>)
        ├── app.routes.ts      # Enrutador principal (Lazy loading de features)
        ├── app.config.ts      # Proveedores globales (HttpClient, Router)
        │
        ├── core/              # ⚙️ Cosas de un solo uso (Singletons)
        │   ├── guards/        # Protección de rutas (auth.guard.ts, role.guard.ts)
        │   ├── interceptors/  # Interceptores HTTP (token.interceptor.ts inyecta el Bearer de Clerk)
        │   └── services/      # Servicios globales puros (auth.service.ts → AutenticacionService)
        │
        ├── shared/            # 🧩 Tipos y piezas reutilizables por cualquier feature
        │   ├── components/    # Componentes compartidos (enlace-invitacion, motivo-selector)
        │   ├── config/        # url-api.ts, motivos-mutacion.ts
        │   ├── interfaces/    # Tipos TypeScript que reflejan los schemas del backend
        │   └── utils/         # Helpers transversales (etiqueta-estado, idempotencia, portapapeles, errores-http)
        │
        └── features/          # 🚀 Dominios de Negocio (Smart Components)
            ├── dashboard/
            │   ├── services/               # dashboard.service.ts
            │   ├── dashboard.component.ts
            │   └── dashboard.routes.ts
            │
            ├── inventario/
            │   ├── services/               # inventario.service.ts
            │   ├── inventario.component.ts
            │   ├── producto-detalle.component.ts
            │   └── inventario.routes.ts
            │
            ├── tickets/
            │   ├── services/               # ticket.service.ts
            │   ├── tickets.component.ts
            │   ├── ticket-detalle.component.ts
            │   └── tickets.routes.ts
            │
            ├── administracion/
            │   ├── services/               # administracion.service.ts
            │   ├── administracion.component.ts
            │   ├── administracion-nav.component.ts
            │   ├── usuarios.component.ts
            │   ├── sedes.component.ts
            │   ├── departamentos.component.ts
            │   └── administracion.routes.ts
            │
            ├── compras/
            │   ├── services/               # compras.service.ts
            │   ├── ...
            │   └── compras.routes.ts
            │
            ├── control/
            │   ├── services/               # control.service.ts
            │   ├── ...
            │   └── control.routes.ts
            │
            ├── auth/                       # Login; sin routes.ts propio
            └── acceso-denegado/            # Estado dedicado; sin routes.ts propio
```

**Nota 1 — seis features de negocio.** `dashboard`, `inventario`, `tickets`,
`administracion`, `compras` y `control` agrupan las áreas funcionales del sistema
(`AGENTS.md` §2). `auth` y `acceso-denegado` son piezas de soporte de la sesión y
del control de acceso; no tienen `routes.ts` propio. La estructura real y esta
norma deben permanecer sincronizadas.

**Nota 2 — `shared/components/` existe; `shared/pipes/` no.** Los diagramas
originales preveían ambas carpetas, pero solo se creó la primera cuando apareció
un segundo consumidor real: `enlace-invitacion.component` y
`motivo-selector.component` se usan en más de una vista administrativa. Los
helpers transversales sin estado viven en `shared/utils/` (etiqueta de estados,
idempotencia, portapapeles y errores HTTP). `shared/pipes/` sigue sin existir:
se creará cuando haya un pipe con al menos dos consumidores; mientras tanto, la
regla es "código de la feature".

**Nota 3 — sin subcarpeta `components/` en las features.** Los componentes viven en la raíz de su feature. `plan.md` de la Feature 001 los situaba en `features/*/components/`; prevalece este documento.

**Nota 4 — `shared/config/url-api.ts` (Feature 003).** `URL_API` nació dentro de
`features/inventario/services/inventario.service.ts`, lo que incumplía en los hechos el
`AC-10` de la Feature 001 ("nada fuera de `shared/`") en cuanto una segunda feature lo
necesitó. Vive ahora en `shared/config/` porque es una constante de infraestructura de la
que dependen todas las features y no pertenece a ningún dominio. Si alguna vez necesita
diferirse por entorno, se resuelve con un interceptor de entorno, no con un segundo
`URL_API` en cada feature.

**Nota 5 — errores de validación del backend en el formulario (Features 003 y 027).** FastAPI
responde 422 con `detail` como lista de objetos `{"loc": [...], "msg": ..., "type": ...}`. Para un
`FormArray`, `loc` llega como `['body', 'detalles', <índice de fila>, '<campo>']`, así que
el mapeo toma `loc.at(-2)` como índice de fila y `loc.at(-1)` como nombre de campo. El caso
`['body', 'asunto']` no tiene fila y hay que tratarlo aparte: no se puede usar un alias de
plantilla en el `@else if` de un `@if` para repetir la condición del error de la cabecera.

Desde la Feature 027 ese parseo es **compartido** en `shared/utils/validacion-http.ts`
(`detallesDeValidacion`, `mensajeDeCampo`, `mensajeDeDetalle`, `traducirMensajeValidacion` y
`mensajeDeValidacion`). `errores-http.ts` lo aplica antes del texto genérico del 422, de modo
que todos los dominios muestran el campo culpable sin duplicar lógica. El espejo del RUT vive
en `shared/utils/rut.ts` (`rutValido` como `ValidatorFn`) y replica el módulo 11 del backend
(`app/core/rut.py`); el vacío lo decide `required`. Los 409/422 de `IntegrityError`/`DataError`
se traducen en `app/core/errores_bd.py` sin exponer el mensaje del motor.

**Regla de oro del Frontend**: Todo lo que va en `features/` es específico de ese módulo de negocio y debe ser Lazy Loaded desde `app.routes.ts` con `loadChildren`. Todo lo que va en `shared/` puede ser usado por cualquier feature. No uses clases de CSS quemadas en el HTML, usa clases de Tailwind. Todo se importa con la función `inject()` de Angular 14+.

## 4. Convención de idioma: identificadores en español

Aplica a **backend y frontend**. Definido en `AGENTS.md` §6, originate en Feature 001.

**En español:** variables, parámetros, funciones, métodos, clases, campos de interfaces y type aliases.

```text
Backend      listar_productos()   crear_ticket()   ServicioInventario
             UsuarioCrear         TicketRespuesta  InventarioRespuesta
Frontend     obtenerTickets()     listaStock       AutenticacionService
```

**No se renombran:**

- Nombres de archivo y carpetas — los de este documento.
- Tablas y columnas de BD — ya están en español y son inmutables (§4 de `AGENTS.md`).
- APIs de terceros y de framework.
- Sufijos estructurales de Angular (`Component`, `Service`, `Guard`, `Interceptor`, `Pipe`, `Routes`): se traduce el dominio, no el sufijo. Por eso `auth.service.ts` exporta `AutenticacionService`.

**Los modelos de dominio (22 entidades) ya cumplen** la regla; por ejemplo: `Institucion`, `Departamento`, `Rol`, `Usuario`, `Categoria`, `Producto`, `Prioridad`, `EstadoTicket`, `Ticket`, `DetalleTicket`, `HistorialTransicionTicket`, `HistorialProducto`, `HistorialCategoria`, `Sede`, `StockSede`, `MovimientoInventario`, `Proveedor`, `OrdenCompra`, `DetalleOrdenCompra`, `FacturaCompra`, `OrdenCompraTicket`, `Notificacion`. `VersionEsquema` es la marca de versión, no una entidad. La tabla auxiliar `DepartamentoEncargado` se retiró con la enmienda 012 (implementada el 27/Nov/2026); el modelo queda sin tabla auxiliar.
  *Nota: `MovimientoInventario` persiste como tipo de dato de auditoria (no como tabla operativa de entidad de dominio), referenciado por `stock_sede_id` y con la versión esquema `version_esquema` como catálogo global. La tabla `inventario` se retiró en la Feature 026.*

**Los DTO de lectura también, y en las dos capas.** La Feature 002 agregó un par de
schemas y su par de tipos de TypeScript, con el mismo nombre en ambos lados:

```text
Backend      SedeExistenciaRespuesta   ProductoExistenciaRespuesta
             es_stock_critico()        listar_existencias()
Frontend     SedeExistencia            ProductoExistencia
             obtenerExistencias()
```

Los campos viajan en `snake_case` a propósito: el backend serializa sin alias de
camelCase, y normalizar en la vista partaría la regla de "los tipos reflejan 1:1 los
schemas". `shared/interfaces/index.ts` es el único lugar donde viven esos tipos: el
componente los importa, no los declara.

## 5. ¿Por qué esta estructura es la correcta para tu Capstone?

- **Pasa la revisión de cualquier arquitecto de software**: Sigue el principio de Responsabilidad Única (SOLID).
- **Cero dolores de cabeza con OpenCode / IA**: Al tener los servicios separados de las rutas (backend) y las features separadas del core (frontend), el agente de IA sabe exactamente qué archivo modificar sin romper el resto de la aplicación.
- **Escalabilidad directa a Release 2.0**: Clerk ya está integrado (Feature 006). La exigencia de
  identidad se aplica por dependencia de seguridad en el **router agregado**
  (`backend/app/api/v1/api.py`), de modo que todas las rutas de negocio de `/api/v1` piden un
  Bearer válido sin tocar la lógica de Tickets o Inventario; salud y documentación quedan sin
  protección. La autorización por rol se implementó en la Feature 007 (matriz central en el
  backend + `RolGuard` en el frontend; ver §2).
