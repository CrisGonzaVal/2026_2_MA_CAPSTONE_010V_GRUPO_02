# database/

Dos scripts, en este orden alfabético y funcional. Son los **únicos** scripts de
instalación vigentes: no hay migraciones ni cadena incremental.

| Script | Qué hace |
|---|---|
| `01_esquema.sql` | Crea `control` (26 tablas) y un esquema `tenant_<slug>_<hash>` por institución (23 tablas de negocio cada uno). Siembra la topología: las 4 instituciones de QA (las capacidades funcionales las llena `02_`). |
| `02_datos_semilla.sql` | Llena la semilla QA, la reparte a los tenants, replica catálogos, consolida `stock_sede`, puebla el mapa `correo -> esquema`, fija la versión `016.1` y deja `control` como contexto global. Corre en una transacción con guardia fail-closed. |

Estructura de la Feature 014: `producto.activo` y `categoria.activo` (booleanas,
`NOT NULL DEFAULT TRUE`) y las dos tablas de historial de transición del catálogo
—`historial_transicion_producto` e `historial_transicion_categoria`, entidades de
dominio 16.ª y 17.ª—, creadas tanto en `control` como en la plantilla tenant. La
semilla siembra todo el catálogo activo y **no** inventa transiciones: los dos
historiales quedan vacíos.

Estructura de la Feature 020: cuatro tablas nuevas —`proveedor`,
`orden_compra`, `detalle_orden_compra` y `factura_compra`— creadas en `control` y
en la plantilla tenant. `proveedor` es el **catálogo global compartido**: en
`control` tiene identity y datos; en cada tenant se replica con el **mismo**
`proveedor_id` como PK simple. Las otras tres tablas existen en `control` por
paridad de DDL pero quedan vacías (las compras son datos de negocio por tenant).
La semilla siembra **3 proveedores** en `control` y los replica en los cuatro
tenants; no siembra órdenes ni facturas. Además se agrega la séptima capacidad
`compras`, así que `funcion_institucion` tiene **28 filas** (4 × 7).

Estructura de la Feature 021: una tabla nueva, `orden_compra_ticket`, creada en
`control` y en la plantilla tenant. Guarda el plan congelado de cobertura con
una fila por `(OC, pedido, producto)`; la semilla la deja vacía. No es una
entidad de dominio: la 22.ª entidad es `Notificacion` (Feature 016).
`historial_transicion_ticket` gana la columna nullable `orden_compra_id` con FK
a `orden_compra`, que solo se llena en la fila `EnCurso → EnCurso` del
desbloqueo por recepción. La versión subió a `021.1` en su momento.

Estructura de la Feature 016: una tabla nueva, `notificacion`, creada en
`control` y en la plantilla tenant. Es el aviso personal y persistente de los
cambios de pedido que involucran a cada usuario: una fila por destinatario y
mutación, con el tipo del evento, el ticket, el actor, el motivo de
anulación/rechazo y el estado de lectura. Es la **22.ª entidad de dominio**; la
semilla la deja **vacía** en ambos esquemas (sin backfill ni avisos de ejemplo).
La versión sube a `016.1`.

Retiro de la enmienda de la Feature 012 (27/Nov/2026): la tabla puente
`departamento_encargado` se eliminó de `control` y de la plantilla tenant, con
sus filas, secuencia e índices. Con la Feature 016 el DDL queda en **26 tablas
en `control`** y **23 por tenant**, el modelo canónico en **22 entidades de
dominio** (incluye `Notificacion`) y el token en **`016.1`**. No hay migración:
el volumen se recrea.

El prefijo numérico es funcional: `docker-compose.yml` monta esta carpeta en
`/docker-entrypoint-initdb.d` y PostgreSQL ejecuta los `.sql` en orden
alfabético, con `ON_ERROR_STOP=1`, **solo al crear el volumen**.

## Reset

No hay migraciones ni semilla reejecutable: la guardia de `02_` aborta si la
base ya tiene filas de negocio. El reset es **recrear el volumen**, no ejecutar
scripts sobre la base existente. Para volver a una base limpia (el entorno es de
QA, sin datos reales):

```bash
docker compose -f docker-compose.yml down -v
docker compose -f docker-compose.yml up -d
```

En Windows: `reset-db.cmd` o `reset-db.ps1` desde la raíz del proyecto.

Un cambio de esquema o de semilla se resuelve actualizando `01_`/`02_` y
recreando el volumen; no se crean scripts nuevos ni carpetas de migración.

## Agregar una institución a la topología

1. Agrega la fila en la sección `TOPOLOGIA DE TENANTS` de `01_esquema.sql`
   (inserta en `control.institucion`).
2. Agrega sus datos en `02_datos_semilla.sql` (sedes, departamentos, usuarios,
   catálogo, stock, tickets).
3. Recrea el volumen.

Los esquemas tenant se derivan de esa lista con la misma regla que
`app/services/tenant_service.nombre_esquema_para_institucion`; no hay nombres de
esquema hardcodeados.

## Verificación rápida tras un reset

```sql
SELECT count(*) FROM control.institucion;              -- 4
SELECT count(*) FROM control.mapa_usuario_esquema;     -- 17 (16 usuarios + Superadmin)
SELECT count(*) FROM control.funcion_institucion;      -- 28 (4 × 7)
SELECT version FROM control.version_esquema;           -- 016.1
SELECT count(*) FROM control.historial_transicion_producto;   -- 0
SELECT count(*) FROM control.historial_transicion_categoria;  -- 0
SELECT count(*) FROM control.proveedor;                -- 3 (catálogo global)
SELECT count(*) FROM control.orden_compra;             -- 0
SELECT count(*) FROM control.detalle_orden_compra;     -- 0
SELECT count(*) FROM control.factura_compra;           -- 0
SELECT count(*) FROM control.orden_compra_ticket;      -- 0
SELECT count(*) FROM control.notificacion;             -- 0 (sin backfill)
SELECT count(*) FROM information_schema.columns
WHERE table_schema = 'control' AND table_name = 'historial_transicion_ticket'
  AND column_name = 'orden_compra_id';                 -- 1
SELECT table_schema, count(*) FROM information_schema.tables
WHERE table_schema = 'control' AND table_type = 'BASE TABLE'
GROUP BY table_schema;                                 -- control: 26
SELECT table_schema, count(*) FROM information_schema.tables
WHERE table_schema LIKE 'tenant_%' AND table_type = 'BASE TABLE'
GROUP BY table_schema;                                 -- 23 por tenant
```

Cada tenant debe declarar la versión `016.1` en su `version_esquema`: el routing
exige igualdad exacta con `VERSION_ESQUEMA_OBJETIVO` (`backend/app/core/config.py`)
y una versión menor no se enruta.
