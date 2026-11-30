# Plan técnico — Feature 016: Notificaciones in-app y acción pendiente en la tarjeta

**Feature:** `016-notificaciones-in-app/`
**Spec:** [spec.md](spec.md) — **aprobada (29/Nov/2026); enmienda AC-27 (30/Nov/2026)**
**Plan:** aprobado (29/Nov/2026); enmienda AC-27 (30/Nov/2026)
**Tareas:** [tasks.md](tasks.md)
**Hito:** 2 — 11/Dic/2026
**Regla:** este plan implementa la spec aprobada; no la reescribe. Cualquier cambio de alcance
vuelve a la spec y requiere aprobación. No se añaden dependencias.

> **Enmienda AC-27 (30/Nov/2026).** La 016 está implementada hasta T14 y T15 preparada. Se agrega
> un contador de **tickets accionables** en el menú «Pedidos»: un endpoint aditivo, un servicio
> frontend y un badge. No hay entidad, DDL, semilla ni cambio de `016.1`; la matriz pasa a **77** y
> `/openapi.json` a **79**. Las tareas nuevas son T16–T18 y T15 se ejecuta después de T18.

## 0. Resumen ejecutivo

La 016 añade la **22.ª entidad de dominio** (`Notificacion`), una tabla `notificacion` por tenant
con paridad vacía en `control`, tres endpoints personales (`GET`, `PATCH /{id}`, `PATCH /leidas`),
el campo aditivo `accion_pendiente` en el read model del pedido y la campana del shell con su
panel `<dialog>` modal. La creación ocurre **en la misma transacción** de cada mutación y la señal
SSE de la 028 se publica después del `commit`, como hoy.

El camino crítico es: **DDL/modelo → servicio de escritura/lectura → endpoints → alta → campana →
marcar leída → contador 0**. Ese corte vertical se entrega antes de cubrir el resto del catálogo.
No se toca la 028, no se abre un canal nuevo y no se agrega ninguna dependencia.

**Calendario:** el alcance completo no entra en las 9 jornadas hábiles que quedan hasta el
11/Dic con un solo implementador (estimación §9.3). Se detalla la brecha y las opciones; cualquier
recorte requiere re-aprobación de la spec.

## 1. Arquitectura de la solución

### 1.1 Componentes y responsabilidades

```text
Backend (sync)
  ticket_service / inventario_service / compra_service.recepcion
    ├─ mutación + historial + (nuevo) notificacion_service.crear_evento(...)   [misma transacción]
    ├─ db.commit()
    └─ evento_service.publicar_* (028, best-effort, después del commit)

  notificacion_service
    ├─ crear_evento(tipo, ticket, actor, estado_origen, detalle) -> filas
    ├─ crear_desbloqueos(tickets, actor) -> filas por (pedido, dueño)
    ├─ listar_notificaciones(...) -> DTO + textos derivados + accion_pendiente
    ├─ marcar_leida(...) / marcar_todas(...) -> contador real posterior
    └─ contar_no_leidas(...)

  api/v1/endpoints/notificaciones.py
    ├─ GET /api/v1/notificaciones/           (200/401/403/422)
    ├─ PATCH /api/v1/notificaciones/leidas   (200/401/403)   [antes de /{id}]
    └─ PATCH /api/v1/notificaciones/{id}     (200/401/403/404/422)

  api/v1/endpoints/tickets.py
    └─ pasa CapacidadesAccion (kanban, tickets) al servicio para accion_pendiente

Frontend (Angular)
  app.component (shell institucional)
    └─ <app-campana-notificaciones>  [solo roles institucionales; no /control ni Superadmin]
         ├─ botón + badge (0 oculto, 99+)
         └─ <dialog> showModal() -> lista, marcar una/todas, cargar más, navegar

  NotificacionService (root)
    ├─ GET/PATCH por HttpClient (Bearer del interceptor)
    ├─ señales noLeidas/notificaciones/total/cargando/error/estado
    ├─ crearRefrescoAgrupado (028: 250 ms/1 s)
    └─ TiempoRealService.alCambio(['pedidos','inventario']) / alResincronizar / alEstado
```

### 1.2 Decisiones técnicas

| ID | Decisión | Por qué / alternativa descartada |
|---|---|---|
| **TD-1** | La escritura vive en `notificacion_service.crear_evento(...)`, invocado por los servicios de dominio **antes** del `commit`, con `db.flush()` para aflorar restricciones. | Atomicidad: si la mutación revierte, no queda aviso. Alternativa descartada: crear desde `evento_service` (pierde atomicidad y depende del bus) o desde el endpoint (se saltan las rutas de servicio y los tests directos). |
| **TD-2** | Un solo punto de entrada `crear_evento(tipo, ticket, actor_id, estado_origen_id, detalle)` con un **catálogo cerrado** de nueve tipos; la audiencia se resuelve dentro por tipo y estado de origen. | Evita nueve copias de la regla de destinatarios y garantiza que el `CHECK` del DDL y el código usen la misma lista. Alternativa descartada: una función pública por evento con audiencia repetida en cada llamador. |
| **TD-3** | `actor_usuario_id` se toma de `identidad.usuario.usuario_id`; el alta sin identidad usa `ticket.usuario_id` (mismo criterio que su fila de historial); las demás mutaciones sin identidad **no crean filas**. | El actor es NOT NULL y una invocación directa sin identidad no es un camino HTTP: inventar un actor falsearía la auditoría. Alternativa descartada: un usuario «sistema» o `NULL` (viola §7.1). |
| **TD-4** | `accion_pendiente` se calcula en `ticket_service` con una función pura sobre el read model ya cargado y **flags de capacidad inyectados por el endpoint**. | La capacidad vive en `control.funcion_institucion`, que no existe en el esquema tenant; consultarla desde la sesión de negocio rompería el aislamiento y SQLite. Alternativa descartada: consultar `control` desde el servicio o calcularlo en el cliente (D-6 prohíbe duplicar la regla). |
| **TD-5** | Nueva dependencia HTTP `get_capacidades_accion` (sesión de `control`) que devuelve `CapacidadesAccion(kanban, tickets)`; los endpoints la pasan a los servicios. | Una sola lectura de `control` por petición, cacheada por FastAPI, y los tests de servicio conservan el default «todo encendido». Alternativa descartada: una consulta por ticket o un flag global en memoria. |
| **TD-6** | La lectura de la campana carga la página con `joinedload(ticket→estado, actor→rol)` y calcula `accion_pendiente` en **un lote** con el read model del pedido. | Evita N+1 y mantiene una sola fórmula para listado, detalle, `201` y campana. Alternativa descartada: una consulta por notificación. |
| **TD-7** | El título/mensaje se derivan en lectura (D-3); para `pedido_aprobado` y `pedido_retirado` el título cambia según el rol del **destinatario** (Bodeguero/dueño). | El mismo hecho se cuenta distinto a quien actúa y a quien solo se informa; guardar dos textos por fila duplicaría y caducaría. Alternativa descartada: un texto único neutro que pierde la señal de acción. |
| **TD-8** | `NotificacionService` es root, con señales y el `crearRefrescoAgrupado` de la 028; no usa `EventSource` ni abre una segunda conexión. | Una conexión por pestaña ya existe; el frame solo invalida. Alternativa descartada: polling o un dominio SSE `notificaciones` (prohibido por D-7/D-14). |
| **TD-9** | El panel es un `<dialog>` con `showModal()` obligatorio, componente en `shared/components/`. | Top layer: escapa del `overflow-hidden`/`contain:paint` del shell y aporta foco/`Esc`/backdrop sin CDK. Alternativa descartada: `div` absoluto, panel no modal o Angular CDK (dependencia nueva). |
| **TD-10** | DDL en `control` y en la plantilla tenant por **paridad estructural**; token `016.1`; la semilla no crea filas. | Es el patrón vigente (008/013/020/021) y el routing compara igualdad exacta, no orden. Alternativa descartada: migración incremental (el proyecto recrea el volumen). |
| **TD-11** | Imports diferidos para romper ciclos: `notificacion_service` importa `ticket_service` **dentro** del lector; `inventario_service` importa `compra_service.calcular_cobertura_tickets` **dentro** del movimiento manual. | `ticket_service` ya importa `notificacion_service` y `compra_service.recepcion` importa `inventario_service`; el import diferido es mínimo y no cambia firmas. Alternativa descartada: extraer la cobertura a un módulo neutro (mayor superficie y riesgo con la 018/021 en HEAD). |
| **TD-12** | La matriz gana tres filas (`76`) y el mapa de capacidades tres asociaciones a `tickets`; el `GET` y los `PATCH` se documentan por operación. | Es un alta aditiva; el conjunto cerrado de 7 capacidades no cambia. Alternativa descartada: una capacidad `notificaciones` (ampliaría el conjunto cerrado). |
| **TD-13** | El contador posterior de `PATCH /leidas` se lee **después del commit**, en una transacción nueva. | Así una notificación concurrente ya confirmada se refleja y el badge no se fija en 0. Alternativa descartada: contar dentro de la misma transacción (no vería la concurrencia) o devolver 0 fijo (D-8). |
| **TD-14** | Los tests de servicio usan `CapacidadesAccion()` por defecto (todo encendido); solo los tests de capacidad pasan flags apagados. | Conserva el comportamiento de la suite existente y hace explícito el borde. Alternativa descartada: leer `control` en cada test de servicio. |

### 1.3 Flujo de extremo a extremo

1. El actor ejecuta la mutación (alta, edición, aprobación, retiro, confirmación, anulación,
   rechazo, cambio de estado, entrada manual o recepción).
2. El servicio valida y muta; antes del `commit` llama a `notificacion_service.crear_evento(...)`.
   El servicio resuelve destinatarios con el ticket persistido, excluye al actor y deduplica.
3. Se insertan las filas y se hace `flush()`; una restricción fallida revierte la mutación completa
   (riesgo aceptado en la spec §9).
4. `commit()`. Después, `evento_service.publicar_*` publica `pedidos`/`inventario` como hoy.
5. El hub de la 028 entrega el frame; `NotificacionService` agrupa y relee `GET /notificaciones/`.
6. El `GET` compone título/mensaje, calcula `accion_pendiente` y devuelve `no_leidas`/`total`.
7. La campana pinta el badge; el panel lista, marca y navega. Marcar devuelve el contador real y
   el badge se fija a ese valor.

### 1.4 Corte vertical y camino crítico

El primer corte deja **alta → aviso en la campana del Admin → marcar leída → contador 0**:

```text
T1 (DDL/modelo) → T2 (servicio) → T3 (endpoints) → T4 (alta) → T5 (servicio frontend) → T6 (campana)
```

No se implementa el resto del catálogo hasta que ese corte esté verde en `pytest` y en 4200. El
resto se ordena en T7–T12 y el cierre en T13–T15 (ver `tasks.md`).

## 2. DDL exacto

### 2.1 `database/01_esquema.sql`

Se añade `control.notificacion` después de `control.orden_compra_ticket` (sus FKs ya existen) y se
agrega la misma tabla a la plantilla tenant (`v_plantillas`), con `%1$I` y sin prefijo de esquema:

```sql
CREATE TABLE control.notificacion (
    notificacion_id SERIAL PRIMARY KEY,
    institucion_id VARCHAR(20) NOT NULL,
    usuario_id INTEGER NOT NULL,
    ticket_id INTEGER NOT NULL,
    tipo VARCHAR(40) NOT NULL,
    actor_usuario_id INTEGER NOT NULL,
    detalle VARCHAR(500),
    leida BOOLEAN NOT NULL DEFAULT FALSE,
    fecha_creacion TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    fecha_lectura TIMESTAMP,
    CONSTRAINT notificacion_institucion_fk
        FOREIGN KEY (institucion_id) REFERENCES control.institucion (institucion_id),
    CONSTRAINT notificacion_usuario_fk
        FOREIGN KEY (usuario_id) REFERENCES control.usuario (usuario_id),
    CONSTRAINT notificacion_actor_fk
        FOREIGN KEY (actor_usuario_id) REFERENCES control.usuario (usuario_id),
    CONSTRAINT notificacion_ticket_institucion_fk
        FOREIGN KEY (institucion_id, ticket_id)
        REFERENCES control.ticket (institucion_id, ticket_id),
    CONSTRAINT notificacion_tipo_ck CHECK (tipo IN (
        'pedido_creado', 'pedido_editado', 'pedido_aprobado', 'pedido_retirado',
        'pedido_confirmado', 'pedido_anulado', 'pedido_rechazado',
        'pedido_cambio_estado', 'pedido_desbloqueado'
    )),
    CONSTRAINT notificacion_detalle_ck CHECK (
        tipo NOT IN ('pedido_anulado', 'pedido_rechazado') OR detalle IS NOT NULL
    ),
    CONSTRAINT notificacion_lectura_ck CHECK (
        (leida = FALSE AND fecha_lectura IS NULL)
        OR (leida = TRUE AND fecha_lectura IS NOT NULL)
    ),
    CONSTRAINT notificacion_fecha_lectura_ck CHECK (
        fecha_lectura IS NULL OR fecha_lectura >= fecha_creacion
    )
);

CREATE INDEX notificacion_usuario_leida_fecha_idx
    ON control.notificacion (usuario_id, leida, fecha_creacion DESC, notificacion_id DESC);
CREATE INDEX notificacion_usuario_fecha_idx
    ON control.notificacion (usuario_id, fecha_creacion DESC, notificacion_id DESC);
CREATE INDEX notificacion_institucion_ticket_idx
    ON control.notificacion (institucion_id, ticket_id);
```

La plantilla tenant replica la tabla con `%1$I.notificacion`, `%1$I.institucion`, `%1$I.usuario`
y `%1$I.ticket`, y los tres índices. Se actualizan:

- La cabecera del archivo: `control` **26** tablas y **23** por tenant.
- El guardia `IF v_conteo <> 22` → `<> 23` y su mensaje/`RAISE NOTICE` (22 → 23).
- Cualquier comentario de conteo de la plantilla y de la sección de índices.

### 2.2 `database/02_datos_semilla.sql`

- Añadir `notificacion` a las dos listas de la guardia fail-closed (control y tenant), sin sembrar
  filas.
- Añadir `DELETE FROM control.notificacion;` a la Fase 3 (defensivo; la tabla nace vacía), antes de
  `ticket`/`usuario` por sus FKs.
- `v_version_objetivo constant text := '016.1'`.
- Comentario de cabecera: token `016.1`.
- No hay backfill ni datos de ejemplo.

### 2.3 Versión, conteos y reset

- `backend/app/core/config.py`: `VERSION_ESQUEMA_OBJETIVO = "016.1"` y comentario de origen.
- `database/README.md`: `control` **26**, tenant **23**, modelo **22 entidades**, token **016.1**;
  revisar la mención «22.ª entidad» de la 021: `orden_compra_ticket` es una tabla de plan de
  cobertura, no una entidad de dominio; la 22.ª entidad es `Notificacion`.
- `docs/spec/stack.md` §1.4 ya quedó redactado en la fase de spec; se verifica al cierre y no se
  reescribe la narrativa de la 028.
- Reset: `docker compose -f docker-compose.yml down -v` + `up -d`; el arranque limpio debe crear
  26/23 y `016.1` en `control` y en cada tenant.

## 3. Backend

### 3.1 Modelo ORM

**Archivo nuevo:** `backend/app/models/notificacion.py`.

- `TIPOS_NOTIFICACION: tuple[str, ...]` con los nueve tipos (fuente única del `CHECK` y del
  servicio).
- `class Notificacion(Base)` con `__tablename__ = "notificacion"`, columnas de §2, la
  `ForeignKeyConstraint` compuesta y las dos FKs a `usuario`; relaciones `ticket`, `usuario`
  (destinatario) y `actor` con `primaryjoin` explícito y `foreign_keys` para no depender del orden
  de las claves.
- `Index(...)` de los tres índices, con `desc()` donde corresponde.
- **Archivo modificado:** `backend/app/models/__init__.py` re-exporta `Notificacion` y
  `TIPOS_NOTIFICACION` para que `Base.metadata` la registre.

### 3.2 Schemas

**Archivo nuevo:** `backend/app/schemas/notificacion_schema.py`.

| DTO | Campos |
|---|---|
| `NotificacionRespuesta` | `notificacion_id`, `tipo`, `titulo`, `mensaje`, `ticket_id`, `leida`, `fecha_creacion`, `fecha_lectura`, `accion_pendiente` |
| `NotificacionesRespuesta` | `no_leidas`, `total`, `notificaciones: list[NotificacionRespuesta]` |
| `MarcarLeidaSolicitud` | `leida: Literal[True]` con `model_config = ConfigDict(extra="forbid")` |
| `MarcarLeidaRespuesta` | `notificacion: NotificacionRespuesta`, `no_leidas: int` |
| `MarcarTodasRespuesta` | `actualizadas: int`, `no_leidas: int` |

No se expone `detalle` por separado (D-3/§7.2); el mensaje ya lo incorpora. Todos usan
`ConfigDict(from_attributes=True)` salvo la solicitud.

### 3.3 Servicio

**Archivo nuevo:** `backend/app/services/notificacion_service.py`.

Constantes y helpers:

- `TIPOS_NOTIFICACION` (importada del modelo) y alias `TIPO_*`.
- `crear_evento(db, tipo, *, ticket, actor_id, estado_origen_id=None, detalle=None)`:
  valida el tipo, resuelve destinatarios, excluye al actor, deduplica por `usuario_id`, inserta
  `Notificacion` y hace `db.flush()`. **No hace commit.**
- `crear_desbloqueos(db, tickets, actor_id)`: una llamada a `crear_evento` por ticket con
  `TIPO_DESBLOQUEO`; una fila por `(pedido, dueño)`.
- Resolutores privados: `_admins_de_institucion(db, institucion_id)`,
  `_bodegueros_de_sede(db, institucion_id, sede_id)`, `_dueno(ticket)`,
  `_destinatarios_de(tipo, ticket, actor, estado_origen_id)`.
- `_insertar_filas(db, tipo, ticket, actor_id, destinatarios, detalle)`.
- Lector: `listar_notificaciones(db, identidad, limite=20, desplazamiento=0,
  capacidades=None) -> NotificacionesRespuesta`.
  - Filtra por `usuario_id`; no acepta `usuario_id`/`institucion_id` del cliente.
  - `total` y `no_leidas` con `select(func.count())` indexados.
  - Página con `order_by(fecha_creacion.desc(), notificacion_id.desc())`, `limit/offset`,
    `joinedload` de ticket/estado/actor/rol.
  - Texto derivado con `_texto_de(notificacion, rol_destinatario, accion)`.
  - `accion_pendiente` en lote: import local de `ticket_service` y llamada a
    `ticket_service.calcular_acciones_para_tickets(...)`.
- `marcar_leida(db, notificacion_id, identidad) -> MarcarLeidaRespuesta`:
  `select(...).where(id, usuario_id).with_for_update()`; si no existe → **404** idéntico;
  si ya está leída, no reescribe `fecha_lectura`; si no, la sella con
  `func.current_timestamp()`; `commit`; cuenta y devuelve el DTO actualizado.
- `marcar_todas(db, identidad) -> MarcarTodasRespuesta`: `UPDATE ... WHERE usuario_id AND NOT
  leida`, `rowcount` → `actualizadas`, `commit`, y **después** `contar_no_leidas` (TD-13).
- `contar_no_leidas(db, usuario_id) -> int`.
- `_texto_de`: tabla de títulos/mensajes de §5 con el nombre del actor, el asunto, el estado y el
  `detalle`; `pedido_aprobado`/`pedido_retirado` cambian el título según el rol del destinatario.

**Regla de audiencia** (resumen; el detalle vive en §4):

- Alta → Admins de la institución.
- Edición → Admin(s) si edita el Solicitante; dueño si edita el Admin; actor excluido; Bodeguero no.
- Aprobación → dueño + Bodegueros de la sede.
- Retiro → dueño + Admin(s).
- Confirmación → Admin(s) + Bodegueros de la sede.
- Anulación/rechazo → según estado de origen (§4.2).
- Cambio de estado → dueño + Bodegueros de la sede + Admin(s) no actor.
- Desbloqueo → solo dueños de los pedidos cubiertos.
- El dueño solo cuenta si su rol es Solicitante; un ticket legado sin dueño Solicitante no genera
  fila de dueño.

### 3.4 Endpoints y gobierno

**Archivo nuevo:** `backend/app/api/v1/endpoints/notificaciones.py`.

- `router = APIRouter(prefix="/notificaciones", tags=["Notificaciones"])`.
- `GET /` con `response_model=NotificacionesRespuesta`, `status_code=200`,
  `limite: int = Query(20, ge=1, le=50)`, `desplazamiento: int = Query(0, ge=0)`, `responses` de
  401/403, `requiere_operacion` y `requiere_capacidad("GET", "/api/v1/notificaciones/")`.
- `PATCH /leidas` **antes** de `/{notificacion_id}`, `response_model=MarcarTodasRespuesta`,
  `status_code=200`, sin cuerpo, `responses` 401/403.
- `PATCH /{notificacion_id}` con `response_model=MarcarLeidaRespuesta`, `status_code=200`,
  cuerpo `MarcarLeidaSolicitud`, `responses` 401/403/404.
- **Archivo modificado:** `backend/app/api/v1/api.py` incluye el router.
- **Archivo modificado:** `backend/app/core/permisos.py` añade las tres filas con
  `_LECTURA_NEGOCIO` (Administrador, Bodeguero, Solicitante). La matriz pasa de **73 a 76**.
- **Archivo modificado:** `backend/app/core/capacidades.py` añade las tres asociaciones a
  `tickets` (el conjunto cerrado de 7 no cambia) y el `CapacidadesAccion` de TD-5/TD-14.
- **Archivo modificado:** `backend/app/api/dependencies.py` añade `get_capacidades_accion`
  (TD-5) usando `get_db` (control) y `get_contexto_capacidad`; devuelve `CapacidadesAccion`.
- `/openapi.json`: **78** entradas (76 v1 + `GET /` + `/health`). El contrato por operación es el
  de §8.4 de la spec; no se generalizan códigos. El **422** de `GET` (query inválida) y de
  `PATCH /{id}` (cuerpo) lo emite FastAPI por la validación del DTO; `PATCH /leidas` no tiene
  cuerpo ni query y no documenta 422.
- Superadmin: **403** por matriz; no se le añade fila. La campana no se renderiza.

### 3.5 `accion_pendiente`

- **`backend/app/schemas/ticket_schema.py`:** añadir
  `accion_pendiente: Optional[str] = Field(default=None, description=...)` a `TicketRespuesta`
  (el detalle lo hereda). Valores cerrados: `aprobar`, `retirar`, `esperar_stock`,
  `confirmar_entrega`, `None`.
- **`backend/app/core/capacidades.py`:** `@dataclass(frozen=True) class CapacidadesAccion` con
  `kanban: bool = True` y `tickets: bool = True`.
- **`backend/app/services/ticket_service.py`:**
  - `_calcular_accion_pendiente(ticket, proceso, identidad, capacidades, institucion_id)`
    puro, con la matriz de §6 de la spec: Admin + `EnRevision` + ticket de su institución +
    `kanban` → `aprobar`; Bodeguero + `EnCurso` + misma sede + `kanban` →
    `retirar`/`esperar_stock` según `stock_disponible`; Solicitante dueño + `Cerrado` + no
    confirmado + `tickets` → `confirmar_entrega`; resto/`None`.
  - `calcular_acciones_para_tickets(db, tickets, identidad, capacidades=None) -> dict[int, str|None]`
    resuelve una sola vez la institución del actor con
    `ambito_service.alcance_institucional`, carga el proceso en lote y aplica la función pura
    (usable por la campana).
  - `_aplicar_proceso(..., accion_pendiente=None)` copia el campo.
  - `listar_tickets`, `obtener_ticket_detalle` y `_respuesta_ticket_con_proceso` calculan el campo
    con `identidad` y `capacidades`.
- **`backend/app/api/v1/endpoints/tickets.py`:** añadir el parámetro
  `capacidades: CapacidadesAccion = Depends(dependencies.get_capacidades_accion)` y pasarlo a
  `listar_tickets`, `crear_ticket`, `obtener_ticket_detalle` y las mutaciones que ya devuelven el
  read model. El **`201`** del alta también lo calcula (AC-12).
- No cambia estado, `stock_disponible`, `entrega_confirmada` ni `etiqueta_proceso`; con la
  capacidad de la mutación apagada el valor es `None` (el aviso persistido no se oculta).

## 4. Creación por mutación

### 4.1 Mapa evento → tipo → destinatarios → punto de inserción

| Operación | Tipo | Destinatarios | Dónde se inserta (misma transacción) |
|---|---|---|---|
| `POST /tickets/` | `pedido_creado` | Admin(s) de la institución | `crear_ticket`, después del historial y antes del `commit` |
| `PUT /tickets/{id}` | `pedido_editado` | Admin(s) si edita el Solicitante; dueño si edita el Admin; actor excluido; Bodeguero no | `editar_ticket`, antes del `commit` |
| `POST /tickets/{id}/aprobacion` | `pedido_aprobado` | Dueño + Bodeguero(s) de la sede | `aprobar_ticket`, antes del `commit` |
| `POST /tickets/{id}/retiro` | `pedido_retirado` | Dueño + Admin(s) | `registrar_retiro_ticket`, antes del `commit` |
| `POST /tickets/{id}/confirmacion-entrega` | `pedido_confirmado` | Admin(s) + Bodeguero(s) de la sede | `confirmar_entrega_ticket`, antes del `commit` |
| `POST /tickets/{id}/anulacion` (`EnRevision`) | `pedido_anulado` | Dueño + Admin(s); Bodeguero no | `_cambiar_a_anulado`, rama `EnRevision`, antes del `commit` |
| `POST /tickets/{id}/anulacion` (`Cerrado`) | `pedido_anulado` + `pedido_desbloqueado` | Dueño + Admin(s) + Bodeguero(s) de la sede (no actores); dueños de otros `EnCurso` cubiertos | `_anular_retiro_administrativo`, antes del `commit` |
| `POST /tickets/{id}/rechazo` | `pedido_rechazado` | `EnRevision`: dueño + Admin(s), Bodeguero no; `EnCurso`/`Cerrado`: dueño + Admin(s) + Bodeguero(s) de la sede (hoy 409) | `_cambiar_a_anulado`, antes del `commit` |
| `PATCH /tickets/{id}/estado` | `pedido_cambio_estado` | Dueño + Bodeguero(s) de la sede + Admin(s) no actor | `actualizar_estado_ticket`, antes del `commit` |
| `POST /inventario/movimientos` (`ENTRADA`) | `pedido_desbloqueado` | Solo dueños de los pedidos que pasan a cubiertos | `_registrar_movimiento_por_sede`, antes del `commit` |
| `POST /compras/ordenes/{id}/recepcion` | `pedido_desbloqueado` | Solo dueños desbloqueados | `recepcionar_orden_compra`, antes de `_confirmar` |
| `_devolver_stock_de_anulacion` (`Cerrado → Anulado`) | `pedido_desbloqueado` | Dueños de **otros** pedidos `EnCurso` cubiertos | `_anular_retiro_administrativo`, tras devolver stock y antes del `commit` |
| Emisión/facturación/cancelación de OC | — | — | No se llama al servicio (D-15/AC-23) |

### 4.2 Anulación y rechazo por estado de origen

- `_cambiar_a_anulado` captura el estado de origen antes de mutar y lo pasa a `crear_evento`.
- `EnRevision`: dueño + Admin(s); **nunca** Bodeguero; el actor se excluye (si anula el dueño,
  solo recibe el Admin; si anula el Admin, solo el dueño).
- `Cerrado`: dueño + Admin(s) + Bodeguero(s) de la sede; el Administrador actor queda excluido;
  `detalle` obligatorio con el motivo.
- `EnCurso`: hoy responde **409**; no se crea ninguna fila. La regla queda implementada para el
  día en que la operación sea elegible, pero no se abre esa puerta en esta feature.
- `rechazo` sobre `Cerrado`: **409** sin aviso. `rechazo` sobre `EnRevision`: dueño + Admin(s),
  sin Bodeguero.

### 4.3 Desbloqueo por recepción, entrada manual y devolución

- **Recepción:** `recepcionar_orden_compra` ya calcula `desbloqueados_ids`. Cargar los `Ticket`,
  llamar `notificacion_service.crear_desbloqueos(db_tenant, tickets, actor_id)` antes de
  `_confirmar`; el actor Bodeguero y los demás Bodegueros no reciben; solo los dueños.
- **Entrada manual:** en `_registrar_movimiento_por_sede`, solo si `tipo == "ENTRADA"`:
  1. `cobertura_antes = compra_service.calcular_cobertura_tickets(db, fila.sede_id)` (import
     diferido, TD-11).
  2. incrementar el saldo y `db.flush()`.
  3. `cobertura_despues = ...`; `desbloqueados = [id for id, cubierto in despues.items() if
     cubierto and not antes.get(id, False)]`.
  4. cargar los tickets y `crear_desbloqueos(...)`; el Bodeguero actor no se auto-notifica.
  5. `commit()` y publicación `inventario` como hoy.
  Una `SALIDA` no calcula nada.
- **Devolución de stock (`Cerrado → Anulado`):** en `_anular_retiro_administrativo`, antes de
  `_devolver_stock_de_anulacion` calcular `cobertura_antes` de la sede; después, `db.flush()` y
  `cobertura_despues`; los **otros** `EnCurso` que pasan a cubiertos reciben
  `pedido_desbloqueado` en la misma transacción. Si no cubre a nadie, no se crea ninguna fila. La
  lógica de devolución, estado, cantidades y auditoría no cambia.
- La cobertura de OC (emisión/facturación/cancelación) no llama al servicio.

### 4.4 Reglas transversales

1. **Una fila por mutación y destinatario.** El conjunto se deduplica dentro de esa mutación; no
   hay unicidad global `(tipo, ticket, usuario)`.
2. **Actor excluido** en todos los tipos, incluido el Bodeguero que recepciona o registra la
   entrada que desbloquea.
3. **Bodeguero de la sede** por `usuario.sede_id == ticket.sede_id`; si no hay Bodeguero, no se
   crea fila y la tarjeta no muestra la acción.
4. **Dueño** solo si `ticket.usuario_id` tiene rol Solicitante; un ticket legado creado por
   Administrador/Bodeguero no genera aviso al dueño.
5. **Motivo** en `detalle` para anulación/rechazo (obligatorio, ≤500); el resto, `NULL`.
6. **Sin backfill** ni filas para eventos anteriores a la feature.

## 5. `accion_pendiente`

### 5.1 Matriz implementada

| Rol | Estado | Condición | Valor |
|---|---|---|---|
| Administrador | `EnRevision` | `kanban` encendida | `aprobar` |
| Bodeguero | `EnCurso` | `stock_disponible`, `ticket.sede_id == usuario.sede_id`, `kanban` | `retirar` |
| Bodeguero | `EnCurso` | sin stock, misma sede, `kanban` | `esperar_stock` |
| Bodeguero | `EnCurso` | otra sede | `None` |
| Solicitante | `Cerrado` | dueño, `entrega_confirmada = false`, `tickets` | `confirmar_entrega` |
| Cualquiera | otro / capacidad apagada | — | `None` |

### 5.2 Dónde se calcula

- `GET /tickets/` (listado), `GET /tickets/{id}` (detalle), `POST /tickets/` (`201`) y el `GET` de
  la campana (cada ítem, para el mismo destinatario).
- No se persiste; no se duplica en el frontend; no cambia el estado canónico ni
  `stock_disponible`/`entrega_confirmada`.
- Con `kanban` apagada, `aprobar`/`retirar`/`esperar_stock` pasan a `None`; con `tickets` apagada,
  `confirmar_entrega` pasa a `None`. El aviso persistido sigue visible.

### 5.3 Borde del `201`

El alta devuelve el read model con el campo calculado para el actor (Solicitante: `None` en
`EnRevision`) y el Administrador lo ve al listar. El `201` no cambia su contrato.

## 6. Frontend

### 6.1 Interfaces y servicio

- **`frontend/src/app/shared/interfaces/index.ts`:**
  - `Ticket.accion_pendiente?: 'aprobar' | 'retirar' | 'esperar_stock' | 'confirmar_entrega' | null`.
  - `Notificacion` (`notificacion_id`, `tipo`, `titulo`, `mensaje`, `ticket_id`, `leida`,
    `fecha_creacion`, `fecha_lectura`, `accion_pendiente`), `NotificacionesRespuesta`,
    `MarcarLeidaRespuesta`, `MarcarTodasRespuesta`.
- **`frontend/src/app/core/services/notificacion.service.ts`:** singleton root con:
  - Señales `noLeidas`, `notificaciones`, `total`, `cargando`, `error`, `estado`
    (`inactivo|cargando|conectado|degradado|oculta`).
  - `obtener(limite = 20, desplazamiento = 0, acumular = false)`, `marcarLeida(id)`,
    `marcarTodas()`, `cargarMas()`, `iniciar()`, `detener()`.
  - `iniciar()` se suscribe a `TiempoRealService.alCambio(['pedidos','inventario'])`,
    `alResincronizar` y `alEstado`; usa `crearRefrescoAgrupado` (250 ms/1 s) para el `GET`; no
    abre `EventSource` ni una conexión nueva.
  - `alEstado`: `degradado` → `degradado`; `conectado` tras `degradado` → resincroniza;
    `conectando`/`reconectando` → `cargando`; 403 del `GET` o falta de sesión → `oculta`.
    `oculta` es terminal para la sesión: un `inactivo` del hub no la reabre.
  - Marcar una/todas fija `noLeidas` al valor **devuelto por el servidor**, nunca a 0 fijo;
    `cargarMas` usa `desplazamiento = notificaciones().length`.
  - `ngOnDestroy`/`detener` cancelan suscripciones y el agrupador.
- **`frontend/src/app/shared/utils/fecha-relativa.ts`:** helper puro para «hace N min» con tests.

### 6.2 Campana y panel

**Archivos nuevos:** `frontend/src/app/shared/components/campana-notificaciones/`
(`campana-notificaciones.component.ts`, `.html`, `.spec.ts`).

- Botón en la cabecera institucional, extremo derecho, después de los badges. Badge `0` oculto y
  `99+` desde 100; `aria-label` con el número, `aria-expanded`/`aria-controls`; badge
  `aria-hidden` y región `aria-live="polite"`.
- `<dialog>` con `showModal()` obligatorio; `aria-labelledby`; foco inicial en el primer ítem o en
  «Marcar todas»; `Esc`/backdrop/botón cierran; al cerrar, el foco vuelve a la campana.
- Lista: icono por tipo, título, mensaje, fecha relativa, no leídas destacadas con punto/peso y
  `aria-label` «no leída», insignia de `accion_pendiente` si aplica.
- Clic en ítem: `PATCH` si no está leída, cierra y navega a `/tickets/{id}`; si el `PATCH` falla,
  no baja el contador y muestra el error sin bloquear la navegación.
- «Marcar todas» deshabilitado con `no_leidas = 0`; usa el `no_leidas` real devuelto.
- «Cargar más» si `notificaciones.length < total`; conserva el scroll.
- Estados vacío/cargando/error (`role="alert"` + reintentar) y aviso «Actualizaciones en pausa» si
  el hub está degradado.
- Móvil: ancho disponible, `max-h` y scroll interno; sin desbordar la cabecera.
- **`frontend/src/app/app.component.html/.ts`:** incluir `<app-campana-notificaciones />` solo si
  `puedeVerTickets(rol)` (Administrador, Bodeguero y Solicitante), la URL no empieza por
  `/control` y `NotificacionService.estado() !== 'oculta'`; `NotificacionService` decide `oculta`
  si el `GET` responde 403 por capacidad `tickets`.

### 6.3 Tarjeta

- **`frontend/src/app/features/tickets/tickets.component.ts`:**
  - `TarjetaKanban` gana `accionPendiente`, `textoAccion`, `claseAccion`, `iconoAccion`.
  - `resolverTarjeta` mapea `ticket.accion_pendiente`; `descripcionAccesible` incluye la frase.
  - `esperar_stock` es un estado neutro, **no** una acción pendiente.
- **`tickets.component.html`:** insignia/franja con color + texto + icono (`aria-hidden` en el
  icono), insertada después de la etiqueta de proceso; el color no es el único indicador.
- La tarjeta se actualiza con el refresco de la 028 (`pedidos`/`inventario`); no hay polling.

## 7. Pruebas por tipo

### 7.1 Backend (`pytest`)

| Tipo | Archivos | Qué cubre |
|---|---|---|
| Unitarios | `tests/funcional/unitarios/test_notificaciones_016.py` | Catálogo cerrado, DTOs, derivación de textos, función pura de `accion_pendiente`, `fecha`/`detalle`. |
| Integración | `tests/funcional/integracion/test_notificaciones_api_016.py` | `GET` 200/orden/paginación/422, `PATCH` 200/404/422/idempotencia, `PATCH /leidas` con contador real, 401/403, matriz y capacidad. |
| Integración | `tests/funcional/integracion/test_notificaciones_creacion_016.py` | Alta, edición cruzada, aprobación, retiro, confirmación, cambio de estado, actor excluido, dedupe, dos ediciones legítimas, rollback, bus falso. |
| Integración | `tests/funcional/integracion/test_notificaciones_anulacion_016.py` | Anulación/rechazo por estado de origen, `detalle`, Bodeguero fuera en `EnRevision`, 409 sin filas, `Cerrado` con Bodeguero. |
| Integración | `tests/funcional/integracion/test_notificaciones_desbloqueo_016.py` | Recepción N pedidos/M dueños, entrada manual, `SALIDA` sin aviso, devolución de stock, OC sin aviso, actor/otros Bodegueros. |
| Integración | `tests/funcional/integracion/test_accion_pendiente_016.py` | Matriz por rol/estado/sede/stock/capacidad, `201`, listado/detalle, sin mutar estado/stock/confirmación. |
| Seguridad | `tests/no_funcional/seguridad/test_notificaciones_seguridad_016.py` | Aislamiento por usuario y tenant, Superadmin 403, sin borrado, logs sin PII. |
| Sistema (gated PostgreSQL) | `tests/funcional/sistema/test_notificaciones_postgres_016.py` | Instalación limpia 26/23/`016.1`, tabla en control/tenant, FKs/checks/índices, aislamiento multi-tenant, concurrencia de «marcar todas», sin unicidad global. |
| Regresión | Tests existentes de §7.3 | Aserciones absolutas 73/75 y versiones `026.1`. |

### 7.2 Frontend (`ng test`)

| Archivo | Qué cubre |
|---|---|
| `core/services/notificacion.service.spec.ts` | GET/PATCH, señales, 403→`oculta`, badge 0/99+, agrupación 250 ms/1 s, `alCambio`/`alResincronizar`/`alEstado`, contador real, paginación, error, `detener`. |
| `shared/components/campana-notificaciones/campana-notificaciones.component.spec.ts` | `showModal`, `Esc`/backdrop/foco, badge, lista, no leídas, marcar una/todas, cargar más, navegación, vacío/cargando/error, móvil, ARIA. |
| `app.component.spec.ts` | Campana presente para los tres roles, ausente para Superadmin y `/control`; una sola conexión; cabecera sin regresión. |
| `features/tickets/tickets.component.spec.ts` | Insignia con texto/clase/icono/`aria-label` para los cuatro valores; sin insignia con `None`; refresco. |
| `shared/utils/fecha-relativa.spec.ts` | Fecha relativa. |
| `features/tickets/services/ticket.service.spec.ts` | Fixtures con `accion_pendiente` (sin cambio de contrato). |
| `src/testing/funcional/README.md` | Índice de los nuevos specs. |

### 7.3 Aserciones absolutas y versiones a actualizar

- **Matriz 73 → 76 / OpenAPI 75 → 78:** `test_alta_solo_solicitante_007.py`,
  `test_ciclo_vida_autorizacion_014.py`, `test_contrato_024.py`, `test_filtros_inventario_018.py`,
  `test_detalle_producto_019.py`, `test_compras_endpoints_020.py`, `test_cobertura_021.py`,
  `test_permisos_endpoint_028.py`, `test_permisos_retiro_013.py`,
  `test_ciclo_vida_aprobacion_013.py`, `test_ciclo_vida_confirmacion_013.py`,
  `test_contrato_usuarios_suministros_012.py` y las de 024/025/013/012 que fijen el total.
- **Token `026.1` → `016.1`:** `test_instalacion_limpia_postgres.py`,
  `test_validacion_entradas_postgres_027.py`, `test_cobertura_postgres_021.py`,
  `test_catalogo_retiro_postgres_013.py`, `test_metricas_024.py` (`schema_version`).
- **Conteos 25/22 → 26/23:** `test_instalacion_limpia_postgres.py`, guardias de `01_`/`02_`,
  `database/README.md`.

> **Enmienda AC-27 (30/Nov/2026):** la matriz vigente pasa a **77** y OpenAPI a **79**; T16
> actualiza las aserciones 76/78 de esta lista. El resto de las rutas y versiones no cambia.

## 8. Trazabilidad AC → componente → tarea

| AC | Componente / evidencia | Tareas |
|---|---|---|
| AC-1 | `01_esquema.sql`, `02_datos_semilla.sql`, `config.py`, `database/README.md`; gated de instalación limpia | T1, T14 |
| AC-2 | Tabla, FKs, checks e índices; gated de esquema | T1, T14 |
| AC-3 | `GET /notificaciones/`, DTOs, paginación | T2, T3, T14 |
| AC-4 | `PATCH /notificaciones/{id}`, 404/422, idempotencia | T2, T3, T14 |
| AC-5 | `PATCH /notificaciones/leidas`, contador real posterior | T2, T3, T14 |
| AC-6 | `permisos.py`, `capacidades.py`, OpenAPI, aserciones 73/75 | T3, T13, T14 |
| AC-7 | Filtro por `usuario_id`, aislamiento tenant | T3, T14 |
| AC-8 | Inserción antes del `commit` en cada mutación | T2, T4, T7, T8, T9, T14 |
| AC-9 | Catálogo de §5 y textos derivados | T2, T4, T7, T8, T9 |
| AC-10 | Actor excluido, dedupe, fan-out, una fila por mutación | T2, T4, T7, T8, T9 |
| AC-11 | Persistencia con bus caído | T2, T4, T14 |
| AC-12 | `accion_pendiente` y su matriz | T10 |
| AC-13 | Insignia de la tarjeta | T11 |
| AC-14 | Campana, badge, capacidad, SSE | T5, T6, T12 |
| AC-15 | `<dialog>` `showModal`, foco, estados | T6, T12 |
| AC-16 | Dos pestañas y contador real | T5, T12 |
| AC-17 | Hub 028, `estado`/`degradado`/`oculta` | T5, T6, T12 |
| AC-18 | Aislamiento, logs, sin PII | T2, T3, T14 |
| AC-19 | Sin dependencias, suites y OpenAPI 78/76 | T13, T14, T15 |
| AC-20 | 4200 con tres roles y humo 8080 | T6, T12, T15 |
| AC-21 | `stack.md`, `AGENTS.md`, `roadmap.md`, `MEMORY.md`, README, deuda, evidencia | T15 |
| AC-22 | Retención: sin `DELETE`, paginación, DT | T2, T3, T15 |
| AC-23 | OC sin aviso de cobertura | T9 |
| AC-24 | Edición cruzada Admin↔dueño | T7 |
| AC-25 | Anulación/rechazo por estado | T8 |
| AC-26 | Devolución de stock que desbloquea | T8 |
| AC-27 | Contador de tickets accionables y badge en «Pedidos»; endpoint aditivo | T16, T17, T18, T15 |

## 9. Orden crítico, esfuerzo y calendario

### 9.1 Secuencia

1. **Corte vertical (T1–T6):** DDL/modelo → servicio → endpoints → alta → servicio frontend →
   campana/panel → verificación en 4200.
2. **Resto del catálogo (T7–T9):** edición/aprobación/retiro/confirmación/cambio de estado,
   anulación/rechazo, desbloqueos.
3. **Acción y tarjeta (T10–T11).**
4. **Cierre de frontend y contrato (T12–T13):** dos pestañas, accesibilidad, aserciones 73/75.
5. **Gated y cierre (T14–T15):** PostgreSQL/Redis, 8080, documentación, evidencia, DT.

### 9.2 Camino crítico

```text
T1 → T2 → T3 → T4 → T5 → T6 → T7 → T8 → T9 → T10 → T11 → T12 → T13 → T14 → T15
```

T1–T3 son el cuello: sin DDL, servicio y endpoints no hay nada que la campana pueda leer. T4 y T6
son el primer hito demostrable. T14 (gated) y T15 (8080/documentación) no se pueden adelantar.

### 9.3 Estimación y brecha de calendario

| Tarea | Jornadas |
|---|---|
| T1 DDL/modelo/semilla/versión | 1,0 |
| T2 Schemas + servicio (escritura/lectura) | 1,0 |
| T3 Endpoints + matriz + capacidad + OpenAPI | 1,0 |
| T4 Alta + corte backend | 0,5 |
| T5 Servicio frontend | 1,0 |
| T6 Campana + panel + shell + corte 4200 | 1,5 |
| T7 Ciclo de vida restante | 1,0 |
| T8 Anulación/rechazo/devolución | 1,0 |
| T9 Recepción/entrada manual/OC | 1,0 |
| T10 `accion_pendiente` | 1,0 |
| T11 Tarjeta | 0,5 |
| T12 Frontend completo (dos pestañas, a11y) | 1,0 |
| T13 Aserciones 73/75 y no regresión | 0,5 |
| T14 Gated y suites completas | 0,5 |
| T15 8080 + documentación + evidencia + cierre | 1,0 |
| **Total** | **13,5** |

> **Enmienda AC-27 (30/Nov/2026):** sumar T16–T18 (**1,5** jornadas), total **15,0**. T15 se ejecuta
> después de T18; el detalle está en §12.4.

Quedan **9 jornadas hábiles** (30/Nov–10/Dic) antes del Hito 2 del **11/Dic**. Con un solo
implementador y sin paralelismo, **el alcance completo no entra**: faltan ~4,5 jornadas del total
y ~3,5 incluso del camino crítico sin T12. Opciones, todas con decisión explícita del usuario:

- **A. Extender el Hito 2** al **17/Dic/2026** (4 jornadas más). Es la opción de menor riesgo y no
  toca la spec.
- **B. Paralelizar** un segundo implementador tras T3: uno en T7–T9 (backend de eventos) y otro en
  T5–T6/T11–T12 (frontend). Ahorra ~3 jornadas, pero exige coordinación de merges en
  `ticket_service.py` y `tickets.component.ts`.
- **C. Recortar alcance con una enmienda de spec** (requiere re-aprobación): diferir
  `pedido_cambio_estado`, la anulación/rechazo (AC-25), la devolución de stock que desbloquea
  (AC-26) y la reconciliación de dos pestañas (AC-16) ahorra ~2,5–3 jornadas. No se puede hacer
  sin reabrir la spec y volver a aprobar los AC afectados (incluido AC-9, que enumera esos tipos).

**Recomendación:** B si hay un segundo implementador disponible (mantiene el 11/Dic); si no, A
(extender al 17/Dic). En ambos casos, empezar T1 hoy y decidir el **4/Dic** con el corte vertical
verde. Si el corte vertical no está verde el 4/Dic, el Hito 2 no se alcanza con el alcance
completo.

## 10. Riesgos

| Riesgo | Impacto | Mitigación |
|---|---|---|
| **Calendario** (13,5 vs 9 jornadas) | Alto | §9.3: extender, paralelizar o enmienda; decidir el 4/Dic. |
| **DDL/reset** y guardias 26/23 | Alto | T1 con gated de instalación limpia; `down -v` + `up -d`; grep de conteos. |
| **Fan-out dentro de la transacción** | Medio | `flush()` + tests de rollback; si una FK/check falla, la mutación revierte (aceptado). |
| **Duplicados** | Medio | Dedupe por mutación; sin unicidad global; test de dos ediciones legítimas. |
| **Contador/concurrencia** | Medio | Contar después del commit (TD-13); gated con dos conexiones; dos pestañas. |
| **`inventario_service.py` y la 018** | Medio | La 018 (HEAD `4cd280b`) no toca `registrar_movimiento`; el cambio es local y con import diferido; revisar el diff antes de mergear. |
| **Ciclos de import** | Medio | Imports diferidos TD-11; correr `pytest` de colección tras T2/T9. |
| **Panel recortado por el shell** | Bajo | `showModal()` obligatorio; spec de `showModal` y foco; 8080. |
| **SSE caído** | Bajo | Persistencia + relectura al foco/`listo`; `degradado` informativo; no se bloquea. |
| **Rendimiento de la lista** | Bajo | `limite` 20, índices, una consulta por página + proceso en lote; sin N+1. |
| **Tests del shell con la campana** | Medio | `app.component.spec.ts` debe prever el `GET` de la campana o inyectar un doble; no dejar peticiones pendientes. |
| **Aserciones absolutas dispersas** | Medio | T13 con grep de 73/75 y `026.1`; no relajar tests, actualizar el número. |
| **Documentación desincronizada** | Medio | T15 con grep de 25/22/21/`026.1` y revisión de `AGENTS.md` §4/§7. |

## 11. Cierre

1. **Criterio de feature (AGENTS §8.5–§8.7):** `tasks.md` con todas las casillas, `spec.md` §14 con
   cada AC marcado y su evidencia, tests en verde y recorrido en los **dos** puertos.
2. **4200:** recorrido funcional con Administrador, Bodeguero y Solicitante: alta → campana del
   Admin; aprobación → Bodeguero; retiro → dueño; confirmación → Admin/Bodeguero; anulación y
   rechazo; desbloqueo por recepción, entrada manual y devolución; marcar una/todas; panel; color;
   dos pestañas. Es la evidencia principal e incluye escritura real contra la BD.
3. **8080:** `docker compose -f docker-compose.yml build frontend` + `up -d --force-recreate
   frontend`; humo de campana, panel, SSE y color. Verificar el hash real del bundle y que el
   contenedor no reutilice la imagen anterior.
4. **Backend:** `pytest` (SQLite), gated PostgreSQL (`POSTGRES_TEST_URL`) y gated Redis
   (`REDIS_TEST_URL`) en verde; `/openapi.json` **79/77** y matriz **77**.
5. **Frontend:** `ng test --watch=false --browsers=ChromeHeadless` y `ng build` limpios.
6. **Documentación:** `stack.md` (§1.3/§1.4 coherentes), `AGENTS.md` §4 (26/23, `016.1`) y §7
   (22 entidades), `database/README.md`, `roadmap.md` (`[x]` solo al cerrar), `MEMORY.md` (solo al
   cierre), `deuda-tecnica.md` (DT-20: retención sin job/borrado) y evidencia en
   `docs/spec/features/016-notificaciones-in-app/evidencia/README.md`.
7. **AC-27:** el badge de «Pedidos» y el `GET /tickets/acciones-pendientes` se verifican en 4200 y
   8080 con los tres roles; el reviewer valida **AC-1…AC-27**. T15 se ejecuta después de T18 y
   reconstruye 8080 otra vez.
8. **Grep de coherencia:** rutas citadas, 25/22, 21 entidades, `026.1`, 73/75 y cualquier afirmación
   sobre la campana o el badge que ya no exista.
9. **No se toca la 028** ni se reabre su contrato; la campana y el badge solo consumen su hub.

## 12. Enmienda AC-27 — contador de acciones en «Pedidos» (30/Nov/2026)

### 12.1 Backend

- **Schema aditivo:** `AccionesPendientesRespuesta {total: int}` en
  `backend/app/schemas/ticket_schema.py` (o en un schema adyacente de tickets). No se toca
  `TicketRespuesta`.
- **Servicio:** `ticket_service.contar_acciones_pendientes(db, identidad, capacidades)`:
  1. Resuelve la institución del actor una vez con `ambito_service.alcance_institucional`.
  2. Consulta los candidatos con `_acotar_consulta_tickets` y un filtro por rol/estado:
     Administrador `EnRevision`; Bodeguero `EnCurso` (la sede se filtra al calcular); Solicitante
     `Cerrado` con `usuario_id` propio.
  3. Llama una vez a `calcular_acciones_para_tickets` y cuenta los valores
     `aprobar`/`retirar`/`confirmar_entrega`; **excluye** `esperar_stock` y `None`.
  4. No consulta por ticket: el proceso se carga en lote; no N+1.
- **Endpoint:** `GET /api/v1/tickets/acciones-pendientes` en
  `backend/app/api/v1/endpoints/tickets.py`, **antes** de `/{ticket_id}`; `response_model`,
  `status_code=200`, `responses` 401/403, `requiere_operacion` y `requiere_capacidad("GET",
  "/api/v1/tickets/acciones-pendientes")`.
- **Gobierno:** una fila nueva en `MATRIZ_PERMISOS` (`Administrador`, `Bodeguero`, `Solicitante`;
  matriz **77**) y una asociación a `tickets` en `MAPA_OPERACION_CAPACIDAD`. Superadmin **403**;
  `tickets` apagada **403**. `/openapi.json` **79**.
- **Pruebas:** `backend/tests/funcional/integracion/test_acciones_pendientes_016.py` (nuevo):
  conteo por rol/estado/stock/sede/`kanban`/`tickets`; `esperar_stock` y `None` no cuentan;
  aislamiento por usuario/institución; 401/403/Superadmin; `{total}` sin ids; ruta estática antes
  de `/{ticket_id}`; conteo de consultas sin N+1; matriz 77/OpenAPI 79. Actualiza las aserciones
  76/78 de T13 (y las de los archivos de §7.3) a 77/79, incluido `len(previas) == 75` → 76 en
  `test_filtros_inventario_018.py`.

### 12.2 Frontend

- **`frontend/src/app/core/services/acciones-pendientes.service.ts`** (nuevo, root):
  - Señales `total`, `cargando`, `error`, `oculto`; `obtener()`, `iniciar()`, `detener()`.
  - `GET /tickets/acciones-pendientes`; 403 → `oculto = true` y `total = 0` sin error visible.
  - `TiempoRealService.alCambio(['pedidos', 'inventario'])` y `alResincronizar` con
    `crearRefrescoAgrupado` (250 ms/1 s); sin `EventSource`, sin segunda conexión, sin polling.
- **Shell:** en `app.component.html`, el ítem «Pedidos» recibe el badge cuando
  `puedeVerTickets(rol)`, la URL no es `/control` y `!oculto()`. `0` oculto, `99+` desde 100,
  `aria-label` con el número y `aria-live="polite"`. Con la barra expandida va tras el texto; con
  la barra colapsada se ancla al icono sin cambiar el layout. `AppComponent` inyecta
  `AccionesPendientesService`, llama `iniciar()` cuando la identidad está disponible y el rol es
  uno de los tres, y `detener()` en `ngOnDestroy`; el servicio no consulta para el Superadmin.
- **Pruebas:** `acciones-pendientes.service.spec.ts` (nuevo) y `app.component.spec.ts` (badge por
  rol, 0/99+, 403, SSE agrupado, sin segunda conexión, barra colapsada). `src/testing/funcional/
  README.md` se actualiza.
- **Independencia:** no se modifica `NotificacionService`; el badge y la campana comparten el hub
  y el agrupador, pero cada uno tiene su `GET` y su estado.

### 12.3 Impacto en T13/T15 y contrato

- **T13 (histórica):** dejó la matriz **76** y el OpenAPI **78/76**. La enmienda los supera:
  T16 actualiza las aserciones a **77** y **79/77**; T13 no se reescribe, se referencia como estado
  previo.
- **T15 (final):** se ejecuta **después de T18**, reconstruye 8080 otra vez, verifica el badge y
  cierra `AC-1…AC-27`. No se marca `[x]` hasta que T15 y `@reviewer` estén completos.
- **Conteos:** matriz **77**, OpenAPI **79** (77 v1 + `/` + `/health`). `016.1`, 26/23 y 22
  entidades no cambian. No hay DDL, modelo, semilla ni dependencias nuevas.

### 12.4 Calendario

| Tarea nueva | Jornadas |
|---|---|
| T16 Backend count + matriz/OpenAPI + tests | 0,5 |
| T17 Frontend servicio + badge + tests | 0,5 |
| T18 Evidencia + 8080 + preparación reviewer | 0,5 |
| **Total enmienda** | **1,5** |

La estimación base era **13,5** jornadas; con la enmienda pasa a **15,0**. T15 se ejecuta después
de T18. La brecha con las 9 jornadas hábiles hasta el 11/Dic sigue siendo la del §9.3; la enmienda
no cambia las opciones A/B/C ni la decisión del 4/Dic.

### 12.5 Riesgos de la enmienda

| Riesgo | Mitigación |
|---|---|
| El badge cuenta avisos o `esperar_stock` | Endpoint que reutiliza `accion_pendiente` y filtra solo `aprobar`/`retirar`/`confirmar_entrega`; tests por rol/estado. |
| N+1 en el conteo | Una consulta de candidatos + `calcular_acciones_para_tickets` en lote; test de número de consultas. |
| Segunda conexión o GET por frame | `AccionesPendientesService` usa el hub y el agrupador de la 028; inspección de red en AC-27. |
| Badge desborda el nav colapsado | Badge inline/anclado al icono; `app.component.spec` y 4200/8080. |
| 403 de `tickets` tratado como error | `oculto = true`, sin badge ni alerta; test dedicado. |
| Aserciones 76/78 quedan obsoletas | T16 las actualiza a 77/79 con grep; T15 las verifica. |

### 12.6 Trazabilidad y tareas

| AC | Componente | Tareas |
|---|---|---|
| AC-27 | `GET /tickets/acciones-pendientes`, `contar_acciones_pendientes`, matriz 77/OpenAPI 79 | T16 |
| AC-27 | `AccionesPendientesService`, badge del nav, `app.component` | T17 |
| AC-27 | evidencia, 8080 y preparación de `@reviewer` | T18 |
| AC-27 | cierre final, documentación y validación AC-1…AC-27 | T15 (después de T18) |
