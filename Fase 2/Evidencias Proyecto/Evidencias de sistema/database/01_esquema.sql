-- =====================================================
-- COMPUSTOCK ERP - ESQUEMA COMPLETO (instalacion limpia)
-- Base de datos: apt_erp
-- PostgreSQL 16
-- =====================================================
--
-- PROPOSITO
--   Crear TODA la estructura de una instalacion limpia:
--     * el esquema global `control` (26 tablas);
--     * un esquema `tenant_<slug>_<hash>` por institucion, con las 23 tablas
--       de negocio replicadas.
--   Los datos de negocio los siembra `02_datos_semilla.sql`, que corre despues.
--
-- ORDEN DE EJECUCION (no lo cambies sin leer esto)
--   PostgreSQL ejecuta los .sql de esta carpeta solo al crear el volumen, en
--   orden alfabetico y con ON_ERROR_STOP=1. `01_` va antes que `02_`; si se
--   invierte, la semilla no encuentra las tablas y el arranque aborta.
--
-- TOPOLOGIA DE TENANTS
--   La lista de instituciones que define los esquemas tenant vive en la seccion
--   "TOPOLOGIA DE TENANTS" de este archivo (4 filas en `control.institucion`).
--   Es la unica data que contiene este script: sin esa lista no se pueden crear
--   los esquemas. Si agregas una institucion, agregala aqui y siembra sus datos
--   en `02_datos_semilla.sql`.
--
-- MODELO
--   Es el modelo canonico de 22 entidades de dominio (institucion, sede,
--   departamento, rol, usuario, categoria, producto, stock_sede,
--   movimiento_inventario, prioridad, estado_ticket, ticket, detalle_ticket,
--   historial_transicion_ticket, historial_transicion_producto,
--   historial_transicion_categoria, proveedor, orden_compra,
--   detalle_orden_compra, factura_compra, orden_compra_ticket, notificacion),
--   mas las tablas de control (`funcion_institucion`, `mapa_usuario_esquema`,
--   `registro_motivo_constancia`, `version_esquema`). La enmienda 27/Nov/2026 de
--   la 012 retiro la tabla puente auxiliar del modelo organizacional. Las
--   justificaciones de las Features 008/010/011/012/013/014/017/020/021/026/016
--   viven en docs/spec/stack.md; aqui solo esta el DDL vigente.
--
-- VERSION OBJETIVO DEL DDL
--   016.1 (`VERSION_ESQUEMA_OBJETIVO` en backend/app/core/config.py).
-- =====================================================

-- =====================================================
-- 0. ESQUEMA DE CONTROL (Feature 010)
-- =====================================================
-- Las tablas canonicas viven en el esquema `control` (justificacion
-- aprobada en docs/spec/stack.md seccion "Multi-tenant por esquemas PostgreSQL:
-- control y tenants"). Para que toda referencia SIN prefijo resuelva al esquema
-- de control y no a `public`, este script fija el `search_path` por defecto de
-- la base en `control, public`:
--   * la semilla (`02_`) y la sesion de control de la aplicacion usan nombres
--     sin prefijo y por tanto resuelven a `control`;
--   * `public` queda como ultimo recurso.
-- Los `REFERENCES` internos de cada tabla (todos locales al mismo esquema) se
-- resuelven dentro de `control` gracias a ese `search_path`.

CREATE SCHEMA IF NOT EXISTS control;

DO $search_path$
BEGIN
    EXECUTE format(
        'ALTER DATABASE %I SET search_path TO control, public',
        current_database()
    );
END;
$search_path$;

SET search_path TO control, public;

-- =====================================================
-- 1. INSTITUCION
-- =====================================================

-- Feature 012: `activo` es el estado de ciclo de vida del registro institucional
-- canonico (suspender/reactivar sin borrado). Vive SOLO en control; el espejo
-- tenant `institucion` lo materializa el constructor/`control_service` con dos
-- columnas (`institucion_id`, `nombre`), sin `activo`. Justificacion aprobada en
-- docs/spec/stack.md, seccion "Gestion del ciclo de vida institucional y capacidades
-- funcionales (Feature 012)".
CREATE TABLE control.institucion (
    institucion_id VARCHAR(20) PRIMARY KEY,
    nombre VARCHAR(150) NOT NULL,
    rut VARCHAR(20),
    direccion VARCHAR(200),
    activo BOOLEAN NOT NULL DEFAULT TRUE
);

-- =====================================================
-- 1a. FUNCION_INSTITUCION  (Feature 012, auxiliar)
-- =====================================================
-- Estructura auxiliar SOLO de control: una fila por pareja
-- `(institucion_id, funcion)` con estado `habilitada` explicito. No es entidad de
-- dominio ni catalogo configurable: el conjunto de funciones es una lista cerrada
-- del codigo (`catalogo`, `inventario`, `tickets`, `kanban`, `dashboard`,
-- `gestion_organizacional`, `compras`). FK **local** a `institucion` del mismo
-- esquema. Nunca se copia a un tenant.

CREATE TABLE control.funcion_institucion (
    institucion_id VARCHAR(20) NOT NULL,
    funcion VARCHAR(50) NOT NULL,
    habilitada BOOLEAN NOT NULL,

    CONSTRAINT funcion_institucion_pk
        PRIMARY KEY (institucion_id, funcion),

    CONSTRAINT funcion_institucion_institucion_fk
        FOREIGN KEY (institucion_id)
        REFERENCES institucion(institucion_id),

    CONSTRAINT funcion_institucion_funcion_ck
        CHECK (funcion IN ('catalogo', 'inventario', 'tickets', 'kanban', 'dashboard', 'gestion_organizacional', 'compras'))
);

-- =====================================================
-- 1b. SEDE  (Feature 011)
-- =====================================================
-- Entidad de dominio nueva. Cada sede pertenece a exactamente una institucion
-- (`institucion_id` NOT NULL) y expone la clave compuesta
-- `(institucion_id, sede_id)`, destino de la FK compuesta de `stock_sede`.
-- Se crea aqui, antes de `departamento`, porque `departamento.sede_id` la
-- referencia. La direccion es el dato organizacional propio de la sede (la
-- antigua `inventario.ubicacion` desaparecio con esa tabla en la Feature 026).

CREATE TABLE control.sede (
    sede_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    nombre VARCHAR(100) NOT NULL,
    direccion VARCHAR(200),
    institucion_id VARCHAR(20) NOT NULL,
    -- Feature 012 (AC-6/AC-11): estado logico de la sede. Desactivar no borra ni
    -- pierde historial; una base migrada parte con todas las sedes activas.
    activo BOOLEAN NOT NULL DEFAULT TRUE,

    CONSTRAINT sede_institucion_fk
        FOREIGN KEY (institucion_id)
        REFERENCES institucion(institucion_id),

    -- Destino de la FK compuesta stock_sede -> sede (Feature 011, AC-2).
    CONSTRAINT sede_institucion_uk
        UNIQUE (institucion_id, sede_id)
);

-- =====================================================
-- 2. DEPARTAMENTO
-- =====================================================

CREATE TABLE control.departamento (
    departamento_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    nombre_dep VARCHAR(100) NOT NULL,
    descripcion VARCHAR(200),
    institucion_id VARCHAR(20) NOT NULL,
    -- Feature 011 (D-5): sede del departamento. Nullable a proposito: la
    -- obligatoriedad es operativa (sin sede se rechazan las operaciones
    -- dependientes), de modo que una base migrada puede partir sin asignaciones.
    sede_id INTEGER,
    -- Feature 012 (AC-11): estado logico del departamento. Desactivar no borra ni
    -- pierde historial; una base migrada parte con todos los departamentos activos.
    activo BOOLEAN NOT NULL DEFAULT TRUE,

    CONSTRAINT departamento_institucion_fk
        FOREIGN KEY (institucion_id)
        REFERENCES institucion(institucion_id),

    CONSTRAINT departamento_sede_fk
        FOREIGN KEY (sede_id)
        REFERENCES sede(sede_id),

    -- Destino de la FK compuesta `stock_sede -> sede` y de la antigua
    -- `inventario -> departamento` (Feature 008), retirada en la 026.
    CONSTRAINT departamento_institucion_uk
        UNIQUE (institucion_id, departamento_id)
);

-- =====================================================
-- 3. ROL
-- =====================================================

CREATE TABLE control.rol (
    rol_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    nombre_rol VARCHAR(50) NOT NULL,
    descripcion VARCHAR(150)
);

-- =====================================================
-- 4. USUARIO
-- =====================================================

CREATE TABLE control.usuario (
    usuario_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    nombre VARCHAR(100) NOT NULL,
    apellido VARCHAR(100) NOT NULL,
    correo VARCHAR(150) NOT NULL UNIQUE,
    departamento_id INTEGER NOT NULL,
    rol_id INTEGER NOT NULL,
    -- Feature 011 (D-5/D-7): sede asignada al Bodeguero. Nullable: la
    -- obligatoriedad es operativa y un usuario que no es Bodeguero no la necesita.
    sede_id INTEGER,

    CONSTRAINT usuario_departamento_fk
        FOREIGN KEY (departamento_id)
        REFERENCES departamento(departamento_id),

    CONSTRAINT usuario_rol_fk
        FOREIGN KEY (rol_id)
        REFERENCES rol(rol_id),

    CONSTRAINT usuario_sede_fk
        FOREIGN KEY (sede_id)
        REFERENCES sede(sede_id),

    -- Feature 026 (K-01): todo correo se guarda canonico (minusculas y sin
    -- espacios exteriores). `security.normalizar_correo` ya lo hace; el check
    -- cierra la puerta a escrituras directas.
    CONSTRAINT usuario_correo_canonico_ck
        CHECK (correo = lower(trim(correo)) AND length(correo) > 0)
);

-- =====================================================
-- 5. CATEGORIA
-- =====================================================

CREATE TABLE control.categoria (
    categoria_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    nombre_cat VARCHAR(100) NOT NULL,
    descripcion_cat VARCHAR(200),
    -- Feature 008 (D-1): cada categoria pertenece a una sola institucion.
    institucion_id VARCHAR(20) NOT NULL,
    -- Feature 014 (D-3): estado de ciclo de vida reversible. Nace activa; no se
    -- borra fisicamente ni se alteran sus referencias al desactivarla.
    activo BOOLEAN NOT NULL DEFAULT TRUE,

    CONSTRAINT categoria_institucion_fk
        FOREIGN KEY (institucion_id)
        REFERENCES institucion(institucion_id),

    -- Destino de la FK compuesta producto -> categoria (Feature 008, AC-2).
    CONSTRAINT categoria_institucion_uk
        UNIQUE (institucion_id, categoria_id)
);

-- =====================================================
-- 6. PRODUCTO
-- =====================================================

CREATE TABLE control.producto (
    producto_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    nombre VARCHAR(150) NOT NULL,
    descripcion VARCHAR(250),
    unidad_medida VARCHAR(30),
    stock_minimo INTEGER NOT NULL DEFAULT 0,
    categoria_id INTEGER NOT NULL,
    -- Feature 008 (D-1): cada producto pertenece a una sola institucion.
    institucion_id VARCHAR(20) NOT NULL,
    -- Feature 014 (D-3): estado de ciclo de vida reversible. Solo puede pasar a
    -- inactivo con saldo cero en `stock_sede` (regla del servicio, AC-6).
    activo BOOLEAN NOT NULL DEFAULT TRUE,

    CONSTRAINT producto_institucion_fk
        FOREIGN KEY (institucion_id)
        REFERENCES institucion(institucion_id),

    -- Sustituye a la FK simple producto.categoria_id -> categoria: exige que la
    -- categoria sea de la misma institucion (Feature 008, AC-2).
    CONSTRAINT producto_categoria_institucion_fk
        FOREIGN KEY (institucion_id, categoria_id)
        REFERENCES categoria(institucion_id, categoria_id),

    -- Destino de las FK compuestas stock_sede -> producto y
    -- detalle_ticket -> producto (Feature 008, AC-2, AC-4).
    CONSTRAINT producto_institucion_uk
        UNIQUE (institucion_id, producto_id),

    CONSTRAINT producto_stock_minimo_ck
        CHECK (stock_minimo >= 0)
);

-- =====================================================
-- 7. STOCK_SEDE  (Feature 011; unica fuente de saldo desde la 026)
-- =====================================================
-- El saldo operativo vigente es por `(sede, producto)`. Las FKs compuestas
-- obligan a que la sede y el producto sean de la misma institucion. La Feature
-- 026 retiro `inventario`: ya no hay saldo departamental ni registro legado.

CREATE TABLE control.stock_sede (
    stock_sede_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    stock_actual INTEGER NOT NULL DEFAULT 0,
    sede_id INTEGER NOT NULL,
    producto_id INTEGER NOT NULL,
    institucion_id VARCHAR(20) NOT NULL,

    CONSTRAINT stock_sede_institucion_fk
        FOREIGN KEY (institucion_id)
        REFERENCES institucion(institucion_id),

    CONSTRAINT stock_sede_sede_institucion_fk
        FOREIGN KEY (institucion_id, sede_id)
        REFERENCES sede(institucion_id, sede_id),

    CONSTRAINT stock_sede_producto_institucion_fk
        FOREIGN KEY (institucion_id, producto_id)
        REFERENCES producto(institucion_id, producto_id),

    CONSTRAINT stock_sede_stock_ck
        CHECK (stock_actual >= 0),

    CONSTRAINT stock_sede_sede_producto_uk
        UNIQUE (sede_id, producto_id)
);

-- =====================================================
-- 8. MOVIMIENTO_INVENTARIO
-- =====================================================

CREATE TABLE control.movimiento_inventario (
    movimiento_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tipo_movimiento VARCHAR(20) NOT NULL,
    cantidad INTEGER NOT NULL,
    fecha_movimiento TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    observacion VARCHAR(250),
    -- Feature 026 (D-5): `stock_sede` es el unico destino. El legado
    -- `inventario_id` desaparecio con la tabla `inventario`.
    stock_sede_id INTEGER NOT NULL,

    CONSTRAINT movimiento_stock_sede_fk
        FOREIGN KEY (stock_sede_id)
        REFERENCES stock_sede(stock_sede_id),

    CONSTRAINT movimiento_cantidad_ck
        CHECK (cantidad > 0),

    CONSTRAINT movimiento_tipo_ck
        CHECK (tipo_movimiento IN ('ENTRADA', 'SALIDA'))
);

-- =====================================================
-- 9. PRIORIDAD
-- =====================================================

CREATE TABLE control.prioridad (
    prioridad_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    nombre VARCHAR(30) NOT NULL,
    descripcion VARCHAR(100)
);

-- =====================================================
-- 10. ESTADO_TICKET
-- =====================================================

CREATE TABLE control.estado_ticket (
    estado_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    nombre VARCHAR(30) NOT NULL,
    descripcion VARCHAR(100)
);

-- =====================================================
-- 11. TICKET
-- =====================================================

CREATE TABLE control.ticket (
    ticket_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    usuario_id INTEGER NOT NULL,
    prioridad_id INTEGER NOT NULL,
    estado_id INTEGER NOT NULL,
    asunto VARCHAR(150) NOT NULL,
    descripcion VARCHAR(500),
    fecha_creacion TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    fecha_cierre TIMESTAMP,
    -- Feature 008: derivada del solicitante (usuario -> departamento -> institucion);
    -- la puebla el servicio.
    institucion_id VARCHAR(20) NOT NULL,
    -- Feature 011 (D-5/AC-9): instantanea de la sede del departamento al crearse
    -- el ticket. El despacho usa esta sede aunque el departamento se reasigne
    -- despues; los tickets legados quedan nulos hasta que la migracion los asigne.
    sede_id INTEGER,

    CONSTRAINT ticket_institucion_fk
        FOREIGN KEY (institucion_id)
        REFERENCES institucion(institucion_id),

    CONSTRAINT ticket_sede_fk
        FOREIGN KEY (sede_id)
        REFERENCES sede(sede_id),

    CONSTRAINT ticket_usuario_fk
        FOREIGN KEY (usuario_id)
        REFERENCES usuario(usuario_id),

    CONSTRAINT ticket_prioridad_fk
        FOREIGN KEY (prioridad_id)
        REFERENCES prioridad(prioridad_id),

    CONSTRAINT ticket_estado_fk
        FOREIGN KEY (estado_id)
        REFERENCES estado_ticket(estado_id),

    -- Destino de la FK compuesta detalle_ticket -> ticket (Feature 008, AC-4).
    CONSTRAINT ticket_institucion_uk
        UNIQUE (institucion_id, ticket_id)
);

-- =====================================================
-- 12. DETALLE_TICKET
-- =====================================================

CREATE TABLE control.detalle_ticket (
    detalle_ticket_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ticket_id INTEGER NOT NULL,
    producto_id INTEGER NOT NULL,
    cantidad_solicitada INTEGER NOT NULL,
    cantidad_entregada INTEGER NOT NULL DEFAULT 0,
    -- Feature 008: derivada del ticket; la puebla el servicio.
    institucion_id VARCHAR(20) NOT NULL,

    CONSTRAINT detalle_ticket_institucion_fk
        FOREIGN KEY (institucion_id)
        REFERENCES institucion(institucion_id),

    -- El detalle queda anclado a la institucion de su ticket y obligado a un
    -- producto de esa misma institucion (Feature 008, AC-4). Sustituyen a las FK
    -- simples previas.
    CONSTRAINT detalle_ticket_ticket_institucion_fk
        FOREIGN KEY (institucion_id, ticket_id)
        REFERENCES ticket(institucion_id, ticket_id),

    CONSTRAINT detalle_ticket_producto_institucion_fk
        FOREIGN KEY (institucion_id, producto_id)
        REFERENCES producto(institucion_id, producto_id),

    CONSTRAINT detalle_cantidad_solicitada_ck
        CHECK (cantidad_solicitada > 0),

    CONSTRAINT detalle_cantidad_entregada_ck
        CHECK (cantidad_entregada >= 0),

    -- Feature 026 (K-03): el despacho nunca entrega mas de lo solicitado.
    CONSTRAINT detalle_cantidad_entregada_tope_ck
        CHECK (cantidad_entregada <= cantidad_solicitada)
);

-- =====================================================
-- 12b. HISTORIAL_TRANSICION_TICKET  (Feature 013)
-- =====================================================
-- Una fila por transicion del ciclo de vida del ticket (spec D-10, AC-9):
-- creacion (estado_origen_id nulo), cambio de estado de la 004, despacho de la
-- 005 y anulacion/rechazo de la 013. Es inmutable y de solo lectura por API: no
-- hay operacion de creacion/edicion/borrado fuera de las transiciones mismas, y
-- cada fila se escribe en la MISMA transaccion que el cambio que representa
-- (constitucion.md, seccion 3). Tabla de negocio por esquema tenant; aqui se crea en
-- `control` por paridad estructural del DDL canonico (el constructor de
-- tenants y la migracion `013.1` la replican a cada tenant). Sin columna
-- `institucion_id`: su aislamiento es el de su esquema, con la misma defensa
-- que `movimiento_inventario` (anclada por su ticket, que ya porta la
-- institucion). Justificacion aprobada en docs/spec/stack.md, seccion "Ciclo de vida
-- del ticket: estado `Anulado` e historial de transiciones (Feature 013)".

CREATE TABLE control.historial_transicion_ticket (
    historial_transicion_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ticket_id INTEGER NOT NULL,
    -- Nulo SOLO en la fila de creacion del ticket (Feature 013, AC-9).
    estado_origen_id INTEGER,
    estado_destino_id INTEGER NOT NULL,
    -- Actor autenticado de la transicion.
    usuario_id INTEGER NOT NULL,
    fecha_transicion TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    -- Escala de `ticket.descripcion`. Nullable: la anulacion y el rechazo lo
    -- exigen no vacio, pero esa validacion vive en el servicio, no en el DDL.
    motivo VARCHAR(500),
    -- Feature 021: enlace de auditoria de la recepcion de compras. Nulo en todas
    -- las transiciones salvo en la fila `EnCurso -> EnCurso` que desbloquea un
    -- pedido cubierto por una OC. La FK se agrega con ALTER TABLE despues de
    -- crear `orden_compra`, porque esta tabla se crea antes en el DDL.
    orden_compra_id INTEGER,

    CONSTRAINT historial_transicion_ticket_ticket_fk
        FOREIGN KEY (ticket_id)
        REFERENCES ticket(ticket_id),

    CONSTRAINT historial_transicion_ticket_estado_origen_fk
        FOREIGN KEY (estado_origen_id)
        REFERENCES estado_ticket(estado_id),

    CONSTRAINT historial_transicion_ticket_estado_destino_fk
        FOREIGN KEY (estado_destino_id)
        REFERENCES estado_ticket(estado_id),

    CONSTRAINT historial_transicion_ticket_usuario_fk
        FOREIGN KEY (usuario_id)
        REFERENCES usuario(usuario_id)
);

-- =====================================================
-- 12c. HISTORIAL_TRANSICION_PRODUCTO  (Feature 014)
-- =====================================================
-- Una fila por cambio REAL de vigencia de un producto (spec D-8, AC-7): estado
-- anterior/nuevo, actor, instante y motivo libre obligatorio de hasta 500
-- caracteres. Es la 16.ª entidad de dominio (stack.md §2, apartado 014). Se
-- escribe en la MISMA transaccion que el cambio de estado; la repeticion
-- idempotente no genera fila (AC-8). Inmutable y de solo lectura por API. Tabla
-- de negocio por esquema tenant; aqui se crea en `control` por paridad
-- estructural del DDL canonico, igual que `historial_transicion_ticket`. Sin
-- `institucion_id`: su aislamiento es el de su esquema.

CREATE TABLE control.historial_transicion_producto (
    historial_producto_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    producto_id INTEGER NOT NULL,
    -- Actor autenticado de la transicion.
    usuario_id INTEGER NOT NULL,
    fecha_transicion TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    -- Estado de vigencia antes y despues del cambio (AC-7).
    activo_origen BOOLEAN NOT NULL,
    activo_destino BOOLEAN NOT NULL,
    -- Motivo libre obligatorio (spec D-8). El servicio valida contenido y
    -- longitud (500) para respetar el orden de errores (AC-3).
    motivo VARCHAR(500) NOT NULL,

    CONSTRAINT historial_transicion_producto_producto_fk
        FOREIGN KEY (producto_id)
        REFERENCES producto(producto_id),

    CONSTRAINT historial_transicion_producto_usuario_fk
        FOREIGN KEY (usuario_id)
        REFERENCES usuario(usuario_id)
);

-- =====================================================
-- 12d. HISTORIAL_TRANSICION_CATEGORIA  (Feature 014)
-- =====================================================
-- Tabla hermana de `historial_transicion_producto`, con FK real a `categoria`.
-- Es la 17.ª entidad de dominio y comparte reglas de inmutabilidad, atomicidad
-- y paridad control/tenant.

CREATE TABLE control.historial_transicion_categoria (
    historial_categoria_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    categoria_id INTEGER NOT NULL,
    -- Actor autenticado de la transicion.
    usuario_id INTEGER NOT NULL,
    fecha_transicion TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    -- Estado de vigencia antes y despues del cambio (AC-7).
    activo_origen BOOLEAN NOT NULL,
    activo_destino BOOLEAN NOT NULL,
    -- Motivo libre obligatorio (spec D-8).
    motivo VARCHAR(500) NOT NULL,

    CONSTRAINT historial_transicion_categoria_categoria_fk
        FOREIGN KEY (categoria_id)
        REFERENCES categoria(categoria_id),

    CONSTRAINT historial_transicion_categoria_usuario_fk
        FOREIGN KEY (usuario_id)
        REFERENCES usuario(usuario_id)
);

-- =====================================================
-- FEATURE 010: CONTEXTO DE CONTROL Y VERSIONADO POR TENANT
-- =====================================================
--
-- Esta seccion es **aditiva** respecto del DDL de las doce tablas definido
-- arriba (que ahora se crea en el esquema `control`, ver seccion 0). Agrega las
-- estructuras auxiliares del esquema global de control y la tabla de version que
-- cada esquema tenant materializa. Justificacion aprobada en docs/spec/stack.md
-- seccion "Multi-tenant por esquemas PostgreSQL: control y tenants (Feature 010)".
--
-- o `mapa_usuario_esquema` vive en el esquema de control y traduce el correo
--   primario verificado a un esquema tenant (no es una de las doce entidades
--   3NF). `institucion_id` mantiene una FK **local** al registro de
--   `institucion` del mismo esquema (control); nunca hay FK cross-schema.
-- o `version_esquema` es la marca de version del DDL por esquema: exactamente
--   una fila vigente. En la instalacion limpia se materializa en `control` (el
--   esquema canonico de este script); cada tenant tiene la suya, creada por el
--   aprovisionamiento y por la migracion.

CREATE TABLE control.mapa_usuario_esquema (
    -- Correo primario verificado; clave de la identidad local: un correo no
    -- puede apuntar a mas de un esquema.
    correo VARCHAR(150) PRIMARY KEY,
    -- Registro de institucion del mismo esquema (control). FK local, sin
    -- cross-schema.
    institucion_id VARCHAR(20) NOT NULL,
    -- Nombre PostgreSQL del esquema tenant, generado/validado en servidor.
    nombre_esquema VARCHAR(63) NOT NULL,
    -- Solo las asociaciones activas resuelven solicitudes.
    activo BOOLEAN NOT NULL DEFAULT TRUE,
    -- Feature 017: proyeccion persistida del ciclo de invitacion. NULL en
    -- registros legados; la API los publica como `no disponible`, nunca como
    -- `aceptada`. `expirada` se deriva de `invitacion_expira_en`.
    estado_invitacion VARCHAR(20),
    -- Identificador Clerk de la invitacion (localizable/revocable). Nunca URL.
    invitacion_id VARCHAR(100),
    -- Instante de expiracion entregado por Clerk.
    invitacion_expira_en TIMESTAMP,
    -- Instante de aceptacion confirmado en el primer login verificado.
    invitacion_aceptada_en TIMESTAMP,

    CONSTRAINT mapa_usuario_esquema_institucion_fk
        FOREIGN KEY (institucion_id)
        REFERENCES control.institucion (institucion_id),

    CONSTRAINT mapa_usuario_esquema_estado_invitacion_ck
        CHECK (
            estado_invitacion IS NULL
            OR estado_invitacion IN ('pendiente', 'aceptada', 'revocada', 'expirada')
        )
);

-- Feature 017: estructura auxiliar SOLO de control para evidencia recuperable
-- de mutaciones administrativas y compensaciones. No es entidad de dominio ni se
-- replica a los esquemas tenant. Registra actor, objetivo, institucion, accion,
-- motivo, instante e idempotencia; conserva `invitacion_id` y el resultado de la
-- revocacion, NUNCA la URL. Sin endpoint lector en 017 (stack.md).
CREATE TABLE control.registro_motivo_constancia (
    registro_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    -- `justificacion`, `constancia_compensacion` o `constancia_motivo`.
    tipo_registro VARCHAR(30) NOT NULL,
    -- Identidad del actor (correo normalizado).
    actor_correo VARCHAR(150) NOT NULL,
    -- Usuario objetivo cuando exista; sin FK cross-schema al tenant.
    usuario_objetivo_id INTEGER,
    -- Correo normalizado del objetivo cuando no hay fila local (compensacion).
    correo_objetivo VARCHAR(150),
    -- Institucion afectada; FK local al canonico de control.
    institucion_id VARCHAR(20) NOT NULL,
    -- Operacion auditada (edicion/baja/reactivacion/compensacion/...).
    accion VARCHAR(50) NOT NULL,
    -- Codigo del catalogo D-5 (solo justificaciones).
    codigo_motivo VARCHAR(50),
    -- Texto explicativo de hasta 500 caracteres (obligatorio para `otro`).
    texto_motivo VARCHAR(500),
    fecha_registro TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    -- Clave idempotente de la operacion; unica para no duplicar evidencia.
    clave_idempotente VARCHAR(100) NOT NULL,
    -- Invitacion Clerk involucrada (constancia de compensacion). Nunca URL.
    invitacion_id VARCHAR(100),
    -- Resultado del intento de revocacion; sin enlace.
    resultado_revocacion VARCHAR(500),

    CONSTRAINT registro_motivo_constancia_institucion_fk
        FOREIGN KEY (institucion_id)
        REFERENCES control.institucion (institucion_id),

    CONSTRAINT registro_motivo_constancia_tipo_ck
        CHECK (
            tipo_registro IN (
                'justificacion',
                'constancia_compensacion',
                'constancia_motivo'
            )
        ),

    CONSTRAINT registro_motivo_constancia_clave_uk
        UNIQUE (clave_idempotente)
);

CREATE TABLE control.version_esquema (
    version_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    -- Token de version objetivo del DDL (VERSION_ESQUEMA_OBJETIVO). No nulo.
    version VARCHAR(20) NOT NULL,
    -- Instante del ultimo registro exitoso.
    actualizada_en TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Feature 026 (U-07): una sola fila de version por esquema. El indice parcial
-- sobre la constante `true` es el mecanismo portable en PostgreSQL 16; el ORM
-- no lo declara (solo aplica al DDL de control y al bootstrap de tenants).
CREATE UNIQUE INDEX version_esquema_unica_idx
    ON control.version_esquema ((true));

-- =====================================================
-- FEATURE 020: REABASTECIMIENTO EXTERNO Y COMPRAS
-- =====================================================
-- Cuatro entidades de dominio nuevas. Justificacion aprobada en
-- docs/spec/stack.md, seccion "Reabastecimiento externo y compras (Feature 020)".
--
-- `proveedor` es el **catalogo global compartido**: vive con datos en `control` y
-- se replica en cada tenant con el MISMO `proveedor_id`, sin identidad propia en
-- el tenant y sin FK cross-schema. Las otras tres tablas existen en `control` por
-- paridad estructural del DDL canonico, pero permanecen vacias: las ordenes,
-- sus lineas y las facturas son datos de negocio de cada tenant.

CREATE TABLE control.proveedor (
    -- Identidad global del catalogo. La replica tenant usa el mismo valor como
    -- PK simple (sin identidad), por eso `orden_compra.proveedor_id` es local.
    proveedor_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    rut VARCHAR(20) NOT NULL,
    razon_social VARCHAR(150) NOT NULL,
    nombre_fantasia VARCHAR(100),
    giro VARCHAR(100),
    correo VARCHAR(100),
    telefono VARCHAR(20),
    -- Sin operacion de baja/reactivacion en la Feature 020: nace activo.
    activo BOOLEAN NOT NULL DEFAULT TRUE,

    CONSTRAINT proveedor_rut_uk
        UNIQUE (rut),

    -- Feature 026 (K-02): el RUT visible conserva puntos y guion, pero se
    -- guarda en mayusculas y sin espacios exteriores.
    CONSTRAINT proveedor_rut_canonico_ck
        CHECK (rut = upper(trim(rut)) AND length(rut) > 0)
);

CREATE TABLE control.orden_compra (
    orden_compra_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    -- Nulo mientras la orden esta en `Borrador`; se asigna al emitir como
    -- OC-{ANIO}-{orden_compra_id:06d}. El UNIQUE es defensa, no el generador.
    numero_oc VARCHAR(30),
    institucion_id VARCHAR(20) NOT NULL,
    sede_id INTEGER NOT NULL,
    proveedor_id INTEGER NOT NULL,
    estado VARCHAR(20) NOT NULL DEFAULT 'Borrador',
    total NUMERIC(12,2) NOT NULL DEFAULT 0,
    -- Cancelacion (AC-12): actor, instante y motivo obligatorio del servicio.
    motivo_cancelacion VARCHAR(500),
    cancelado_por_usuario_id INTEGER,
    fecha_creacion TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    fecha_emision TIMESTAMP,
    fecha_recepcion TIMESTAMP,
    fecha_cancelacion TIMESTAMP,

    CONSTRAINT orden_compra_institucion_fk
        FOREIGN KEY (institucion_id)
        REFERENCES institucion(institucion_id),

    CONSTRAINT orden_compra_sede_institucion_fk
        FOREIGN KEY (institucion_id, sede_id)
        REFERENCES sede(institucion_id, sede_id),

    CONSTRAINT orden_compra_proveedor_fk
        FOREIGN KEY (proveedor_id)
        REFERENCES proveedor(proveedor_id),

    CONSTRAINT orden_compra_cancelado_por_fk
        FOREIGN KEY (cancelado_por_usuario_id)
        REFERENCES usuario(usuario_id),

    CONSTRAINT orden_compra_numero_uk
        UNIQUE (numero_oc),

    -- Destino de la FK compuesta de `detalle_orden_compra`.
    CONSTRAINT orden_compra_institucion_uk
        UNIQUE (institucion_id, orden_compra_id),

    -- Destino de la FK compuesta de `factura_compra`.
    CONSTRAINT orden_compra_proveedor_uk
        UNIQUE (orden_compra_id, proveedor_id),

    CONSTRAINT orden_compra_estado_ck
        CHECK (estado IN ('Borrador', 'Emitida', 'Facturada', 'Recibida', 'Cancelada')),

    CONSTRAINT orden_compra_total_ck
        CHECK (total >= 0)
);

CREATE TABLE control.detalle_orden_compra (
    detalle_orden_compra_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    orden_compra_id INTEGER NOT NULL,
    institucion_id VARCHAR(20) NOT NULL,
    producto_id INTEGER NOT NULL,
    cantidad_solicitada INTEGER NOT NULL,
    precio_unitario NUMERIC(10,2) NOT NULL DEFAULT 0,

    CONSTRAINT detalle_orden_compra_orden_fk
        FOREIGN KEY (institucion_id, orden_compra_id)
        REFERENCES orden_compra(institucion_id, orden_compra_id),

    CONSTRAINT detalle_orden_compra_producto_fk
        FOREIGN KEY (institucion_id, producto_id)
        REFERENCES producto(institucion_id, producto_id),

    CONSTRAINT detalle_orden_compra_producto_uk
        UNIQUE (orden_compra_id, producto_id),

    CONSTRAINT detalle_orden_compra_cantidad_ck
        CHECK (cantidad_solicitada > 0),

    CONSTRAINT detalle_orden_compra_precio_ck
        CHECK (precio_unitario >= 0)
);

CREATE TABLE control.factura_compra (
    factura_compra_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    -- Una sola factura por orden (recepcion unitaria y total).
    orden_compra_id INTEGER NOT NULL,
    -- Se porta explicitamente para declarar UNIQUE (proveedor_id, numero_factura)
    -- y para que la FK compuesta impida facturar una OC de otro proveedor.
    proveedor_id INTEGER NOT NULL,
    numero_factura VARCHAR(50) NOT NULL,
    fecha_factura DATE NOT NULL,
    monto_total NUMERIC(12,2) NOT NULL,
    observaciones VARCHAR(500),
    fecha_registro TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT factura_compra_orden_uk
        UNIQUE (orden_compra_id),

    CONSTRAINT factura_compra_numero_proveedor_uk
        UNIQUE (proveedor_id, numero_factura),

    CONSTRAINT factura_compra_orden_proveedor_fk
        FOREIGN KEY (orden_compra_id, proveedor_id)
        REFERENCES orden_compra(orden_compra_id, proveedor_id),

    CONSTRAINT factura_compra_monto_ck
        CHECK (monto_total > 0)
);

-- =====================================================
-- 12g. ORDEN_COMPRA_TICKET  (Feature 021)
-- =====================================================
-- Plan congelado de cobertura: una fila por `(OC, pedido, producto)` con las
-- unidades que esa OC asigna a ese pedido al emitir. `cantidad_faltante` es la
-- foto del hueco que dejo esa asignacion, no un saldo vivo. Varias OC pueden
-- cubrir el mismo pedido/producto y un pedido puede quedar cubierto en parte.
-- La FK a `detalle_orden_compra` impide asignar un producto que no esta en la
-- OC; la FK compuesta a `ticket` y `producto` impide cruzar instituciones.

CREATE TABLE control.orden_compra_ticket (
    orden_compra_ticket_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    institucion_id VARCHAR(20) NOT NULL,
    orden_compra_id INTEGER NOT NULL,
    ticket_id INTEGER NOT NULL,
    producto_id INTEGER NOT NULL,
    cantidad_asignada INTEGER NOT NULL,
    cantidad_faltante INTEGER NOT NULL,
    fecha_asignacion TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT orden_compra_ticket_institucion_fk
        FOREIGN KEY (institucion_id)
        REFERENCES institucion(institucion_id),

    CONSTRAINT orden_compra_ticket_orden_institucion_fk
        FOREIGN KEY (institucion_id, orden_compra_id)
        REFERENCES orden_compra(institucion_id, orden_compra_id),

    CONSTRAINT orden_compra_ticket_orden_producto_fk
        FOREIGN KEY (orden_compra_id, producto_id)
        REFERENCES detalle_orden_compra(orden_compra_id, producto_id),

    CONSTRAINT orden_compra_ticket_ticket_institucion_fk
        FOREIGN KEY (institucion_id, ticket_id)
        REFERENCES ticket(institucion_id, ticket_id),

    CONSTRAINT orden_compra_ticket_producto_institucion_fk
        FOREIGN KEY (institucion_id, producto_id)
        REFERENCES producto(institucion_id, producto_id),

    CONSTRAINT orden_compra_ticket_clave_uk
        UNIQUE (orden_compra_id, ticket_id, producto_id),

    CONSTRAINT orden_compra_ticket_asignada_ck
        CHECK (cantidad_asignada > 0),

    CONSTRAINT orden_compra_ticket_faltante_ck
        CHECK (cantidad_faltante >= 0)
);

CREATE INDEX orden_compra_ticket_ticket_idx
    ON control.orden_compra_ticket (institucion_id, ticket_id);

CREATE INDEX orden_compra_ticket_producto_idx
    ON control.orden_compra_ticket (institucion_id, producto_id);

-- La FK del historial se agrega aqui, cuando `orden_compra` ya existe.
ALTER TABLE control.historial_transicion_ticket
    ADD CONSTRAINT historial_transicion_ticket_orden_compra_fk
    FOREIGN KEY (orden_compra_id)
    REFERENCES orden_compra(orden_compra_id);

-- =====================================================
-- 12h. NOTIFICACION  (Feature 016)
-- =====================================================
-- Aviso personal y persistente de los cambios de pedido que involucran a cada
-- usuario: una fila por destinatario y mutacion (no una lista derivada). La FK
-- compuesta con `institucion_id` impide apuntar a un pedido de otra
-- institucion; las dos FK a `usuario` distinguen destinatario y actor.
-- `detalle` solo guarda el motivo de anulacion/rechazo y el estado de lectura es
-- por usuario. `control` la crea por paridad estructural y nace vacia; la
-- semilla no la puebla (sin backfill).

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

-- =====================================================
-- INDICES P0  (Feature 026)
-- =====================================================
-- Cubren los planes de lectura mas calientes de la API: saldo por producto/sede,
-- bitacora por saldo y por fecha global, tablero por sede/estado, detalle de
-- ticket, historiales por entidad, catalogos por departamento/categoria y
-- ordenes por institucion/sede. Se crean al final porque referencian tablas
-- creadas arriba (en particular `orden_compra`).

CREATE INDEX stock_sede_producto_sede_idx
    ON control.stock_sede (producto_id, sede_id);

CREATE INDEX movimiento_stock_sede_fecha_idx
    ON control.movimiento_inventario (stock_sede_id, fecha_movimiento DESC, movimiento_id DESC);

CREATE INDEX movimiento_fecha_idx
    ON control.movimiento_inventario (fecha_movimiento DESC, movimiento_id DESC);

CREATE INDEX ticket_sede_estado_fecha_idx
    ON control.ticket (sede_id, estado_id, fecha_creacion DESC, ticket_id DESC);

CREATE INDEX ticket_usuario_fecha_idx
    ON control.ticket (usuario_id, fecha_creacion DESC, ticket_id DESC);

CREATE INDEX detalle_ticket_ticket_idx
    ON control.detalle_ticket (ticket_id, detalle_ticket_id);

CREATE INDEX detalle_ticket_producto_idx
    ON control.detalle_ticket (producto_id, ticket_id);

CREATE INDEX historial_ticket_ticket_fecha_idx
    ON control.historial_transicion_ticket (ticket_id, fecha_transicion DESC, historial_transicion_id DESC);

CREATE INDEX historial_producto_producto_fecha_idx
    ON control.historial_transicion_producto (producto_id, fecha_transicion DESC, historial_producto_id DESC);

CREATE INDEX historial_categoria_categoria_fecha_idx
    ON control.historial_transicion_categoria (categoria_id, fecha_transicion DESC, historial_categoria_id DESC);

CREATE INDEX usuario_departamento_idx
    ON control.usuario (departamento_id);

CREATE INDEX departamento_sede_idx
    ON control.departamento (sede_id);

CREATE INDEX producto_categoria_idx
    ON control.producto (categoria_id);

CREATE INDEX orden_compra_institucion_fecha_idx
    ON control.orden_compra (institucion_id, fecha_creacion, orden_compra_id);

CREATE INDEX orden_compra_sede_estado_fecha_idx
    ON control.orden_compra (sede_id, estado, fecha_creacion, orden_compra_id);

-- =====================================================
-- UNICIDADES B2  (Feature 026)
-- =====================================================
-- Normalizan el dato visible: correo en minusculas, RUT sin separadores y
-- nombres de catalogo comparados sin mayusculas ni espacios exteriores. El
-- historial de ticket tiene una sola fila de creacion (`estado_origen_id` nulo).

CREATE UNIQUE INDEX usuario_correo_normalizado_uk
    ON control.usuario (lower(trim(correo)));

CREATE UNIQUE INDEX proveedor_rut_normalizado_uk
    ON control.proveedor (
        upper(replace(replace(replace(trim(rut), '.', ''), '-', ''), ' ', ''))
    );

CREATE UNIQUE INDEX sede_nombre_institucion_uk
    ON control.sede (institucion_id, lower(trim(nombre)));

CREATE UNIQUE INDEX departamento_nombre_institucion_uk
    ON control.departamento (institucion_id, lower(trim(nombre_dep)));

CREATE UNIQUE INDEX categoria_nombre_institucion_uk
    ON control.categoria (institucion_id, lower(trim(nombre_cat)));

CREATE UNIQUE INDEX historial_transicion_ticket_creacion_uk
    ON control.historial_transicion_ticket (ticket_id)
    WHERE estado_origen_id IS NULL;


-- =====================================================
-- TOPOLOGIA DE TENANTS  (un esquema por institucion)
-- =====================================================
-- Las cuatro instituciones de la instalacion de QA. Esta lista es la
-- TOPOLOGIA de los esquemas `tenant_*`: el bloque siguiente la recorre y crea
-- un esquema por cada fila. Es la unica data de este archivo; el resto de los
-- datos (capacidades, sedes, usuarios, catalogo, stock, tickets) los siembra
-- `02_datos_semilla.sql`.
--
-- Si agregas una institucion aqui, agrega tambien sus datos en `02_`; el
-- constructor de tenants de `02_` recorre esta misma tabla. Las FK de
-- `funcion_institucion` y `mapa_usuario_esquema` apuntan a este registro.
--
-- `activo` toma su DEFAULT TRUE; no se nombra la columna.

INSERT INTO control.institucion (institucion_id, nombre, rut, direccion) VALUES
('INST-001', 'Instituto Profesional Los Alpes', '65.432.100-0', 'Av. Providencia 1234, Santiago'),
('INST-002', 'Centro de Salud Familiar Norte', '65.887.230-3', 'Calle Los Robles 45, Maipu'),
('INST-003', 'Corporacion Educacional Cordillera', '77.120.540-2', 'Camino La Ladera 890, Lo Barnechea'),
('INST-004', 'Municipalidad de Talagante', '65.998.720-1', 'Plaza de Armas s/n, Talagante');

-- Nombre determinista del esquema tenant: espejo EXACTO en SQL de
-- `app.services.tenant_service.nombre_esquema_para_institucion`
-- (`tenant_` + slug ASCII del ID + `_` + primeros 8 hex del SHA-256).
-- La misma funcion se repite en `02_datos_semilla.sql` porque ambos scripts
-- corren en sesiones distintas y `pg_temp` no se comparte entre archivos.
CREATE OR REPLACE FUNCTION pg_temp.nombre_esquema_tenant(p_institucion_id text)
RETURNS text
LANGUAGE sql
IMMUTABLE
AS $nombre$
    SELECT 'tenant_'
        || left(
             btrim(
               regexp_replace(
                 lower(
                   regexp_replace(
                     normalize(btrim(p_institucion_id), NFKD),
                     '[^[:ascii:]]', '', 'g'
                   )
                 ),
                 '[^a-z0-9]', '_', 'g'
               ),
               '_'
             ),
             47
           )
        || '_'
        || substr(encode(sha256(convert_to(btrim(p_institucion_id), 'UTF8')), 'hex'), 1, 8);
$nombre$;

-- Crea un esquema tenant por cada institucion de la topologia. Las plantillas
-- son identicas al DDL de `control` de las 23 tablas de negocio, con las FKs
-- calificadas al mismo esquema (sin referencias cross-schema). El espejo
-- `institucion` se limita a dos columnas (`institucion_id`, `nombre`): `rut`,
-- `direccion`, `activo` y `funcion_institucion` viven SOLO en control.
DO $tenants$
DECLARE
    v_institucion_id text;
    v_esquema text;
    v_plantilla text;
    v_plantillas text[];
    v_conteo integer;
BEGIN
    v_plantillas := ARRAY[
        'CREATE TABLE %1$I.institucion ('
        'institucion_id VARCHAR(20) PRIMARY KEY, '
        'nombre VARCHAR(150) NOT NULL)',

        'CREATE TABLE %1$I.sede ('
        'sede_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY, '
        'nombre VARCHAR(100) NOT NULL, '
        'direccion VARCHAR(200), '
        'institucion_id VARCHAR(20) NOT NULL, '
        'activo BOOLEAN NOT NULL DEFAULT TRUE, '
        'CONSTRAINT sede_institucion_fk FOREIGN KEY (institucion_id) '
        'REFERENCES %1$I.institucion(institucion_id), '
        'CONSTRAINT sede_institucion_uk UNIQUE (institucion_id, sede_id))',

        'CREATE TABLE %1$I.departamento ('
        'departamento_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY, '
        'nombre_dep VARCHAR(100) NOT NULL, '
        'descripcion VARCHAR(200), '
        'institucion_id VARCHAR(20) NOT NULL, '
        'sede_id INTEGER, '
        'activo BOOLEAN NOT NULL DEFAULT TRUE, '
        'CONSTRAINT departamento_institucion_fk FOREIGN KEY (institucion_id) '
        'REFERENCES %1$I.institucion(institucion_id), '
        'CONSTRAINT departamento_sede_fk FOREIGN KEY (sede_id) '
        'REFERENCES %1$I.sede(sede_id), '
        'CONSTRAINT departamento_institucion_uk UNIQUE (institucion_id, departamento_id))',

        'CREATE TABLE %1$I.rol ('
        'rol_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY, '
        'nombre_rol VARCHAR(50) NOT NULL, '
        'descripcion VARCHAR(150))',

        'CREATE TABLE %1$I.usuario ('
        'usuario_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY, '
        'nombre VARCHAR(100) NOT NULL, '
        'apellido VARCHAR(100) NOT NULL, '
        'correo VARCHAR(150) NOT NULL UNIQUE, '
        'departamento_id INTEGER NOT NULL, '
        'rol_id INTEGER NOT NULL, '
        'sede_id INTEGER, '
        'CONSTRAINT usuario_departamento_fk FOREIGN KEY (departamento_id) '
        'REFERENCES %1$I.departamento(departamento_id), '
        'CONSTRAINT usuario_rol_fk FOREIGN KEY (rol_id) REFERENCES %1$I.rol(rol_id), '
        'CONSTRAINT usuario_sede_fk FOREIGN KEY (sede_id) REFERENCES %1$I.sede(sede_id), '
        'CONSTRAINT usuario_correo_canonico_ck CHECK (correo = lower(trim(correo)) AND length(correo) > 0))',

        'CREATE TABLE %1$I.categoria ('
        'categoria_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY, '
        'nombre_cat VARCHAR(100) NOT NULL, '
        'descripcion_cat VARCHAR(200), '
        'institucion_id VARCHAR(20) NOT NULL, '
        'activo BOOLEAN NOT NULL DEFAULT TRUE, '
        'CONSTRAINT categoria_institucion_fk FOREIGN KEY (institucion_id) '
        'REFERENCES %1$I.institucion(institucion_id), '
        'CONSTRAINT categoria_institucion_uk UNIQUE (institucion_id, categoria_id))',

        'CREATE TABLE %1$I.producto ('
        'producto_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY, '
        'nombre VARCHAR(150) NOT NULL, '
        'descripcion VARCHAR(250), '
        'unidad_medida VARCHAR(30), '
        'stock_minimo INTEGER NOT NULL DEFAULT 0, '
        'categoria_id INTEGER NOT NULL, '
        'institucion_id VARCHAR(20) NOT NULL, '
        'activo BOOLEAN NOT NULL DEFAULT TRUE, '
        'CONSTRAINT producto_institucion_fk FOREIGN KEY (institucion_id) '
        'REFERENCES %1$I.institucion(institucion_id), '
        'CONSTRAINT producto_categoria_institucion_fk FOREIGN KEY (institucion_id, categoria_id) '
        'REFERENCES %1$I.categoria(institucion_id, categoria_id), '
        'CONSTRAINT producto_institucion_uk UNIQUE (institucion_id, producto_id), '
        'CONSTRAINT producto_stock_minimo_ck CHECK (stock_minimo >= 0))',

        'CREATE TABLE %1$I.stock_sede ('
        'stock_sede_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY, '
        'stock_actual INTEGER NOT NULL DEFAULT 0, '
        'sede_id INTEGER NOT NULL, '
        'producto_id INTEGER NOT NULL, '
        'institucion_id VARCHAR(20) NOT NULL, '
        'CONSTRAINT stock_sede_institucion_fk FOREIGN KEY (institucion_id) '
        'REFERENCES %1$I.institucion(institucion_id), '
        'CONSTRAINT stock_sede_sede_institucion_fk FOREIGN KEY (institucion_id, sede_id) '
        'REFERENCES %1$I.sede(institucion_id, sede_id), '
        'CONSTRAINT stock_sede_producto_institucion_fk FOREIGN KEY (institucion_id, producto_id) '
        'REFERENCES %1$I.producto(institucion_id, producto_id), '
        'CONSTRAINT stock_sede_stock_ck CHECK (stock_actual >= 0), '
        'CONSTRAINT stock_sede_sede_producto_uk UNIQUE (sede_id, producto_id))',

        'CREATE TABLE %1$I.movimiento_inventario ('
        'movimiento_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY, '
        'tipo_movimiento VARCHAR(20) NOT NULL, '
        'cantidad INTEGER NOT NULL, '
        'fecha_movimiento TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP, '
        'observacion VARCHAR(250), '
        'stock_sede_id INTEGER NOT NULL, '
        'CONSTRAINT movimiento_stock_sede_fk FOREIGN KEY (stock_sede_id) '
        'REFERENCES %1$I.stock_sede(stock_sede_id), '
        'CONSTRAINT movimiento_cantidad_ck CHECK (cantidad > 0), '
        'CONSTRAINT movimiento_tipo_ck CHECK (tipo_movimiento IN (''ENTRADA'', ''SALIDA'')))',

        'CREATE TABLE %1$I.prioridad ('
        'prioridad_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY, '
        'nombre VARCHAR(30) NOT NULL, '
        'descripcion VARCHAR(100))',

        'CREATE TABLE %1$I.estado_ticket ('
        'estado_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY, '
        'nombre VARCHAR(30) NOT NULL, '
        'descripcion VARCHAR(100))',

        'CREATE TABLE %1$I.ticket ('
        'ticket_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY, '
        'usuario_id INTEGER NOT NULL, '
        'prioridad_id INTEGER NOT NULL, '
        'estado_id INTEGER NOT NULL, '
        'asunto VARCHAR(150) NOT NULL, '
        'descripcion VARCHAR(500), '
        'fecha_creacion TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP, '
        'fecha_cierre TIMESTAMP, '
        'institucion_id VARCHAR(20) NOT NULL, '
        'sede_id INTEGER, '
        'CONSTRAINT ticket_institucion_fk FOREIGN KEY (institucion_id) '
        'REFERENCES %1$I.institucion(institucion_id), '
        'CONSTRAINT ticket_sede_fk FOREIGN KEY (sede_id) REFERENCES %1$I.sede(sede_id), '
        'CONSTRAINT ticket_usuario_fk FOREIGN KEY (usuario_id) REFERENCES %1$I.usuario(usuario_id), '
        'CONSTRAINT ticket_prioridad_fk FOREIGN KEY (prioridad_id) REFERENCES %1$I.prioridad(prioridad_id), '
        'CONSTRAINT ticket_estado_fk FOREIGN KEY (estado_id) REFERENCES %1$I.estado_ticket(estado_id), '
        'CONSTRAINT ticket_institucion_uk UNIQUE (institucion_id, ticket_id))',

        'CREATE TABLE %1$I.detalle_ticket ('
        'detalle_ticket_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY, '
        'ticket_id INTEGER NOT NULL, '
        'producto_id INTEGER NOT NULL, '
        'cantidad_solicitada INTEGER NOT NULL, '
        'cantidad_entregada INTEGER NOT NULL DEFAULT 0, '
        'institucion_id VARCHAR(20) NOT NULL, '
        'CONSTRAINT detalle_ticket_institucion_fk FOREIGN KEY (institucion_id) '
        'REFERENCES %1$I.institucion(institucion_id), '
        'CONSTRAINT detalle_ticket_ticket_institucion_fk FOREIGN KEY (institucion_id, ticket_id) '
        'REFERENCES %1$I.ticket(institucion_id, ticket_id), '
        'CONSTRAINT detalle_ticket_producto_institucion_fk FOREIGN KEY (institucion_id, producto_id) '
        'REFERENCES %1$I.producto(institucion_id, producto_id), '
        'CONSTRAINT detalle_cantidad_solicitada_ck CHECK (cantidad_solicitada > 0), '
        'CONSTRAINT detalle_cantidad_entregada_ck CHECK (cantidad_entregada >= 0), '
        'CONSTRAINT detalle_cantidad_entregada_tope_ck CHECK (cantidad_entregada <= cantidad_solicitada))',

        'CREATE TABLE %1$I.historial_transicion_ticket ('
        'historial_transicion_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY, '
        'ticket_id INTEGER NOT NULL, '
        'estado_origen_id INTEGER, '
        'estado_destino_id INTEGER NOT NULL, '
        'usuario_id INTEGER NOT NULL, '
        'fecha_transicion TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP, '
        'motivo VARCHAR(500), '
        'orden_compra_id INTEGER, '
        'CONSTRAINT historial_transicion_ticket_ticket_fk '
        'FOREIGN KEY (ticket_id) REFERENCES %1$I.ticket(ticket_id), '
        'CONSTRAINT historial_transicion_ticket_estado_origen_fk '
        'FOREIGN KEY (estado_origen_id) REFERENCES %1$I.estado_ticket(estado_id), '
        'CONSTRAINT historial_transicion_ticket_estado_destino_fk '
        'FOREIGN KEY (estado_destino_id) REFERENCES %1$I.estado_ticket(estado_id), '
        'CONSTRAINT historial_transicion_ticket_usuario_fk '
        'FOREIGN KEY (usuario_id) REFERENCES %1$I.usuario(usuario_id))',

        'CREATE TABLE %1$I.historial_transicion_producto ('
        'historial_producto_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY, '
        'producto_id INTEGER NOT NULL, '
        'usuario_id INTEGER NOT NULL, '
        'fecha_transicion TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP, '
        'activo_origen BOOLEAN NOT NULL, '
        'activo_destino BOOLEAN NOT NULL, '
        'motivo VARCHAR(500) NOT NULL, '
        'CONSTRAINT historial_transicion_producto_producto_fk '
        'FOREIGN KEY (producto_id) REFERENCES %1$I.producto(producto_id), '
        'CONSTRAINT historial_transicion_producto_usuario_fk '
        'FOREIGN KEY (usuario_id) REFERENCES %1$I.usuario(usuario_id))',

        'CREATE TABLE %1$I.historial_transicion_categoria ('
        'historial_categoria_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY, '
        'categoria_id INTEGER NOT NULL, '
        'usuario_id INTEGER NOT NULL, '
        'fecha_transicion TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP, '
        'activo_origen BOOLEAN NOT NULL, '
        'activo_destino BOOLEAN NOT NULL, '
        'motivo VARCHAR(500) NOT NULL, '
        'CONSTRAINT historial_transicion_categoria_categoria_fk '
        'FOREIGN KEY (categoria_id) REFERENCES %1$I.categoria(categoria_id), '
        'CONSTRAINT historial_transicion_categoria_usuario_fk '
        'FOREIGN KEY (usuario_id) REFERENCES %1$I.usuario(usuario_id))',

        -- Feature 020: replica local del catalogo global. El PK NO es identity:
        -- conserva exactamente el `proveedor_id` de `control.proveedor`.
        'CREATE TABLE %1$I.proveedor ('
        'proveedor_id INTEGER PRIMARY KEY, '
        'rut VARCHAR(20) NOT NULL, '
        'razon_social VARCHAR(150) NOT NULL, '
        'nombre_fantasia VARCHAR(100), '
        'giro VARCHAR(100), '
        'correo VARCHAR(100), '
        'telefono VARCHAR(20), '
        'activo BOOLEAN NOT NULL DEFAULT TRUE, '
        'CONSTRAINT proveedor_rut_uk UNIQUE (rut), '
        'CONSTRAINT proveedor_rut_canonico_ck CHECK (rut = upper(trim(rut)) AND length(rut) > 0))',

        'CREATE TABLE %1$I.orden_compra ('
        'orden_compra_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY, '
        'numero_oc VARCHAR(30), '
        'institucion_id VARCHAR(20) NOT NULL, '
        'sede_id INTEGER NOT NULL, '
        'proveedor_id INTEGER NOT NULL, '
        'estado VARCHAR(20) NOT NULL DEFAULT ''Borrador'', '
        'total NUMERIC(12,2) NOT NULL DEFAULT 0, '
        'motivo_cancelacion VARCHAR(500), '
        'cancelado_por_usuario_id INTEGER, '
        'fecha_creacion TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP, '
        'fecha_emision TIMESTAMP, '
        'fecha_recepcion TIMESTAMP, '
        'fecha_cancelacion TIMESTAMP, '
        'CONSTRAINT orden_compra_institucion_fk FOREIGN KEY (institucion_id) '
        'REFERENCES %1$I.institucion(institucion_id), '
        'CONSTRAINT orden_compra_sede_institucion_fk FOREIGN KEY (institucion_id, sede_id) '
        'REFERENCES %1$I.sede(institucion_id, sede_id), '
        'CONSTRAINT orden_compra_proveedor_fk FOREIGN KEY (proveedor_id) '
        'REFERENCES %1$I.proveedor(proveedor_id), '
        'CONSTRAINT orden_compra_cancelado_por_fk FOREIGN KEY (cancelado_por_usuario_id) '
        'REFERENCES %1$I.usuario(usuario_id), '
        'CONSTRAINT orden_compra_numero_uk UNIQUE (numero_oc), '
        'CONSTRAINT orden_compra_institucion_uk UNIQUE (institucion_id, orden_compra_id), '
        'CONSTRAINT orden_compra_proveedor_uk UNIQUE (orden_compra_id, proveedor_id), '
        'CONSTRAINT orden_compra_estado_ck '
        'CHECK (estado IN (''Borrador'', ''Emitida'', ''Facturada'', ''Recibida'', ''Cancelada'')), '
        'CONSTRAINT orden_compra_total_ck CHECK (total >= 0))',

        'CREATE TABLE %1$I.detalle_orden_compra ('
        'detalle_orden_compra_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY, '
        'orden_compra_id INTEGER NOT NULL, '
        'institucion_id VARCHAR(20) NOT NULL, '
        'producto_id INTEGER NOT NULL, '
        'cantidad_solicitada INTEGER NOT NULL, '
        'precio_unitario NUMERIC(10,2) NOT NULL DEFAULT 0, '
        'CONSTRAINT detalle_orden_compra_orden_fk FOREIGN KEY (institucion_id, orden_compra_id) '
        'REFERENCES %1$I.orden_compra(institucion_id, orden_compra_id), '
        'CONSTRAINT detalle_orden_compra_producto_fk FOREIGN KEY (institucion_id, producto_id) '
        'REFERENCES %1$I.producto(institucion_id, producto_id), '
        'CONSTRAINT detalle_orden_compra_producto_uk UNIQUE (orden_compra_id, producto_id), '
        'CONSTRAINT detalle_orden_compra_cantidad_ck CHECK (cantidad_solicitada > 0), '
        'CONSTRAINT detalle_orden_compra_precio_ck CHECK (precio_unitario >= 0))',

        'CREATE TABLE %1$I.factura_compra ('
        'factura_compra_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY, '
        'orden_compra_id INTEGER NOT NULL, '
        'proveedor_id INTEGER NOT NULL, '
        'numero_factura VARCHAR(50) NOT NULL, '
        'fecha_factura DATE NOT NULL, '
        'monto_total NUMERIC(12,2) NOT NULL, '
        'observaciones VARCHAR(500), '
        'fecha_registro TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP, '
        'CONSTRAINT factura_compra_orden_uk UNIQUE (orden_compra_id), '
        'CONSTRAINT factura_compra_numero_proveedor_uk UNIQUE (proveedor_id, numero_factura), '
        'CONSTRAINT factura_compra_orden_proveedor_fk '
        'FOREIGN KEY (orden_compra_id, proveedor_id) '
        'REFERENCES %1$I.orden_compra(orden_compra_id, proveedor_id), '
        'CONSTRAINT factura_compra_monto_ck CHECK (monto_total > 0))',

        -- Feature 021: plan congelado de cobertura por (OC, pedido, producto).
        'CREATE TABLE %1$I.orden_compra_ticket ('
        'orden_compra_ticket_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY, '
        'institucion_id VARCHAR(20) NOT NULL, '
        'orden_compra_id INTEGER NOT NULL, '
        'ticket_id INTEGER NOT NULL, '
        'producto_id INTEGER NOT NULL, '
        'cantidad_asignada INTEGER NOT NULL, '
        'cantidad_faltante INTEGER NOT NULL, '
        'fecha_asignacion TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP, '
        'CONSTRAINT orden_compra_ticket_institucion_fk FOREIGN KEY (institucion_id) '
        'REFERENCES %1$I.institucion(institucion_id), '
        'CONSTRAINT orden_compra_ticket_orden_institucion_fk FOREIGN KEY (institucion_id, orden_compra_id) '
        'REFERENCES %1$I.orden_compra(institucion_id, orden_compra_id), '
        'CONSTRAINT orden_compra_ticket_orden_producto_fk FOREIGN KEY (orden_compra_id, producto_id) '
        'REFERENCES %1$I.detalle_orden_compra(orden_compra_id, producto_id), '
        'CONSTRAINT orden_compra_ticket_ticket_institucion_fk FOREIGN KEY (institucion_id, ticket_id) '
        'REFERENCES %1$I.ticket(institucion_id, ticket_id), '
        'CONSTRAINT orden_compra_ticket_producto_institucion_fk FOREIGN KEY (institucion_id, producto_id) '
        'REFERENCES %1$I.producto(institucion_id, producto_id), '
        'CONSTRAINT orden_compra_ticket_clave_uk UNIQUE (orden_compra_id, ticket_id, producto_id), '
        'CONSTRAINT orden_compra_ticket_asignada_ck CHECK (cantidad_asignada > 0), '
        'CONSTRAINT orden_compra_ticket_faltante_ck CHECK (cantidad_faltante >= 0))',

        'CREATE INDEX orden_compra_ticket_ticket_idx '
        'ON %1$I.orden_compra_ticket (institucion_id, ticket_id)',

        'CREATE INDEX orden_compra_ticket_producto_idx '
        'ON %1$I.orden_compra_ticket (institucion_id, producto_id)',

        -- Feature 016: aviso personal persistente por destinatario y mutacion.
        -- La FK compuesta ata el aviso al pedido de su misma institucion.
        'CREATE TABLE %1$I.notificacion ('
        'notificacion_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY, '
        'institucion_id VARCHAR(20) NOT NULL, '
        'usuario_id INTEGER NOT NULL, '
        'ticket_id INTEGER NOT NULL, '
        'tipo VARCHAR(40) NOT NULL, '
        'actor_usuario_id INTEGER NOT NULL, '
        'detalle VARCHAR(500), '
        'leida BOOLEAN NOT NULL DEFAULT FALSE, '
        'fecha_creacion TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP, '
        'fecha_lectura TIMESTAMP, '
        'CONSTRAINT notificacion_institucion_fk FOREIGN KEY (institucion_id) '
        'REFERENCES %1$I.institucion(institucion_id), '
        'CONSTRAINT notificacion_usuario_fk FOREIGN KEY (usuario_id) '
        'REFERENCES %1$I.usuario(usuario_id), '
        'CONSTRAINT notificacion_actor_fk FOREIGN KEY (actor_usuario_id) '
        'REFERENCES %1$I.usuario(usuario_id), '
        'CONSTRAINT notificacion_ticket_institucion_fk FOREIGN KEY (institucion_id, ticket_id) '
        'REFERENCES %1$I.ticket(institucion_id, ticket_id), '
        'CONSTRAINT notificacion_tipo_ck CHECK (tipo IN ('
        '''pedido_creado'', ''pedido_editado'', ''pedido_aprobado'', ''pedido_retirado'', '
        '''pedido_confirmado'', ''pedido_anulado'', ''pedido_rechazado'', '
        '''pedido_cambio_estado'', ''pedido_desbloqueado'')), '
        'CONSTRAINT notificacion_detalle_ck CHECK ('
        'tipo NOT IN (''pedido_anulado'', ''pedido_rechazado'') OR detalle IS NOT NULL), '
        'CONSTRAINT notificacion_lectura_ck CHECK ('
        '(leida = FALSE AND fecha_lectura IS NULL) '
        'OR (leida = TRUE AND fecha_lectura IS NOT NULL)), '
        'CONSTRAINT notificacion_fecha_lectura_ck CHECK ('
        'fecha_lectura IS NULL OR fecha_lectura >= fecha_creacion))',

        'CREATE INDEX notificacion_usuario_leida_fecha_idx '
        'ON %1$I.notificacion (usuario_id, leida, fecha_creacion DESC, notificacion_id DESC)',

        'CREATE INDEX notificacion_usuario_fecha_idx '
        'ON %1$I.notificacion (usuario_id, fecha_creacion DESC, notificacion_id DESC)',

        'CREATE INDEX notificacion_institucion_ticket_idx '
        'ON %1$I.notificacion (institucion_id, ticket_id)',

        'CREATE TABLE %1$I.version_esquema ('
        'version_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY, '
        'version VARCHAR(20) NOT NULL, '
        'actualizada_en TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP)',

        -- Feature 021: la FK se agrega al final, cuando `orden_compra` ya existe.
        'ALTER TABLE %1$I.historial_transicion_ticket '
        'ADD CONSTRAINT historial_transicion_ticket_orden_compra_fk '
        'FOREIGN KEY (orden_compra_id) '
        'REFERENCES %1$I.orden_compra(orden_compra_id)',

        -- Feature 026: indices P0 y unicidades B2 al final del arreglo, cuando
        -- todas las tablas ya existen.
        'CREATE INDEX stock_sede_producto_sede_idx '
        'ON %1$I.stock_sede (producto_id, sede_id)',

        'CREATE INDEX movimiento_stock_sede_fecha_idx '
        'ON %1$I.movimiento_inventario (stock_sede_id, fecha_movimiento DESC, movimiento_id DESC)',

        'CREATE INDEX movimiento_fecha_idx '
        'ON %1$I.movimiento_inventario (fecha_movimiento DESC, movimiento_id DESC)',

        'CREATE INDEX ticket_sede_estado_fecha_idx '
        'ON %1$I.ticket (sede_id, estado_id, fecha_creacion DESC, ticket_id DESC)',

        'CREATE INDEX ticket_usuario_fecha_idx '
        'ON %1$I.ticket (usuario_id, fecha_creacion DESC, ticket_id DESC)',

        'CREATE INDEX detalle_ticket_ticket_idx '
        'ON %1$I.detalle_ticket (ticket_id, detalle_ticket_id)',

        'CREATE INDEX detalle_ticket_producto_idx '
        'ON %1$I.detalle_ticket (producto_id, ticket_id)',

        'CREATE INDEX historial_ticket_ticket_fecha_idx '
        'ON %1$I.historial_transicion_ticket (ticket_id, fecha_transicion DESC, historial_transicion_id DESC)',

        'CREATE INDEX historial_producto_producto_fecha_idx '
        'ON %1$I.historial_transicion_producto (producto_id, fecha_transicion DESC, historial_producto_id DESC)',

        'CREATE INDEX historial_categoria_categoria_fecha_idx '
        'ON %1$I.historial_transicion_categoria (categoria_id, fecha_transicion DESC, historial_categoria_id DESC)',

        'CREATE INDEX usuario_departamento_idx '
        'ON %1$I.usuario (departamento_id)',

        'CREATE INDEX departamento_sede_idx '
        'ON %1$I.departamento (sede_id)',

        'CREATE INDEX producto_categoria_idx '
        'ON %1$I.producto (categoria_id)',

        'CREATE INDEX orden_compra_institucion_fecha_idx '
        'ON %1$I.orden_compra (institucion_id, fecha_creacion, orden_compra_id)',

        'CREATE INDEX orden_compra_sede_estado_fecha_idx '
        'ON %1$I.orden_compra (sede_id, estado, fecha_creacion, orden_compra_id)',

        'CREATE UNIQUE INDEX usuario_correo_normalizado_uk '
        'ON %1$I.usuario (lower(trim(correo)))',

        'CREATE UNIQUE INDEX proveedor_rut_normalizado_uk '
        'ON %1$I.proveedor '
        '(upper(replace(replace(replace(trim(rut), ''.'', ''''), ''-'', ''''), '' '', '''')))',

        'CREATE UNIQUE INDEX sede_nombre_institucion_uk '
        'ON %1$I.sede (institucion_id, lower(trim(nombre)))',

        'CREATE UNIQUE INDEX departamento_nombre_institucion_uk '
        'ON %1$I.departamento (institucion_id, lower(trim(nombre_dep)))',

        'CREATE UNIQUE INDEX categoria_nombre_institucion_uk '
        'ON %1$I.categoria (institucion_id, lower(trim(nombre_cat)))',

        'CREATE UNIQUE INDEX historial_transicion_ticket_creacion_uk '
        'ON %1$I.historial_transicion_ticket (ticket_id) '
        'WHERE estado_origen_id IS NULL',

        'CREATE UNIQUE INDEX version_esquema_unica_idx '
        'ON %1$I.version_esquema ((true))'
    ];

    FOR v_institucion_id IN SELECT institucion_id FROM control.institucion ORDER BY institucion_id LOOP
        v_esquema := pg_temp.nombre_esquema_tenant(v_institucion_id);

        EXECUTE format('CREATE SCHEMA %I', v_esquema);
        FOREACH v_plantilla IN ARRAY v_plantillas LOOP
            EXECUTE format(v_plantilla, v_esquema);
        END LOOP;

        -- Fail-closed: el tenant debe tener exactamente las 23 tablas de negocio.
        SELECT count(*) INTO v_conteo
        FROM information_schema.tables
        WHERE table_schema = v_esquema
          AND table_type = 'BASE TABLE';
        IF v_conteo <> 23 THEN
            RAISE EXCEPTION
                '01: el tenant % tiene % tabla(s) (esperadas 23).',
                v_esquema, v_conteo;
        END IF;
        RAISE NOTICE '01: tenant % creado con 23 tablas.', v_esquema;
    END LOOP;
END;
$tenants$;