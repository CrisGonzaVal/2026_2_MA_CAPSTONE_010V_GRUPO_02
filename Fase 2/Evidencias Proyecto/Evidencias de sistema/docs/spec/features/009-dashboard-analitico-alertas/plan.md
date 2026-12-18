# Feature 009 — Plan Técnico

Spec: [`spec.md`](spec.md), aprobada por el usuario y el reviewer (AC-1…AC-16, D-1…D-7). Este plan define la implementación técnica y sus evidencias; no amplía ni altera requisitos. No se añaden dependencias.

## 1. Enfoque técnico

### API analítica y elección de router

Crear un router de dominio `dashboard` y exponer **una sola lectura consolidada**:

| Método y ruta | Query params | Éxito | Autorización |
|---|---|---|---|
| `GET /api/v1/dashboard/` | Ninguno | `200`, `DashboardAnaliticoRespuesta` | Todos los roles para KPI/alertas; movimientos incluidos únicamente para Superadmin, Administrador y Bodeguero. Solicitante obtiene su dashboard permitido sin actividad de movimientos. |

El router se agrega al router v1 protegido por `get_current_user` en `api.py`. No se altera `/inventario/movimientos`: la matriz vigente conserva su 403 para Solicitante. Se recomienda separar el dashboard de `/inventario` porque el contrato consolida métricas de inventario, tickets y departamentos; ubicarlo bajo inventario sugeriría pertenencia funcional exclusiva y mezclaría la lectura analítica con los endpoints operativos. La consolidación evita una cascada de peticiones independientes y da una sola carga coherente al dashboard.

El contrato es único para todos los roles permitidos. Para Solicitante, `actividad_movimientos` se devuelve como lista vacía, distinguible como sección no disponible mediante un booleano `actividad_disponible: false`; para los otros roles es `true` aun si la lista está vacía. No se hace una llamada HTTP a `GET /inventario/movimientos` desde el dashboard. El permiso de `GET /api/v1/dashboard/` se declara explícitamente para los cuatro roles; las lecturas internas por rol se componen como read model y no representan un permiso nuevo sobre otros endpoints.

**Alternativa descartada:** pedir por separado inventario, tickets, departamentos y movimientos desde Angular. Eso incrementaría el número de viajes, permitiría estados parciales e incoherencias temporales entre KPI y alertas y haría que el cliente replicara las reglas de ámbito. También se descarta alojar la consolidación en `/inventario`, por no representar tickets y departamentos como responsabilidad exclusiva de inventario.

### Matriz central de permisos y ámbito

Añadir a `MATRIZ_PERMISOS` exactamente `("GET", "/api/v1/dashboard/")` con el conjunto `_TODOS` (Superadmin, Administrador, Bodeguero y Solicitante). No agregar una entrada para movimientos ni cambiar la existente: `GET /api/v1/inventario/movimientos` sigue permitido solo a `_INVENTARIO_Y_TICKETS` (Superadmin, Administrador, Bodeguero). La superficie de la ruta dashboard no concede a Solicitante acceso general al historial de movimientos.

El servicio resuelve el ámbito una sola vez con `ambito_service.alcance_institucional(db, identidad)`; `None` significa Superadmin global únicamente. Para los roles limitados, un ámbito irresoluble conserva 403. Reutilizar `filtrar_por_institucion` o aplicar equivalentes ORM/Core en cada lectura para productos/inventario/departamentos/movimientos. La institución se deriva de Departamento, y no se acepta un ámbito desde query/body/header. Para tickets se reutiliza la regla existente: Solicitante se restringe a sus `usuario_id`; Administrador/Bodeguero a tickets de su institución; Superadmin global.

La actividad se añade al read model consolidado solo tras identificar la capacidad de rol, con la regla exacta derivada de `permisos.nombre_rol_de(identidad)`: Solicitante no recibe filas ni provoca una consulta de movimientos; los otros tres roles las reciben filtradas por ámbito. La dependencia de ruta autentica y autoriza el acceso a la lectura consolidada; el control explícito en el servicio gobierna qué sección de datos se ensambla, sin sustituir la política central.

**Alternativa descartada:** autorizar los cuatro roles en el endpoint de historial existente o descargar el historial y ocultarlo en Angular. La primera modifica un permiso previo expresamente conservado; la segunda expone datos a quien puede invocar la API directamente.

### Servicio de dominio y composición de datos

Crear `dashboard_service.py` para `obtener_dashboard_analitico(db, identidad)`, que calcula el ámbito y ensambla un DTO. Mantener lógica SQL, agregación y autorización de filas en servicio; el router solo valida identidad/DB, delega y devuelve el resultado.

El servicio reutiliza `inventario_service.es_stock_critico(stock_actual, stock_minimo)` para obtener la lista de filas críticas. Esta función existente acepta valores de una fila, que es exactamente la unidad de criticidad de D-1; no reutilizar `listar_existencias(solo_criticos=True)` porque esa respuesta calcula criticidad sobre el agregado por producto y no corresponde al criterio de Feature 009. Extraer, si hace falta, un query/read helper puro en el servicio de inventario o dashboard que exponga las filas con `inventario_id`, producto, departamento, institución, `stock_actual` y `stock_minimo`, y use el predicado común.

Para mantener consistencia entre KPI de alertas y listado, formar una única lista `alertas` y derivar `total_alertas = len(alertas)`. El KPI de unidades es la suma global o institucional de `Inventario.stock_actual`; Superadmin obtiene **un solo escalar global agregado**. La observación del reviewer queda resuelta así: la “no fusión” de AC-7 aplica a filas/listados con identidad propia —alertas y actividad, cada una atribuida a institución— y no al escalar del KPI «Unidades en Stock», que por D-4 #1 es una suma única global para Superadmin. Departamentos se cuentan por registros/PK, sin depender de filas de inventario. Para todos los KPI sin filas el resultado es cero.

Los tickets activos se cuentan con join a `EstadoTicket` y condición `EstadoTicket.nombre != "Cerrado"` (comparación literal sensible a mayúsculas y sin normalización). Aplicar el alcance vigente por rol: global para Superadmin; join ticket→usuario→departamento e institución para Administrador/Bodeguero; `Ticket.usuario_id == identidad.usuario.usuario_id` para Solicitante. No exponer asunto, usuario ni detalle de tickets en el DTO de dashboard.

Los movimientos autorizados se consultan con la misma proyección enriquecida que `listar_movimientos`: `movimiento_inventario → inventario → producto + departamento + institución`, orden `fecha_movimiento DESC, movimiento_id DESC`, y un límite fijo de 10 filas. El límite solo afecta a la actividad reciente, no al KPI ni al historial existente. La institución global y cada respuesta se proyectan explícitamente, manteniendo productos homónimos separados por su `producto_id` e institución.

No cambiar `listar_movimientos()` ni su respuesta pública: permanece sin paginación y con el contrato de historial intacto. No se crea entidad, tabla, columna ni migración.

**Alternativa descartada:** calcular los KPI y criticos en Angular a partir de `/inventario/existencias`, `/stock`, `/tickets/` y movimientos. Los clientes no son frontera de ámbito, no poseen un conjunto de datos común suficiente (departamentos sin inventario) y podrían aplicar la regla de stock equivocado. También se descarta una consulta crítica por producto agregado porque ocultaría departamentos deficitarios que compensan stock de otra ubicación.

### Contrato DTO consolidado

Agregar schemas Pydantic v2 en `dashboard_schema.py`, sin `from_attributes` para las proyecciones multi-tabla/agregadas. Todos los campos de la API están en `snake_case`; los campos nullable expresan ausencia real de atribución solo si el dato no puede resolverse (caso legado inconsistente, que debe tratarse conforme al ámbito/errores y no usarse para degradar a global).

Contrato de éxito propuesto:

```text
DashboardAnaliticoRespuesta
  kpi: DashboardKpiRespuesta
    unidades_en_stock: int
    tickets_activos: int
    total_departamentos: int
    total_alertas: int
  alertas: list[AlertaStockRespuesta]
    inventario_id: int
    producto_id: int
    producto_nombre: str
    departamento_id: int
    departamento_nombre: str
    stock_actual: int
    stock_minimo: int
    institucion_id: str | null
    institucion_nombre: str | null
  actividad_disponible: bool
  actividad_movimientos: list[MovimientoDashboardRespuesta]
    movimiento_id: int
    tipo_movimiento: str
    cantidad: int
    fecha_movimiento: datetime
    producto_id: int
    producto_nombre: str
    departamento_id: int
    departamento_nombre: str
    ubicacion: str | null
    institucion_id: str | null
    institucion_nombre: str | null
```

Para roles limitados, toda fila de alerta/movimiento pertenece a la institución del actor; `institucion_id` puede acompañar la respuesta por consistencia, pero la UI solo requiere distinguir atribución global. Para Superadmin los dos campos institucionales de cada fila son obligatorios en términos de resultado y llevan el ID y nombre legible; no agrupar alertas por nombre ni combinar movimientos de productos homónimos. El escalar `kpi.unidades_en_stock` de Superadmin sí es la suma global única, no una serie por institución. Tickets y departamentos son métricas agregadas y no se exponen como registros de detalle en este contrato.

La actividad del Solicitante es `actividad_disponible: false` con `actividad_movimientos: []`. Para roles autorizados es `true`, incluso cuando no haya movimientos, en cuyo caso la lista vacía significa ausencia de registros. Este valor de presentación no otorga autorización sobre `GET /inventario/movimientos`.

Documentar en OpenAPI `200`, `401` y `403`; el endpoint no recibe query params. El 403 incluye rol no autorizado si la matriz se restringe más adelante y ámbito irresoluble para rol limitado. Mantener `status_code` explícito y una descripción que documente el rol Solicitante sin actividad, la regla crítica por fila, el desempate y el límite fijo de actividad.

### Frontend Angular

Crear `DashboardService` de feature con `obtenerDashboard(): Observable<DashboardAnalitico>` consultando solamente `GET ${URL_API}/dashboard/`. Los tipos TypeScript 1:1 con Pydantic se incorporan a `shared/interfaces/index.ts`, porque los DTO compartidos representan contratos de API y ya viven en ese índice. No extender AutenticacionService ni reutilizar servicios de inventario/tickets para disparar más llamadas.

Modificar `dashboard.component.ts` y su template. El componente carga una vez en su inicialización, guarda estado remoto en `signal()` (`cargando`, `datos`, `mensajeError`) y expone valores derivados con `computed()` cuando faciliten la plantilla. Seguir el patrón de estado y mensajes recuperables de InventarioComponent/TicketsComponent. Incluir acción de reintento si el error reemplaza los datos cargados. No usar datos de muestra en carga, error ni resultado vacío.

Reemplazar las cuatro tarjetas por la etiqueta exacta «Unidades en Stock», «Tickets Activos», «Departamentos» y «Alertas de Stock» con datos del DTO. Retirar por completo la tarjeta placeholder «Estado de Sedes Descentralizadas». Añadir el único listado de alertas actual y la sección Actividad Reciente con filas de movimientos. Si `actividad_disponible` es falso, no pintar la sección de actividad ni mostrar mensaje que sugiera que Solicitante debería ver historial; el servidor sigue imponiendo 403 al endpoint de movimientos existente. Si es verdadera y la lista es vacía, presentar un vacío explícito.

Usar clases Tailwind y markup accesible con estados visibles (texto/`role="alert"` para errores; encabezados y etiquetas con nombre). No introducir componente compartido nuevo: cada sección es específica del dashboard y por ahora tiene un único consumidor. La ruta y guard del dashboard permanecen con acceso a los cuatro roles.

**Alternativa descartada:** esconder actividad exclusivamente en frontend por `rol` mientras se llama al endpoint histórico. Además de romper la pantalla por el 403 esperado, produciría tráfico denegado y ocultaría una violación de contrato en vez de respetar la matriz.

## 2. Archivos previstos y responsabilidad

Los nombres de archivo son técnicos y no alteran el alcance funcional aprobado.

| Archivo / grupo | Responsabilidad | AC |
|---|---|---|
| `backend/app/schemas/dashboard_schema.py` (nuevo) | DTOs Pydantic v2 del KPI, alertas, movimientos y respuesta consolidada, sin entidad ORM fingida para agregados. | AC-1…AC-7, AC-13 |
| `backend/app/services/dashboard_service.py` (nuevo) | Componer KPI, lista única de críticos, actividades autorizadas, filtros de ámbito y atribución global; aplicar límite de actividad. | AC-1…AC-12 |
| `backend/app/api/v1/endpoints/dashboard.py` (nuevo) | Ruta GET del dashboard, dependencia por operación, response model, status/documentación OpenAPI y delegación. | AC-8…AC-14 |
| `backend/app/api/v1/api.py` | Registrar el router analítico en el router de negocio protegido. | AC-13 |
| `backend/app/core/permisos.py` | Añadir exclusivamente `GET /api/v1/dashboard/` para `_TODOS`; no alterar `GET /inventario/movimientos`. | AC-8…AC-11, AC-14 |
| `backend/app/services/ambito_service.py` | Preferir reutilización directa de `alcance_institucional` y helpers existentes; modificar solo si una abstracción general necesaria se demuestra compartible y no altera las reglas 007/008. | AC-8, AC-11 |
| `backend/app/services/inventario_service.py` | Reutilizar `es_stock_critico`; solo extraer helper de read model si evita duplicar una consulta/filtro y mantiene intactos contratos existentes. | AC-4, AC-5, AC-12 |
| `backend/tests/funcional/integracion/test_dashboard_analitico.py` (nuevo) | Contrato HTTP, KPI, alertas, actividad, ámbito por rol, 403 y prueba de no persistencia de alertas. | AC-1…AC-14 |
| `backend/tests/no_funcional/seguridad/test_permisos_endpoints.py` | Actualizar matriz de referencia independiente, operación de éxito/denegación y OpenAPI para total de rutas actualizado. | AC-13, AC-14 |
| `backend/tests/conftest.py` (solo si hace falta) | Extender fixtures reutilizables de instituciones, roles, departamentos y tickets sin cambiar datos/base compartidos de pruebas no relacionadas. | AC-1…AC-12 |
| `frontend/src/app/shared/interfaces/index.ts` | Interfaces TypeScript espejo del contrato Pydantic. | AC-1…AC-8, AC-13 |
| `frontend/src/app/features/dashboard/services/dashboard.service.ts` (nuevo) | Una petición HTTP tipada al endpoint consolidado. | AC-13, AC-15 |
| `frontend/src/app/features/dashboard/dashboard.component.ts` | Carga, señales de estado y presentación derivada; no decide ámbito ni autorización. | AC-1…AC-10, AC-15 |
| `frontend/src/app/features/dashboard/dashboard.component.html` | KPI reales, alertas, actividad autorizada, estados vacíos/carga/error y retiro de placeholder. | AC-1…AC-10, AC-15 |
| `frontend/src/app/features/dashboard/dashboard.component.spec.ts` (nuevo) | Contrato visual, cuatro tarjetas, retiro placeholder, rol Solicitante, carga/vacío/error y atribución. | AC-1…AC-10, AC-15 |
| `frontend/src/app/features/dashboard/services/dashboard.service.spec.ts` (nuevo) | URL/método/tipo, una sola lectura, respuesta consolidada y ausencia de ámbito enviado por cliente. | AC-8, AC-13, AC-15 |
| `docs/spec/features/009-dashboard-analitico-alertas/spec.md` | En cierre, consignar evidencia AC por AC sin modificar requisitos aprobados. | AC-1…AC-16 |
| `docs/spec/features/009-dashboard-analitico-alertas/tasks.md`, `MEMORY.md`, `docs/spec/roadmap.md` | Marcar tareas/evidencias, memoria y estado del roadmap únicamente con cierre verificado. | AC-16 |

Si durante implementación aparece que hacen falta cambios de modelo, migración, una tabla de alerta o una modificación de la semántica aprobada, detenerse: no forman parte de la spec ni están cubiertos por el plan. No instalar paquetes.

## 3. Estrategia de pruebas e integración

### Backend — pytest

1. **Servicio y read model vía HTTP:** probar solo el seam HTTP (`TestClient`), siguiendo el patrón de `tests/funcional/integracion/`; el fixture SQL puede preparar filas, pero los resultados se asertan a través del endpoint. Verificar nombres/campos del DTO y lista vacía donde corresponda.
2. **KPI:** casos con suma de unidades, stock cero, tickets en estados no cerrados/cerrado literal, departamentos sin inventario, IDs distintos con nombres homónimos y ámbito global/institucional. Asegurar que el conteo de departamento incluye solo la PK y cada PK una vez.
3. **Críticos y log único:** stock `M-1`, `M`, `M+1` y mínimo cero; múltiples departamentos para mismo producto; agregar filas y comprobar que KPI equivale exactamente a `len(alertas)`. Mutar stock en una operación real de movimiento y consultar antes/después; comprobar que no se crea tabla/fila de alerta y que la cantidad de registros de movimiento solo cambia por el movimiento esperado.
4. **Roles y aislamiento:** cuatro roles por HTTP. Solicitante puede consultar el dashboard, obtiene KPI/alertas propios del ámbito y `actividad_disponible=false`, lista vacía; petición directa a `/inventario/movimientos` sigue 403. Superadmin recibe actividad/alertas de ambas instituciones con `institucion_id` y nombre; sus agregados no mezclan objetos por homónimo y el KPI de unidades es un escalar global único. Administrador/Bodeguero reciben solo su institución. Para rol limitado sin departamento/ámbito resoluble, dashboard responde 403, nunca global.
5. **Matriz y auth:** extender prueba de inventario de operaciones, contrastando router real con matriz de referencia independiente. Comprobar autorización 200/403 por rol y 401 de sesión ausente/inválida; el movimiento conserva su conjunto vigente de roles. Revisar `/openapi.json`: ruta, `response_model`, `200`, `401`, `403`, ausencia de parámetros query y documentación de actividad/no permiso Solicitante.
6. **Suite completa:** ejecutar `cd backend && pytest`. Suite ordinaria corre SQLite en memoria y no requiere `db`; cualquier caso que dependa de PostgreSQL debe quedar explícitamente gated con `POSTGRES_TEST_URL`, pero esta feature no modifica constraints ni necesita una prueba PostgreSQL obligatoria.

### Frontend — ng test

1. `DashboardService`: `HttpTestingController` comprueba una sola petición `GET /api/v1/dashboard/`, sin `institucion_id`, encabezado de ámbito ni body; respuesta tipada se entrega sin recomputar agregados.
2. `DashboardComponent`: montar mediante respuestas controladas y verificar valores/títulos exactos de cuatro KPI, lista de alertas, movimientos y atribución global. Confirmar que no aparece «Estado de Sedes Descentralizadas» ni datos hardcodeados.
3. Solicitante: doble de `AutenticacionService.identidad` con rol Solicitante y DTO con `actividad_disponible=false`; sección de actividad no se renderiza y no hay una petición a `/inventario/movimientos`.
4. Estados: durante pendiente se ve carga; respuesta vacía muestra ceros/listas vacías; fallo presenta alerta y permite reintento sin restaurar cifras ficticias.
5. Ejecutar con Edge mediante `$env:CHROME_BIN = "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"` y `cd frontend && npx ng test --watch=false --browsers=ChromeHeadless`. No usar `npm test` a secas.

### Verificación de contrato y recorridos

- Consultar `/openapi.json` después de añadir ruta y revisar el diff/inventario de `MATRIZ_PERMISOS`; verificar en particular que no cambie el conjunto de lectura de `/inventario/movimientos`.
- En 4200, iniciar sesión con Superadmin, roles institucionales y Solicitante: comprobar números contra datos consultados, ámbito, homónimos atribuidos, críticos a nivel departamento y ausencia de actividad para Solicitante.
- Reconstruir y levantar frontend para 8080 (`docker compose -f docker-compose.yml build frontend` y luego `docker compose -f docker-compose.yml up -d frontend`) y hacer humo de la UI actualizada y flujo de carga básico. El backend mantiene su recarga por volumen.

## 4. Riesgos y mitigaciones

| Riesgo | Mitigación |
|---|---|
| Agregados y joins del dashboard elevan latencia a medida que crecen tickets/stock | Un contrato consolidado, proyecciones de columnas y filtros aplicados en SQL; limitar actividad a 10; verificar que métricas no descarguen colecciones completas a Python. Medir/inspeccionar consultas con fixture representativa. No introducir cache que vuelva obsoletas las alertas actuales. |
| Agregados Superadmin fusionan homónimos o se confunden con atribución de filas | La suma global de unidades es deliberadamente un escalar; filas de alerta y actividad incluyen IDs/nombres institucionales. Cubrir ambas semánticas en pytest con dos instituciones y homónimos. |
| KPI departamentos derivado de inventario omite departamentos vacíos | Contar `Departamento` directamente por PK dentro del ámbito, no agrupar las filas de inventario. Incluir departamento sin inventario en el fixture. |
| Stock crítico agregado difiere de criticidad por departamento | No reutilizar `ProductoExistencia.es_critico`/`solo_criticos` como definición de alertas; invocar predicado puro existente por cada fila de inventario. Probar igualdad y mínimos cero. |
| Solicitante recibe 403 por historial desde el dashboard | Endpoint consolidado omite lectura de movimientos para Solicitante y expresa `actividad_disponible=false`; template no muestra sección. Endpoint histórico sigue 403 y tiene test de regresión. |
| Cambio de matriz no coincide con operaciones expuestas o accidentalmente abre historial a Solicitante | Añadir solo el GET dashboard con `_TODOS`; mantener la matriz independiente de prueba y aserción exacta de rutas. Verificar roles efectivos sobre endpoint histórico sin cambios. |
| El nombre de estado o ID elegido cambia la cuenta de tickets cerrados | Comparar literal `EstadoTicket.nombre == "Cerrado"` para exclusión y probar variantes que no son exactamente ese nombre; no codificar `estado_id`. |
| Imagen Docker 8080 conserva build anterior o falla la ruta Angular | Cierre requiere reconstruir frontend y recrear contenedor antes del humo; registrar evidencia del build y vista servido. |
| La atribución institucional es nula por joins incompletos | joins internos conforme a FKs; tests Superadmin con dos instituciones afirman `institucion_id` y nombre por cada fila. Ámbito irresoluble de usuario limitado debe responder 403 en vez de emitir resultados globales. |
| Los estados de datos parciales vuelven a cifras ficticias | El componente consume el resultado consolidado como unidad; error vacía/retira datos anteriores y muestra error recuperable, nunca fallback de muestra. |

## 5. Cobertura de AC y evidencia esperada

| AC | Partes principales | Evidencia requerida al cierre |
|---|---|---|
| AC-1 | `dashboard_service`, esquema KPI, template | Pytest de suma dentro/fuera de ámbito y cero sin filas; test Angular verifica etiqueta exacta «Unidades en Stock» y valor. |
| AC-2 | conteo de tickets en `dashboard_service` | Pytest con estados varios, nombre literal «Cerrado», otro casing/nombre y alcance propio de Solicitante. |
| AC-3 | consulta directa de departamentos | Pytest incluye departamentos sin inventario, PK distintas con nombre homónimo, por institución y global. |
| AC-4 | query de filas críticas y predicado `es_stock_critico` | Pytest por fila en M-1/M/M+1, compensación de stock entre departamentos y producto sin inventario. |
| AC-5 | lista única `alertas` y KPI derivado `len(alertas)` | Pytest constata identidad del conjunto, el conteo de filas y la desaparición tras cruzar de vuelta el umbral. |
| AC-6 | proyección/orden de movimientos | Pytest por fecha DESC/id DESC para roles autorizados; no hay eventos ficticios/tickets y Solicitante directo recibe 403. |
| AC-7 | atribución global en filas y suma KPI global | Pytest dos instituciones y homónimos: cada alerta/movimiento tiene institución; agrega único escalar `unidades_en_stock`, sin comparación/ranking. |
| AC-8 | filtros de servicio y rol | Pytest por Administrador/Bodeguero/Solicitante, parámetros de ámbito adversariales; ninguna fila de B en respuestas limitadas. |
| AC-9 | filtro tickets según rol | Pytest con tickets de distintos usuarios en misma institución y globales; no se incluyen propios ajenos del Solicitante. |
| AC-10 | actividad consolidada y template por rol | Pytest respuesta Solicitud con actividad vacía/no disponible + 403 directo a historial; test Angular no renderiza actividad ni hace GET histórico. |
| AC-11 | resolución de ámbito | Pytest con rol limitado sin institución/departamento válido obtiene 403, sin contenido global. |
| AC-12 | lectura derivada y servicio de stock existente | Pytest mueve stock a ambos lados del mínimo, vuelve a consultar; no persiste alertas y auditoría cambia solo por movimiento real. |
| AC-13 | sin DDL/modelos; respuesta consolidada | Revisión de archivos/modelos/DDL y prueba OpenAPI de DTO exacto; no hay tabla/columna/migración nueva. |
| AC-14 | router, permisos, schemas y OpenAPI | Comparación de rutas API frente a matriz independiente, parametrización 401/403/200 y OpenAPI `GET /dashboard/`; `GET /inventario/movimientos` no cambia permisos. |
| AC-15 | componente, template, service y pruebas | Test frontend confirma carga, respuesta real simulada, vacío, error/reintento, etiqueta y placeholder ausente; recorrido visual en 4200/8080. |
| AC-16 | cierre | Todas las tareas y AC con evidencia, pytest/ng test verdes, contrato OpenAPI/matriz, recorridos 4200/8080, MEMORY y grep documental; roadmap solo tras satisfacer AGENTS §8.5. |

## 6. Cierre de feature

El plan no marca la feature como cerrada ni la fila de roadmap. Tras completar tareas:

1. `pytest` y frontend `ng test` en verde (Edge vía `CHROME_BIN`, `--watch=false --browsers=ChromeHeadless`).
2. AC en spec con evidencia, incluyendo contrato `/openapi.json`, lista de rutas contra matriz y el 403 vigente de Solicitante en actividad de movimientos.
3. Recorrido funcional en **4200** con datos reales y ámbitos Superadmin/limitados/Solicitante.
4. Ejecutar `docker compose -f docker-compose.yml build frontend`, después `docker compose -f docker-compose.yml up -d frontend`, y recorrer humo en **8080** sobre la imagen nueva.
5. Actualizar `MEMORY.md` al cerrar, y ejecutar grep de coherencia de rutas/estado según `AGENTS.md` §8.7.
6. Marcar roadmap `[x]` solo una vez satisfechas todas las verificaciones de `AGENTS.md` §8.5; la validación de cierre corresponde al flujo coordinador/reviewer.

## 7. Enmienda post-cierre (04/Dic/2026): dashboard por sede y departamento

Spec: [`spec.md`](spec.md) §10, **aprobada el 04/Dic/2026**. Este §7 es el plan técnico vigente
para **D-8…D-16 / AC-17…AC-27**; no reescribe §1–§6. La enmienda quedó **implementada y recorrida
el 04/Dic/2026 y cerrada el 05/Dic/2026** con `@reviewer` **APROBADO** (AC-27 parcial aceptado); los
AC se acreditan en `spec.md` y este plan no los marca.

**Vigencia sobre el plan histórico.** No se reabre la 017. Quedan superadas por la 017 y por §10,
solo en lo que respecta a esta enmienda:

- La fila de §1 que asigna `GET /dashboard/` a los cuatro roles y la lectura global del Superadmin.
  El contrato vigente es **Administrador, Bodeguero y Solicitante** con dashboard; el **Superadmin
  recibe 403** (017 D-9/AC-15) y su superficie es `/control/*`.
- El alcance de tickets del Solicitante «solo los suyos» y el alcance institucional del Bodeguero
  de §1/§3: pasan a **departamento actual del autor** y **sede**, respectivamente.
- Las menciones de §1 al DTO histórico con `inventario_id`/`departamento_id`: desde la 011/026 la
  fuente es `stock_sede` y el DTO vigente es el de `dashboard_schema.py` (`sede_id`/`sede_nombre`).
  La enmienda **no cambia la forma** de `DashboardAnaliticoRespuesta`.
- Las filas de §2 sobre `dashboard_schema.py`, `permisos.py` y la matriz de cuatro roles ya están
  implementadas; la enmienda no las cambia. El contrato vigente es tres roles institucionales + 403
  del Superadmin.
- Los casos de §3 que asignan dashboard al Superadmin o «solo sus tickets» al Solicitante se leen
  con §7.6; no se reabren los tests históricos.
- El cierre de §6 no aplica a la enmienda: su cierre propio está en `tasks.md` §«Cierre de la
  enmienda».

### 7.1 Alcance backend

| Rol | Unidades en stock | Tickets activos | Departamentos | Alertas | Actividad |
|---|---|---|---|---|---|
| **Bodeguero** | `stock_sede.sede_id == usuario.sede_id` | `ticket.sede_id == usuario.sede_id`, sin otras sedes ni `sede_id` nulo | `departamento.sede_id == usuario.sede_id` | `stock_sede.sede_id == usuario.sede_id` | `stock_sede.sede_id == usuario.sede_id`, top 10 |
| **Solicitante** | `stock_sede.sede_id == departamento.sede_id` (sede de su departamento) | autor con `Usuario.departamento_id == departamento.departamento_id` actual | **1** (su departamento) | `stock_sede.sede_id == departamento.sede_id` | No se invoca |
| **Administrador** | Institución: todas sus sedes | Institución: por departamento del autor; incluye `sede_id` nulo | Institución: todos los registros | Institución | Institución, top 10 |
| **Superadmin** | — | — | — | — | **403** (017); no se ejecuta el servicio |

Notas de alcance:

- **Bodeguero:** `usuario.sede_id` es la única fuente de sede, igual que 013/016/018/007. Los
  tickets se cuentan por la instantánea `ticket.sede_id` (011), no por el departamento del autor;
  se excluyen `sede_id` nulo. La institución sigue siendo la frontera externa y se aplica en
  intersección, nunca en sustitución.
- **Solicitante:** `usuario.departamento_id` es el departamento actual del actor; la sede sale de
  `departamento.sede_id`. Los tickets se cuentan por el **departamento actual del autor**
  (`Usuario.departamento_id`, 007 D-26), incluidos colegas y otros roles del departamento. El
  `total_departamentos` es **1** (D-10). No hay actividad: `actividad_disponible=false`,
  `actividad_movimientos=[]` y no se invoca `_listar_actividad`.
- **Administrador:** conserva la institución en los cinco bloques; no recibe filtro de sede.
- **Superadmin:** la frontera HTTP de la 017 responde **403** antes del servicio. No se modifica
  `_dashboard_global` ni `global_service`; su prueba es histórica y no es evidencia de esta
  enmienda. No se reabre la 017.
- **Sin parámetros del cliente:** el endpoint no gana query params; el ámbito se deriva solo de la
  identidad y de la sesión del tenant.
- **Coherencia:** 007 (tickets por sede/departamento), 011/026 (`stock_sede`, `ticket.sede_id`),
  016 (badge por sede/dueño, sin cambios), 018 (inventario por sede), 017 (Superadmin 403), 010
  (aislamiento por esquema, sin cambios).

### 7.2 Servicio

`obtener_dashboard_analitico(db, identidad)` conserva la estructura de una lectura y añade una
resolución de alcance por rol antes de componer el DTO:

1. `institucion_id = ambito_service.alcance_institucional(db, identidad)`; si el rol es limitado y
   no se resuelve, **403** (009 AC-11/007 D-4). `None` solo para Superadmin, que no llega por HTTP.
2. `rol = permisos.nombre_rol_de(identidad)`, con literales exactos `Bodeguero`/`Solicitante`.
3. **Bodeguero:** `sede_id = identidad.usuario.sede_id`. Si es `None`, devolver un DTO vacío
   (`_dashboard_vacio`) con `actividad_disponible=True`, sin consultas ni `IS NULL`, y sin fallback
   a la institución.
4. **Solicitante:** resolver `departamento = db.get(Departamento, identidad.usuario.departamento_id)`.
   Si no existe → **403** de 007 D-31. Si `departamento.sede_id is None` → **409** con
   `{"detail": "El departamento del solicitante no tiene una sede asignada"}`. Si existe, fijar
   `sede_id = departamento.sede_id`, `departamento_id = departamento.departamento_id` y
   `total_departamentos_fijo = 1`.
5. **Administrador:** sin `sede_id` ni `departamento_id`; el ámbito es la institución.
6. Pasar el alcance a los helpers:
   - `_sumar_unidades_en_stock(db, institucion_id, sede_id=None)`: conserva la suma
     `coalesce(sum(StockSede.stock_actual), 0)`, el filtro institucional y añade
     `StockSede.sede_id == sede_id` cuando no es `None`.
   - `_contar_tickets_activos(db, identidad, institucion_id, sede_id=None, departamento_id=None)`:
     conserva el `count()` con join a `EstadoTicket` y la exclusión literal
     `NOMBRES_ESTADOS_NO_ACTIVOS = ("Cerrado", "Anulado")`; para Bodeguero añade
     `Ticket.sede_id == sede_id` **junto con** el filtro institucional existente; para Solicitante
     cambia `Ticket.usuario_id == actor` por join a `Usuario` y
     `Usuario.departamento_id == departamento_id`; para Administrador no cambia.
   - `_contar_departamentos(db, institucion_id, sede_id=None, fijo=None)`: si `fijo` no es `None`
     devuelve `fijo` (Solicitante = 1); para Bodeguero añade `Departamento.sede_id == sede_id` y
     conserva el conteo por PK con los departamentos sin stock; para Administrador no cambia. No se
     agrega filtro `activo`.
   - `_listar_alertas(db, institucion_id, sede_id=None)`: conserva la proyección
     `stock_sede → producto/categoria → sede → institución`, el orden por `stock_sede_id`, la
     exclusión de productos/categorías retirados y `es_stock_critico` por fila; añade
     `StockSede.sede_id == sede_id` cuando aplica. `total_alertas = len(alertas)`.
   - `_listar_actividad(db, institucion_id, sede_id=None)`: conserva la subquery, el orden
     `fecha_movimiento DESC, movimiento_id DESC` y el límite 10; añade
     `actividad.c.sede_id == sede_id` para Bodeguero. El Solicitante no la invoca.
   - `_dashboard_global`: se conserva sin cambios funcionales; sus llamadas usan los nuevos
     parámetros con `None`. No es una ruta HTTP de esta enmienda.
7. `actividad_disponible = not _es_solicitante(identidad)`; para Bodeguero sin sede es `True` con
   lista vacía. El dashboard sigue siendo una sola lectura consolidada.

**Sin N+1:** cada bloque se resuelve con **una** consulta/proyección; el departamento del
Solicitante se resuelve con un `db.get` y `total_departamentos=1` no consulta la sede. El DTO vacío
del Bodeguero sin sede se arma sin consultas. Las alertas se evalúan en Python sobre una única
proyección, como hoy. No se descargan tickets ni colecciones de movimientos a Python.

**Qué no se toca:** `dashboard_schema.py`, `permisos.py`, `ambito_service.alcance_institucional`,
`inventario_service.es_stock_critico`, la fuente `stock_sede`, la criticidad, el top 10, el DTO y
la matriz. El 403 del Superadmin ya está en la matriz/endpoint de la 017.

### 7.3 Bordes

- **Bodeguero sin `usuario.sede_id`, institución resoluble:** **200** con
  `unidades_en_stock=0`, `tickets_activos=0`, `total_departamentos=0`, `total_alertas=0`,
  `alertas=[]`, `actividad_disponible=true` y `actividad_movimientos=[]`. No se usa
  `sede_id IS NULL`, no se cae a la institución y no se devuelve 403/409. El frontend muestra el
  aviso informativo (sin `role="alert"`).
- **Solicitante sin `usuario.departamento_id`:** **403** de 007 D-31; sin `200 []` ni ceros; no se
  muestra dashboard.
- **Solicitante con departamento y `departamento.sede_id` nulo:** **409** con
  `{"detail": "El departamento del solicitante no tiene una sede asignada"}`; se documenta en
  `responses`; no hay 200 parcial con stock/alertas en cero ni fallback. La UI lo muestra como
  error de ámbito (`role="alert"` + «Reintentar»), no como aviso.
- **Institución no resoluble para rol limitado:** **403** vigente; nunca global.
- **Id/ticket inexistente:** no aplica; el dashboard no recibe id de recurso ni resuelve un ticket
  concreto. No se añade lógica 404.

### 7.4 Contrato

- `GET /api/v1/dashboard/` sigue siendo **una** operación; matriz **77** y `/openapi.json` **79**;
  sin endpoint, query param, DTO, campo, rol ni capacidad nuevos.
- `DashboardAnaliticoRespuesta` y sus DTO anidados **no cambian de forma**; se mantienen
  `sede_id`/`sede_nombre` de `AlertaStockRespuesta` y `MovimientoDashboardRespuesta`.
- Solo cambian las **descripciones** de la operación y la respuesta **409** en `responses` (con el
  `detail` de arriba). El 403 del Superadmin se conserva y el OpenAPI sigue publicando
  200/401/403/409.
- `permisos.py` no cambia: `GET /api/v1/dashboard/` ya está para Administrador, Bodeguero y
  Solicitante, con Superadmin fuera (017). `test_permisos_endpoints.py` se ejecuta como regresión,
  no se reabre ni se modifica por la enmienda.
- No hay DDL, semilla, modelo, entidad ni migración; las **22** entidades, **26/23** tablas y el
  token `016.1` quedan intactos. No se introduce persistencia de alertas ni se añaden dependencias.

### 7.5 Frontend

Archivos: `dashboard.component.ts`, `dashboard.component.html` y `dashboard.component.spec.ts`.
`DashboardService`, `shared/interfaces`, `roles.ts` y `app.routes.ts` **no cambian**.

- `DashboardComponent` inyecta `AutenticacionService` y expone la identidad como señal. Deriva una
  nota/aviso de alcance con `computed()`:
  - Bodeguero con sede: «Datos de tu sede: {sede.nombre}.»
  - Solicitante con departamento y sede: «Tickets de tu departamento: {departamento.nombre}; stock
    y alertas de la sede: {sede.nombre}.»
  - Bodeguero sin sede: aviso informativo «Tu usuario no tiene una sede asignada. Los indicadores
    aparecen en cero hasta que un administrador te asigne una sede.», sin `role="alert"` ni
    «Reintentar».
  - Administrador: sin nota. Superadmin: no monta el dashboard; `/dashboard` está retirado y su
    entrada es `/control/dashboard` (017).
- El callback de error de `cargar()` recibe `HttpErrorResponse` y mapea por `status`:
  - 403 del Solicitante: «Tu usuario no tiene un departamento asignado. El dashboard no está
    disponible hasta que un administrador te asigne uno.»
  - 409 del Solicitante: «La sede de tu departamento no está asignada. El dashboard de stock y
    alertas no está disponible hasta que un administrador la asigne.»
  - Ambos usan el estado de error existente (`role="alert"`, botón «Reintentar») y **no** muestran
    el `detail` crudo. El resto de errores conserva el mensaje recuperable actual. El refresco
    silencioso de la 028 conserva su comportamiento (no sustituye datos ni publica error global).
- El template añade la nota/aviso junto al encabezado, sin selector, sin filtro, sin parámetro y
  sin clave nueva de icono (si se usa icono, sale de `ICONOS` y `app-icono`). Mantiene carga,
  vacío, alertas, actividad autorizada, accesibilidad y Tailwind.
- `dashboard.component.spec.ts`: se amplía la identidad auxiliar con `sede`/`departamento` y
  nombres; la identidad por defecto deja de ser `Superadmin` y pasa a una con dashboard
  (`Administrador`) para los casos generales. Casos nuevos:
  - nota del Bodeguero y del Solicitante con nombres;
  - sin selector/desplegable y sin params;
  - Bodeguero sin sede: aviso + KPI en cero + `[role="alert"]` ausente + sin «Reintentar»;
  - Solicitante 403: `flush({detail: …}, {status: 403})` + texto exacto en `[role="alert"]` +
    dashboard no renderizado;
  - Solicitante 409: ídem con el detalle de sede;
  - Administrador sin nota; Solicitante sin actividad y `httpMock.expectNone('/inventario/movimientos')`.
  - La retirada del Superadmin se remite a `superficies-retiradas.spec.ts` y `app.routes.spec.ts`
    (017); no se duplica.
- `dashboard.service.spec.ts` se mantiene como regresión: una sola lectura, sin params/headers/body
  de ámbito.

### 7.6 Tests y TDD

**Rojo primero.** Antes de tocar el servicio/endpoint/componente, ajustar las pruebas para que
fallen por la capacidad ausente, no por fixtures ni sintaxis.

Backend HTTP (`tests/funcional/integracion/test_dashboard_analitico.py`):

- Bodeguero por sede en los cinco bloques; Solicitante por departamento/sede; Admin institución;
  Superadmin **403**; no fuga entre sedes/departamentos/instituciones; parámetros adversariales
  ignorados; 200/403/409; `get` sin params.
- Cambian: `test_kpi_tickets_activos_solicitante_cuenta_solo_los_propios` (propios 2 → departamento
  4 en el fixture); `test_rol_limitado_solo_ve_su_institucion_y_el_parametro_ajeno_se_ignora`
  (Bodeguero con sede y cifras de sede); `test_cruce_de_umbral_por_movimiento_real_no_persiste_alertas`
  (Bodeguero 2/3 → 1/2); `test_kpi_tickets_activos_excluye_solo_el_nombre_literal_cerrado` (añadir
  `Anulado`, 013 D-12/AC-22).
- `test_dashboard_permite_a_los_tres_roles_institucionales` y
  `test_dashboard_solicitante_no_expone_actividad` usan `datos_base`, cuyo departamento tiene
  `sede_id=NULL`; con 409 obligatorio el Solicitante no recibe 200. Sembrar la sede con
  `asegurar_sede_de_departamento` de `_soporte_sede_011.py` (o usar `escenario_kpi`, que ya tiene
  sedes) para conservar los casos 200; añadir un caso específico de departamento sin sede que
  espere **409** con el `detail`.
- `test_dashboard_superadmin_*` siguen **403** y no se tocan. `test_permisos_endpoints.py` no se
  modifica: se ejecuta como regresión de matriz **77** y OpenAPI **79**.
- El test OpenAPI del dashboard (`test_openapi_del_dashboard_declara_200_y_response_model`) añade
  la respuesta **409** y comprueba que el `detail`/respuesta está documentado; no cambia el conteo
  de operaciones.

Backend servicio (`tests/funcional/integracion/test_dashboard_service.py`):

- Cambiar `test_tickets_activos_solicitante_cuenta_solo_los_propios` a departamento (incluye
  colegas/otros roles) y cubrir el 409 de departamento sin sede y el 200/vacío del Bodeguero sin
  sede.
- Cubrir el filtro de sede en los cinco helpers, el `total_departamentos=1` del Solicitante y la
  intersección institucional. `test_alcance_institucional_global_para_superadmin` queda como prueba
  histórica del servicio global; no se usa como evidencia HTTP.

Frontend (`dashboard.component.spec.ts`): casos de §7.5; `DashboardService` spec sin cambios.
Comandos: `cd backend && pytest`; `cd frontend && npx ng test --watch=false
--browsers=ChromeHeadless` (Edge con `CHROME_BIN`) y `npx ng build`.

### 7.7 Manual y evidencia

- Recrear la semilla (`docker compose -f docker-compose.yml down -v` + `up -d`) y recorrer en
  **4200**: Bodeguero **12** (Sede Maipu): **452/2/3/1** y actividad **3**; Solicitante **16**
  (`ri.nilo@duocuc.cl`, dep. 6, `usuario.sede_id=NULL`): **452/0/1/1**, sin actividad; Admin **13**:
  **572/6/7/3**; Superadmin: **403** sin dashboard. Confirmar que el Solicitante 16 usa la sede de
  su departamento (2), no `usuario.sede_id`.
- **8080:** esta enmienda cambia componente y template, así que **exige reconstruir** la imagen
  (`docker compose -f docker-compose.yml build frontend` + `up -d frontend`) antes del humo. No es
  un cambio backend-only. Sin rebuild, 8080 muestra la vista anterior y no acredita AC-26.
- Evidencia propia:
  `docs/spec/features/009-dashboard-analitico-alertas/evidencia/enmienda-dashboard-sede-departamento.md`,
  con comandos, resultados, cifras, notas de rol y desviaciones.

### 7.8 Archivos previstos y responsabilidad

| Archivo / grupo | Responsabilidad | AC |
|---|---|---|
| `backend/app/services/dashboard_service.py` | Resolver alcance por rol; filtros opcionales de sede/departamento; DTO vacío del Bodeguero sin sede; 403/409; conservar una consulta por bloque. | AC-17…AC-24 |
| `backend/app/api/v1/endpoints/dashboard.py` | Actualizar descripciones de alcance; añadir 409 a `responses`; sin params/DTO nuevos; conservar 403 Superadmin. | AC-24, AC-25 |
| `backend/app/schemas/dashboard_schema.py` | **Sin cambios**; confirmar que la forma del DTO se conserva. | AC-25 |
| `backend/app/core/permisos.py` | **Sin cambios**; matriz 77 y Superadmin fuera (017). | AC-22, AC-25 |
| `backend/tests/funcional/integracion/test_dashboard_analitico.py` | Casos HTTP de alcance, bordes, 409, Superadmin 403 y OpenAPI 409. | AC-17…AC-25 |
| `backend/tests/funcional/integracion/test_dashboard_service.py` | Casos de servicio por sede/departamento, `total_departamentos=1` y bordes. | AC-17…AC-24 |
| `backend/tests/no_funcional/seguridad/test_permisos_endpoints.py` | **Sin cambios**; regresión de 77/79 y dashboard de tres roles. | AC-22, AC-25 |
| `frontend/src/app/features/dashboard/dashboard.component.ts` | Identidad, nota/aviso, mapeo 403/409 y estado existente. | AC-26 |
| `frontend/src/app/features/dashboard/dashboard.component.html` | Nota/aviso, error de ámbito y no selector; Tailwind/accesibilidad. | AC-26 |
| `frontend/src/app/features/dashboard/dashboard.component.spec.ts` | Identidades con sede/departamento, textos exactos, 403/409 y ausencia de selector. | AC-21, AC-26 |
| `frontend/src/app/features/dashboard/services/dashboard.service.spec.ts` | **Sin cambios**; regresión de una lectura sin ámbito. | AC-25, AC-26 |
| `frontend/src/app/core/auth/roles.ts`, `frontend/src/app/app.routes.ts` | **Sin cambios**; la 017 ya retira el dashboard al Superadmin. | AC-22, AC-26 |
| `docs/spec/features/009-dashboard-analitico-alertas/evidencia/enmienda-dashboard-sede-departamento.md` | Evidencia propia de la enmienda (se crea al implementar). | AC-27 |

### 7.9 Cobertura AC de la enmienda

| AC | Partes principales | Evidencia esperada |
|---|---|---|
| AC-17 | `_sumar_unidades_en_stock`, `_contar_departamentos`, `_listar_alertas`; sede del Bodeguero | Pytest HTTP/servicio con dos sedes y sede sin stock pero con departamento; Bodeguero 452/3/1. |
| AC-18 | `_contar_tickets_activos` Bodeguero por `Ticket.sede_id` | Pytest con dos sedes y `sede_id` nulo; Bodeguero 2, Admin 6. |
| AC-19 | `_listar_actividad` por `stock_sede.sede_id` | Pytest con movimientos en dos sedes; orden/límite; manual Maipu. |
| AC-20 | Tickets del Solicitante por `Usuario.departamento_id` | Pytest con colegas/otros roles y otros departamentos; 2→4. |
| AC-21 | Unidades/alertas por sede del departamento; `total_departamentos=1`; sin actividad | Pytest + componente; semilla 452/0/1/1. |
| AC-22 | Admin institución; Superadmin 403 | Regresión HTTP/matriz; `test_superadmin_*` verdes y 77/79. |
| AC-23 | Sin fuga y sin parámetros de ámbito | Pytest con `?sede_id`/`?departamento_id`/`?institucion_id` ignorados; dos sedes/departamentos. |
| AC-24 | Bordes 200/0, 403, 409 | Pytest HTTP/servicio con identidades fabricadas; `detail` 409; aviso no error. |
| AC-25 | Contrato 77/79, DTO intacto, 409 documentado | `app.openapi()`, matriz, diff de DTO/modelo; `test_permisos_endpoints.py` sin cambios. |
| AC-26 | Nota/aviso/errores 403/409 y no selector | `dashboard.component.spec.ts` con identidades y `flush` 403/409; `ng test`/`ng build`. |
| AC-27 | Suites, manual, evidencia, cierre documental | `pytest`, `ng test`, `ng build`, 4200/8080, evidencia y grep §8.7. |

### 7.10 Riesgos y mitigaciones de la enmienda

| Riesgo | Mitigación |
|---|---|
| `datos_base` tiene departamento sin sede y los tests 200 se vuelven 409 | Sembrar con `asegurar_sede_de_departamento` o usar `escenario_kpi`; añadir un caso 409 explícito. |
| El Bodeguero sin sede cae a `IS NULL` o a la institución | Cortocircuito a DTO vacío antes de consultar; test de ceros y `[role="alert"]` ausente. |
| El filtro de sede se aplica en lugar del institucional | Intersección explícita en los cinco helpers; prueba con dos instituciones/sedes y arnés de ids coincidentes. |
| El 409 no queda documentado o se confunde con 403 | `responses` 409 con `detail`; AC-24/AC-25; prueba OpenAPI. |
| El frontend muestra el `detail` técnico o trata el aviso como error | Mensajes propios y `role="alert"` solo en 403/409; aviso informativo sin `role="alert"`. |
| Se reabre la 017 o se modifica la matriz | No tocar `permisos.py`; Superadmin 403 se ejecuta como regresión. |
| 8080 sirve una plantilla vieja | Rebuild obligatorio por cambio de componente/template y humo con bundle nuevo. |
| N+1 o descarga de tickets | Una consulta por bloque; `db.get` de departamento; sin bucles por ticket; tests/inspección. |

### 7.11 Cierre de la enmienda

No se declara cerrada en este plan. El cierre exige todas las tareas `E04D-*` de `tasks.md` en
`[x]`, AC-17…AC-27 con evidencia en la spec, `pytest`, `ng test`, `ng build`, contrato 77/79,
4200/8080 con la semilla y la evidencia propia. `roadmap.md`/`MEMORY.md` se actualizan solo al
final, después de la verificación y la validación del reviewer; no antes.
