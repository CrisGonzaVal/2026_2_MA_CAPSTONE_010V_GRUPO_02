# Feature 016: Notificaciones in-app y acción pendiente en la tarjeta

**Estado:** **cerrada (30/Nov/2026); validación `@reviewer`: APROBADO** — aprobada el 29/Nov/2026; enmienda AC-27 (30/Nov/2026)
**Release:** 2.0 — Sprint 7 (después de la 028, antes del Hito 2)
**Tipo:** Notificaciones persistentes por usuario + señal de acción pendiente; entidad y DDL nuevos
**Sucede a:** Feature 028 (actualización en tiempo real, cerrada el 28/Nov/2026)
**Hito:** 2 — 11/Dic/2026

> **Relación con la 028.** La 028 entrega el **transporte** de invalidación (SSE) y refresca las
> vistas; sus eventos son efímeros y no tienen estado de lectura. La 016 agrega el **registro
> personal y persistente** de los cambios que involucran a cada usuario, el contador de no leídas
> y la señal de acción pendiente en la tarjeta. La campana **reutiliza el hub de la 028**: no se
> abre un canal nuevo ni se modifica su contrato.

## 1. Problema

### 1.1 Un cambio en vivo no deja rastro personal

Con la 028, un usuario que tiene el tablero, el detalle o el dashboard abiertos ve el cambio sin
recargar. Pero si no estaba mirando —o no tenía la aplicación abierta—, el frame se pierde: el
evento es una señal de invalidación sin persistencia, sin destinatario y sin estado de lectura.
Al volver, el usuario no sabe **qué cambió, cuándo ni si le concierne**; tiene que recorrer el
tablero y abrir cada pedido.

La 028 tampoco distingue «me enteré» de «tengo que actuar». Un pedido en `EnRevision` espera la
aprobación del Administrador, un pedido `EnCurso` con stock espera el retiro del Bodeguero y un
pedido `Cerrado` sin confirmación espera al Solicitante. Hoy esa condición no se ve en la tarjeta:
el usuario debe abrir el detalle y deducirla del estado y de la etiqueta de proceso.

### 1.2 Lo que falta

- Un **buzón personal** de avisos de pedidos, persistente, con leída/no leída y contador.
- Un **icono de campana** en la cabecera institucional, con el número de no leídas y un panel
  para leer, marcar y navegar al pedido.
- Una **señal visual de acción pendiente** en la tarjeta del tablero, por rol y estado, que no
  dependa solo del color y que se actualice con el refresco de la 028.
- Un **registro que sobreviva** a la desconexión, al cierre de sesión y al reinicio: si el bus
  falla, el aviso ya está en la base y la campana se pone al día al reabrir o al volver a foco.

### 1.3 Lo que ya existe y se reutiliza

- El hub `TiempoRealService` de la 028, con `alCambio(dominios, callback)`,
  `alResincronizar(callback)` y `alEstado(callback)`, una conexión por pestaña y refresco agrupado.
- Los dominios `pedidos` e `inventario`: cubren todas las mutaciones que generan aviso (el
  desbloqueo por stock manual se anuncia por `inventario`; la recepción de OC, por `pedidos` y
  `inventario`).
- La identidad local (`usuario`, `rol`, `sede`), la matriz central, las capacidades por institución
  y el aislamiento por esquema tenant.
- El patrón de tabla de negocio por tenant y de paridad estructural en `control`.

## 2. Objetivo

Que cada cambio del ciclo de vida de un pedido —y el desbloqueo de pedidos por stock u orden de
compra— quede registrado como una **notificación personal persistente** para los usuarios a
quienes concierne; que la campana muestre el número de no leídas, permita leer y marcar una o
todas, y se actualice en vivo con la 028; y que la tarjeta del pedido muestre, con **color más
texto e icono**, la acción pendiente del rol en ese momento.

Al cierre:

1. Un usuario ve en su campana los avisos de los pedidos que le conciernen, **aunque no haya
   estado conectado** cuando ocurrieron.
2. El contador de no leídas es **del servidor**, se puede marcar una o todas, y no se desincroniza
   dentro de la sesión; en otra pestaña se reconcilia en la próxima resincronización.
3. Un usuario **nunca** ve ni marca avisos de otro usuario ni de otra institución.
4. La tarjeta muestra «Pendiente de tu aprobación», «Pendiente de retiro», «Pendiente de confirmar
   entrega» o «Esperando stock» según el rol y el estado, sin depender solo del color.
5. La campana se actualiza con el hub de la 028 **sin un canal nuevo**; si el bus falla, el aviso
   persiste y la campana se pone al día.

## 3. Alcance

### 3.1 Dentro de alcance

- Tabla **`notificacion`** en el esquema tenant y su paridad vacía en `control`, con DDL, modelo,
  FKs, checks, índices, semilla vacía y token de esquema nuevo.
- Catálogo cerrado de notificaciones del ciclo de vida del pedido y del desbloqueo por stock/OC.
- Creación **en la misma transacción** de la mutación, con fan-out por rol, propietario y sede;
  exclusión del actor y sin duplicados.
- API de listado con contador, orden y paginación; marcar una leída; marcar todas; DTOs, códigos,
  aislamiento por usuario e institución, gating por capacidad y Superadmin 403.
- Campana en la cabecera institucional: badge de no leídas (0 oculto, 99+), panel/diálogo
  accesible, estados vacío/cargando/error, teclado, móvil y sin recorte por el shell.
- Campo aditivo **`accion_pendiente`** en el read model del pedido, calculado en servidor, y su
  presentación en la tarjeta con color + texto/icono.
- **Contador de acciones pendientes en el menú «Pedidos»** (enmienda AC-27, 30/Nov/2026): número de
  tickets que requieren la acción del usuario actual, con el mismo `accion_pendiente`, endpoint
  aditivo, badge accesible y actualización por el hub de la 028. No cuenta avisos no leídos ni
  `esperar_stock`.
- Integración con la 028: la campana escucha `pedidos` e `inventario` y relee; no hay dominio ni
  canal nuevos.
- Pruebas backend/frontend, evidencia y actualización documental (modelo, versión, conteos,
  matriz, OpenAPI).
- Sin dependencias nuevas.

### 3.2 Fuera de alcance

- **Correo, push del navegador, SMS, WhatsApp** y cualquier canal externo.
- **Preferencias por tipo, silenciamiento, horarios o digest**: todos los avisos del catálogo se
  generan; el usuario solo controla la lectura.
- **Centro de notificaciones del Superadmin** y notificaciones de `control`, administración,
  catálogo, proveedores u organización.
- **Notificaciones de compras**: creación/edición de OC en `Borrador`, proveedores y preview. La
  emisión/facturación/cancelación que cambia la cadena del pedido tampoco genera aviso: la cadena
  se ve en el detalle por la 028 (D-15).
- **Borrado, archivo o retención programada** de notificaciones; no hay endpoint de borrado ni job.
- **Editar una notificación**, marcarla como no leída o reenviarla.
- **Un dominio SSE `notificaciones`** o un canal nuevo: la 028 no se reabre.
- **Rediseño del shell**, de la tarjeta o del tablero; solo se agrega la señal visual.
- **Cambios de reglas de negocio** del pedido, del stock, de compras o de cobertura.
- **Notificaciones de eventos anteriores** a la feature: no hay backfill ni filas fabricadas.
- **Informes** (015) y cualquier cambio de autenticación.

## 4. Decisiones

### D-1 — La notificación es una entidad de dominio persistente, no una lista derivada

Se crea una tabla `notificacion` en cada esquema tenant (y su paridad vacía en `control`) con una
fila por destinatario y evento. Es la **22.ª entidad de dominio**.

**Por qué:** el estado de lectura es por usuario, el contador es una consulta y el aviso debe
sobrevivir a la desconexión. Derivar la lista del historial del ticket no representa «leída por
este usuario», no cubre el desbloqueo por stock manual (que no escribe una transición de estado) y
obligaría a inventar destinatarios a posteriori. La alternativa de una tabla de leídas + derivar
el resto tampoco evita la tabla y agrega dos fuentes que se desincronizan.

**Alternativa descartada:** derivar del historial y guardar solo un puntero de lectura; una
lista solo en memoria/sesión; un `localStorage` por navegador.

### D-2 — Una fila por destinatario y por evento

Cada mutación que genera aviso inserta **una fila por usuario destinatario** con el tipo de
evento, el ticket, el actor, el detalle (motivo cuando aplica) y el estado de lectura. No hay una
tabla puente de destinatarios: el destinatario es la clave de la campana y del contador.

**Por qué:** la campana es personal; el `GET` filtra por `usuario_id` y el `PATCH` oculta el ajeno.
Una fila por evento con N destinatarios en una tabla puente complica el contador y el «marcar
todas» sin aportar nada. Una mutación que afecta a N pedidos (recepción) genera una fila por
`(pedido, dueño)`; el fan-out se resuelve una vez, en la transacción.

### D-3 — El texto se deriva; la fila guarda el hecho, no una copia del mensaje

La tabla guarda `tipo`, `ticket_id`, `usuario_id`, `actor_usuario_id`, `detalle` (motivo de
anulación/rechazo) y el estado de lectura. El **título y el mensaje se componen en servidor** en
la lectura, a partir del tipo, el ticket (asunto y estado), el actor y el `detalle`.

**Por qué:** el texto libre duplicado en la base se queda obsoleto si el asunto cambia, obliga a
una decisión de idioma en el DDL y no aporta nada que el servidor no pueda componer. El hecho
inmutable es el tipo y sus referencias; el motivo se guarda porque no está en el ticket y es
parte del evento. Todas las acciones del catálogo tienen actor, por eso `actor_usuario_id` es
`NOT NULL`; el mensaje usa su nombre. La campana no necesita un editor de texto.

**Alternativa descartada:** guardar `titulo`/`mensaje` renderizados (duplicación y caducidad);
guardar solo el `tipo` y perder el motivo de una anulación.

### D-4 — La notificación se crea en la misma transacción; la señal 028 va después del commit

Cada servicio de mutación llama a `notificacion_service` **antes** del `commit`, con el ticket y
el actor ya cargados. Si la mutación revierte, no queda ninguna fila. Después del commit, el
servicio publica el evento de la 028 como hasta hoy. La notificación no depende del bus: si el
bus falla, la fila ya está confirmada y la campana se pone al día al reabrir o al volver a foco.

**Por qué:** la notificación es un hecho de negocio y debe ser atómico con el cambio que lo
origina; el evento 028 es una señal best-effort de otro sistema. Hacerlo al revés (notificar
después del commit) permitiría que una mutación confirmada quedara sin aviso si falla la
publicación, y perdería la atomicidad que el usuario pidió.

**Alternativa descartada:** publicar la notificación desde el bus; crearla en un job o en una
tarea de fondo; crearla en el endpoint después del servicio (se saltearían los tests de servicio
y otras rutas).

### D-5 — Catálogo de destinatarios: los interesados no actores, con el Bodeguero desde la aprobación

Propuesta (detalle en §5 y Anexo A):

- **Alta**: solo Administrador(es) de la institución (acción de aprobar). El Bodeguero no recibe:
  su intervención empieza en `EnCurso`; el Solicitante es el actor.
- **Edición**: si edita el Solicitante, el Administrador(es); si edita el Administrador, el
  Solicitante dueño; el actor de la edición queda excluido en ambos casos y el Bodeguero no recibe
  aviso de edición.
- **Aprobación**: el Solicitante dueño (informativo) y el Bodeguero de la sede (acción de retiro o
  estado «esperando stock»).
- **Retiro**: el Solicitante dueño (acción de confirmar) y el Administrador(es) (informativo).
- **Confirmación**: el Administrador(es) y el Bodeguero (informativos).
- **Anulación/rechazo por estado de origen**: en `EnRevision`, el dueño y el Administrador(es); el
  **Bodeguero no** recibe. En `EnCurso` o `Cerrado` (cuando la operación es elegible; hoy `EnCurso`
  responde 409 y `Cerrado` solo admite la anulación administrativa), el dueño, el Administrador(es)
  y el Bodeguero de la sede, siempre que no sean el actor.
- **Cambio de estado de legado**: el Solicitante dueño y el Bodeguero de la sede (no actores) y el
  Administrador(es) no actor. En el `PATCH` vigente el Administrador es el actor y queda excluido,
  así que el aviso efectivo va al dueño y al Bodeguero.
- **Desbloqueo por stock/OC o devolución de stock**: solo el/los Solicitante(s) dueño(s) de los
  pedidos que quedan cubiertos —por recepción de OC, entrada manual o devolución de stock de una
  anulación de retiro—. El Bodeguero actor **no** se auto-notifica y ningún otro Bodeguero recibe
  este aviso; la acción se ve en la tarjeta por `accion_pendiente`.

**Por qué:** el aviso debe llegar a quien puede actuar o a quien el cambio le importa, sin
convertir el tablero en un feed de ruido. El actor ya conoce su propia acción y no se
auto-notifica; la tarjeta le muestra la acción pendiente. El Administrador y el Bodeguero de la
sede son los dos roles operativos; el dueño es el tercero. Las respuestas del QA cerraron los
bordes (edición cruzada, anulación/rechazo por estado, devolución de stock y cadena de OC).

**Alternativa descartada:** notificar a todos los roles en cada evento (ruido y duplicados);
notificar solo al siguiente actor (el dueño/Administrador se enterarían por el tablero, no por la
campana); notificar al actor (auto-aviso).

### D-6 — La acción pendiente se calcula en servidor y viaja en el read model del pedido

Se agrega `accion_pendiente: str | None` a `TicketRespuesta` (aditivo; el detalle lo hereda) con
valores cerrados: `aprobar`, `retirar`, `esperar_stock`, `confirmar_entrega` o `None`. El servidor
lo deriva por rol, estado, `stock_disponible`, sede, propiedad y **capacidad de la mutación**:

| Rol | Estado | Condición | `accion_pendiente` |
|---|---|---|---|
| Administrador | `EnRevision` | ticket de su institución y capacidad `kanban` encendida | `aprobar` |
| Bodeguero | `EnCurso` | `stock_disponible = true`, `ticket.sede_id = usuario.sede_id` y `kanban` encendida | `retirar` |
| Bodeguero | `EnCurso` | `stock_disponible = false`, misma sede y `kanban` encendida | `esperar_stock` (estado, no acción) |
| Bodeguero | `EnCurso` | otra sede | `None` (no es su acción) |
| Solicitante | `Cerrado` | es el dueño, `entrega_confirmada = false` y capacidad `tickets` encendida | `confirmar_entrega` |
| Cualquiera | otro / capacidad apagada | — | `None` |

**Por qué:** la regla es la misma para el listado, el detalle, el `201` y la campana; si se
calculara en el cliente habría dos implementaciones (una por vista) y se desincronizaría con
`stock_disponible`, la sede, la confirmación y las capacidades. El campo es aditivo: no cambia
estados, stock ni `etiqueta_proceso`. Si la capacidad de la mutación está apagada (`kanban` para
aprobar/retirar/esperar/anular/rechazar/`PATCH`; `tickets` para confirmar), **no se ofrece una
acción que respondería 403**: el valor es `None`. El aviso informativo ya persistido sigue
visible; lo que no se muestra es la acción.

**Alternativa descartada:** calcularlo en el cliente con el estado y el stock (duplicación y
riesgo de contradecir al servidor); persistirlo como columna (se desactualiza con cada stock).

### D-7 — La campana reutiliza el hub de la 028; no hay dominio ni canal nuevos

La campana se suscribe a `pedidos` e `inventario` con `TiempoRealService.alCambio(...)` y a
`alResincronizar(...)`; relee `GET /notificaciones/` con el mismo agrupador de la 028. No se crea
un dominio `notificaciones`, no se toca la 028 y no se abre una segunda conexión.

**Por qué:** todas las notificaciones nacen de mutaciones que la 028 ya anuncia (`pedidos` para el
ciclo de vida y la cadena; `inventario` para el movimiento manual que desbloquea). La audiencia
de la 028 ya incluye a los destinatarios (Administrador/Bodeguero y dueño para `pedidos`; los tres
para `inventario`). Un dominio nuevo reabriría la 028 y multiplicaría el contrato sin aportar
información: el frame solo dice «relee».

**Alternativa descartada:** un dominio `notificaciones` en la 028; polling de la campana; una
segunda conexión SSE; un evento por notificación con datos.

### D-8 — Listado personal con contador y paginación; marcar una o todas

`GET /api/v1/notificaciones/` devuelve `{no_leidas, total, notificaciones}` del usuario
autenticado, orden `fecha_creacion DESC, notificacion_id DESC`, `limite` 1–50 (20 por defecto) y
`desplazamiento ≥ 0`. `PATCH /notificaciones/{id}` marca una; `PATCH /notificaciones/leidas` marca
todas las del usuario. Ambas devuelven el **contador real de no leídas después de la operación**,
que puede ser mayor que 0 si llega una notificación concurrente; no se fija en 0. Marcar una ya
leída es idempotente y no reescribe `fecha_lectura`. Un id de otro usuario o institución responde
**404** idéntico al inexistente.

**Por qué:** la campana necesita el contador y la lista en una sola lectura; el panel pagina sin
traer todo; el servidor es la fuente del contador y la lectura; el 404 evita revelar la existencia.
Devolver el contador real evita que una notificación concurrente quede «perdida» detrás de un 0
optimista.

**Alternativa descartada:** devolver todas las notificaciones sin paginar (crecimiento); un
contador calculado solo en el cliente (se desincroniza); `DELETE` o marcar no leída (fuera de
alcance).

### D-9 — Panel en `<dialog>` (top layer) para no quedar recortado por el shell

El panel de la campana se monta en un `<dialog>` con **`showModal()`** obligatoriamente (top
layer), no en un `div` absoluto dentro del header y no como panel no modal. El shell tiene
`h-screen overflow-hidden [contain:paint]`; un desplegable hijo quedaría recortado. El top layer
del `<dialog>` escapa del recorte y del `overflow`, y aporta foco, `Esc` y backdrop nativos.

**Por qué:** el usuario pidió explícitamente que el panel no quede recortado por el shell. Un
`z-index` alto no corrige `contain: paint` y un panel no modal no garantiza el top layer en todos
los navegadores. El `<dialog>` ya se usa en la 003/013 y no agrega dependencias. La campana se
muestra solo en el shell institucional; el Superadmin no la ve.

**Alternativa descartada:** un `div` absoluto con `z-[9999]` (recortado); un panel no modal dentro
del header (no garantiza el top layer); un overlay con Angular CDK (no instalado, dependencia
nueva); mover el header fuera del `contain` (cambio de shell).

### D-10 — Modelo, versión y conteos: `016.1`, 26/23 tablas y 22 entidades

La tabla `notificacion` se crea en `control` (vacía, por paridad) y en cada tenant. El DDL pasa de
**25 a 26 tablas en `control`** y de **22 a 23 por tenant**; el modelo pasa de **21 a 22 entidades
de dominio**; el token objetivo pasa de `026.1` a **`016.1`**.

**Por qué `016.1` y no `026.2`/`028.0`:** la convención `NNN.x` identifica a la **feature que
cambia el DDL**, no a la última feature implementada. La 026 ya cambió el esquema y la 028 no lo
tocó; la 016 es la que lo cambia ahora. La comparación de enrutamiento es de **igualdad exacta**,
no de orden, así que un token «más bajo» no rompe nada; `026.2` atribuiría el cambio a la 026 y
`028.0` a la 028, ambas falsas. Se revisará en `stack.md` y en `config.py`.

**Alternativa descartada:** un token cronológico inventado; una migración incremental (el proyecto
reconstruye la base con `down -v` + `up -d`).

### D-11 — Retención: conservar todo en esta entrega

No hay borrado, archivo ni job de retención. La lista se pagina y el `total` es visible; la
limpieza por antigüedad queda como deuda técnica (DT nueva) a definir con datos de uso. No se
inventa un programador de tareas que el proyecto no tiene.

**Por qué:** el volumen QA es pequeño; el valor de la campana es el historial; un job exigiría
infraestructura y una política de negocio que el usuario no fijó. La deuda deja la decisión
explícita y evita un borrado silencioso de avisos.

### D-12 — Permisos y capacidades: tres operaciones, capacidad `tickets`, Superadmin fuera

Las tres operaciones (`GET /notificaciones/`, `PATCH /notificaciones/{id}`,
`PATCH /notificaciones/leidas`) se conceden a **Administrador, Bodeguero y Solicitante** y se
atan a la capacidad **`tickets`** ya existente. El Superadmin recibe **403** por matriz y no ve la
campana. La matriz pasa de **73 a 76**; `/openapi.json` de **75 a 78**. Las 7 capacidades no
cambian. Además, `accion_pendiente` respeta la capacidad de la mutación (D-6): con `kanban` apagada
no se ofrece aprobar/retirar/esperar/anular/rechazar/`PATCH`; con `tickets` apagada no se ofrece
confirmar. El aviso persistido no se oculta por `kanban`; solo se retira la acción.

**Por qué:** los avisos son de pedidos; si la institución tiene `tickets` apagado, el usuario no
puede abrir el pedido y la campana no debe mostrar un aviso que no puede atender. No se crea una
capacidad nueva («notificaciones») para no ampliar el conjunto cerrado. El Superadmin no tiene
lecturas de negocio.

### D-13 — La tarjeta usa color + texto/icono, nunca solo color

La tarjeta incorpora una franja/insignia con la acción pendiente y un texto corto
(«Pendiente de tu aprobación», «Pendiente de retiro», «Pendiente de confirmar entrega»,
«Esperando stock»). Colores propuestos: ámbar para aprobar, verde para retirar, azul para
confirmar, neutro para esperar stock. El `aria-label` y la descripción accesible de la tarjeta
incluyen la acción; el color es un refuerzo, no el único portador del significado.

**Por qué:** accesibilidad (daltonismo, contraste) y claridad; el usuario lo pidió. No es un
rediseño: se suma a la tarjeta existente y a su `descripcionAccesible`.

### D-14 — Sin dependencias nuevas, sin canales externos y sin cambios de la 028

Se usan la tabla/modelo/servicio/endpoints existentes, `HttpClient` para la campana, el hub de la
028, Tailwind y `<dialog>`. No se instala una librería de notificaciones, un servicio de push ni
un overlay. La 028 no se modifica: el frame sigue siendo una señal de invalidación.

**Por qué:** el stack ya cubre todo; una dependencia nueva es coste y riesgo para el Hito 2.

### D-15 — La cadena de cobertura de la OC no genera aviso en esta entrega

La emisión, facturación y cancelación de OC que cambian la cadena del pedido **no** generan
ninguna notificación; solo el desbloqueo por stock/recepción o por la devolución de stock de una
anulación de retiro genera `pedido_desbloqueado`. La cadena se ve en el detalle y la 028 ya
refresca `pedidos`; no se crea el tipo `pedido_cobertura` ni un aviso equivalente.

**Por qué:** el catálogo del usuario enumera el ciclo de vida y el desbloqueo, no los hitos de
compra; notificar cada emisión/facturación/cancelación añadiría ruido y tipos que no son una
acción del usuario. La exclusión quedó cerrada por la respuesta 4 de §17 y no es revisable sin
reabrir la spec.

### D-16 — El badge de «Pedidos» cuenta tickets accionables, no avisos (enmienda AC-27, 30/Nov/2026)

El ítem «Pedidos» del menú lateral muestra un **badge numérico** con la cantidad de **tickets** que
requieren una acción del usuario actual. No es el contador de notificaciones ni el de no leídas: es
una lectura derivada del mismo `accion_pendiente` del pedido (D-6), calculada en servidor y
expuesta por un endpoint aditivo.

**Semántica cerrada:**

| Rol | Cuenta como acción |
|---|---|
| Administrador | Tickets `EnRevision` de su institución con `kanban` encendida (`aprobar`). |
| Bodeguero | Tickets `EnCurso` con `stock_disponible = true`, de su `usuario.sede_id` y `kanban` encendida (`retirar`). |
| Solicitante dueño | Tickets `Cerrado` sin confirmación de entrega y `tickets` encendida (`confirmar_entrega`). |

- **No cuenta** `esperar_stock` (estado neutro, no acción) ni `None`.
- Cuenta **tickets distintos**, no filas de notificación, ni avisos no leídos, ni la campana.
- Es por usuario e institución: el alcance es el de `GET /tickets/`; el Superadmin no lo ve.
- `0` se oculta; desde `100` muestra `99+`; el badge tiene `aria-label` con el número y una región
  `aria-live="polite"` anuncia el cambio.
- Se actualiza con el hub de la 028 (`pedidos`/`inventario` y `alResincronizar`) mediante el
  agrupador existente; no abre una segunda conexión, no usa `EventSource` y no hace polling.
- La capacidad `tickets` gobierna el endpoint: apagada → **403** y el badge no se muestra.
  `kanban` apagada no rompe el endpoint; solo deja sin acciones a Administrador y Bodeguero. La
  confirmación del Solicitante sigue contando si `tickets` está encendida.
- No cambia `TicketRespuesta`, no crea entidad/tabla, no toca `016.1`, 26/23 ni 22 entidades.

**Por qué un endpoint propio y no contar en el cliente:** el cliente tendría que traer todos los
pedidos y replicar la regla de rol/estado/sede/stock/capacidad, con dos implementaciones que se
desincronizan y una carga innecesaria. El endpoint reutiliza `calcular_acciones_para_tickets` en
lote, hace una consulta de candidatos y no N+1. **Alternativa descartada:** derivar el badge del
`GET /tickets/` completo (pesado y duplicado), del contador de no leídas (semántica equivocada) o
de una nueva tabla de contadores (estado duplicado y no derivable).

**Por qué un servicio frontend propio:** `AccionesPendientesService` mantiene separado el contador
de tickets del estado de la campana (`oculta` por 403, no leídas, panel). Ambos comparten el mismo
`TiempoRealService` y el mismo agrupador, así que no hay una segunda conexión. **Alternativa
descartada:** añadir `totalAcciones` a `NotificacionService` (mezcla dos contadores y acopla el
badge del menú al ciclo de vida del panel).

## 5. Catálogo cerrado de notificaciones

**Tipos técnicos** (check del DDL): `pedido_creado`, `pedido_editado`, `pedido_aprobado`,
`pedido_retirado`, `pedido_confirmado`, `pedido_anulado`, `pedido_rechazado`,
`pedido_cambio_estado`, `pedido_desbloqueado`.

| Tipo | Evento (operación) | Destinatarios propuestos | Acción que origina | Título / mensaje (derivado) |
|---|---|---|---|---|
| `pedido_creado` | Alta del pedido | Administrador(es) de la institución | `aprobar` | «Nuevo pedido por aprobar» / «El Solicitante {actor} creó el pedido #{id} «{asunto}».» |
| `pedido_editado` | Edición en `EnRevision` | Administrador(es) si edita el Solicitante; Solicitante dueño si edita el Administrador; el actor queda excluido; el Bodeguero no recibe | Informativo (la acción vigente es `aprobar` para el Admin) | «Pedido editado» / «{actor} editó el pedido #{id} «{asunto}».» |
| `pedido_aprobado` | Aprobación | Solicitante dueño (informativo); Bodeguero de la sede (acción) | `retirar` o `esperar_stock` (Bodeguero); `None` (dueño) | «Pedido aprobado» / «El pedido #{id} «{asunto}» fue aprobado.»; al Bodeguero: «Pendiente de retiro» o «Esperando stock». |
| `pedido_retirado` | Retiro | Solicitante dueño (acción); Administrador(es) (informativo) | `confirmar_entrega` (dueño); `None` (Admin) | «Pedido retirado» / «El Bodeguero {actor} retiró el pedido #{id} «{asunto}».»; al dueño: «Pendiente de confirmar entrega». |
| `pedido_confirmado` | Confirmación de entrega | Administrador(es) y Bodeguero de la sede (informativos) | `None` | «Entrega confirmada» / «El Solicitante {actor} confirmó la entrega del pedido #{id} «{asunto}».» |
| `pedido_anulado` | Anulación (desde `EnRevision` o del retiro) | Según estado de origen (tabla siguiente): `EnRevision` → dueño + Admin; `EnCurso`/`Cerrado` → dueño + Admin + Bodeguero de la sede; actores excluidos | `None` | «Pedido anulado» / «{actor} anuló el pedido #{id} «{asunto}»: {motivo}.» |
| `pedido_rechazado` | Rechazo | Según estado de origen (tabla siguiente): `EnRevision` → dueño + Admin; `EnCurso`/`Cerrado` → dueño + Admin + Bodeguero de la sede; actores excluidos | `None` | «Pedido rechazado» / «{actor} rechazó el pedido #{id} «{asunto}»: {motivo}.» |
| `pedido_cambio_estado` | `PATCH /estado` de legado | Solicitante dueño + Bodeguero de la sede (no actores) + Administrador(es) no actor; en el flujo vigente el Administrador es el actor y queda excluido | La vigente del nuevo estado | «Pedido actualizado» / «El pedido #{id} «{asunto}» pasó a {estado}.» |
| `pedido_desbloqueado` | Recepción de OC, entrada manual o devolución de stock de la anulación del retiro que cubre el pedido | Solo Solicitante(s) dueño(s) de los pedidos desbloqueados; el Bodeguero actor y los demás Bodegueros **no** reciben | `None` (informativo) | «Stock disponible» / «El pedido #{id} «{asunto}» ya tiene stock disponible.» |

**Matriz de anulación/rechazo por estado de origen.** Los destinatarios son los no actores; el
Bodeguero solo aparece si el pedido ya estaba en `EnCurso` o `Cerrado` y es de su sede.

| Estado de origen | Anulación | Rechazo | Destinatarios (no actores) |
|---|---|---|---|
| `EnRevision` | Sí | Sí | Dueño + Administrador(es); **Bodeguero no** |
| `EnCurso` | No (409) | No (409) | Si se habilitara: dueño + Administrador(es) + Bodeguero de la sede |
| `Cerrado` | Sí, solo el Administrador | No (409) | Dueño + Administrador(es) + Bodeguero de la sede; el Administrador actor queda excluido |

La anulación de `Cerrado → Anulado` puede generar además `pedido_desbloqueado` para los dueños de
**otros** pedidos `EnCurso` que queden cubiertos por la devolución de stock; ver §9.

Reglas del catálogo:

1. **Actor excluido.** El usuario que ejecuta la mutación no recibe fila; su acción se muestra en
   la tarjeta. Esto incluye al Bodeguero que recepciona o registra la entrada manual que
   desbloquea: **no** recibe `pedido_desbloqueado`; solo los dueños. No hay excepción de
   auto-aviso.
2. **Bodeguero de la sede.** Los avisos operativos del Bodeguero son para los Bodegueros cuyo
   `usuario.sede_id` coincide con `ticket.sede_id`; no para los de otra sede. Si no hay Bodeguero
   en la sede, no se crea fila y la tarjeta no muestra la acción. El `pedido_desbloqueado` no
   avisa a ningún Bodeguero.
3. **Dueño.** El Solicitante dueño es `ticket.usuario_id` si su rol es Solicitante. Un ticket
   legado creado por un Administrador/Bodeguero no tiene dueño Solicitante y no genera aviso al
   dueño; conserva los avisos de los roles operativos.
4. **Motivo.** `pedido_anulado` y `pedido_rechazado` guardan el motivo en `detalle` (obligatorio,
   ≤ 500); el resto lo deja nulo. El mensaje lo incluye.
5. **Una fila por mutación y destinatario.** El servicio deduplica el conjunto de destinatarios de
   **esa** mutación; no hay una unicidad global `(tipo, ticket, usuario)`, porque un mismo pedido
   puede recibir legítimamente el mismo tipo en mutaciones distintas (dos ediciones, dos cambios de
   estado).
6. **Fan-out.** Una recepción que desbloquea N pedidos de M dueños crea una fila por
   `(pedido, dueño)`; no una fila agregada ni N mensajes de bus.
7. **Texto derivado.** El título y el mensaje no se guardan; se componen en la lectura con el
   ticket, el actor, el estado y el `detalle` (D-3).
8. **Acción vigente.** La acción que muestra la campana es la **actual** del destinatario sobre el
   mismo ticket (D-6), no una copia del momento; un aviso histórico sigue visible aunque la acción
   ya se haya resuelto.
9. **Aviso informativo vs. acción.** El contador de la campana cuenta **no leídas**, no acciones.
   La acción pendiente se muestra en la tarjeta y en el ítem del panel como un refuerzo, no cambia
   el contador. El badge de «Pedidos» (AC-27) cuenta **tickets accionables**, no avisos ni no
   leídas; son dos contadores independientes.

> **Catálogo cerrado por el QA (29/Nov/2026).** Las respuestas fijaron la edición cruzada
> (Administrador ↔ dueño, actor excluido), la matriz de anulación/rechazo por estado de origen, la
> devolución de stock que desbloquea a otros pedidos y la capacidad `kanban` para la acción. No
> quedan preguntas de destinatarios.

## 6. Matriz de acción pendiente y color

El campo `accion_pendiente` es **por usuario y por pedido**, calculado en el servidor (D-6). La
tarjeta del tablero lo presenta con color + texto + icono; el detalle lo hereda y puede mostrarlo
en su barra de acciones.

| Rol | Estado | Condición | `accion_pendiente` | Señal | Texto/icono |
|---|---|---|---|---|---|
| Administrador | `EnRevision` | ticket de su institución y `kanban` encendida | `aprobar` | Ámbar | «Pendiente de tu aprobación» ⏳ |
| Bodeguero | `EnCurso` | `stock_disponible`, `ticket.sede_id = usuario.sede_id` y `kanban` encendida | `retirar` | Verde | «Pendiente de retiro» 📦 |
| Bodeguero | `EnCurso` | sin stock, misma sede y `kanban` encendida | `esperar_stock` | Neutro | «Esperando stock» ⏱ (no es una acción) |
| Bodeguero | `EnCurso` | otra sede | `None` | Normal | — |
| Solicitante | `Cerrado` | dueño, `entrega_confirmada = false` y `tickets` encendida | `confirmar_entrega` | Azul | «Pendiente de confirmar entrega» ✅ |
| Cualquiera | otro / capacidad apagada | — | `None` | Normal | — |

Reglas:

1. **Servidor, no cliente.** El campo viaja en `TicketRespuesta` (y en el detalle por herencia) y
   se calcula con la misma regla para el listado, el detalle, el `201` y la campana.
2. **No es un estado.** `accion_pendiente` no cambia el estado canónico, `etiqueta_proceso`,
   `stock_disponible` ni `entrega_confirmada`; es una propiedad derivada.
3. **Sede.** El retiro y el «esperando stock» solo aplican al Bodeguero de la sede del pedido; un
   Bodeguero de otra sede ve la tarjeta normal aunque el pedido esté `EnCurso`.
4. **Dueño.** La confirmación es solo del Solicitante dueño; otro Solicitante no ve el pedido en
   su tablero y, si lo viera por otra vía, `accion_pendiente` sería `None`.
5. **«Esperando stock» no es acción.** El valor existe para dar una señal neutra de estado; el
   panel y la tarjeta no lo cuentan como «pendiente de tu acción».
6. **El Bodeguero que desbloquea no recibe campana.** La recepción o la entrada manual que cubre
   pedidos no crea `pedido_desbloqueado` para el Bodeguero actor ni para otros Bodegueros; su
   señal es `retirar`/`esperar_stock` en la tarjeta, calculado por el servidor. El dueño sí recibe
   el aviso informativo.
7. **Color no único.** La señal siempre lleva texto e icono; el color es refuerzo. El
   `aria-label` de la tarjeta incluye la frase y el color no es el único indicador.
8. **Actualización.** La tarjeta se refresca con el hub de la 028 (`pedidos`/`inventario`); no hay
   polling ni un campo que se actualice solo.
9. **Capacidad apagada.** Si la capacidad de la mutación está apagada (`kanban` para
   aprobar/retirar/esperar/anular/rechazar/`PATCH`; `tickets` para confirmar), `accion_pendiente`
   es `None`; no se ofrece una acción que respondería 403. El aviso informativo ya persistido no se
   oculta por `kanban`.

## 7. Modelo de datos

### 7.1 Tabla `notificacion` (tenant y paridad en `control`)

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `notificacion_id` | `SERIAL` / identity | no | PK. |
| `institucion_id` | `VARCHAR(20)` | no | FK a `institucion`; ancla de la FK compuesta del ticket. |
| `usuario_id` | `INTEGER` | no | FK a `usuario`; destinatario. |
| `ticket_id` | `INTEGER` | no | Pedido del aviso; FK compuesta `(institucion_id, ticket_id)`. |
| `tipo` | `VARCHAR(40)` | no | `CHECK` contra los 9 tipos del catálogo. |
| `actor_usuario_id` | `INTEGER` | no | FK a `usuario`; quién ejecutó la mutación. Todas las acciones del catálogo tienen actor. |
| `detalle` | `VARCHAR(500)` | sí | Motivo de anulación/rechazo; obligatorio para esos dos tipos. |
| `leida` | `BOOLEAN` | no | `DEFAULT FALSE`. |
| `fecha_creacion` | `TIMESTAMP` | no | `DEFAULT CURRENT_TIMESTAMP`. |
| `fecha_lectura` | `TIMESTAMP` | sí | Se sella al marcar leída; nula mientras no se lea. |

**Restricciones e índices:**

- FK compuesta `(institucion_id, ticket_id) → ticket (institucion_id, ticket_id)` (destino ya
  único por la 008): un aviso no puede apuntar a un pedido de otra institución.
- FK `usuario_id → usuario` y `actor_usuario_id → usuario` (**no nullable**).
- `CHECK (tipo IN (...))` con los nueve tipos.
- `CHECK (tipo NOT IN ('pedido_anulado','pedido_rechazado') OR detalle IS NOT NULL)`.
- `CHECK ((leida = false AND fecha_lectura IS NULL) OR (leida = true AND fecha_lectura IS NOT NULL))`.
- `CHECK (fecha_lectura IS NULL OR fecha_lectura >= fecha_creacion)`.
- Índice `notificacion_usuario_leida_fecha_idx (usuario_id, leida, fecha_creacion DESC, notificacion_id DESC)`
  para el contador y la lista no leída.
- Índice `notificacion_usuario_fecha_idx (usuario_id, fecha_creacion DESC, notificacion_id DESC)`
  para la lista completa paginada.
- Índice `notificacion_institucion_ticket_idx (institucion_id, ticket_id)` para el lado
  referenciante de la FK compuesta y las lecturas por pedido.

**Paridad y semilla:**

- La tabla existe también en `control`, vacía y con las mismas FKs locales (paridad estructural
  del DDL canónico). El Superadmin no la usa.
- `01_esquema.sql`: crea la tabla en `control` y en el template tenant; actualiza los comentarios
  de conteo (26 en `control` / 23 por tenant) y el token.
- `02_datos_semilla.sql`: la agrega a la guardia fail-closed y a la lista de tablas que la Fase 3
  deja vacías; **no siembra filas**. La versión objetivo pasa a `016.1` en control y tenants.
- `backend/app/core/config.py`: `VERSION_ESQUEMA_OBJETIVO = "016.1"`.
- `database/README.md`: 26/23, 22 entidades, token `016.1`.
- No hay backfill: los eventos anteriores a la feature no generan filas; la campana arranca vacía.

### 7.2 Modelo ORM y lectura

- `Notificacion` (nueva, 22.ª entidad) con relaciones `usuario`, `actor` y `ticket`; la FK
  compuesta se declara en el modelo.
- La lectura de la lista se resuelve con una consulta por página y los joins necesarios
  (ticket, actor, estado) para no hacer N+1; el `accion_pendiente` y el `stock_disponible` se
  calculan con los helpers existentes del read model del pedido.
- **Sin `detalle` separado:** el `GET` no expone `detalle` por separado; el mensaje ya lo
  incorpora. El `tipo` sí se expone para el icono y el filtro visual del panel.
- **Actor no nulo:** todas las mutaciones del catálogo tienen actor, por eso `actor_usuario_id` es
  `NOT NULL`; el mensaje usa su nombre.

### 7.3 Impacto en el modelo canónico

- 21 → **22 entidades de dominio** (la notificación es un hecho de negocio con actor, ticket,
  tipo, estado de lectura y API; no es una tabla auxiliar).
- 25 → **26 tablas en `control`**; 22 → **23 por tenant**.
- Token `026.1` → **`016.1`** (D-10).
- Sin cambios en las tablas existentes ni en sus columnas; no se toca `ticket`, `usuario`,
  `historial_transicion_ticket` ni `stock_sede`.
- La justificación para `stack.md` se redacta en el plan/cierre: persistencia del aviso, estado de
  lectura por usuario, entidad con API, paridad de control y versión del esquema.

## 8. Contrato de la API

### 8.1 `GET /api/v1/notificaciones/`

- **Query:** `limite` entero 1–50 (default 20), `desplazamiento` entero ≥ 0 (default 0). No
  existen `usuario_id`, `institucion_id`, `solo_no_leidas` ni `dominios`; si llegan, se ignoran.
- **Respuesta 200:** `NotificacionesRespuesta`:
  - `no_leidas: int` — total de no leídas del usuario (no solo de la página).
  - `total: int` — total de notificaciones del usuario.
  - `notificaciones: list[NotificacionRespuesta]` — orden `fecha_creacion DESC,
    notificacion_id DESC`.
- **`NotificacionRespuesta`:** `notificacion_id`, `tipo`, `titulo`, `mensaje`, `ticket_id`,
  `leida`, `fecha_creacion`, `fecha_lectura` (nullable), `accion_pendiente` (nullable; la vigente
  del destinatario sobre ese ticket).
- **Errores:** 401 sin sesión; 403 Superadmin, capacidad `tickets` apagada o rol fuera de matriz;
  422 por `limite`/`desplazamiento` inválidos.
- **Aislamiento:** el servicio filtra por `usuario_id` de la identidad y por la institución del
  tenant; un aviso ajeno no aparece.

### 8.2 `PATCH /api/v1/notificaciones/{notificacion_id}`

- **Cuerpo:** `{"leida": true}`; `extra="forbid"`. `false` u otro valor responde **422** (solo se
  marca leída; no hay «marcar no leída»).
- **Éxito 200:** `MarcarLeidaRespuesta` con la `NotificacionRespuesta` actualizada y
  `no_leidas: int` (el contador actual del usuario). Si ya estaba leída, responde 200 y conserva
  `fecha_lectura` (idempotente).
- **Errores:** 404 si el id no existe o es de otro usuario/institución (idéntico); 422 por cuerpo;
  401/403 como arriba.

### 8.3 `PATCH /api/v1/notificaciones/leidas`

- **Sin cuerpo.** Marca todas las no leídas del usuario autenticado.
- **Éxito 200:** `MarcarTodasRespuesta` `{actualizadas: int, no_leidas: int}`. `no_leidas` es el
  **contador real posterior** a la operación: normalmente 0, pero puede ser >0 si una notificación
  concurrente llegó después del `UPDATE`; no se fija en 0. Idempotente: si no había no leídas,
  `actualizadas=0` y `no_leidas` es el contador actual.
- **Errores:** 401/403; no acepta ids ni filtros ni cuerpo (un cuerpo inesperado no se interpreta
  como actualización).

> **Orden de rutas:** `/leidas` se declara antes de `/{notificacion_id}` para que el parámetro
> entero no capture la ruta fija.

### 8.4 Gobierno: matriz, capacidades y OpenAPI

- Tres filas nuevas en `MATRIZ_PERMISOS`: `GET /api/v1/notificaciones/`,
  `PATCH /api/v1/notificaciones/{notificacion_id}` y `PATCH /api/v1/notificaciones/leidas`, todas
  con `{Administrador, Bodeguero, Solicitante}`. La matriz pasa de **73 a 76**.
- Las tres se asocian a la capacidad **`tickets`** en el mapa de capacidades; el conjunto cerrado
  de **7** no cambia.
- `/openapi.json` pasa de **75 a 78** entradas (76 v1 + `GET /` + `/health`). Las **aserciones
  absolutas de 73/75** se actualizan en, al menos: `test_alta_solo_solicitante_007.py`,
  `test_ciclo_vida_autorizacion_014.py`, `test_filtros_inventario_018.py`,
  `test_detalle_producto_019.py`, `test_compras_endpoints_020.py`, `test_cobertura_021.py`,
  `test_permisos_endpoint_028.py`, `test_permisos_retiro_013.py`, además de las de 024/025/013/012.
- Contrato por operación, sin generalizar códigos que no aplican: `GET /notificaciones/` documenta
  **200/401/403/422** (query inválida; no tiene 404); `PATCH /notificaciones/{notificacion_id}`
  documenta **200/401/403/404/422** (id ajeno/inexistente y cuerpo inválido);
  `PATCH /notificaciones/leidas` documenta **200/401/403** (sin 404 ni 422 de cuerpo). Todas
  declaran `response_model`, `status_code` explícito y `description`.
- El Superadmin no tiene fila: **403** por matriz; el portal `/control` no muestra la campana.
- **Campana y capacidad:** con `tickets` apagada, la API responde 403 y la UI **no muestra** la
  campana. `kanban` apagada no oculta la campana ni los avisos; solo deja `accion_pendiente=None`.

> **Enmienda AC-27 (30/Nov/2026).** La matriz vigente pasa a **77** y `/openapi.json` a **79**
> (77 v1 + `GET /` + `/health`) con la operación aditiva de §8.5. Los valores **76/78** de AC-6,
> AC-19 y AC-21 quedan superados por esta enmienda; el resto de sus reglas se conserva.

### 8.5 `GET /api/v1/tickets/acciones-pendientes` (enmienda AC-27)

- **Ruta estática** declarada **antes** de `GET /tickets/{ticket_id}` para que el parámetro de
  path no capture `acciones-pendientes`.
- **Sin query ni cuerpo.** No acepta filtros por usuario, institución, estado ni sede; el alcance
  sale de la identidad autenticada.
- **Respuesta 200:** `AccionesPendientesRespuesta {total: int}`. `total` es el número de **tickets**
  con `accion_pendiente` en `aprobar`, `retirar` o `confirmar_entrega` para el usuario actual; no
  incluye `esperar_stock` ni `None` y no cuenta notificaciones.
- **Errores:** **401** sin sesión; **403** para el Superadmin, para un rol fuera de la matriz o
  con la capacidad `tickets` apagada. No tiene 404 ni 422 (no hay recurso ni entrada que validar).
- **Permisos:** `MATRIZ_PERMISOS` gana una fila con `{Administrador, Bodeguero, Solicitante}`; el
  Superadmin queda fuera. La capacidad asociada es **`tickets`**; el conjunto cerrado de 7 no
  cambia.
- **Contrato:** `response_model=AccionesPendientesRespuesta`, `status_code=200`, `description` y
  `responses` 401/403. La operación es **aditiva**: no modifica `TicketRespuesta` ni ningún
  endpoint existente.
- **Eficiencia:** una consulta de candidatos acotada por rol/estado/sede/propiedad y una carga en
  lote del read model de proceso; **sin N+1**. No reutiliza el listado completo de pedidos.
- **Aislamiento:** mismo alcance que `GET /tickets/`; un usuario no cuenta pedidos de otra
  institución ni de otra sede, y el Solicitante solo cuenta los propios.

## 9. Creación transaccional y fan-out

| Operación (028) | Tipo 016 | Destinatarios (cerrados) | Condición |
|---|---|---|---|
| `POST /tickets/` | `pedido_creado` | Admin(s) de la institución | Alta confirmada; actor Solicitante excluido; Bodeguero no |
| `PUT /tickets/{id}` | `pedido_editado` | Admin(s) si edita el Solicitante; dueño si edita el Admin; actor excluido; Bodeguero no | Edición confirmada |
| `POST /tickets/{id}/aprobacion` | `pedido_aprobado` | Dueño + Bodeguero de la sede | Aprobación confirmada; actor Admin excluido |
| `POST /tickets/{id}/retiro` | `pedido_retirado` | Dueño + Admin(s) | Retiro confirmado; actor Bodeguero excluido |
| `POST /tickets/{id}/confirmacion-entrega` | `pedido_confirmado` | Admin(s) + Bodeguero de la sede | Confirmación confirmada; actor Solicitante excluido |
| `POST /tickets/{id}/anulacion` (`EnRevision`) | `pedido_anulado` | Dueño + Admin(s); **Bodeguero no** | Anulación confirmada; `detalle` con el motivo |
| `POST /tickets/{id}/anulacion` (`Cerrado`) | `pedido_anulado` (+ `pedido_desbloqueado` si cubre otros) | Dueño + Admin(s) + Bodeguero de la sede (no actores); los dueños de los otros pedidos cubiertos | Anulación con devolución; `detalle`; el aviso de desbloqueo en la misma transacción |
| `POST /tickets/{id}/rechazo` | `pedido_rechazado` | `EnRevision`: dueño + Admin(s), **Bodeguero no**; `EnCurso`/`Cerrado`: dueño + Admin(s) + Bodeguero de la sede (no actores; hoy 409) | Rechazo confirmado; `detalle` |
| `PATCH /tickets/{id}/estado` | `pedido_cambio_estado` | Dueño + Bodeguero de la sede + Admin(s) no actor; en el flujo vigente el Admin es el actor y queda excluido | Cambio confirmado |
| `POST /inventario/movimientos` (`ENTRADA`) | `pedido_desbloqueado` | Solo dueño(s) de los pedidos que pasan a cubiertos | Entrada confirmada; Bodeguero actor y otros Bodegueros no |
| `POST /compras/ordenes/{id}/recepcion` | `pedido_desbloqueado` | Solo dueño(s) de los pedidos desbloqueados | Recepción confirmada; Bodeguero actor y otros Bodegueros no |
| `POST /tickets/{id}/anulacion` (`Cerrado`) — devolución de stock | `pedido_desbloqueado` (otros pedidos) | Dueños de **otros** pedidos `EnCurso` que quedan cubiertos | Misma transacción de la anulación; si no cubre a nadie, no crea filas |
| Emisión/facturación/cancelación de OC | — | — | No genera aviso (D-15) |

Reglas de creación:

1. **Misma transacción.** `notificacion_service.crear_evento(...)` se llama dentro del `try` de la
   mutación, **antes** del `commit`, con el ticket, el actor y los destinatarios ya resueltos. Si
   la mutación revierte o responde 409/422, no queda ninguna fila.
2. **Audiencia previa a la inserción.** El servicio resuelve los destinatarios con el ticket ya
   persistido (o con el `flush` del alta) y filtra al actor; deduplica por `usuario_id`.
3. **Alta.** El `crear_ticket` inserta el ticket, su historial y las notificaciones en la misma
   transacción; el `201` no cambia su contrato.
4. **Recepción.** El `recepcionar_orden_compra` ya calcula `tickets_desbloqueados`; con esos ids
   crea una fila por dueño. La publicación 028 sigue después del commit.
5. **Movimiento manual.** Una `ENTRADA` que cubre pedidos `EnCurso` de la sede crea
   `pedido_desbloqueado` para los dueños; una `SALIDA` no. El cálculo de cobertura antes/después
   reutiliza la simulación de la 020/021; no se duplica la fórmula.
6. **Actor.** El `usuario_id` de la identidad no recibe fila. La tarjeta le muestra su acción
   pendiente; el contador no aumenta por su propia mutación. En el desbloqueo, el Bodeguero actor
   no recibe `pedido_desbloqueado` y ningún otro Bodeguero lo recibe.
7. **Sin duplicados.** El conjunto de destinatarios se deduplica; una mutación no inserta dos
   filas iguales para el mismo usuario y ticket.
8. **Después del commit.** La publicación 028 (`evento_service`) ocurre como hoy, después del
   `commit`, best-effort y con la cota de 0,5 s. Un fallo del bus no borra ni retrasa la
   notificación.
9. **Sin backfill.** No se generan avisos para eventos anteriores a la feature ni para la semilla.
10. **Cobertura de OC sin aviso.** La emisión, facturación y cancelación de OC no llaman a
    `notificacion_service`; la cadena se ve en el detalle por el refresco de la 028. Solo el
    desbloqueo por recepción, entrada manual o devolución de stock crea `pedido_desbloqueado`.
11. **Devolución de stock que desbloquea.** La anulación `Cerrado → Anulado` usa
    `ticket_service._devolver_stock_de_anulacion` (ENTRADA directa, sin
    `registrar_movimiento`). En la misma transacción, antes del commit, se calcula la cobertura
    antes/después: los **otros** pedidos `EnCurso` que pasan a cubiertos generan
    `pedido_desbloqueado` para sus dueños; si no cubre a nadie, no se crea ninguna fila. La lógica
    de devolución, estado, cantidades y auditoría no cambia; solo se agrega el aviso.

**Riesgo de acoplamiento:** si la inserción de la notificación falla por una restricción, la
mutación completa revierte. Es el precio de la atomicidad que el usuario pidió; las restricciones
son simples (FKs y checks) y se prueban con la mutación real.

## 10. Campana y panel

### 10.1 Ubicación y visibilidad

- La campana vive en la **cabecera del shell institucional**, en el extremo derecho, después de
  los badges de rol/institución/sede/departamento. No se muestra al **Superadmin** ni en el
  portal `/control`; su superficie es el gobierno SaaS.
- Se muestra a Administrador, Bodeguero y Solicitante. Si la capacidad `tickets` está apagada, el
  primer `GET` responde 403 y la campana se oculta (sin error visible).
- El badge muestra el número de no leídas; `0` se oculta; a partir de **100** muestra `99+`.
  El botón tiene `aria-label` con el número y `aria-expanded`/`aria-controls`; el badge es
  `aria-hidden` y una región `aria-live="polite"` anuncia el cambio de contador.

### 10.2 Panel/diálogo

- Se abre con clic o teclado (`Enter`/`Espacio`); se cierra con el botón, `Esc`, clic fuera o al
  navegar. Es un `<dialog>` en el **top layer** (D-9), con `aria-labelledby` y foco inicial en el
  primer ítem o en «Marcar todas».
- Lista las notificaciones del usuario, más recientes primero; las no leídas se destacan (punto,
  peso y `aria-label` «no leída»). Cada ítem muestra el icono del tipo, el título, el mensaje, la
  fecha relativa y, si corresponde, una insignia de acción vigente.
- El clic en un ítem: marca leída (si no lo estaba), cierra el panel y navega a `/tickets/{id}`.
  Si el `PATCH` falla, la notificación sigue no leída, el contador no baja y el error se muestra
  sin bloquear la navegación.
- «Marcar todas» deshabilitado si `no_leidas = 0`; al pulsarlo, actualiza el estado local y el
  badge con el **`no_leidas` real** que devuelve el servidor (0 solo si no llegó una notificación
  concurrente), no con un 0 fijo; el servidor devuelve `actualizadas` y el contador posterior.
- Paginación: la primera página trae `limite=20`; si `notificaciones.length < total`, un botón
  «Cargar más» pide la siguiente con `desplazamiento`; el panel conserva el scroll.
- Estados: vacío («No tienes notificaciones»), cargando (esqueleto/`aria-busy`), error
  (`role="alert"` + reintentar). Si el hub de la 028 está degradado, un aviso discreto
  «Actualizaciones en pausa» sin bloquear; al recuperarse, resincroniza.
- Móvil: el panel ocupa el ancho disponible con `max-h` y scroll interno; la cabecera no se
  desborda; el botón sigue accesible.
- Accesibilidad: foco atrapado en el diálogo, retorno del foco a la campana al cerrar, nombres
  accesibles, contraste de los colores, nada depende solo del color.

### 10.3 Servicio y actualización

- `NotificacionService` (core, singleton): `obtener(limite?, desplazamiento?)`,
  `marcarLeida(id)`, `marcarTodas()`, señales `noLeidas`, `notificaciones`, `total`, `cargando`,
  `error`, `cargarMas()` y `estado` (`inactivo`, `cargando`, `conectado`, `degradado`, `oculta`).
- Se suscribe al hub de la 028 con `alCambio(['pedidos', 'inventario'], ...)`,
  `alResincronizar(...)` y `alEstado(...)`; `degradado` muestra «Actualizaciones en pausa» y
  `recuperado` resincroniza. `oculta` se activa cuando el `GET` responde 403 por capacidad
  `tickets` apagada (la campana no se muestra) o no hay sesión.
- Usa el `crearRefrescoAgrupado` de la 028 (250 ms/1 s) para no lanzar un GET por frame. El `GET`
  inicial ocurre al montar la campana y al `listo`.
- No abre una segunda conexión SSE ni usa `EventSource`; no guarda el token.
- `ngOnDestroy` cancela la suscripción y el agrupador; el hub raíz sigue vivo.

### 10.4 Contador de acciones en el menú «Pedidos» (enmienda AC-27)

- **Ubicación:** badge dentro del ítem «Pedidos» del `nav` del shell. Solo existe para los roles que
  ya ven ese ítem (`Administrador`, `Bodeguero`, `Solicitante`); no se muestra al Superadmin ni en
  `/control`.
- **Valor:** `GET /tickets/acciones-pendientes` (`{total}`). Cuenta **tickets accionables**, no
  notificaciones. `0` oculto; `99+` desde 100.
- **Accesibilidad:** `aria-label` con el número («N acciones pendientes» / «1 acción pendiente»),
  `aria-hidden` en el número visual y una región `aria-live="polite"` que anuncia el cambio; no se
  depende del color.
- **Layout:** con la barra expandida, el badge va después del texto «Pedidos»; con la barra
  colapsada, se ancla al icono sin cambiar el ancho del `aside` ni la altura del ítem.
- **Actualización:** `AccionesPendientesService` (root) hace el `GET` inicial, escucha
  `alCambio(['pedidos', 'inventario'])` y `alResincronizar` con `crearRefrescoAgrupado`
  (250 ms/1 s), y expone `iniciar()`/`detener()`. No abre una segunda conexión, no usa `EventSource`
  y no hace polling. `pedidos` cubre el ciclo de vida y `inventario`/`pedidos` cubren el
  desbloqueo; `alResincronizar` corrige al volver a foco o al `listo`.
- **Capacidad y sesión:** si `tickets` está apagada, el `GET` responde 403 y el badge se oculta sin
  error visible; sin sesión, no se monta. `kanban` apagada no oculta el badge: puede quedar en 0
  para Administrador/Bodeguero y conservar las confirmaciones del Solicitante.
- **Independencia de la campana:** el badge y la campana coexisten; el primero cuenta tickets
  accionables, la segunda avisos y no leídas. Marcar una notificación no cambia el badge; resolver
  la acción del ticket sí, en la siguiente relectura.

## 11. Integración con la 028 (sin reabrirla)

- **Dominios escuchados:** `pedidos` e `inventario`. El ciclo de vida y la cadena se anuncian por
  `pedidos`; el movimiento manual de stock que puede desbloquear se anuncia por `inventario`. La
  recepción de OC que desbloquea publica `pedidos` e `inventario`.
- **Audiencia:** los destinatarios de la 016 son subconjunto de la audiencia de la 028:
  Administrador/Bodeguero de la institución y Solicitante dueño para `pedidos`; los tres roles para
  `inventario`. Un Bodeguero de otra sede o un Solicitante no dueño puede recibir el frame y
  refrescar su campana sin que exista una fila para él; el `GET` devuelve su propio contador.
- **Sin dominio nuevo:** no se agrega `notificaciones` a la 028. El frame sigue siendo una señal;
  la notificación vive en la base y se lee por el GET.
- **Sin cambio de contrato:** no se toca el endpoint SSE, sus frames, su matriz, su rate limit ni
  su borde. La campana solo consume `alCambio`/`alResincronizar`/`alEstado`.
- **Degradación:** si el bus falla, la notificación ya está persistida; la campana se actualiza al
  reabrir, al volver a foco o en la siguiente resincronización. El aviso «Actualizaciones en
  pausa» es informativo.
- **Límite de tasa:** el `GET` de la campana y el del contador de acciones cuentan como peticiones
  del límite de 120/min; el agrupador de la 028 evita una por frame. No se abre una conexión nueva.

## 12. Aislamiento, seguridad y consistencia

- **Por usuario:** el `GET` filtra `Notificacion.usuario_id = identidad.usuario.usuario_id`; el
  `PATCH` de un id ajeno responde **404** idéntico al inexistente; «marcar todas» solo actualiza
  las del usuario.
- **Por institución:** la sesión es `get_db_negocio` (tenant); el `institucion_id` del aviso es el
  del ticket; un id de otro tenant no existe en el esquema. Un `?institucion_id`/`?usuario_id`
  enviado por el cliente se ignora.
- **Superadmin:** 403 por matriz; no ve la campana ni el badge de acciones; su portal no los incluye.
- **Capacidad:** `tickets` apagada → 403 en las tres operaciones y la campana se oculta.
  `kanban` apagada no oculta la campana ni los avisos; solo deja `accion_pendiente = None` para
  aprobar/retirar/esperar/anular/rechazar/`PATCH`. La acción de confirmar depende de `tickets`.
- **Contador de acciones (AC-27):** el `GET /tickets/acciones-pendientes` usa el alcance de
  `GET /tickets/` y solo cuenta los tickets visibles para el usuario; no filtra notificaciones ni
  expone datos de pedidos ajenos. Superadmin 403; `tickets` apagada 403 y badge oculto. La
  respuesta es solo `{total}`, sin ids ni asuntos. El badge no cambia `TicketRespuesta` ni la
  campana.
- **Mensaje:** el aviso solo se compone para el destinatario; el enlace al detalle vuelve a
  autorizar por rol/institución. No se filtran datos de pedidos ajenos.
- **Desbloqueo:** solo se notifica a los dueños; el Bodeguero actor y los demás Bodegueros no
  reciben `pedido_desbloqueado`. Aplica a recepción, entrada manual y devolución de stock de una
  anulación de retiro. El Bodeguero sigue viendo `retirar`/`esperar_stock` por `accion_pendiente`
  en la tarjeta, no por la campana.
- **Informativos del Administrador:** recibe retiro, confirmación, anulación/rechazo y cambio de
  estado cuando no es el actor; en el `PATCH` vigente es el actor y queda excluido, igual que en
  cualquier auto-aviso.
- **Cobertura de OC:** la emisión/facturación/cancelación no crea filas; la cadena se ve en el
  detalle por la 028 (D-15).
- **Logs:** no se registran tokens, correos, cuerpos, query string ni el texto de los avisos; la
  línea de acceso usa la plantilla de ruta. El `X-Request-ID` se conserva.
- **Consistencia:** el servidor es la fuente del contador. Cada `GET`/`PATCH` devuelve
  `no_leidas`; el frontend actualiza el badge con esa cifra y nunca baja de 0. Marcar dos veces es
  idempotente. «Marcar todas» devuelve el contador **real posterior** (puede ser >0 por una
  notificación concurrente; 0 solo si no la hubo) y el badge se fija a ese valor, no a 0. Dos
  pestañas: la que marca actualiza su badge; la otra se reconcilia en la próxima resincronización
  (foco, `listo`, `pedidos`/`inventario`) y no se añade un evento de lectura.
- **Concurrencia:** una notificación que llega mientras se marca «todas» queda no leída y el
  `no_leidas` devuelto la refleja; la siguiente relectura converge. El `PATCH` individual no
  reescribe `fecha_lectura` si ya estaba leída.

## 13. Retención

- **Conservar todo** en esta entrega. No hay `DELETE`, archivo ni job de retención.
- La lista se pagina (`limite`/`desplazamiento`) y el `total` es visible; el panel no trae todo.
- La falta de retención/limpieza se registra como deuda técnica al cierre (DT nueva), con la
  política a decidir cuando haya datos de uso. No se inventa un cron ni una tarea de fondo.
- El crecimiento de la tabla es el de los avisos por usuario; el índice `(usuario_id, ...)` acota
  la lectura.

## 14. Criterios de aceptación

> **Validación `@reviewer` (30/Nov/2026): `VEREDICTO: APROBADO`.** Los **27 AC** quedan `[x]`:
> **25 acreditados** por tests y recorrido manual, y **AC-20/AC-21 parciales aceptados** (sin
> capturas y sin desglose manual completo; cubiertos por los **187 tests backend**, los **864 de
> frontend** y la inspección viva del reviewer en 8080). La evidencia AC por AC, con sus módulos de
> prueba, está en [`evidencia/README.md` §4 y §12](evidencia/README.md).

### Modelo y DDL

- [x] **AC-1** DADO el volumen recreado con `down -v` + `up -d`, ENTONCES existe `notificacion` en
      `control` y en cada esquema tenant, vacía en ambos; el DDL queda en **26 tablas de control /
      23 por tenant**, **22 entidades de dominio** y token **`016.1`**; `VERSION_ESQUEMA_OBJETIVO`,
      `01_esquema.sql`, `02_datos_semilla.sql`, la guardia y `database/README.md` coinciden.
  - **Verificación prevista:** gated PostgreSQL de instalación limpia (conteos, `version_esquema`,
    tabla en control/tenant); `grep` de `016.1`/22/26/23 en config, DDL y README (las menciones
    históricas a `026.1`/21 se distinguen como tales); reset `down -v`/`up -d`.
- [x] **AC-2** La tabla tiene las columnas, FKs, checks e índices de §7: `tipo` cerrado,
      `detalle` obligatorio en anulación/rechazo, `leida`/`fecha_lectura` coherentes,
      `fecha_lectura >= fecha_creacion`, FK compuesta con `ticket`, las dos FKs a `usuario` con
      `actor_usuario_id NOT NULL`, y los índices de usuario/fecha y `(institucion_id, ticket_id)`
      existen.
  - **Verificación prevista:** gated de esquema (`information_schema`, `pg_indexes`), tests de
      check/FK en PostgreSQL y SQLite; `test_semilla` de la guardia.

### API y permisos

- [x] **AC-3** `GET /api/v1/notificaciones/` devuelve **200** con `no_leidas`, `total` y la lista
      del usuario, orden `fecha_creacion DESC, notificacion_id DESC`, `limite` 1–50 (default 20) y
      `desplazamiento`; cada ítem trae `tipo`, `titulo`, `mensaje`, `ticket_id`, `leida`, fechas y
      `accion_pendiente`. `limite=0`, `51` o `desplazamiento=-1` responden **422**; sin sesión,
      **401**.
  - **Verificación prevista:** integración con notificaciones sembradas por el test; 4200 con el
    panel; OpenAPI.
- [x] **AC-4** `PATCH /notificaciones/{id}` con `{"leida": true}` responde **200**, marca la fila,
      sella `fecha_lectura` y devuelve el `no_leidas` actualizado; repetirlo es **200** y conserva
      `fecha_lectura`; un id de otro usuario o institución responde **404**; `false` o un campo
      extra, **422**.
  - **Verificación prevista:** integración con dos usuarios; gated de aislamiento; 4200.
- [x] **AC-5** `PATCH /notificaciones/leidas` sin cuerpo marca todas las no leídas del usuario,
      responde **200** con `actualizadas` y el **`no_leidas` real posterior** (0 si no hubo una
      notificación concurrente; >0 si la hubo), no toca las de otro usuario y es idempotente
      (segunda vez `actualizadas=0` y el contador actual).
  - **Verificación prevista:** integración; dos usuarios; caso con inserción concurrente entre el
    `UPDATE` y el `count`; 4200 con el panel.
- [x] **AC-6** Las tres operaciones se conceden a Administrador, Bodeguero y Solicitante; el
      Superadmin recibe **403** por matriz; con la capacidad `tickets` apagada, **403** y la UI
      **no muestra la campana**; con `kanban` apagada, la campana y los avisos siguen y solo
      `accion_pendiente` pasa a `None`. La matriz pasa de **73 a 76** y `/openapi.json` de **75 a
      78**. Se actualizan **todas las aserciones absolutas de 73/75**, al menos:
      `test_alta_solo_solicitante_007.py`, `test_ciclo_vida_autorizacion_014.py`,
      `test_filtros_inventario_018.py`, `test_detalle_producto_019.py`,
      `test_compras_endpoints_020.py`, `test_cobertura_021.py`,
      `test_permisos_endpoint_028.py`, `test_permisos_retiro_013.py`, más las de 024/025/013/012.
      El contrato OpenAPI es por operación: `GET` 200/401/403/422; `PATCH /{id}`
      200/401/403/404/422; `PATCH /leidas` 200/401/403.
  - **Verificación prevista:** tests de permisos/capacidad; `/openapi.json`; grep de 73/75 y de la
    lista; gated de capacidad.
- [x] **AC-7** Un usuario no ve ni marca avisos de otro usuario ni de otra institución; un
      `?usuario_id`/`?institucion_id` enviado por el cliente no altera el resultado; el listado y
      el «marcar todas» solo afectan al autenticado.
  - **Verificación prevista:** integración con dos usuarios de la misma institución y dos tenants;
    gated multi-tenant; 4200 con dos sesiones.

### Creación y catálogo

- [x] **AC-8** Cada mutación del catálogo crea sus notificaciones **en la misma transacción** antes
      del `commit`; una mutación que revierte, responde 409/422 o falla no deja filas; una
      confirmada deja las filas esperadas y la publicación 028 ocurre después.
  - **Verificación prevista:** tests de servicio/BD por mutación; rollback forzado; bus falso;
    conteo de filas por SQL.
- [x] **AC-9** El catálogo de §5 se cumple: tipo, destinatarios, `detalle` en anulación/rechazo,
      mensaje derivado, enlace al pedido y acción; alta → Admin; edición → Admin si edita el
      Solicitante y dueño si edita el Admin (actor excluido; Bodeguero no); aprobación → dueño +
      Bodeguero de la sede; retiro → dueño + Admin; confirmación → Admin + Bodeguero;
      anulación/rechazo → según estado: `EnRevision` dueño + Admin **sin Bodeguero**;
      `EnCurso`/`Cerrado` dueño + Admin + Bodeguero de la sede (no actores); cambio de estado →
      dueño + Bodeguero + Admin no actor; desbloqueo → solo dueños (recepción, entrada manual o
      devolución de stock).
  - **Verificación prevista:** tests parametrizados por evento y por estado de origen; 4200 con
    los tres roles.
- [x] **AC-10** El actor de cada mutación **no recibe** fila; no hay auto-avisos. En particular, el
      Bodeguero que recepciona una OC o registra la entrada manual que desbloquea **no** recibe
      `pedido_desbloqueado`; solo los dueños; ningún otro Bodeguero recibe ese aviso. La regla es
      **una fila por mutación y destinatario**, no una unicidad global `(tipo, ticket, usuario)`:
      dos ediciones o dos cambios de estado del mismo pedido pueden generar filas legítimas. Una
      recepción que desbloquea N pedidos de M dueños crea una fila por `(pedido, dueño)` y no un
      agregado.
  - **Verificación prevista:** tests de fan-out y actor; recepción y movimiento manual con dos
    pedidos; SQL de filas; 4200 con el Bodeguero que desbloquea (sin campana) y el dueño (con
    aviso).
- [x] **AC-11** Si el bus de la 028 está caído, la mutación confirma y la notificación persiste;
      la campana la muestra al reabrir, al volver a foco o en la siguiente resincronización; el
      fallo del bus no cambia la respuesta ni borra filas.
  - **Verificación prevista:** test con bus simulado caído; gated Redis detenido; 4200 con Redis
    apagado y recarga.

### Acción pendiente y tarjeta

- [x] **AC-12** `TicketRespuesta.accion_pendiente` (y el detalle por herencia) devuelve
      `aprobar` para Administrador en `EnRevision` con `kanban` encendida; `retirar` para
      Bodeguero en `EnCurso` con stock, sede propia y `kanban` encendida; `esperar_stock` para el
      mismo Bodeguero sin stock; `None` para otra sede o con `kanban` apagada;
      `confirmar_entrega` para el Solicitante dueño en `Cerrado` sin confirmar con `tickets`
      encendida; `None` en el resto y con la capacidad de la mutación apagada. Se calcula también
      en el **`201` del alta** (el actor Solicitante ve `None`; el Administrador lo ve en su
      listado). No cambia estado, `stock_disponible`, `entrega_confirmada` ni `etiqueta_proceso`.
  - **Verificación prevista:** tests del read model por rol/estado/sede/stock/capacidad y del
    `201`; OpenAPI del campo; 4200 con los tres roles.
- [x] **AC-13** La tarjeta muestra la acción con color + texto/icono: ámbar «Pendiente de tu
      aprobación», verde «Pendiente de retiro», azul «Pendiente de confirmar entrega», neutro
      «Esperando stock»; el `aria-label`/descripción accesible incluye la frase; el color no es el
      único indicador; la tarjeta se actualiza con el refresco de la 028 sin recargar.
      `esperar_stock` se presenta como estado neutro, **no** como acción pendiente. El Bodeguero
      que ejecuta el desbloqueo ve la acción por la tarjeta, no por una notificación.
  - **Verificación prevista:** specs de la tarjeta (clases/texto/aria); 4200/8080 con los roles;
    contraste y no-solo-color.

### Campana y panel

- [x] **AC-14** La campana aparece en la cabecera institucional (derecha) para los tres roles, no
      para el Superadmin ni en `/control`; con la capacidad `tickets` apagada, la API responde 403
      y la campana **no se muestra** (se oculta sin error visible); el badge oculta 0 y muestra
      `99+` desde 100; anuncia el contador con `aria-live`; se actualiza con los frames
      `pedidos`/`inventario` y con `listo` sin abrir una segunda conexión ni un canal nuevo.
  - **Verificación prevista:** specs del componente/servicio con hub falso; 4200 con dos sesiones;
    gated de capacidad; inspección de red (una sola conexión SSE).
- [x] **AC-15** El panel es un `<dialog>` abierto con **`showModal()`** (top layer) que no queda
      recortado por el `overflow-hidden`/`contain:paint` del shell; abre/cierra con clic, teclado,
      `Esc` y clic fuera; atrapa y devuelve el foco; lista con no leídas destacadas,
      vacío/cargando/error, «Marcar todas», «Cargar más» y clic que marca leída y navega a
      `/tickets/{id}`; funciona en móvil y mantiene el contraste.
  - **Verificación prevista:** specs del componente (foco, `Esc`, estados, navegación, badge);
    4200 y 8080; vista móvil; axe/teclado.
- [x] **AC-16** Dos pestañas: marcar en una actualiza el badge con el **`no_leidas` real** que
      devuelve el servidor (no un 0 fijo), la otra se reconcilia al volver a foco o en la siguiente
      resincronización; marcar dos veces es idempotente; el contador nunca baja de 0 ni se
      desincroniza tras un `GET`/`PATCH`, y una notificación concurrente puede dejar >0.
  - **Verificación prevista:** test de servicio con respuestas del servidor y una inserción
    concurrente; 4200 con dos pestañas; SQL del contador.

### SSE, seguridad y cierre

- [x] **AC-17** La campana usa el hub de la 028 (`alCambio`/`alResincronizar`/`alEstado`) con
      `pedidos` e `inventario`; un alta/aprobación/retiro/confirmación/anulación/desbloqueo
      actualiza la campana en **≤ 5 s** sin recargar; no se modifica la 028 ni se agrega un
      dominio/canal; el `GET` de la campana se agrupa y no agota el límite de 120/min. El
      `NotificacionService` expone `estado` (`inactivo`, `cargando`, `conectado`, `degradado`,
      `oculta`) y `alEstado`: `degradado` muestra «Actualizaciones en pausa» sin bloquear,
      `recuperado` resincroniza y `oculta` se activa con 403 de `tickets` o sin sesión.
  - **Verificación prevista:** test de integración con hub falso; specs del servicio para los
    cinco estados; 4200 con dos sesiones y el recorrido; inspección de frames y de peticiones.
- [x] **AC-18** Ningún aviso, mensaje, log o panel expone datos de un pedido ajeno ni PII
      innecesaria; los logs no incluyen token, correo, cuerpos, query ni texto de avisos; un
      usuario no puede leer ni marcar lo de otro.
  - **Verificación prevista:** tests de seguridad/aislamiento; inspección de logs de una sesión
    real; 4200 con dos sesiones.
- [x] **AC-19** No se agrega ninguna dependencia; las suites de backend (SQLite, gated PostgreSQL,
      gated Redis), `ng test` y `ng build` quedan en verde; la 028, el tablero, el detalle, el
      dashboard y el shell no regresan; `/openapi.json` 78/76 y matriz 76; se actualizan todas las
      aserciones absolutas de 73/75 de la lista de AC-6.
  - **Verificación prevista:** `pytest`, gated, `ng test`, `ng build`, `/openapi.json`; grep de
    `package.json`/`requirements.txt`; grep de la lista de AC-6.
- [x] **AC-20** Recorrido funcional en **4200** con los tres roles: alta → campana del Admin;
      aprobación → Bodeguero; retiro → Solicitante; confirmación → Admin/Bodeguero; anulación y
      rechazo; desbloqueo por recepción y por stock; marcar una/todas; panel; color; dos pestañas.
      Humo en **8080** con la imagen reconstruida: campana, panel, SSE y color.
  - **Verificación prevista:** recorrido y capturas; `docker compose build frontend` +
    `up -d --force-recreate frontend`; consola limpia.
- [x] **AC-21** `stack.md`, `AGENTS.md` (§3/§4/§7), `roadmap.md`, `MEMORY.md` (solo al cierre),
      `database/README.md`, `deuda-tecnica.md` y la evidencia quedan sincronizados con 22
      entidades, 26/23 tablas, token `016.1`, matriz 76 y OpenAPI 78; `grep` de coherencia sin
      rutas ni conteos obsoletos.
  - **Verificación prevista:** revisión documental y grep; evidencia de cierre.
- [x] **AC-22** La retención es conservar todo: no existe endpoint de borrado, archivo ni job; la
      lista está paginada; la limitación se registra como deuda técnica. Una notificación antigua
      sigue visible y marcable.
  - **Verificación prevista:** test de que no hay `DELETE`; listado con más de una página; revisión
    de `deuda-tecnica.md`.
### Alcance de avisos

- [x] **AC-23** DADO que una emisión, facturación o cancelación de OC cambia la cadena de
      cobertura de uno o más pedidos, CUANDO se confirma, ENTONCES **no se crea ninguna fila** en
      `notificacion` (no existe el tipo `pedido_cobertura` ni un aviso equivalente) y la cadena se
      actualiza en el detalle por el refresco de la 028. Solo el desbloqueo por recepción, entrada
      manual o devolución de stock crea `pedido_desbloqueado` para los dueños.
  - **Verificación prevista:** tests de las tres mutaciones de OC con bus falso y conteo SQL; el
    check del `tipo` no incluye `pedido_cobertura`; 4200 con la cadena actualizada y la campana sin
    aviso de cobertura.

### Catálogo y desbloqueos (cierre QA)

- [x] **AC-24** DADO un pedido en `EnRevision`, CUANDO el Administrador lo edita, ENTONCES el
      Solicitante dueño recibe `pedido_editado` (si no es el actor); CUANDO el Solicitante lo
      edita, ENTONCES el Administrador(es) lo recibe; el actor de la edición queda excluido y el
      Bodeguero no recibe aviso de edición. Una segunda edición del mismo actor puede generar una
      fila legítima nueva (no hay unicidad global por tipo/ticket/usuario).
  - **Verificación prevista:** tests de la edición por cada actor; SQL de destinatarios; 4200 con
    Administrador y Solicitante.
- [x] **AC-25** DADO un pedido en `EnRevision`, CUANDO se anula o rechaza, ENTONCES el dueño y el
      Administrador(es) reciben y el **Bodeguero no**. DADO un pedido en `EnCurso` o `Cerrado`
      (cuando la operación es elegible; hoy `EnCurso` responde 409 y `Cerrado` solo admite la
      anulación administrativa), ENTONCES el dueño, el Administrador(es) y el Bodeguero de la sede
      reciben, excluidos los actores. Nunca se notifica a un Bodeguero de otra sede ni al actor.
  - **Verificación prevista:** tests por estado y actor; 4200 con los tres roles y SQL de filas.
- [x] **AC-26** DADO un pedido `Cerrado` sin confirmar que se anula y cuya devolución de stock
      cubre otros pedidos `EnCurso`, CUANDO se confirma la anulación, ENTONCES se crea
      `pedido_desbloqueado` para los dueños de **esos otros** pedidos en la misma transacción; si
      no cubre a nadie, no se crea ninguna fila. El Bodeguero actor no se auto-notifica; la lógica
      de devolución, estado, cantidades y auditoría no cambia.
  - **Verificación prevista:** test de `_devolver_stock_de_anulacion`/endpoint con y sin pedidos
    cubiertos; SQL de filas y de stock; 4200 con la anulación del retiro y la campana de los
    dueños cubiertos.

### Contador de acciones en «Pedidos» (enmienda AC-27, 30/Nov/2026)

- [x] **AC-27** DADO un usuario autenticado con rol Administrador, Bodeguero o Solicitante, CUANDO
      consulta `GET /api/v1/tickets/acciones-pendientes`, ENTONCES recibe **200** con
      `{total}` igual al número de **tickets** que requieren su acción: Administrador →
      `EnRevision` de su institución con `kanban`; Bodeguero → `EnCurso` con
      `stock_disponible = true`, de su sede y con `kanban`; Solicitante dueño → `Cerrado` sin
      confirmación con `tickets`. **No** cuenta `esperar_stock` ni `None`, no cuenta
      notificaciones ni avisos no leídos, y no expone ids ni asuntos. El alcance es el de
      `GET /tickets/`; el Superadmin recibe **403**; con `tickets` apagada, **403** y el badge no
      se muestra; con `kanban` apagada, el endpoint sigue en 200 y solo desaparecen las acciones
      de Administrador/Bodeguero. La consulta se resuelve sin N+1. El frontend muestra el badge en
      el ítem «Pedidos» para los tres roles, fuera de `/control`, con `0` oculto, `99+` desde 100,
      `aria-label`/`aria-live`, actualización por `pedidos`/`inventario`/`alResincronizar` con el
      agrupador de la 028, sin segunda conexión ni polling. La matriz queda en **77** y
      `/openapi.json` en **79**; las aserciones absolutas de 76/78 se actualizan.
  - **Verificación prevista:** integración por rol/estado/stock/sede/`kanban`/`tickets`, 401/403,
    conteo de consultas sin N+1, `GET` con `{total}` y sin 404/422; matriz 77 y OpenAPI 79;
    specs del servicio y del badge (0/99+, roles, SSE agrupado, sin segunda conexión,
    `app.component.spec`); 4200 con los tres roles y humo 8080; evidencia para `@reviewer`.

> **Nota de conteos de la enmienda AC-27.** AC-27 fija el contrato vigente en **matriz 77** y
> **OpenAPI 79** (77 v1 + `/` + `/health`). Los valores **76/78** de AC-6, AC-19 y AC-21 son el
> estado previo a esta enmienda y quedan superados por AC-27; no se reescriben sus textos.

## 15. Supuestos y dependencias

- **Depende de:** 028 (hub, dominios, audiencia y refresco), 007 (matriz/roles), 010 (tenant),
  013 (estados, historial, acciones y confirmación), 020/021 (recepción, cobertura y
  `stock_disponible`), 012 (capacidades) y 024 (logging).
- **No depende de:** 015 ni de un servicio externo de correo/push.
- **Supone que** la 028 está cerrada y no cambia; el hub expone `alCambio`/`alResincronizar` y
  `pedidos`/`inventario` cubren todos los eventos del catálogo.
- **Supone que** la institución tiene al menos un Administrador y que el Bodeguero operativo tiene
  `usuario.sede_id`; si no hay Bodeguero en la sede, no hay aviso operativo ni acción en la
  tarjeta.
- **Supone que** el dueño es un Solicitante; un ticket legado de otro rol no genera aviso al
  dueño.
- **Supone que** el esquema tenant se reconstruye; no hay migración ni backfill.
- **Supone que** la semilla no trae notificaciones; la campana arranca vacía y las filas nacen de
  las mutaciones.
- **Supone que** la capacidad `tickets` es la que gobierna los avisos de pedidos y el contador de
  acciones (AC-27).
- **Supone que** el panel puede ser un `<dialog>` del top layer; no se instala CDK.

## 16. Riesgos y mitigación

| Riesgo | Probabilidad | Impacto | Mitigación |
|---|---|---|---|
| La inserción de la notificación hace fallar una mutación válida | Media | Alto | Restricciones simples; tests por mutación; si una FK/check falla, se corrige el dato, no se relaja la transacción |
| El fan-out crece (N pedidos/dueños) y ralentiza la recepción | Media | Medio | Deduplicar destinatarios; una fila por (pedido, dueño); la recepción ya calcula los desbloqueados; medir |
| Un destinatario no recibe el frame de la 028 | Baja | Alto | La audiencia de la 028 cubre Admin/Bodeguero/dueño y los tres para inventario; AC-17 con dos sesiones; el `GET` al foco corrige |
| El `GET` de la campana por cada frame agota el límite | Media | Medio | Reutilizar el agrupador 250 ms/1 s de la 028; una petición por ráfaga; AC-17 |
| El panel queda recortado por `contain:paint`/`overflow-hidden` | Media | Alto | `<dialog>` top layer (D-9); AC-15; 8080 |
| El contador se desincroniza entre pestañas | Media | Medio | Servidor como fuente; `no_leidas` en cada respuesta; resincronización al foco; AC-16 |
| El campo `accion_pendiente` contradice al stock, a la sede o a la capacidad | Media | Alto | Cálculo único en servidor; tests por rol/sede/stock/capacidad; no es columna |
| El badge de «Pedidos» cuenta avisos no leídos o `esperar_stock` | Media | Medio | Endpoint propio que reutiliza `accion_pendiente` y filtra `aprobar`/`retirar`/`confirmar_entrega`; tests por rol/estado; AC-27 |
| El `GET` del contador se dispara por cada frame o abre otra conexión | Media | Medio | `AccionesPendientesService` usa `alCambio`/`alResincronizar` y el agrupador 250 ms/1 s; no `EventSource`; inspección de red en AC-27 |
| El badge desborda el `nav` colapsado o duplica el layout | Baja | Bajo | Badge inline con la barra abierta y anclado al icono con la barra cerrada; `app.component.spec`; 4200/8080 |
| La acción «esperar stock» se lee como acción | Media | Bajo | Texto neutro; `esperar_stock` no es accionable y la UI no lo pinta como pendiente |
| La cobertura antes/después de la devolución de stock o de la entrada manual es costosa o duplica la fórmula | Media | Medio | Reutilizar la simulación de la 020/021; medir la transacción; tests de los dos caminos |
| La 018 (ya en HEAD) y la 016 tocan `inventario_service.py` y pueden colisionar en integración | Media | Medio | La 018 no toca `registrar_movimiento`; coordinar el merge y correr los tests de ambas features |
| El token `016.1` desconcierta por ser menor que `026.1` | Media | Bajo | Nota en `stack.md`/`config.py`; la comparación es de igualdad; D-10 |
| Las aserciones absolutas 73/75 se relajan | Media | Bajo | Actualización explícita a 77/79 en la lista de §8.4/AC-27; grep |
| El calendario del Hito 2 aprieta (016 + 015) | Alta | Alto | Vertical slice campana→tabla; recortes solo con re-aprobación; la 015 es independiente |
| La retención crece sin control | Baja | Medio | Lista paginada; deuda DT; no se inventa job |

## 17. Preguntas cerradas (29/Nov/2026)

Las preguntas de la primera ronda y las del QA quedaron cerradas por el usuario; no queda ninguna
pregunta abierta de producto. La spec quedó aprobada por el usuario y validada por `@reviewer`
(**`VEREDICTO: APROBADO`**, 30/Nov/2026).

1. **Edición:** si edita el Solicitante, el destinatario es el Administrador(es); si edita el
   Administrador, el destinatario es el **Solicitante dueño**. El actor de la edición queda
   excluido en ambos casos y el Bodeguero no recibe aviso de edición.
2. **Anulación/rechazo por estado de origen:** en `EnRevision`, el dueño y el Administrador(es);
   el **Bodeguero no** recibe. En `EnCurso` o `Cerrado` (cuando la operación es elegible; hoy
   `EnCurso` responde 409 y `Cerrado` solo admite la anulación administrativa), el dueño, el
   Administrador(es) y el Bodeguero de la sede, siempre que no sean el actor.
3. **Devolución de stock de `Cerrado → Anulado`:** **sí** genera `pedido_desbloqueado` para los
   dueños de **otros** pedidos `EnCurso` que queden cubiertos, en la misma transacción, igual que
   la recepción o la entrada manual. El Bodeguero actor no se auto-notifica; su señal es
   `accion_pendiente`. Si no cubre a nadie, no se crea ninguna fila.
4. **Cobertura por OC:** la emisión, facturación o cancelación de una OC **no** genera
   notificación; solo el desbloqueo por stock/recepción/devolución genera `pedido_desbloqueado`.
   La cadena de cobertura se actualiza en vivo por la 028, sin aviso persistente.
5. **Capacidad `kanban` apagada:** `accion_pendiente = None`; no se muestra una acción que
   respondería 403. El aviso informativo ya persistido puede seguir visible; no se ocultan los
   avisos por `kanban`. La confirmación depende de `tickets`.

**Enmienda AC-27 (30/Nov/2026):** el badge de «Pedidos» cuenta **tickets accionables** con la
misma matriz de `accion_pendiente`; no cuenta avisos no leídos ni `esperar_stock`, y se actualiza
con el hub de la 028. Queda aprobada por el usuario y no abre preguntas nuevas.

## 18. Impacto documental y de contrato

| Documento / artefacto | Cambio esperado |
|---|---|
| `docs/spec/stack.md` | Nueva **§1.4 «Notificaciones in-app (Feature 016)»** con entidad/tabla, columnas/FKs/índices, esquema tenant, `016.1`, sin dependencias y sin migración, y la justificación de la persistencia. Se actualizan las cifras de §1.3, la nota de vigencia y la lista de entidades a 26/23, 22 y `016.1`; la narrativa de la 028 no se reescribe. |
| `AGENTS.md` §3/§4/§7 | Bullet de notificaciones; `notificaciones` en los endpoints; 22 entidades y 26/23 tablas; token `016.1`; matriz **77**/OpenAPI **79** (AC-27). |
| `docs/spec/roadmap.md` | Fila 016: `[x]` **cerrada (30/Nov/2026)** con **27 AC** y `@reviewer` APROBADO; la **015** es la siguiente. |
| `MEMORY.md` | Estado, cifras y deuda al cierre: 016 cerrada, 27 AC, `@reviewer` APROBADO, DT-20/DT-21 y 015 como siguiente. |
| `database/README.md` | 26/23 tablas, 22 entidades, token `016.1`, semilla vacía. |
| `docs/spec/deuda-tecnica.md` | Retención/limpieza y cualquier limitación de lectura cruzada entre pestañas. |
| `docs/diagramas/` | ER/modelo 4+1 con la tabla nueva, al cierre. |
| `backend`/`frontend` | Tabla/modelo/servicio/endpoints/campana/panel/color y badge de acciones; pruebas. |
| Contrato | Matriz 73 → **77**; `/openapi.json` 75 → **79**; `accion_pendiente` aditivo en `TicketRespuesta`; `GET /tickets/acciones-pendientes` aditivo (AC-27). |

## Anexo A — Mapa operación → notificación (cerrado)

| Operación de la 028 | ¿Genera 016? | Tipo | Destinatarios | Transacción |
|---|---|---|---|---|
| `POST /tickets/` | Sí | `pedido_creado` | Admin(s) | Alta + historial + avisos |
| `PUT /tickets/{id}` | Sí | `pedido_editado` | Admin si edita el Solicitante; dueño si edita el Admin; actor excluido; Bodeguero no | Edición + avisos |
| `POST /tickets/{id}/aprobacion` | Sí | `pedido_aprobado` | Dueño + Bodeguero sede | Aprobación + avisos |
| `POST /tickets/{id}/retiro` | Sí | `pedido_retirado` | Dueño + Admin(s) | Retiro + avisos |
| `POST /tickets/{id}/confirmacion-entrega` | Sí | `pedido_confirmado` | Admin(s) + Bodeguero sede | Confirmación + avisos |
| `POST /tickets/{id}/anulacion` (`EnRevision`) | Sí | `pedido_anulado` | Dueño + Admin; **Bodeguero no** | Anulación + avisos + motivo |
| `POST /tickets/{id}/anulacion` (`Cerrado`) | Sí | `pedido_anulado` (+ `pedido_desbloqueado`) | Dueño + Admin + Bodeguero de la sede (no actores); dueños de otros pedidos cubiertos | Anulación + devolución + avisos |
| `POST /tickets/{id}/rechazo` | Sí | `pedido_rechazado` | `EnRevision`: dueño + Admin, no Bodeguero; `EnCurso`/`Cerrado`: dueño + Admin + Bodeguero de la sede (hoy 409) | Rechazo + avisos + motivo |
| `PATCH /tickets/{id}/estado` | Sí | `pedido_cambio_estado` | Dueño + Bodeguero sede + Admin no actor (el actor Admin se excluye) | Cambio + avisos |
| `POST /inventario/movimientos` (`ENTRADA`) | Sí, si cubre | `pedido_desbloqueado` | Solo dueños cubiertos; Bodeguero actor y otros Bodegueros no | Movimiento + avisos |
| `POST /compras/ordenes/{id}/recepcion` | Sí, si desbloquea | `pedido_desbloqueado` | Solo dueños desbloqueados; Bodeguero actor y otros Bodegueros no | Recepción + avisos |
| `_devolver_stock_de_anulacion` (`Cerrado → Anulado`) | Sí, si cubre otros | `pedido_desbloqueado` | Dueños de **otros** pedidos `EnCurso` cubiertos; si no cubre, no crea | Anulación + devolución + avisos |
| `POST /compras/ordenes/{id}/emitir` | No (D-15) | — | — | — |
| `PUT /compras/ordenes/{id}/factura` | No (D-15) | — | — | — |
| `POST /compras/ordenes/{id}/cancelar` | No (D-15) | — | — | — |
| Alta/edición en `Borrador`, proveedores, preview | No | — | — | — |

Notas:

1. La publicación 028 de cada operación no cambia; la 016 solo agrega filas antes del commit.
2. Las operaciones que responden 401/403/404/409/422 o revierten no crean notificaciones.
3. El movimiento manual `SALIDA` no desbloquea; no genera `pedido_desbloqueado`.
4. La recepción que no desbloquea no genera `pedido_desbloqueado`, aunque sí actualice stock y la
   campana del dashboard por `inventario`.
5. La devolución de stock de la anulación `Cerrado → Anulado` puede generar `pedido_desbloqueado`
   para los dueños de otros pedidos `EnCurso` cubiertos; si no cubre a nadie, no crea filas.

## Anexo B — Registro de cambios de la corrección QA (29/Nov/2026)

| Hallazgo | Cambio aplicado | Secciones |
|---|---|---|
| **B1** | `pedido_editado` vuelve al dueño cuando edita el Administrador; el Admin lo recibe cuando edita el Solicitante; actor excluido y Bodeguero fuera. AC-24 nuevo. | D-5, §5, §9, Anexo A, AC-9, AC-24 |
| **B2** | «Marcar todas» devuelve el **contador real posterior**; puede ser >0 por concurrencia; la UI fija el badge a ese valor, no a 0. | D-8, §8.3, §10.2, §12, AC-5, AC-16 |
| **B3** | Nueva **§1.4** en `stack.md` con entidad/tabla, columnas/FKs/índices, tenant, `016.1`, sin dependencias/migración y la justificación frente al historial; cifras de §1.3, nota de vigencia y lista de entidades actualizadas. | `stack.md` §1.3/§1.4/§2/§4 |
| **M4** | Matriz de anulación/rechazo por estado de origen y actor; `EnRevision` sin Bodeguero; `EnCurso`/`Cerrado` con el Bodeguero de la sede; AC-25 nuevo. | D-5, §5, §9, Anexo A, AC-9, AC-25 |
| **M5** | `_devolver_stock_de_anulacion` (`Cerrado → Anulado`) genera `pedido_desbloqueado` para dueños de otros `EnCurso` cubiertos, en la misma transacción; si no cubre, no crea; AC-26 nuevo. | D-5, D-15, §5, §9, Anexo A, AC-10, AC-23, AC-26 |
| **M6** | El panel exige **`showModal()`**; se elimina la alternativa no modal. | D-9, AC-15 |
| **M7** | AC-6/AC-19 exigen actualizar **todas** las aserciones absolutas de 73/75 y listan los ocho archivos del QA más 024/025/013/012. | §8.4, AC-6, AC-19 |
| **M8** | Se corrige «§1.3 no cambia»: la narrativa de la 028 se conserva, pero las cifras vigentes y la lista de entidades pasan a 26/23, 22 y `016.1`; §1.3/§1.4/nota/list coherentes. | §18, AC-21, `stack.md` |
| **M9** | `accion_pendiente` respeta la capacidad de la mutación: `kanban` para aprobar/retirar/esperar/anular/rechazar/`PATCH`; `tickets` para confirmar; si está apagada, `None`; el aviso persiste. | D-6, D-12, §6, AC-12 |
| **M10** | AC-10 y §5 regla 5 pasan a «una fila por mutación y destinatario»; no hay unicidad global `(tipo, ticket, usuario)` que suprima eventos legítimos. | §5, AC-10 |
| **m11** | Se elimina la mención a `es_accion`; `esperar_stock` es un valor neutro y la UI no lo pinta como acción. | §16, AC-13 |
| **m12** | Se corrige la numeración duplicada de la regla 6 de §6 (6/7/8/9). | §6 |
| **m13** | Códigos por operación: `GET` 200/401/403/422; `PATCH /{id}` 200/401/403/404/422; `PATCH /leidas` 200/401/403; no se generaliza. | §8.4, AC-6 |
| **m14** | AC-12 incluye el **`201` del alta** en el cálculo de `accion_pendiente`. | AC-12 |
| **m15** | AC-6/AC-14 y §8.4/§12: con `tickets` apagada, la API 403 y la UI **no muestra** la campana. | AC-6, AC-14, §8.4, §12 |
| **m16** | `NotificacionService` gana `estado` (`inactivo/cargando/conectado/degradado/oculta`) y `alEstado`; `degradado`/`recuperado`/`oculta` documentados. | §10.3, AC-17 |
| **m17** | `actor_usuario_id` es **NOT NULL** (todas las acciones tienen actor); D-3/§7.1/AC-2 actualizados. | D-3, §7.1, AC-2 |
| **m18** | Roadmap: fila 016 «Especificada, pendiente de aprobación»; «Siguiente feature» 016 primero y 015 después; sin `[x]`. | `roadmap.md` |
| **m19** | Índice `notificacion_institucion_ticket_idx (institucion_id, ticket_id)` para el lado referenciante de la FK compuesta; la tabla conserva `institucion_id`. | §7.1, AC-2 |
| **Observación 018** | Riesgo de integración en `inventario_service.py` entre la 018 (HEAD) y la 016; la 018 no toca `registrar_movimiento`. | §16 |

**Total de AC: 27** (AC-1…AC-27). Las cifras 26/23, 22 entidades y `016.1` se confirman; no se
tocan la tabla, la retención ni los AC-1…AC-26. La enmienda AC-27 agrega el contador de acciones y
deja la matriz en **77** y `/openapi.json` en **79**. No quedan preguntas abiertas.

## Anexo C — Enmienda AC-27 (30/Nov/2026)

| Aspecto | Cambio |
|---|---|
| Requisito | Badge en el ítem «Pedidos» con el número de **tickets** que requieren acción del usuario actual. |
| Semántica | Administrador `EnRevision` + `kanban`; Bodeguero `EnCurso` + stock + sede + `kanban`; Solicitante dueño `Cerrado` sin confirmar + `tickets`. Excluye `esperar_stock`/`None`; no cuenta notificaciones. |
| Backend | `GET /api/v1/tickets/acciones-pendientes` → `{total}`; 200/401/403; capacidad `tickets`; roles Administrador/Bodeguero/Solicitante; Superadmin 403; sin N+1. |
| Frontend | `AccionesPendientesService` root; badge 0/99+, `aria-label`/`aria-live`; `pedidos`/`inventario`/`alResincronizar` con el agrupador de la 028; sin segunda conexión ni polling. |
| Contrato | Matriz **77** (+1) y `/openapi.json` **79** (+1); `TicketRespuesta` no cambia; no hay DDL, entidad, versión ni semilla nueva. |
| Tareas | T16 (backend/contrato), T17 (frontend/badge), T18 (evidencia/8080/reviewer); T15 se ejecuta después de T18. |
| Cierre | La 016 se **cerró el 30/Nov/2026**: T15 completo y `@reviewer` **APROBADO** sobre AC-1…AC-27 (25 acreditados y AC-20/AC-21 parciales aceptados). |
