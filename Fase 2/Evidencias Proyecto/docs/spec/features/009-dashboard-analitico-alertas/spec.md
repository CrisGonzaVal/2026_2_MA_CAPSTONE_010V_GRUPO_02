# Feature 009: Dashboard analítico de stock crítico y log de alertas

**Estado:** cerrada (16 AC); enmienda post-cierre §10 **validada por `@reviewer` (APROBADO, 05/Dic/2026) y cerrada**, con AC-17…AC-26 acreditados y AC-27 parcial aceptado (usuario 16 no observado en UI; usuario 11 + SQL/tests)
**Release:** 2.0 — Sprint 4  
**Tipo:** Consulta analítica y alertas de inventario

## 1. Problema

El dashboard actual presenta cifras de ejemplo para productos en stock, tickets activos, departamentos y alertas, además de una actividad reciente ficticia. No existe una lectura consolidada que permita a cada actor tomar decisiones a partir de los datos operativos reales, identificar departamentos con existencias críticas y consultar movimientos recientes de inventario.

Desde la Feature 008 los datos están particionados por institución. Cualquier métrica, alerta o actividad debe respetar ese aislamiento: Superadmin consulta el conjunto global con atribución institucional; los demás roles, solo su institución, y el Solicitante mantiene las restricciones de visibilidad propias de su rol para los datos que no son inventario.

## 2. Objetivo

Reemplazar las métricas y la actividad de muestra del dashboard por datos reales del sistema, presentar existencias críticas a nivel de departamento y ofrecer un log consultable de alertas derivado del estado actual del inventario, sin duplicar la auditoría inmutable de movimientos ni persistir alertas redundantes.

## 3. Alcance

### Dentro

- Sustituir los cuatro KPI de muestra por datos reales: unidades totales en stock, tickets activos, departamentos del ámbito y filas de inventario críticas.
- Mostrar movimientos reales de inventario en la sección «Actividad Reciente», ordenados del más reciente al más antiguo y solo para los roles autorizados por la matriz vigente.
- Retirar el placeholder «Estado de Sedes Descentralizadas», que no presenta datos reales.
- Exponer un único listado de filas departamento-producto actualmente críticas, denominado «log de alertas» y usado tanto por el KPI de alertas como por el listado visible.
- Aplicar el ámbito institucional en servidor: Superadmin ve datos globales, atribuidos a institución; Administrador, Bodeguero y Solicitante ven solo los datos de su institución.
- Mantener las limitaciones existentes del Solicitante para tickets, usuarios y demás datos; los KPIs no deben revelar tickets ajenos a su institución ni detalle personal innecesario.
- Permitir que todos los roles que ya acceden al dashboard consulten KPI y alertas conforme a sus ámbitos vigentes; la actividad de movimientos se limita a los roles autorizados actualmente y no amplía el permiso denegado al Solicitante.
- Conservar la definición de stock mínimo existente en cada producto y aplicarla a cada fila de inventario asociada a un departamento.
- Mantener el log de alertas como lectura derivada del inventario actual; no persistir eventos de alerta ni crear una entidad nueva para ello.
- Presentar estados útiles de carga, resultado vacío y fallo de consulta, sin volver a mostrar números de muestra como si fueran datos reales.
- Dejar el alcance institucional expresado de forma que una futura relación entre institución, sede y departamento pueda adoptarse sin cambiar el significado de esta funcionalidad; la entidad Sede no se incorpora aquí.

### Fuera

- Crear la entidad Sede o cambiar la relación actual entre institución y departamento; la gestión por sede se definirá en una feature posterior.
- Cambiar el modelo de datos existente o añadir tablas/columnas de alertas. La Feature 009 no requiere tabla nueva: las alertas se derivan de `inventario`, `producto` y `departamento`.
- Guardar historial de alertas ya resueltas, estados de lectura, acuse, asignación, notificación o ciclo de vida de alertas.
- Enviar notificaciones por correo, mensajería, push o procesos programados.
- Configurar umbrales distintos por departamento, institución o usuario, ni modificar `stock_minimo` desde el dashboard.
- Alterar el flujo de tickets, el despacho, la auditoría de movimientos o sus reglas transaccionales.
- Añadir filtros interactivos, exportación, vista comparativa entre instituciones, contrastes o rankings entre sedes, o periodos históricos al dashboard. La atribución institucional de cada registro global que ve Superadmin sí está dentro del alcance (AC-7); lo excluido es la comparación interactiva entre instituciones.
- Cambiar la autenticación Clerk, los roles existentes o reimplementar la política de permisos de las Features 007 y 008.

## 4. Actores

- **Superadmin**: consulta KPI, stock crítico y actividad en todas las instituciones, con cada registro atribuido a su institución; los agregados no fusionan registros homónimos entre instituciones.
- **Administrador Institucional (`Administrador`)**: consulta métricas, alertas y movimientos de la institución derivada de su departamento.
- **Bodeguero**: consulta métricas, alertas y movimientos de la institución derivada de su departamento.
- **Solicitante**: consulta KPI y alertas de inventario de su institución; no ve actividad de movimientos, cuyo acceso permanece denegado por la matriz vigente. Los conteos de tickets no revelan tickets ni información de usuarios fuera de los permisos actuales. No obtiene nuevas capacidades de gestión.

## 5. Decisiones

### D-1 — Stock crítico evaluado por fila de departamento

Una fila de inventario es crítica si `stock_actual <= producto.stock_minimo`. La comparación se realiza por cada pareja departamento-producto, no sobre la suma del producto en toda la institución. La igualdad con el mínimo es crítica; una fila con stock cero también lo es cuando el mínimo es cero. Un producto sin fila de inventario no constituye una alerta departamental.

**Por qué:** la consulta debe señalar dónde está el déficit, incluso cuando el stock de otros departamentos haga que el agregado institucional parezca suficiente. Esta definición reutiliza el umbral de dominio ya existente (`producto.stock_minimo`) y el vínculo operativo actual de inventario con departamento.

### D-2 — Log de alertas como vista derivada, sin persistencia

El log representa las filas de inventario que cumplen actualmente la regla de criticidad. Una fila entra en la vista al quedar bajo o en el mínimo y deja de aparecer cuando una entrada u otra operación deja su stock sobre el mínimo. No se crea tabla de alertas ni se almacena un evento separado.

**Por qué:** `movimiento_inventario` ya conserva de forma inmutable la auditoría de cada cambio de stock. Persistir además alertas que reflejan el mismo estado duplicaría información y exigiría resolver transiciones, deduplicación y cierre; el roadmap pide un log consultable, no un historial de notificaciones.

### D-3 — Ámbito analítico idéntico al aislamiento institucional existente

El servidor aplica el ámbito autenticado en todas las lecturas analíticas. Superadmin tiene lectura global y cada registro de inventario/actividad incluye atribución institucional suficiente para distinguir datos. Administrador, Bodeguero y Solicitante quedan limitados a su institución derivada; el ámbito no se acepta como autorización desde parámetros del cliente. Los datos de tickets respetan adicionalmente el alcance por rol vigente, incluido que Solicitante solo cuenta sus propios tickets cuando corresponda.

**Por qué:** el dashboard no puede ser una vía alternativa para eludir el aislamiento de la Feature 008 ni las restricciones de tickets de la 007. La presentación de Angular informa y organiza, pero la autorización es responsabilidad del servidor.

### D-4 — Cuatro KPI con significado explícito

Los KPI quedan definidos así:

1. **Unidades en Stock:** suma de unidades `stock_actual` de las filas de inventario dentro del ámbito aplicable. La etiqueta visible exacta es «Unidades en Stock» y no implica conteo de productos distintos.
2. **Tickets activos:** tickets del ámbito cuyo `estado_ticket.nombre` no es exactamente «Cerrado»; cada ticket se cuenta una vez. Para Solicitante, solo se consideran sus propios tickets. Los agregados globales de Superadmin no fusionan registros entre instituciones; la actividad y cada fila de detalle sí llevan la atribución institucional correspondiente.
3. **Departamentos:** cantidad de registros de departamento (cada PK cuenta una vez) pertenecientes al ámbito, incluidos los que no tienen filas de inventario. Para Superadmin, cuenta todos los registros globales; departamentos homónimos de instituciones distintas cuentan por separado.
4. **Alertas de stock:** cantidad de filas departamento-producto críticas según D-1; una pareja crítica en dos departamentos cuenta como dos alertas.

Los conteos sin filas devuelven cero. Las métricas se calculan sobre datos reales en cada consulta y no se presentan valores ficticios.

**Por qué:** se preservan las cuatro tarjetas que ya comunica la interfaz, aclarando la etiqueta, unidades y reglas de conteo para que su resultado sea verificable y no dependa de interpretaciones del cliente.

### D-5 — Actividad reciente basada en auditoría de movimientos

La sección «Actividad Reciente» presenta movimientos de inventario existentes, con tipo, cantidad, fecha, producto, departamento y atribución institucional para el alcance global. Se ordenan por fecha descendente y, ante empate, por identificador descendente. Solo la consultan Superadmin, Administrador y Bodeguero, conforme a la matriz vigente; Solicitante no accede a esta actividad. La lista se limita a una cantidad reciente fija, definida en el contrato de consulta durante la planificación; no es un historial editable ni sustituye la consulta de auditoría.

**Por qué:** los movimientos son la fuente auditable e inmutable de entradas y salidas. Los tickets son otro flujo con semántica y autorización distintas; mezclarlos produciría un registro heterogéneo y duplicaría decisiones sobre eventos y campos que no son movimientos de stock.

### D-6 — Sin tabla nueva ni cambio del modelo relacional

La feature no añade entidades, tablas, columnas ni relaciones. El log de alertas se obtiene combinando las filas actuales de inventario con su producto, departamento e institución; la actividad procede de `movimiento_inventario` y sus relaciones ya existentes.

**Por qué:** ambos resultados son proyecciones de datos presentes. No existe un requisito de conservar alertas resueltas ni de crear una configuración nueva que justifique alterar el modelo vigente de 12 entidades 3NF.

### D-7 — La futura Sede no se anticipa en esta entrega

La unidad de localización analítica de esta feature es el departamento, de acuerdo con el modelo vigente. La futura entidad Sede y la gestión exclusiva por sede quedan fuera; la evolución deberá mantener la capacidad de identificar dónde está la fila crítica y volver a validar el ámbito y el significado del KPI.

**Por qué:** todavía no existe una decisión aprobada de modelo ni contrato para Sede. Añadirla anticipadamente impediría delimitar con certeza las relaciones, permisos y reglas de gestión de esa futura feature. Este documento no presupone cómo se implementará.

## 6. Reglas del flujo y ámbito de datos

### Reglas de lectura analítica

- Todos los datos del dashboard se derivan de registros persistidos; no hay valores predeterminados de demostración que se presenten como métricas.
- Los agregados de stock usan filas de `inventario` dentro del ámbito; no se suman datos de otra institución para usuarios limitados.
- Los críticos son filas de inventario con `stock_actual <= producto.stock_minimo`. Los productos sin inventario no generan alerta.
- El total KPI de alertas cuenta filas, no productos únicos. El listado identifica el departamento, producto, stock actual, stock mínimo e institución cuando aplique.
- El KPI de departamentos cuenta registros por su identidad (PK), incluidos departamentos sin inventario; homónimos de instituciones distintas cuentan separadamente.
- El KPI de tickets activos cuenta únicamente tickets cuyo `estado_ticket.nombre` no es exactamente «Cerrado». La consulta respeta el ámbito de tickets por rol.
- La actividad reciente incluye únicamente movimientos de inventario persistidos, no altas/cambios de tickets ni registros fabricados a partir del estado actual. Solicitante no la consulta porque su permiso vigente para `GET /inventario/movimientos` es denegado.
- La falta de datos produce listas vacías y métricas cero. Un fallo de lectura se comunica como error recuperable y no se sustituye por datos de muestra.

### Ámbito por rol

| Rol | KPI y alertas de inventario | Tickets activos | Actividad de movimientos |
|---|---|---|---|
| Superadmin | Globales; los registros no se fusionan entre instituciones | Global, agregado | Global, cada movimiento atribuido a institución |
| Administrador | Solo su institución | Tickets de su institución | Solo su institución |
| Bodeguero | Solo su institución | Tickets de su institución | Solo su institución |
| Solicitante | Solo su institución | Solo sus propios tickets | No disponible; conserva la denegación vigente |

Para roles limitados, un ámbito institucional que no pueda resolverse se deniega con 403 conforme a 007/008; nunca se interpreta como global. No se aceptan `institucion_id` ni departamento proporcionados por el cliente como autoridad para ampliar lecturas. Los permisos efectivos de cada operación analítica se incorporan a la matriz central; estar autenticado o ver la ruta en Angular no sustituye dicha autorización.

### Persistencia y trazabilidad

- No se inserta, actualiza ni elimina un registro de alerta al cambiar stock.
- Cada variación de stock continúa registrándose exclusivamente mediante la auditoría existente `movimiento_inventario`, conforme a la Constitución.
- Si una actualización de stock deja una fila por debajo o sobre el umbral, la siguiente lectura refleja ese estado actual; no se reconstruye una transición histórica de alerta.

## 7. Criterios de aceptación

### Datos y métricas

- **AC-1** DADO un conjunto de filas de inventario persistidas dentro del ámbito, CUANDO se consulta el dashboard, ENTONCES la tarjeta lleva exactamente la etiqueta «Unidades en Stock» y muestra la suma de `stock_actual` de esas filas, sin incluir otras instituciones para roles limitados; si no hay filas, muestra cero.
  - **Verificado:** Backend HTTP `tests/funcional/integracion/test_dashboard_analitico.py::test_kpi_unidades_en_stock_suma_solo_las_filas_del_ambito` (INSTA 30 = 9+10+11+0; INSTB 3, sin fuga de ámbito) y `::test_superadmin_unidades_en_stock_es_un_escalar_global_unico` (`unidades_en_stock` es `int` 33, escalar global único); `::test_dashboard_sin_datos_devuelve_ceros_y_listas_vacias` (cero sin filas). Servicio `tests/funcional/integracion/test_dashboard_service.py::test_unidades_en_stock_suma_solo_el_ambito` (30/3/33) y `::test_sin_datos_devuelve_ceros_y_listas_vacias`. Frontend `dashboard.component.spec.ts` «AC-1: las cuatro tarjetas usan sus etiquetas exactas» (incluye «Unidades en Stock») y «AC-1: muestra los valores numéricos del DTO». Comandos: `pytest` 540 passed / 0 failed / 5 skipped; `ng test` 172 SUCCESS / 0 FAILED.
- **AC-2** DADO que existen tickets con varios valores de estado, CUANDO se consulta el KPI de tickets activos, ENTONCES cuenta una vez cada ticket visible cuyo `estado_ticket.nombre` no sea exactamente «Cerrado» y excluye los que sí tengan ese nombre, sin depender de ID fijo. Para Solicitante cuenta solo los tickets propios; sin tickets visibles devuelve cero.
  - **Verificado:** Backend `tests/funcional/integracion/test_dashboard_analitico.py::test_kpi_tickets_activos_excluye_solo_el_nombre_literal_cerrado` (INSTA = 4: excluye solo el nombre exacto «Cerrado»; «cerrado»/«CERRADO»/«Cancelado»/«EnCurso» cuentan) y `::test_kpi_tickets_activos_solicitante_cuenta_solo_los_propios` (Solicitante = 2, solo los propios). Servicio `tests/funcional/integracion/test_dashboard_service.py::test_tickets_activos_excluye_solo_el_nombre_literal`. El conteo se hace en SQL (`select(count())` con join a `EstadoTicket` y `nombre != "Cerrado"`), sin id fijo.
- **AC-3** DADO que existen departamentos, incluidos departamentos sin inventario y departamentos homónimos en instituciones distintas, CUANDO se consulta el dashboard, ENTONCES el KPI cuenta cada registro de departamento por su PK dentro del ámbito; los roles limitados cuentan su institución y Superadmin todos los registros globales, incluidos homónimos por separado.
  - **Verificado:** Backend `tests/funcional/integracion/test_dashboard_analitico.py::test_kpi_departamentos_cuenta_por_pk_incluido_sin_inventario` (INSTA = 4, incluye «Sin Inventario» vacío) y `::test_kpi_departamentos_superadmin_cuenta_homonimos_por_separado` (global = 5, «Operaciones» de INSTA e INSTB contadas aparte). Servicio `tests/funcional/integracion/test_dashboard_service.py::test_departamentos_cuenta_por_pk_incluido_sin_inventario` (4 y 5).
- **AC-4** DADO un producto con stock mínimo M y filas de inventario en distintos departamentos, CUANDO una fila tiene stock igual o menor que M, ENTONCES esa fila aparece como crítica aunque otras filas eleven el total institucional por encima de M; una fila con stock mayor que M no aparece y un producto sin filas no genera alerta.
  - **Verificado:** Backend `tests/funcional/integracion/test_dashboard_analitico.py::test_alertas_marca_igual_o_menor_al_minimo_y_excluye_m_mas_1` (críticas: Papel Bond 9 y 10, Insumo Cero 0; M+1=11 fuera), `::test_alerta_incluye_minimo_cero_con_stock_cero`, `::test_producto_sin_inventario_no_genera_alerta` y `::test_alerta_expone_los_campos_del_contrato`. Servicio `tests/funcional/integracion/test_dashboard_service.py::test_alertas_por_fila_y_kpi_igual_al_listado`. Criticidad por fila vía `inventario_service.es_stock_critico` (no el agregado por producto).
- **AC-5** DADO que el ámbito contiene filas críticas, CUANDO se consulta el KPI o el listado llamado «log de alertas», ENTONCES ambos usan el mismo y único conjunto de filas departamento-producto críticas; el KPI cuenta sus filas (no productos únicos) y el listado identifica departamento, producto, stock actual y mínimo. Una fila que deja de cumplir la regla desaparece del listado en la lectura siguiente.
  - **Verificado:** Backend `tests/funcional/integracion/test_dashboard_analitico.py::test_kpi_total_alertas_es_el_mismo_conjunto_que_el_listado` (`total_alertas == len(alertas)`: global 4, INSTA 3; mismo y único conjunto) y `::test_cruce_de_umbral_por_movimiento_real_no_persiste_alertas` (la fila entra/sale del listado al cruzar el umbral: 3 → 2 → 3). Servicio `tests/funcional/integracion/test_dashboard_service.py::test_alertas_por_fila_y_kpi_igual_al_listado`. Cada fila identifica producto, departamento, stock actual y mínimo.

### Actividad y alertas

- **AC-6** DADO que existen movimientos de inventario y consulta un rol autorizado, CUANDO se presenta «Actividad Reciente», ENTONCES muestra movimientos reales con fecha, tipo, cantidad, producto y departamento, ordenados por fecha descendente y por identificador descendente ante empate, y no incluye entradas ficticias ni eventos de ticket. Una identidad Solicitante recibe 403 si intenta consultar directamente la actividad, conforme al permiso vigente.
  - **Verificado:** Backend `tests/funcional/integracion/test_dashboard_analitico.py::test_actividad_limita_a_diez_y_ordena_descendente` (12 sembrados → 10 más recientes, `fecha DESC` y desempate `id DESC`) y `::test_actividad_desempata_por_id_descendente_ante_fechas_iguales` (fechas iguales → orden por `movimiento_id` descendente); 403 vigente de Solicitante al historial en `::test_movimientos_sigue_denegado_a_solicitante`. Servicio `tests/funcional/integracion/test_dashboard_service.py::test_actividad_ordena_por_fecha_y_id_descendente_con_limite`. Actividad solo desde movimientos persistidos (sin tickets ni entradas ficticias).
- **AC-7** DADO que Superadmin consulta el dashboard con datos de al menos dos instituciones, CUANDO se muestran alertas y movimientos, ENTONCES cada fila de alerta y movimiento lleva la atribución institucional correspondiente y los agregados no fusionan productos homónimos ni stock entre instituciones; el dashboard no ofrece comparación, contraste ni ranking entre instituciones.
  - **Verificado:** Backend `tests/funcional/integracion/test_dashboard_analitico.py::test_alertas_homonimos_se_atribuyen_por_institucion` (Papel Bond de INSTA e INSTB conserva `producto_id` e institución propios), `::test_superadmin_filas_de_alertas_y_actividad_conservan_atribucion` (`institucion_id`/`institucion_nombre` en cada fila de alerta y actividad global) y `::test_actividad_expone_campos_ubicacion_y_atribucion`. El KPI de unidades del Superadmin es un escalar único (`::test_superadmin_unidades_en_stock_es_un_escalar_global_unico`), sin serie por institución. Frontend `dashboard.component.spec.ts` «AC-7: cada alerta global conserva su institución». No hay elemento de comparación/ranking entre instituciones en el template.
- **AC-8** DADO que Administrador, Bodeguero o Solicitante de INST-A consultan KPI o alertas, CUANDO existen datos también en INST-B, ENTONCES ningún KPI, alerta o dato derivado incluye filas de INST-B. Administrador y Bodeguero tampoco ven movimientos de INST-B; Solicitante no obtiene actividad de movimientos. Un parámetro de institución enviado por el cliente no amplía resultados.
  - **Verificado:** Backend `tests/funcional/integracion/test_dashboard_analitico.py::test_rol_limitado_solo_ve_su_institucion_y_el_parametro_ajeno_se_ignora` (parametrizado Admin/Bodeguero/Solicitante: la respuesta con `?institucion_id=INSTB` es idéntica a la petición sin parámetro; cifras de INSTA 30/3/4 y ninguna fila de INSTB), `::test_kpi_unidades_en_stock_suma_solo_las_filas_del_ambito` y `::test_actividad_de_rol_limitado_no_incluye_otra_institucion`. Servicio `tests/funcional/integracion/test_dashboard_service.py::test_unidades_en_stock_suma_solo_el_ambito`. Frontend `dashboard.component.spec.ts` «AC-8: no envía institución ni parámetros de ámbito» y `dashboard.service.spec.ts` (sin params/headers/body de ámbito).
- **AC-9** DADO que una lectura analítica de tickets se realiza como Solicitante, CUANDO existen tickets de otras personas de su misma institución, ENTONCES el KPI no cuenta esos tickets; Administrador y Bodeguero cuentan tickets de su institución y Superadmin cuenta el conjunto global.
  - **Verificado:** Backend `tests/funcional/integracion/test_dashboard_analitico.py::test_kpi_tickets_activos_solicitante_cuenta_solo_los_propios` (Solicitante INSTA = 2, solo sus tickets, no los de otro solicitante de la misma institución). El alcance de tickets replica la regla vigente (Admin/Bodeguero por institución vía `ticket → usuario → departamento`, Superadmin global; `dashboard_service._contar_tickets_activos`). Servicio `tests/funcional/integracion/test_dashboard_service.py::test_tickets_activos_solicitante_cuenta_solo_los_propios`.
- **AC-10** DADO que Solicitante consulta el dashboard, CUANDO la interfaz presenta sus secciones, ENTONCES muestra sus KPI y alertas institucionales pero no presenta actividad de movimientos ni invoca una lectura que amplíe el permiso actualmente denegado en `GET /inventario/movimientos`; una invocación directa a dicha operación responde 403.
  - **Verificado:** Backend `tests/funcional/integracion/test_dashboard_analitico.py::test_dashboard_solicitante_no_expone_actividad` (200 con `actividad_disponible=false` y `actividad_movimientos=[]`), `::test_solicitante_sin_actividad_y_403_en_el_historial` (dashboard 200 + `GET /inventario/movimientos` 403 directo) y `::test_movimientos_sigue_denegado_a_solicitante` (403, sin regresión). Frontend `dashboard.component.spec.ts` «AC-10: el Solicitante no ve actividad y no consulta el historial» (no renderiza «Actividad Reciente» y `httpMock.expectNone('/inventario/movimientos')`).
- **AC-11** DADO un usuario de rol limitado cuyo ámbito institucional no se resuelve, CUANDO consulta una operación analítica, ENTONCES el servidor responde 403 y no devuelve resultados globales.
  - **Verificado:** Backend `tests/funcional/integracion/test_dashboard_analitico.py::test_ambito_irresoluble_responde_403` (parametrizado Administrador/Bodeguero/Solicitante sin departamento resoluble → 403, nunca global). Servicio `tests/funcional/integracion/test_dashboard_service.py::test_ambito_irresoluble_responde_403` (los tres roles limitados). Denegación vía `ambito_service.alcance_institucional` (el mismo mecanismo 007/008).

### Persistencia, contrato y cliente

- **AC-12** DADO un movimiento de stock que hace que una fila cruce hacia o desde el umbral crítico, CUANDO se consulta el log, ENTONCES este refleja el estado actual según D-1 sin crear ni alterar una fila de alerta; los movimientos de auditoría permanecen inmutables y sin duplicación.
  - **Verificado:** Backend `tests/funcional/integracion/test_dashboard_analitico.py::test_cruce_de_umbral_por_movimiento_real_no_persiste_alertas`: la fila Papel Bond/Operaciones (9, mín. 10) sale del log con una ENTRADA real de 5 (14) y reaparece con una SALIDA de 5 (9); el conteo de filas por tabla crece exactamente +2 y solo en `movimiento_inventario`; `total_alertas` 3 → 2 → 3. `::test_no_existe_tabla_ni_columna_de_alertas` recorre `Base.metadata` y confirma que ninguna tabla/columna contiene «alerta». El log es una lectura derivada; no hay tabla ni migración de alertas.
- **AC-13** La Feature 009 no crea tabla, entidad ni columna de alertas; el único log se deriva de `inventario`, `producto`, `departamento` e institución y la actividad autorizada procede de los movimientos existentes. No se requiere migración de datos para instalar la feature.
  - **Verificado:** No se creó ninguna tabla/columna/entidad nueva ni archivo en `database/` (la Feature 009 no toca el modelo de 12 entidades). Backend `tests/funcional/integracion/test_dashboard_analitico.py::test_no_existe_tabla_ni_columna_de_alertas` (metadata ORM sin «alerta») y `::test_dashboard_consolidado_responde_200_con_el_contrato`/`::test_openapi_del_dashboard_declara_200_y_response_model` (DTO `DashboardAnaliticoRespuesta` con las cuatro secciones). Contrato publicado verificado por consola sobre `app.openapi()`: `GET /api/v1/dashboard/` presente, `200` → `DashboardAnaliticoRespuesta`, respuestas `200/401/403`, `parameters: []`. Frontend `dashboard.service.spec.ts` transmite íntegra la respuesta consolidada.
- **AC-14** El contrato de lectura analítica documenta respuestas de éxito, autenticación/autorización y errores relevantes; las operaciones aparecen en el OpenAPI y en la matriz central de permisos. Sesión inválida conserva 401, rol no autorizado 403 y ámbito no resoluble 403; la consulta de movimientos por Solicitante conserva su 403 vigente.
  - **Verificado:** Contrato por consola (`app.openapi()`): `GET /api/v1/dashboard/` con `summary` «Consultar el dashboard analitico consolidado», respuestas `200/401/403` (con descripción), `200` → `#/components/schemas/DashboardAnaliticoRespuesta`, `parameters: []` y `security: [{'HTTPBearer': []}]`. Backend `tests/funcional/integracion/test_dashboard_analitico.py::test_openapi_del_dashboard_declara_200_y_response_model`, `::test_dashboard_sin_sesion_responde_401` (401) y `::test_dashboard_permite_a_los_cuatro_roles` (200). Matriz central por consola: 21 operaciones; `GET /api/v1/dashboard/` = {Superadmin, Administrador, Bodeguero, Solicitante}; `GET /api/v1/inventario/movimientos` = {Superadmin, Administrador, Bodeguero} (Solicitante ausente). Contrastado por `tests/no_funcional/seguridad/test_permisos_endpoints.py::test_inventario_de_rutas_igual_a_la_matriz_d3`, `::test_operacion_dashboard_declarada_para_los_cuatro_roles`, `tests/no_funcional/seguridad/test_permisos.py::test_matriz_cubre_exactamente_las_operaciones_de_d3` y `tests/no_funcional/seguridad/test_permisos_008.py::test_matriz_central_es_la_esperada_para_008` (007/008 verdes).
- **AC-15** DADO que se abre el dashboard autenticado, CUANDO termina la carga, ENTONCES KPI, alertas y actividad autorizada se alimentan de datos reales, se retira el placeholder «Estado de Sedes Descentralizadas» y no se presentan cifras ficticias; durante la carga se identifica el estado pendiente, sin datos se muestran ceros/listas vacías y ante fallo se informa un error recuperable.
  - **Verificado:** Frontend `dashboard.component.spec.ts` (172 SUCCESS / 0 FAILED en `ng test --watch=false --browsers=ChromeHeadless` con Edge): «pide el dashboard una sola vez al inicializar», «retira el placeholder «Estado de Sedes Descentralizadas»», «no presenta cifras ni actividad de ejemplo», «lista las alertas…», «muestra la Actividad Reciente con movimientos y su atribución», «durante la carga identifica el estado pendiente» (`role="status"`), «sin datos muestra ceros y vacíos explícitos», «ante fallo informa un error recuperable con acción de reintento» (`[role="alert"]` + botón «Reintentar») y «el reintento vuelve a pedir el dashboard y limpia el error». `dashboard.service.spec.ts` fija la lectura tipada. `npx ng build` compila limpio (chunk `dashboard-component`).
- **AC-16** La Feature 009 solo se declara cerrada cuando todas las tareas de `tasks.md`, incluidos los checks de cierre, están `[x]`; todos los AC de esta spec están verificados con evidencia; `pytest` y `ng test` están verdes; se documentaron el recorrido funcional en 4200 y el humo en 8080 tras reconstruir la imagen conforme a `AGENTS.md` §8.5; y se revisó la coherencia documental conforme a §8.7.
  - **Verificado:** Cierre integral de la Feature 009. (1) Las 15 tareas de `tasks.md` (T1–T15) están `[x]`, incluidos los checks de cierre. (2) Los 16 AC de §7 tienen evidencia concreta (AC-1…AC-15 en §7; recuento abajo). (3) `pytest` backend completo: **540 passed, 0 failed, 5 skipped** (los 5 skipped son los gated PostgreSQL; ejecutados aparte con `POSTGRES_TEST_URL` → **5 passed**). (4) `ng test` frontend completo (Edge, `--watch=false --browsers=ChromeHeadless`): **172 SUCCESS, 0 FAILED**; `ng build` de producción limpio. (5) Recorrido funcional en **4200** con los cuatro roles contra la BD real: Administrador 626/5/7/3, Superadmin 646/5/10/3 (escalar global + atribución institucional por fila, homónimos sin fundir, sin comparación entre instituciones), Bodeguero 626/5/7/3, Solicitante 626/0/7/3 **sin** sección «Actividad Reciente» y con `GET /api/v1/inventario/movimientos` → **403**. (6) Imagen del frontend **reconstruida** (`docker compose build frontend` + `up -d frontend`) → `sha256:11a287959b12…` (pre-feature 008: `cfdd5de4…`); humo en **8080** confirma el dashboard de la 009 con bundles nuevos (`main-A4LYVLW7.js`, `chunk-S2G2JRYD.js`) y `try_files` de nginx OK. (7) Contrato en `/openapi.json`: `GET /api/v1/dashboard/` → `DashboardAnaliticoRespuesta`, respuestas 200/401/403, sin query params; matriz central de **21 operaciones** (`GET /dashboard/` → 4 roles; `GET /inventario/movimientos` sin cambios, Solicitante excluido). (8) Coherencia documental revisada conforme a §8.7 (grep en `AGENTS.md`, `MEMORY.md`, `docs/spec/` y `.agents/skills/`): sin referencias obsoletas tras retirar el placeholder; la futura Sede no se anticipó.

## 8. Verificación de cierre

La feature permanece abierta hasta completar y documentar todos estos puntos:

- [x] Todas las tareas de `tasks.md`, incluidas las de cierre, están marcadas `[x]` (T1–T15, incluidos los checks de cierre).
- [x] Cada AC de §7 contiene evidencia concreta de verificación (AC-1…AC-15 en §7 con test/comando/respuesta; AC-16 arriba con el resumen de cierre).
- [x] Suite backend completa `pytest` en verde: **540 passed, 0 failed, 5 skipped** (+ gated PostgreSQL **5 passed** con `POSTGRES_TEST_URL`).
- [x] Suite frontend `ng test` en verde: **172 SUCCESS, 0 FAILED** (Edge, `--watch=false --browsers=ChromeHeadless`); `ng build` limpio.
- [x] Recorrido funcional en puerto 4200 con datos reales y comprobaciones de ámbito: Administrador 626/5/7/3, Superadmin 646/5/10/3, Bodeguero 626/5/7/3, Solicitante 626/0/7/3; se confirmó que Solicitante **no** ve actividad de movimientos y recibe 403 en el historial.
- [x] Imagen frontend reconstruida (`docker compose -f docker-compose.yml build frontend` + `up -d frontend`) y humo en 8080: dashboard de la 009 con bundles nuevos (`main-A4LYVLW7.js`, `chunk-S2G2JRYD.js`) sobre la imagen `sha256:11a287959b12…`.
- [x] Contrato de las lecturas analíticas comprobado en `/openapi.json` (`DashboardAnaliticoRespuesta`, 200/401/403, sin query params) y permisos revisados en la matriz central de **21 operaciones**; Solicitante conserva **403** para la lectura de movimientos.
- [x] Cierre verificado conforme a `AGENTS.md` §8.5 (los dos puertos recorridos; 8080 sobre imagen reconstruida).
- [x] Coherencia documental revisada conforme a `AGENTS.md` §8.7; la futura Sede no se anticipó ni se contradijeron las reglas de Feature 008.

## 9. Restricciones

- Clerk sigue siendo la única autoridad de autenticación; no se emite ni acepta JWT local HS256.
- La autorización real es del servidor y se integra en la matriz central vigente; guards o elementos de interfaz nunca constituyen una frontera de seguridad.
- La institución de roles limitados se deriva del usuario autenticado y no se toma de entradas del cliente. Solo Superadmin tiene ámbito global.
- Se conservan los cuatro roles literales existentes y sus restricciones sobre tickets. La lectura analítica no concede capacidades de escritura ni amplía el acceso del Solicitante.
- No se crea persistencia de alertas; `movimiento_inventario` permanece como auditoría inmutable de stock.
- No se cambia el modelo de 12 entidades ni se incorpora Sede. Si una decisión de implementación posterior exige modificar modelo o esquema, la implementación debe detenerse y solicitar la justificación y aprobación documental requerida antes de continuar.
- La definición de criticidad se mantiene en el `stock_minimo` de producto vigente; esta feature no introduce umbrales configurables ni reglas de agregación institucional para determinar alertas departamentales.
- La planificación concreta los archivos, contrato técnico, cantidad de movimientos recientes y estrategias de prueba, sin alterar el qué ni el porqué aprobados aquí.

## 10. Enmienda post-cierre (04/Dic/2026): dashboard del Bodeguero por sede y del Solicitante por departamento

> **Qué enmienda.** La Feature 009 sigue cerrada en su alcance original. Esta enmienda aditiva
> cambia **solo el ámbito de datos** del dashboard ya existente: el **Bodeguero** pasa a ver sus
> cinco bloques —unidades en stock, tickets activos, departamentos, alertas y actividad— acotados a
> **su sede** (`usuario.sede_id`), y el **Solicitante** pasa a ver los **tickets activos** de su
> **departamento** (el departamento actual del autor, como en la enmienda del 03/Dic/2026 de la 007);
> las **unidades y alertas** de la **sede de su departamento** (`departamento.sede_id`), porque
> `stock_sede` es por sede; y el KPI de **departamentos = 1** (su propio departamento), sin
> actividad de movimientos. **El Administrador no cambia** (institución). **El Superadmin no tiene
> dashboard**: `GET /dashboard/` responde **403** desde la **017 D-9/AC-15**, la matriz lo excluye,
> su entrada de frontend es `/control/dashboard` y un acceso directo a `/dashboard` cae en
> `/acceso-denegado`; esta enmienda **no reabre la 017** ni le devuelve el dashboard. No hay
> endpoint, parámetro, DTO ni operación nuevos:
> `GET /api/v1/dashboard/` sigue siendo la única operación, `DashboardAnaliticoRespuesta` conserva
> su forma y la matriz central sigue con **77** operaciones y `/openapi.json` con **79**. El único
> cambio de presentación es una **nota visible de alcance** (y un aviso de sede no asignada) en el
> dashboard del frontend; el resto es servidor. Decisiones **D-8…D-16**; criterios **AC-17…AC-27**.
> **Estado de la enmienda:** **aprobada (04/Dic/2026), implementada y recorrida (04/Dic/2026) y
> cerrada (05/Dic/2026)** con `@reviewer` **APROBADO**: AC-17…AC-26 acreditados y **AC-27 parcial
> aceptado** (el usuario 16 no se observó en UI; su fila se sostiene con el usuario 11 + SQL/tests).
>
> **Superación de la 009 original.** La **017** ya superó la parte de D-3/AC-7 relativa al
> Superadmin (dashboard retirado, **403**); esta enmienda la acepta y no la reabre. Quedan superadas
> **solo para el Bodeguero y el Solicitante**, sin reescribir su texto histórico: **D-3** (ámbito
> institucional de ambos roles), **AC-8** (la
> parte en que el Bodeguero ve su institución), **AC-9** (el Solicitante cuenta solo sus tickets y
> el Bodeguero cuenta los de su institución) y **AC-10** (el Solicitante ve KPI y alertas
> institucionales). La **tabla de actores de §4** queda superada en las líneas del Bodeguero y del
> Solicitante; la de **Administrador** sigue vigente y la de **Superadmin** queda fuera del
> dashboard por la **017** (403; su superficie es `/control/*`). **D-4 #1, #2 y #3** se leen con el
> ámbito que fija esta enmienda —la institución deja de ser el ámbito de esos dos roles, pero sigue
> siendo la frontera externa—; **D-5** conserva que el Solicitante no consulta la actividad y se
> precisa que el Bodeguero la ve solo de su sede; **D-7** no se reabre: la Sede y el stock por sede
> ya existen desde la 011/026 y esta enmienda usa ese ámbito. **Administrador y el resto de la 009
> siguen vigentes** (D-1, D-2, D-4 #4, D-6, AC-1, AC-2 —salvo la cláusula de «solo sus propios
> tickets»—, AC-3 —salvo el ámbito de los dos roles—, AC-4, AC-5, AC-6, AC-11…AC-16). **AC-7 y la
> parte global de AC-14/AC-16 son históricas**: la **017** retiró el dashboard del Superadmin y esta
> enmienda no la reabre. AC-2/D-4 #2 se leen con la regla vigente de la
> 013 D-12/AC-22: no cuentan `Cerrado` **ni `Anulado`**. Las cifras de §8/AC-16 son históricas de la
> fuente anterior a la 011/026; la verificación de esta enmienda usa la semilla vigente y
> `stock_sede`.
>
> **Relación con las features vigentes (precedentes citados, no reabiertos).** La **007**
> (enmienda del 03/Dic/2026) ya fija que el Bodeguero lee y rechaza pedidos de su sede y que el
> Solicitante lee los de su departamento con escritura del dueño; esta enmienda **no reimplementa**
> esa lectura, solo la refleja en los KPI. La **011** fijó `stock_sede` como único saldo,
> `ticket.sede_id` como instantánea y `departamento.sede_id` como sede del departamento; el
> dashboard ya toma sus KPI de `stock_sede` (011 AC-11/026) y esta enmienda **no cambia la fuente
> ni la criticidad**, solo el ámbito de los dos roles. La **016** ya cuenta el badge del Bodeguero
> por sede y el del Solicitante por dueño; **no se toca**. La **018** ya limita el inventario del
> Bodeguero a su sede (con 409 en el ámbito/existencias sin sede) y el del Solicitante a la sede de
> su departamento; esta enmienda **no reabre la 018** y reutiliza su ámbito para el stock y las
> alertas, con el tratamiento de borde que fija D-12. La **004 §9** ya acota el tablero del
> Bodeguero a su sede en el cliente y dejó el KPI del dashboard como institucional «por diseño»;
> esta enmienda ajusta ese KPI para los dos roles **sin reabrir la 004** ni su filtro de
> presentación. La **028** sigue invalidando y el cliente releyendo el mismo DTO; el ámbito es del
> servidor y no cambia el hub. La **029** no gana claves de icono. La **013** conserva su retiro
> por sede (409/404) y la **017** retiró el dashboard del Superadmin: **403** y superficie
> `/control/*`; esta enmienda no reabre la 017.
>
> **Sin cambios de contrato, DDL ni modelo.** La operación `GET /api/v1/dashboard/` sigue siendo
> una; no hay query params, DTO, campos, operaciones ni entidades nuevas; la matriz sigue en **77**
> y `/openapi.json` en **79**; el DDL, la semilla, el token `016.1`, las **26/23** tablas y las
> **22** entidades de dominio quedan intactos. Solo cambian el alcance en los servicios, las
> descripciones de la operación y las pruebas. El **409** del Solicitante con departamento sin
> sede (D-12) se documenta en `responses` como respuesta de error; el **403 del Superadmin** se
> conserva (017) y no agrega una operación ni altera los conteos **77/79**.

### 10.1 Problema

El dashboard es la última superficie que sigue mirando la **institución completa** para roles que
el resto del sistema ya acota. El Bodeguero de **Sede Maipu** (usuario 12 de la semilla, sede 2,
departamento 6) ve hoy las cifras de toda `INST-001`: **572** unidades, **6** tickets activos,
**7** departamentos, **3** alertas y **3** movimientos; su sede tiene **452** unidades, **2**
tickets activos (#1 y #4; #7 y #8 están cerrados), **3** departamentos (2, 4 y 6) y **1** alerta
(Rotulador Marcador, 12 = mínimo 12). Con la misma lectura, ve las **2** alertas de Sede 1
(productos 7 y 8), los **4** departamentos de Sede 1 y los tickets activos #2, #3, #5 y #6, que
pertenecen a otras sedes y que el retiro de la 013, el badge de la 016 y el tablero de la 004 §9 ya
no le atribuyen.

El Solicitante de **Biblioteca** (usuario 11, departamento 6, sede 2) ve los KPI y alertas de toda
la institución y, a la vez, **solo sus propios tickets** (cero activos): si el departamento tuviera
un ticket activo de un colega, el KPI no lo contaría, y el dashboard no refleja ni la lectura por
departamento de la 007 —el departamento 6 tiene el ticket **#8**, cerrado— ni el inventario por sede
de la 018 —las **452** unidades y **1** alerta de Sede Maipu—. La contradicción
es visible: el 007 le permite leer el departamento, el 018 le permite consultar la sede de su
departamento y el 016 mantiene su badge personal, pero el dashboard le sigue mostrando la
institución y sus tickets propios.

La causa está en el servidor. `dashboard_service.obtener_dashboard_analitico` resuelve
`alcance_institucional` y llama a `_sumar_unidades_en_stock`, `_contar_tickets_activos`,
`_contar_departamentos`, `_listar_alertas` y `_listar_actividad`, todos filtrados por
`institucion_id`; `_contar_tickets_activos` cuenta para el Solicitante solo
`Ticket.usuario_id == identidad.usuario.usuario_id` y para el Bodeguero, la institución. No falta
un dato ni un parámetro: `usuario.sede_id`, `departamento.sede_id` y `Ticket.sede_id` ya existen
(011), y `/auth/me` ya publica la sede y el departamento de cada rol. Falta la regla de alcance en
el read model.

La particularidad técnica que gobierna el diseño es que **el stock no existe por departamento**:
desde la 011/026 el único saldo es `stock_sede`, por pareja `(sede, producto)`. El departamento
solo aporta la **sede** a la que pertenece. Por eso el Solicitante no puede recibir «stock de su
departamento»: recibe el de la **sede de su departamento**, que es exactamente el ámbito que ya
usa la 018 para su inventario y el que la 011 usa para su disponibilidad. Los tickets, en cambio,
sí tienen una dimensión departamental: la 007 los lee por el **departamento actual del autor**.

### 10.2 Objetivo

Que el dashboard respete, en el servidor y sin selectores, el mismo ámbito que el resto del
sistema ya aplica a cada rol:

1. **Bodeguero:** los cinco bloques se acotan a **su sede** (`usuario.sede_id`). Los tickets
   activos se cuentan por la **instantánea `ticket.sede_id`** (011), se excluyen las otras sedes y
   los tickets con `sede_id` nulo, y la actividad se limita a los movimientos de su sede. No hay
   fallback a la institución.
2. **Solicitante:** los **tickets activos** se cuentan por el **departamento actual del autor**
   (`Usuario.departamento_id`, regla de la 007 D-26), incluidos los de colegas y los de otros roles
   del mismo departamento; las **unidades y alertas** se acotan a la **sede de su departamento**
   (`departamento.sede_id`, ámbito de la 018/011), porque `stock_sede` es por sede; el KPI de
   **departamentos = 1** (su propio departamento, D-10); la **actividad no se consulta**
   (`actividad_disponible = false`, lista vacía), como ya fija AC-10.
3. **Administrador:** conserva la institución en los cinco bloques. **Superadmin:** no tiene
   dashboard; `GET /dashboard/` responde **403** (017 D-9/AC-15), la matriz lo excluye y su
   superficie es `/control/*`; no se reabre la 017 ni se le devuelve el dashboard.
4. **Bordes fail-closed:** Bodeguero sin sede → **200** con ceros/listas vacías y aviso visible
   (sin movimientos y sin tratarlo como error), sin coincidir con `sede_id` nulo ni con la
   institución; Solicitante sin departamento → **403** (007 D-31); Solicitante con departamento sin
   sede → **409** de la lectura de stock/alertas (semántica de la 018/011; no de la lectura de
   tickets); ámbito institucional no resoluble → **403** (009 AC-11/007 D-4), nunca global.
5. **Mismo contrato:** una sola operación, el mismo DTO y los mismos cuatro KPI; sin parámetros,
   sin endpoint ni DTO nuevos; matriz **77** y `/openapi.json` **79**; sin DDL, semilla ni modelo.
6. **Presentación honesta:** el dashboard muestra una nota de alcance —«Datos de tu sede: …» para
   el Bodeguero y «Tickets de tu departamento: …; stock y alertas de la sede: …» para el
   Solicitante— y un aviso de sede no asignada; no agrega selector ni parámetro. El Administrador
   no ve nota; el Superadmin no accede al dashboard (403/redirección de la 017). La nota explica el
   recorte; no es una frontera de seguridad.
7. **Coherencia y no reapertura:** la 009 se alinea con la 007 (lectura por sede/departamento), la
   011 (stock por sede e instantánea de sede), la 016 (badge por sede/dueño), la 018 (inventario
   por sede) y la 004 §9 (tablero por sede), sin reabrir ninguna.

### 10.3 Alcance de la enmienda

#### Dentro

- Regla de alcance en `dashboard_service` para los cinco bloques, con el rol exacto `Bodeguero`
  (`usuario.sede_id` y `Ticket.sede_id`) y el rol exacto `Solicitante` (departamento del autor para
  tickets; `departamento.sede_id` para unidades y alertas; `total_departamentos = 1`), en
  intersección con la institución y sin parámetros del cliente.
- Ajuste de `_contar_tickets_activos`, `_sumar_unidades_en_stock`, `_contar_departamentos`,
  `_listar_alertas` y `_listar_actividad` (o de los helpers que los alimentan) para aceptar el
  ámbito de sede/departamento; la actividad del Solicitante sigue sin invocarse.
- Bordes de sede/departamento: Bodeguero sin sede (200 con ceros/vacíos y aviso), Solicitante sin
  departamento (403), Solicitante con departamento sin sede (409) y ámbito institucional no
  resoluble (403 vigente).
- Descripciones de la operación `GET /api/v1/dashboard/` para declarar el alcance por rol. El
  **409** del departamento sin sede es **obligatorio**, con
  `{"detail": "El departamento del solicitante no tiene una sede asignada"}`, y se documenta en
  `responses` sin operación, parámetro, DTO ni campo nuevos; no altera **77/79**.
- Nota visible de alcance y aviso de sede no asignada en el dashboard del frontend, derivados de la
  identidad de `/auth/me`; sin selector, sin parámetro, sin filtro en el cliente y sin clave nueva
  del catálogo de iconos de la 029.
- Pruebas backend en `test_dashboard_analitico.py` y `test_dashboard_service.py`; pruebas frontend
  en `dashboard.component.spec.ts` (y la regresión de `dashboard.service.spec.ts`); `pytest`,
  `ng test`, `ng build`, contrato 77/79 y recorrido manual en 4200 y humo en 8080 con la semilla.
- Evidencia propia de la enmienda en `evidencia/enmienda-dashboard-sede-departamento.md`
  (se crea al implementar y verificar; este documento no la crea) y anotación de cierre en
  `roadmap.md` y `MEMORY.md` **solo** cuando el usuario apruebe y la verificación esté completa.

#### Fuera

- Cambiar el modelo `stock_sede` a stock por departamento, crear una tabla/columna de stock
  departamental o reinterpretar `stock_sede` como si tuviera dimensión de departamento. El stock
  sigue siendo por sede; el departamento solo aporta su sede.
- Reabrir la 007, la 011, la 013, la 016, la 017, la 018, la 004 §9, la 028 o la 029; reimplementar
  sus reglas de lectura, badge, retiro, retiro del dashboard al Superadmin, inventario, filtro de
  presentación, hub o catálogo de iconos.
- Agregar filtros, selectores de sede/departamento, una opción «Todas las sedes», persistencia del
  alcance en URL/`localStorage`/preferencias o un control para desactivarlo.
- Cambiar la forma de `DashboardAnaliticoRespuesta`, `DashboardKpiRespuesta`,
  `AlertaStockRespuesta` o `MovimientoDashboardRespuesta`; agregar campos de ámbito/rol al DTO;
  agregar `?sede_id`, `?departamento_id` o `?institucion_id`; aceptar el ámbito desde el cliente.
- Cambiar el DDL, `database/01_esquema.sql`, `database/02_datos_semilla.sql`, el token `016.1`, las
  **26/23** tablas, las **22** entidades, la matriz central (**77**) o el conteo de `/openapi.json`
  (**79**); agregar una operación, un rol, una capacidad o un permiso. El **409** de D-12 se
  documenta en `responses` sin alterar esos conteos.
- Cambiar la regla de criticidad (`stock_actual <= stock_minimo` por pareja sede-producto), el
  filtro de productos/categorías retirados (014), el límite/orden de la actividad, el KPI de
  alertas como `len(alertas)` o los cuatro KPI en su fórmula. Solo cambia el **ámbito**.
- Cambiar el alcance del Administrador; reabrir la 017 o devolver el dashboard al Superadmin
  (403, matriz y redirección de `/control/*`); cambiar el badge de la 016, el inventario de la 018,
  la lectura de tickets de la 007 o el filtro de la 004 §9.
- Cambiar la autenticación Clerk, los roles literales, la autorización por rol o la matriz; la
  autorización sigue siendo del servidor y la nota del cliente no la sustituye.
- Crear una feature nueva (p. ej. una 030) para este ajuste: la enmienda vive en la 009 porque el
  dashboard es su objeto y no hay operación, DTO ni DDL nuevos.
- Reescribir el texto histórico de la 009 (D-3, D-4, D-5, D-7, AC-8…AC-10, la tabla de actores o
  §8); la superación se anota aquí, no se borra la historia.

### 10.4 Decisiones

#### D-8 — El Bodeguero ve su sede en los cinco bloques; la institución deja de ser su ámbito

Para el rol exacto `Bodeguero`, el dashboard aplica en el servidor el ámbito de su sede:

- **Unidades en stock:** suma de `stock_sede.stock_actual` de las filas de su sede.
- **Tickets activos:** tickets de su institución con `ticket.sede_id == usuario.sede_id`, cuyo
  estado no es exactamente `Cerrado` ni `Anulado`; se excluyen otras sedes y los `sede_id` nulos.
- **Departamentos:** registros de `departamento` con `departamento.sede_id == usuario.sede_id`.
- **Alertas:** filas `(sede, producto)` críticas de `stock_sede` de su sede.
- **Actividad:** movimientos cuyo saldo (`stock_sede`) pertenece a su sede.

La sede se toma de `usuario.sede_id` —la misma fuente que la 013, la 016, la 018 y la 007—, no del
departamento del Bodeguero ni de una sede elegida en el cliente. El filtro de sede se suma al
institucional; nunca lo reemplaza.

**Por qué:** el Bodeguero opera una sola sede y el resto del sistema ya lo trata así: el retiro de
la 013 responde 409/404 por sede, el badge de la 016 cuenta solo su sede, el inventario de la 018
se acota a su sede y el tablero de la 004 §9 le oculta las tarjetas de otras sedes. El dashboard es
la última superficie que le muestra la institución; alinearlo evita que vea alertas y pedidos que
no puede operar y hace que sus cifras coincidan con su cola real de trabajo. La instantánea
`ticket.sede_id` es el predicado que ya usan la 007 y la 004 §9; no se introduce una segunda
verdad.

**Descartada:** mantener la institución (el problema original); acotar por el departamento del
Bodeguero (el stock y el retiro se gobiernan por `usuario.sede_id`; el departamento puede no
coincidir o no existir, y crearía un ámbito distinto al de 013/016/018); filtrar en el cliente
(no es frontera de seguridad y duplicaría la regla).

#### D-9 — El Solicitante: tickets y departamentos por su departamento; stock y alertas por la sede de su departamento

Para el rol exacto `Solicitante`:

- **Tickets activos:** se cuenta cada ticket cuyo **autor** pertenece actualmente a su mismo
  `Usuario.departamento_id` —incluidos los de colegas y los de otros roles del departamento—, con
  la regla de estado vigente (`Cerrado`/`Anulado` no cuentan). No es «solo los míos»: replica la
  lectura por departamento de la 007 D-26. La pertenencia es la del departamento **actual**
  del autor, sin instantánea ni columna nueva.
- **Unidades en stock:** suma de `stock_sede.stock_actual` de las filas cuyo `sede_id` es el
  `departamento.sede_id` de su departamento.
- **Alertas:** filas `(sede, producto)` críticas de esa misma sede.
- **Departamentos:** **1**, el registro de su propio departamento (D-10).
- **Actividad:** no se invoca; `actividad_disponible = false` y `actividad_movimientos = []`, como
  en la 009 AC-10. La matriz sigue denegando `GET /inventario/movimientos` al Solicitante.

**Por qué:** el modelo no tiene stock por departamento; desde la 011/026 el saldo es `stock_sede` y
el departamento solo aporta la sede a la que pertenece. La 018 ya le da al Solicitante el
inventario de la sede de su departamento y la 011 su disponibilidad; la 007 ya le da la lectura de
los tickets de su departamento. El dashboard debe reflejar ambas reglas tal como son, sin inventar
un stock departamental ni volver a «solo los míos»: los tickets y el KPI de departamentos son
departamentales (1, el suyo), mientras que las unidades y alertas necesitan la sede porque
`stock_sede` es por sede. La actividad es una lectura de auditoría de stock que su permiso vigente
no le concede; el dashboard no la amplía.

**Descartada:** mantener «solo sus propios tickets» (contradice la 007 y deja el KPI en cero aunque
el departamento tenga pedidos); mantener el stock/alertas institucionales (contradice la 018 y
mezcla sedes); inventar un stock por departamento (no existe; exigiría DDL y un modelo nuevo, fuera
de alcance); contar los departamentos de la sede —sería un dato de la sede en un
dashboard departamental—; darle actividad (permiso denegado).

#### D-10 — El KPI «Departamentos» del Solicitante es 1: su propio departamento

Para el Solicitante, `total_departamentos` vale **1**: cuenta su propio registro de `departamento`
(el de `usuario.departamento_id`), sin sumar los demás departamentos de la sede ni los de la
institución. No se agrega un filtro de `activo`: es el departamento del actor, no una opción de
selector. Las **unidades y alertas** siguen siendo de la **sede de su departamento**, porque
`stock_sede` es por sede y no existe stock por departamento.

**Por qué:** el dashboard del Solicitante es «a nivel de su departamento»; el KPI debe describir ese
nivel, no el de la sede. El 1 no es una serie, pero es el valor correcto de un KPI que identifica el
ámbito departamental del tablero y evita sumar departamentos que el Solicitante no lee (la 007 le
da los tickets de su departamento, no los de la sede). El stock y las alertas no pueden ser
departamentales —`stock_sede` es la única fuente y es por sede—, así que se mantienen en la sede de
su departamento (018/011); contar los departamentos de la sede haría que el KPI hablara de otra
unidad organizacional que la del resto del tablero.

**Descartada:** los departamentos de la sede —sería un conteo de la sede en un
dashboard departamental y mostraría una unidad que el Solicitante no lee—; la institución —el
problema original—.

#### D-11 — La actividad del Bodeguero es de su sede; el Solicitante no la consulta

La sección «Actividad Reciente» del Bodeguero se acota a los movimientos cuyo saldo pertenece a su
sede (`stock_sede.sede_id == usuario.sede_id`); conserva el orden `fecha_movimiento DESC,
movimiento_id DESC`, el límite de 10 y la forma del DTO. El Administrador conserva la institución y
el Solicitante sigue sin consultarla (`actividad_disponible = false`, sin llamada a la consulta).
El Superadmin no tiene dashboard (403, 017). El filtro de sede se suma al institucional.

**Por qué:** la actividad es la auditoría de stock y el stock del Bodeguero es su sede; el 004 §9,
la 007 y la 016 ya le ocultan o le acotan las operaciones de otras sedes. El Solicitante no tiene
permiso sobre `GET /inventario/movimientos` (009 AC-10/AC-14); el dashboard no puede ser una vía
alternativa. Mantener el top 10 y el orden preserva AC-6 y la 028.

**Descartada:** mantener la actividad institucional para el Bodeguero (mezcla sedes y contradice el
resto de su vista); acotarla por departamento (los movimientos no tienen dimensión departamental;
el saldo es por sede); mostrarla al Solicitante (permiso denegado).

#### D-12 — Bordes: Bodeguero sin sede (200 con ceros y aviso), Solicitante sin departamento (403) y departamento sin sede (409)

- **Bodeguero sin `usuario.sede_id`, con institución resoluble:** el dashboard responde **200**
  con `unidades_en_stock=0`, `tickets_activos=0`, `total_departamentos=0`, `total_alertas=0`,
  `alertas=[]`, `actividad_disponible=true` y `actividad_movimientos=[]`; no se traduce a
  `sede_id IS NULL`, no se cae a la institución y no se devuelve 403/409. El frontend muestra el
  aviso de sede no asignada y los indicadores en cero (D-16), sin movimientos y **sin presentar el
  aviso como error**; no se muestra ningún dato institucional.
- **Solicitante sin `usuario.departamento_id`:** **403** de 007 D-31; la institución no se resuelve
  (`usuario → departamento → institución`) y no hay `200 []` ni ceros que oculten el error. La
  vista muestra su estado de error recuperable, no una nota de alcance ni datos institucionales.
- **Solicitante con departamento y `departamento.sede_id` nulo:** **409** de la lectura de
  stock/alertas, con la misma forma y `detail` que ya usa
  `inventario_service.sede_del_alcance_por_rol` (011/018):
  `{"detail": "El departamento del solicitante no tiene una sede asignada"}`. **No es un 409 de la
  lectura de tickets**, que por departamento seguiría siendo resoluble. El dashboard no devuelve un
  200 parcial con stock/alertas en cero —sería un cero falso— ni cae a la institución: **no se
  muestra** y el frontend lo presenta como error de ámbito. La operación declara el **409** en
  `responses`; no agrega una operación, un DTO ni cambia el conteo **77/79**.
- **Ámbito institucional no resoluble para cualquier rol limitado:** **403** vigente de 009
  AC-11/007 D-4, antes de resolver la sede o el departamento; nunca global.

**Por qué:** cada borde sigue el precedente de su propia superficie. El Bodeguero sin sede ya tiene
un estado de **vacío con aviso**, no de error, en la 004 §9 D-16 y en la 007 D-21 (`200 []`); el
dashboard es un read model sin selectores, no el ámbito/existencias de la 018 —cuyo 409 responde a
una superficie operativa que necesita resolver la sede para ofrecer opciones y filtrar—. El 403 del Bodeguero se descarta porque su institución
sí se resuelve y el rol está autorizado: negarlo confundiría «sin sede» con «sin institución». El
Solicitante sin departamento no puede resolver la institución y la 007 D-31 ya fija el 403 en toda
operación de tickets; el departamento sin sede sí resuelve departamento e institución, pero no el
stock, y la 018/011 ya usan 409 para ese caso: el 409 nace de la lectura de stock/alertas, no de la
de tickets, y un 200 con cero stock sería una lectura falsa.

**Descartada:** 409 para el Bodeguero sin sede (bloquea un rol válido y contradice 004 §9 D-16/007
D-21); 403 para el Bodeguero sin sede (mismo problema); 200/0 para el Solicitante sin departamento
(contradice 007 D-31 y oculta el ámbito irresoluble); 200/0 para el departamento sin sede (cero
falso de stock); `IS NULL` como coincidencia (fuga de tickets con sede nula).

#### D-13 — La frontera es el servidor; el cliente no filtra, no elige ámbito y no envía sede/departamento

El ámbito se resuelve en `dashboard_service` desde la identidad autenticada y la sesión del tenant:
`usuario.sede_id` para el Bodeguero, `departamento.sede_id` y el departamento actual del autor para
el Solicitante. El cliente no envía `sede_id`, `departamento_id` ni `institucion_id`, no filtra el
DTO, no oculta filas y no decide el alcance. La nota y el aviso del frontend se derivan de
`/auth/me` y son solo presentación; no cambian la petición. La intersección con la institución se
mantiene: el filtro de sede/departamento se suma al institucional, nunca lo sustituye.

**Por qué:** la 007 D-3/D-4 ya fija que la autorización es del servidor y que un parámetro del
cliente no amplía el ámbito; la 008 y el aislamiento por esquema separan instituciones. Un filtro en el cliente
no sería una frontera de seguridad, duplicaría las reglas de 007/018 y podría divergir de la API.
Un selector sugeriría una elección que no existe: el Bodeguero opera una sede y el Solicitante no
elige departamento; la 004 §9 D-13 ya rechazó ese selector para el tablero.

**Descartada:** filtrar en Angular (inseguro y duplicado); agregar `?sede_id`/`?departamento_id`
(contrato y autorización nuevos); un selector de sede/departamento (elección inexistente).

#### D-14 — Sin cambios de contrato, matriz, DDL ni modelo; solo cambia el alcance y la descripción

`GET /api/v1/dashboard/` sigue siendo una sola operación; la matriz central conserva **77**
operaciones y `/openapi.json` **79**; `DashboardAnaliticoRespuesta`, `DashboardKpiRespuesta`,
`AlertaStockRespuesta` y `MovimientoDashboardRespuesta` conservan sus campos y tipos; no hay query
params, endpoint, DTO, campo, rol, capacidad ni operación nuevos. El DDL, la semilla, el token
`016.1`, las **26/23** tablas y las **22** entidades quedan intactos; la 016, la 017, la 018, la
007, la 028, la 029 y la 004 §9 no se tocan. Solo cambian el alcance en los servicios, las
descripciones de la operación —que declaran el ámbito por rol— y las pruebas. El 409 de D-12 se
declara en `responses`; el **403 del Superadmin** se conserva (017); los conteos **77/79** no
cambian.

**Por qué:** es un ajuste de ámbito sobre un read model existente, de la misma clase que la
enmienda de la 007: no hay operación ni esquema nuevos. Un DTO con metadatos de ámbito o un
endpoint por rol duplicaría el read model y abriría un contrato que el cliente no necesita: la nota
se deriva de `/auth/me`, que ya publica sede y departamento.

**Descartada:** un endpoint por rol/ámbito (duplica el read model; nueva matriz/OpenAPI); un campo
`ambito`/`sede_id` en el DTO (cambio de contrato sin necesidad); un `?sede_id` (autorización).

#### D-15 — La enmienda vive en la 009 y supera solo lo necesario, sin reabrir 007/018/004 §9

La enmienda se registra en la 009 porque el dashboard es su objeto. Supera **solo para el
Bodeguero y el Solicitante** D-3, AC-8, AC-9, AC-10 y las líneas correspondientes de la tabla de
actores §4 (y precisa D-4 #1/#2/#3 y D-5); no reescribe esos textos. El Administrador y el resto de
la 009 siguen vigentes; el Superadmin no tiene dashboard (403, 017) y no se reabre. La 007 (lectura
por sede/departamento), la 011 (stock por sede), la 016 (badge), la 017 (retiro del dashboard al
Superadmin), la 018 (inventario por sede) y la 004 §9 (tablero por sede) se citan como precedentes
y no se reabren; la línea de la 011 AC-11 y de la 007 D-23 que dejaba el KPI del dashboard como
institucional «por diseño» se lee, para estos dos roles, con el ámbito de esta enmienda. No se crea
una feature nueva.

**Por qué:** una feature independiente sin operación, DTO ni DDL nuevos duplicaría la fuente de
verdad y sugeriría un alcance que no existe; el SDD conserva la historia y anota la superación
donde vive el objeto. Reabrir la 007 o la 018 reintroduciría reglas ya cerradas y probadas.

**Descartada:** una feature 030 (artefacto innecesario); reescribir la 009 cerrada (pierde
trazabilidad); reabrir 007/018/004 §9 (sus reglas son el precedente, no el objeto).

#### D-16 — Nota visible de alcance y aviso sin sede; sin selector y sin clave nueva de icono

El dashboard del frontend muestra, a partir de la identidad de `/auth/me` y sin cambiar la
petición:

- **Bodeguero con sede:** «Datos de tu sede: {nombre de la sede}.»
- **Solicitante con departamento y sede:** «Tickets de tu departamento: {nombre del departamento};
  stock y alertas de la sede: {nombre de la sede}.»
- **Bodeguero sin sede:** «Tu usuario no tiene una sede asignada. Los indicadores aparecen en cero
  hasta que un administrador te asigne una sede.»
- **Solicitante sin departamento (403):** la vista no muestra el dashboard; su estado de error
  (`role="alert"`, con el botón «Reintentar» existente) muestra el mensaje propio «Tu usuario no
  tiene un departamento asignado. El dashboard no está disponible hasta que un administrador te
  asigne uno.».
- **Solicitante con departamento sin sede (409):** la vista no muestra el dashboard; su estado de
  error (`role="alert"`, con «Reintentar») muestra el mensaje propio «La sede de tu departamento no
  está asignada. El dashboard de stock y alertas no está disponible hasta que un administrador la
  asigne.».
- **Administrador:** sin nota. **Superadmin:** no accede al dashboard; su entrada es
  `/control/dashboard` y `/dashboard` está retirado (017). No hay nota de alcance.

La nota es texto visible en el orden de lectura, no depende solo del color, no es un control, no se
puede desactivar y no agrega una petición. El aviso de sede no asignada del Bodeguero es
**informativo, no un error**: no usa `role="alert"` ni el estado de error y no ofrece «Reintentar»;
los 403/409 del Solicitante sí usan el estado de error con `role="alert"`. La UI **no muestra el
`detail` crudo** de la API: usa los mensajes propios de arriba, para no exponer lenguaje técnico. Si
se usa un icono, sale de las claves existentes y se consume con `app-icono`; no se agrega una clave
a `ICONOS` ni se reabre la 029.

**Por qué:** un recorte automático que oculta filas sin explicación se percibe como pérdida de
datos; la nota sustituye a la señal que daría un selector («estás viendo X») sin ofrecer una
elección que no existe. Es el mismo criterio de la 004 §9 D-19. La identidad ya está resuelta antes
de activar la ruta, así que no hace falta una segunda consulta ni un parámetro.

**Descartada:** no mostrar nota (confuso); un selector de sede/departamento (elección inexistente);
un banner descartable (el alcance sigue y podría ocultarse); una clave nueva de icono (reabre la
029).

### 10.5 Reglas del alcance por rol

#### Regla general

- El ámbito se resuelve en el servidor desde la identidad (`usuario.sede_id` para el Bodeguero;
  `departamento.sede_id` y el departamento actual del autor para el Solicitante) y la sesión del
  tenant. No se acepta `sede_id`, `departamento_id` ni `institucion_id` del cliente como autoridad.
- La institución sigue siendo la frontera externa: el filtro de sede/departamento se aplica **en
  intersección** con `institucion_id`, nunca en su lugar. Un `sede_id` que coincida entre
  instituciones en el arnés de pruebas no puede producir fuga.
- No se usa `IS NULL` como coincidencia: un ticket con `sede_id` nulo no es de la sede de nadie; un
  Bodeguero sin sede no coincide con él. `stock_sede.sede_id` es `NOT NULL`.
- Las fórmulas de los KPI, la criticidad `stock_actual <= stock_minimo` por pareja sede-producto
  (011), la exclusión de productos/categorías retirados (014), el límite/orden de la actividad y
  `total_alertas = len(alertas)` no cambian. Cambia el **ámbito**.
- **Tickets activos:** la regla vigente excluye `Cerrado` **y `Anulado`** (013 D-12/AC-22); AC-2 y
  D-4 #2 se leen así. La cláusula «solo sus propios tickets» del Solicitante queda superada por
  D-9 (departamento).
- El conteo de departamentos conserva D-4 #3 para Administrador y Bodeguero: cada PK una vez,
  incluidos los departamentos sin stock; no se agrega filtro de `activo` (el dashboard no es el
  selector de la 018). Para el Solicitante, `total_departamentos = 1` (su propio departamento,
  D-10), no el de la sede.

#### Ámbito por rol

| Rol | Unidades en stock | Tickets activos | Departamentos | Alertas | Actividad reciente |
|---|---|---|---|---|---|
| **Superadmin** | — | — | — | — | **Sin dashboard: `GET /dashboard/` 403 (017 D-9/AC-15); su superficie es `/control/*`** |
| **Administrador** | Su institución: todas sus sedes | Su institución: por el departamento del autor, incluye `sede_id` nulo | Su institución: todos los registros | Su institución: todas las filas críticas | Su institución, top 10 |
| **Bodeguero** | Su sede (`usuario.sede_id`) | Su sede: `ticket.sede_id == usuario.sede_id`; excluye otras sedes y `sede_id` nulo | Su sede | Su sede | Su sede, top 10; sin otras sedes |
| **Solicitante** | Sede de su departamento (`departamento.sede_id`) | Su departamento: autor con el mismo `Usuario.departamento_id` actual; incluye colegas y otros roles; excluye otros departamentos e instituciones | **1** (su departamento, D-10) | Sede de su departamento | No disponible: `actividad_disponible = false`, lista vacía y sin consulta |

Notas de la tabla:

1. **Tickets del Bodeguero vs. tickets del Solicitante.** El Bodeguero usa la **instantánea**
   `ticket.sede_id` (011), la misma que la 007 para listar y la 004 §9 para el tablero; el
   Solicitante usa el **departamento actual del autor** (`Usuario.departamento_id`, 007 D-26), no
   `ticket.sede_id`. El Administrador usa el departamento del autor dentro de su institución y por
   eso **sí** incluye tickets con `sede_id` nulo; el Bodeguero los excluye. Es la misma asimetría
   que ya existe entre la lista del Administrador y la del Bodeguero en la 007.
2. **Badge de la 016.** No se toca: el Bodeguero sigue contando solo su sede y el Solicitante solo
   sus confirmaciones pendientes. El KPI de tickets activos del dashboard no es el badge.
3. **Actividad del Solicitante.** La 009 AC-10 y la matriz vigente siguen denegando
   `GET /inventario/movimientos`; el dashboard no invoca la consulta y devuelve
   `actividad_disponible = false` con lista vacía.
4. **Stock del Solicitante.** La sede sale de su departamento actual; si cambia de departamento,
   el ámbito de stock y de tickets cambia con él (no hay instantánea para el actor). El ticket
   conserva su `sede_id` de la 011, pero el KPI de tickets del Solicitante no lo usa.

#### Precedencia de respuestas

1. **401** sin sesión o con Bearer inválido.
2. **403** por matriz/capacidad: el **Superadmin** en `GET /dashboard/` (017 D-9/AC-15).
3. **403** por institución no resoluble en cualquier rol limitado (009 AC-11/007 D-4); para el
   Solicitante sin departamento, el mismo **403** de 007 D-31.
4. **409** de la lectura de stock/alertas para el Solicitante con departamento y
   `departamento.sede_id` nulo (D-12); no es un 409 de tickets. El Bodeguero sin sede **no**
   responde 409.
5. **200** con datos o con ceros/listas vacías para el ámbito resuelto; el Bodeguero sin sede cae
   aquí con ceros/vacíos y aviso informativo en el cliente.

#### Persistencia, contrato y presentación

- No se crea tabla, entidad ni columna; las alertas siguen siendo una vista derivada de
  `stock_sede`, `producto`, `categoria`, `sede` e institución. No se persiste ninguna alerta.
- `GET /api/v1/dashboard/` conserva su `response_model` y sus respuestas **200/401/403/409**: el
  **403** incluye al Superadmin (017) y el **409** de D-12 se declara en `responses` con
  `{"detail": "El departamento del solicitante no tiene una sede asignada"}`; no gana parámetros ni
  cambia el DTO.
- El frontend no filtra, no envía ámbito y no agrega un selector; solo muestra la nota/aviso de
  D-16. La nota no es una frontera de seguridad: la autorización sigue en el servidor.
- La carga, el vacío, el error recuperable, el refresco silencioso de la 028 y la accesibilidad
  existentes se conservan; el dashboard sigue pidiendo una sola vez el DTO consolidado.

### 10.6 Criterios de aceptación de la enmienda (AC-17–AC-27)

> **Registro de evidencia (enmienda aprobada 04/Dic/2026; implementada y recorrida el 04/Dic/2026;
> validada por `@reviewer` y cerrada el 05/Dic/2026).**
> AC-17…AC-27 quedan marcados con evidencia concreta de tests, contrato y recorrido manual. La
> verificación prevista está en §10.7 y la evidencia completa en
> `evidencia/enmienda-dashboard-sede-departamento.md`. El veredicto de cierre es **APROBADO
> (05/Dic/2026)**: AC-17…AC-26 acreditados y **AC-27 parcial aceptado**, porque el login del usuario
> 16 (`ri.nilo@duocuc.cl`) no se pudo automatizar y la vista manual del Solicitante se hizo con el
> usuario 11, cuyo `usuario.sede_id=2` enmascara la prueba departamental; las cifras 452/0/1/1 de la
> fila 16 se sostienen por SQL y por los tests de E04D-2/E04D-4, no por observación UI. Cierre
> conforme a `AGENTS.md` §8.5 y §8.7 con `pytest`, `ng test`, `ng build`, contrato 77/79 y recorrido
> en 4200 y 8080.

- [x] **AC-17 — Bodeguero: unidades, departamentos y alertas de su sede.** DADO un Bodeguero con
  `usuario.sede_id` y una institución resoluble, CUANDO consulta el dashboard, ENTONCES
  `unidades_en_stock` es la suma de `stock_sede.stock_actual` de **su sede** (no la institución ni
  otra sede); `total_departamentos` cuenta los departamentos de **su sede** por PK, incluidos los
  que no tienen stock; `total_alertas` es el número de filas `(sede, producto)` críticas de **su
  sede** y `alertas` contiene exactamente esas filas, con `total_alertas == len(alertas)`. Ninguna
  fila de otra sede o institución aparece; una fila de otro `stock_sede` con el mismo producto no
  cuenta. SI su sede no tiene filas **de stock**, ENTONCES `unidades_en_stock=0`, `total_alertas=0`
  y `alertas=[]`; `total_departamentos` **conserva** el conteo por PK de los departamentos de la
  sede (puede ser 1 aunque no haya stock).
  - *Verificación prevista:* `test_dashboard_analitico.py` (HTTP, dos sedes en INST-A y datos en
    INST-B; el fixture ya tiene una sede con departamento y sin saldo) y
    `test_dashboard_service.py` (servicio); semilla: Bodeguero Maipu
    **unidades/departamentos/alertas 452/3/1** frente a Administrador **572/7/3**.
  - **Evidencia (04/Dic/2026):** HTTP `test_bodeguero_ve_su_sede_en_los_cinco_bloques` (9/2/1/2 y
    alertas solo de su sede), `test_bodeguero_de_la_sede_bodega_no_ve_la_sede_operaciones`
    (10/1/1/1) y `test_cruce_de_umbral_por_movimiento_real_no_persiste_alertas` (1/2 por sede);
    servicio `test_bodeguero_ve_su_sede_en_los_cinco_bloques` y
    `test_bodeguero_de_la_sede_bodega_no_ve_la_sede_operaciones`. Manual: Bodeguero 12
    **452/2/3/1** (unidades/departamentos/alertas 452/3/1) frente a Administrador 572/7/3. Suite
    completa **2635 passed / 145 skipped / 0 failed**.

- [x] **AC-18 — Bodeguero: tickets activos de su sede.** DADO un Bodeguero con sede, CUANDO consulta
  `tickets_activos`, ENTONCES cuenta solo los tickets de su institución con
  `ticket.sede_id == usuario.sede_id` cuyo `estado_ticket.nombre` no es exactamente `Cerrado` ni
  `Anulado`; excluye otras sedes y los `sede_id` nulos; no cuenta por autor ni «solo los míos». SI
  no hay tickets en su sede, ENTONCES devuelve cero. El ticket con `sede_id` nulo **no** cuenta
  para el Bodeguero, pero **sí** cuenta para el Administrador si el autor pertenece a su
  institución.
  - *Verificación prevista:* `test_dashboard_analitico.py` y `test_dashboard_service.py` con
    tickets en dos sedes, un `sede_id` nulo y estados varios; semilla: Maipu **2** (#1 y #4; #7 y
    #8 cerrados) frente a Administrador **6**.
  - **Evidencia:** HTTP `test_bodeguero_ve_su_sede_en_los_cinco_bloques` (2 activos de su sede;
    fuera `Cerrado`, `Anulado`, el `CERRADO` de otra sede y el `sede_id` nulo) y
    `test_kpi_tickets_activos_excluye_solo_el_nombre_literal_cerrado` (ampliado a `Anulado`);
    servicio `test_bodeguero_ve_su_sede_en_los_cinco_bloques` y
    `test_tickets_activos_excluye_solo_el_nombre_literal`;
    `test_ciclo_vida_dashboard_013.py::test_kpi_del_solicitante_no_cuenta_sus_anulados_ac_22`
    ajustado a la lectura departamental (3 activos, `Cerrado`/`Anulado` fuera). Manual: Sede Maipu
    **2** (#1 y #4).

- [x] **AC-19 — Bodeguero: actividad de su sede.** DADO un Bodeguero con sede y
  `actividad_disponible = true`, CUANDO el dashboard presenta la actividad, ENTONCES la lista
  contiene solo los movimientos cuyo `stock_sede.sede_id` es el de su sede, ordenados por
  `fecha_movimiento DESC` y `movimiento_id DESC`, con el límite de 10; ninguna fila de otra sede;
  sin movimientos, lista vacía. El DTO y el orden no cambian.
  - *Verificación prevista:* `test_dashboard_analitico.py` y `test_dashboard_service.py` con
    movimientos en dos sedes; la semilla solo tiene movimientos de Sede Maipu, así que el caso
    negativo (un movimiento de Sede 1) se cubre en prueba y el manual confirma que las tres filas
    son de Maipu.
  - **Evidencia:** HTTP `test_bodeguero_ve_su_sede_en_los_cinco_bloques` (solo el movimiento de su
    sede; excluye otra sede e INST-B), `test_actividad_limita_a_diez_y_ordena_descendente` y
    `test_actividad_desempata_por_id_descendente_ante_fechas_iguales`; servicio
    `test_actividad_ordena_por_fecha_y_id_descendente_con_limite`. Manual: **3** filas, todas de
    Sede Maipu.

- [x] **AC-20 — Solicitante: tickets activos de su departamento.** DADO un Solicitante con
  `usuario.departamento_id`, CUANDO consulta `tickets_activos`, ENTONCES cuenta cada ticket cuyo
  **autor** pertenece actualmente a su mismo `Usuario.departamento_id`, incluidos los de colegas y
  los de otros roles del departamento; no es «solo los míos»; excluye otros departamentos e
  instituciones; conserva la regla de estados de la 013 D-12/AC-22 (`Cerrado` y `Anulado` no
  cuentan). SI no hay tickets en su departamento, ENTONCES devuelve cero. La pertenencia es el
  departamento actual del autor, sin instantánea.
  - *Verificación prevista:* `test_dashboard_analitico.py` y `test_dashboard_service.py` con dos
    departamentos y un autor de otro rol en el mismo departamento; **no** se prueba un autor sin
    departamento: `Usuario.departamento_id` es `nullable=False` y no es fabricable sin violar el
    modelo; la exclusión se cubre con autores de otros departamentos. Semilla: departamento 6
    (Biblioteca) con el ticket **#8** cerrado → **0** activos; el #8 es visible por la lectura de
    la 007, no por el KPI.
  - **Evidencia:** HTTP `test_kpi_tickets_activos_solicitante_cuenta_los_de_su_departamento` (4) y
    `test_kpi_tickets_activos_solicitante_incluye_otros_roles_y_excluye_otro_departamento` (5);
    servicio `test_tickets_activos_solicitante_cuenta_los_de_su_departamento` y
    `test_tickets_activos_solicitante_incluye_otros_roles_y_excluye_otro_departamento`;
    `test_ciclo_vida_dashboard_013.py::test_kpi_del_solicitante_no_cuenta_sus_anulados_ac_22`
    (2→3 con el departamento actual del autor). Manual/SQL: dep. 6 **0** activos (solo #8,
    `Cerrado`); la vista se hizo con el usuario 11 por la limitación registrada en AC-27.

- [x] **AC-21 — Solicitante: unidades y alertas de la sede de su departamento; departamentos = 1; sin
  actividad.** DADO un Solicitante con departamento y `departamento.sede_id`, CUANDO consulta el
  dashboard, ENTONCES `unidades_en_stock` es la suma de `stock_sede.stock_actual` de la sede de su
  departamento; `total_alertas` y `alertas` son las filas críticas de esa sede y ninguna de otra;
  `total_departamentos` = **1**, el registro de su propio departamento, y **no** cuenta los demás
  departamentos de la sede; `actividad_disponible = false` y `actividad_movimientos = []`, sin
  consultar `GET /inventario/movimientos`. El stock y las alertas siguen siendo de la sede porque
  `stock_sede` es por sede; la regla de criticidad y el DTO no cambian.
  - *Verificación prevista:* `test_dashboard_analitico.py`, `test_dashboard_service.py` y
    `dashboard.component.spec.ts` (no actividad y `httpMock.expectNone('/inventario/movimientos')`);
    semilla: dep. 6 → **452/0/1/1**, con la alerta de Rotulador Marcador de Sede Maipu y sin
    actividad.
  - **Evidencia:** HTTP `test_solicitante_ve_unidades_y_alertas_de_la_sede_de_su_departamento`
    (9/4/1/2, `total_departamentos=1` y alertas solo de la sede) y
    `test_solicitante_sin_actividad_y_403_en_el_historial`; servicio
    `test_solicitante_ve_unidades_y_alertas_de_la_sede_de_su_departamento`; frontend
    `AC-26: el Solicitante ve la nota de departamento y sede, sin actividad ni historial` y
    `AC-10: el Solicitante no ve actividad y no consulta el historial`. Manual: **452/0/1/1** con
    nota y sin actividad (usuario 11; limitación parcial aceptada en AC-27).

- [x] **AC-22 — El Administrador conserva su alcance; el Superadmin no tiene dashboard (017).** DADO el
  Administrador, ENTONCES sus cinco bloques siguen siendo institucionales: incluye todas las sedes
  y los tickets con `sede_id` nulo si el autor pertenece a su institución; no hay filtro de sede.
  DADO el Superadmin, ENTONCES `GET /dashboard/` responde **403** (017 D-9/AC-15), la matriz lo
  excluye, no recibe KPI, alertas ni actividad y su superficie es `/control/*`
  (`/control/dashboard`; `/dashboard` está retirado).
  - *Verificación prevista:* regresión de `test_dashboard_analitico.py` y
    `test_dashboard_service.py`; semilla: Administrador **572/6/7/3** y actividad **3**. Los
    `test_superadmin_*` vigentes fijan **403** y no se tocan
    (`test_dashboard_superadmin_recibe_403_sin_datos_ac_15`,
    `test_kpi_departamentos_superadmin_recibe_403_ac_15`,
    `test_superadmin_unidades_en_stock_recibe_403_ac_15`,
    `test_superadmin_filas_de_alertas_y_actividad_recibe_403_ac_15`).
  - **Evidencia:** HTTP `test_administrador_conserva_los_cinco_bloques_institucionales` (30/4/4/3,
    dos sedes y `sede_id` nulo incluido), los cuatro `test_superadmin_*` sin tocar y
    `test_kpi_total_alertas_es_el_mismo_conjunto_que_el_listado` (403 del Superadmin); servicio
    `test_administrador_conserva_alcance_institucional_con_dos_sedes`. Regresión E04D-4: **59**
    casos `-k "superadmin or Superadmin"` verdes y `test_permisos_endpoints.py` sin modificar.
    Manual: Admin **572/6/7/3**; Superadmin `/control/dashboard` y `/dashboard` →
    `/acceso-denegado`.

- [x] **AC-23 — Sin fuga entre sedes, departamentos ni instituciones; sin parámetro de ámbito.** DADO
  un Bodeguero de Sede A, ENTONCES ningún bloque contiene datos de Sede B (misma institución) ni de
  otra institución; un ticket, saldo, departamento o movimiento de Sede B queda excluido; un
  ticket con `sede_id` nulo no coincide. DADO un Solicitante de Departamento A, ENTONCES no
  contiene tickets de Departamento B, ni stock/alertas de otra sede, y `total_departamentos = 1`
  (su departamento). Un
  `?sede_id=`, `?departamento_id=` o `?institucion_id=` enviado por el cliente se ignora y la
  respuesta es idéntica a la de la petición sin parámetro; un ámbito irresoluble no cae a global.
  - *Verificación prevista:* `test_dashboard_analitico.py` (parametrizado por rol y parámetro
    adversarial, dos sedes/departamentos e INST-A/INST-B) y `test_dashboard_service.py`; la
    intersección con la institución se comprueba aunque los ids de sede coincidan en el arnés.
  - **Evidencia:** HTTP `test_parametros_de_ambito_del_cliente_se_ignoran` (6 combinaciones
    rol/parámetro), `test_rol_limitado_solo_ve_su_institucion_y_el_parametro_ajeno_se_ignora`,
    `test_bodeguero_de_la_sede_bodega_no_ve_la_sede_operaciones`,
    `test_actividad_de_rol_limitado_no_incluye_otra_institucion` y
    `test_ambito_irresoluble_responde_403` (3 roles); servicio `test_ambito_irresoluble_responde_403`
    y `test_bodeguero_con_sede_e_institucion_irresoluble_responde_403`. OpenAPI sin parámetros
    (`test_openapi_del_dashboard_documenta_409_sin_operacion_nueva`). Manual: el Bodeguero no ve
    «Providencia» y las peticiones no llevan query string.

- [x] **AC-24 — Bordes de sede/departamento.** DADO un Bodeguero sin `usuario.sede_id` y con
  institución resoluble, ENTONCES **200** con `unidades_en_stock=0`, `tickets_activos=0`,
  `total_departamentos=0`, `total_alertas=0`, `alertas=[]`, `actividad_disponible=true` y
  `actividad_movimientos=[]`; no hay `IS NULL`, ni institución, ni 403/409; el aviso de sede no
  asignada es informativo, no un error. DADO un Solicitante sin `usuario.departamento_id`,
  ENTONCES **403**; no hay `200 []` ni ceros. DADO un Solicitante con departamento y
  `departamento.sede_id` nulo, ENTONCES **409** de la lectura de stock/alertas, no de la de
  tickets, con `{"detail": "El departamento del solicitante no tiene una sede asignada"}`; no hay
  200 parcial con cero stock ni fallback y el dashboard no se muestra. DADO un rol limitado con
  institución no resoluble, ENTONCES **403** vigente, nunca global; el Superadmin recibe **403**
  por matriz (017).
  - *Verificación prevista:* `test_dashboard_analitico.py` y `test_dashboard_service.py` con
    identidades fabricadas para los cuatro casos de borde; el 403 del Superadmin se cubre con los
    tests de la 017. La vista muestra el aviso informativo de sede no asignada (Bodeguero) o el
    error de ámbito (Solicitante), no datos institucionales.
  - **Evidencia:** HTTP `test_bodeguero_sin_sede_devuelve_ceros_y_listas_vacias` (200 con ceros y
    `actividad_disponible=true`), `test_bodeguero_con_sede_pero_institucion_irresoluble_responde_403`,
    `test_solicitante_sin_departamento_responde_403`,
    `test_dashboard_solicitante_sin_sede_de_departamento_responde_409` (`detail` literal) y
    `test_ambito_irresoluble_responde_403`; servicio `test_bodeguero_sin_sede_devuelve_dto_vacio`
    y `test_solicitante_departamento_sin_sede_responde_409`; OpenAPI declara el 409. Frontend:
    aviso informativo sin `role="alert"` y errores 403/409 con texto propio (AC-26).

- [x] **AC-25 — Contrato, matriz, DDL y modelo sin cambios.** DADO el contrato y la matriz, ENTONCES
  `GET /api/v1/dashboard/` sigue siendo una operación con el mismo `response_model` y los mismos
  campos/tipos; la matriz conserva **77** operaciones y `/openapi.json` **79**; no hay query
  params, endpoint, DTO, campo, rol ni capacidad nuevos; la descripción declara el ámbito por rol,
  el **403 del Superadmin** (017) y el **409** del departamento sin sede en `responses`; las
  respuestas son **200/401/403/409**; el DDL, la semilla, el token `016.1`, las
  **26/23** tablas y las **22** entidades quedan intactos; la 016, la 017, la 018, la 007, la 028,
  la 029 y la 004 §9 no cambian.
  - *Verificación prevista:* `app.openapi()` y `openapi.json`; `test_permisos.py` y
    `test_permisos_endpoints.py` (77/79); `test_dashboard_analitico.py` (contrato del DTO y 403 del
    Superadmin); `git diff` sin cambios en `database/` ni en los modelos.
  - **Evidencia:** `test_openapi_del_dashboard_documenta_409_sin_operacion_nueva` (**79**
    operaciones, **77** v1, `parameters=[]`, 409 con `detail`) y
    `test_openapi_del_dashboard_declara_200_y_response_model` (200/401/403 y DTO intacto);
    `test_no_existe_tabla_ni_columna_de_alertas`. E04D-3: `test_permisos_endpoints.py` **236
    passed** sin modificar. E04D-4: matriz **77**, `git status` sin `database/`, `app/models/`,
    `permisos.py` ni `dashboard_schema.py`. E04D-6: token `016.1`, **26/23** tablas y **22**
    entidades intactos. La descripción publica el ámbito por rol, el 403 de la 017 y el 409.

- [x] **AC-26 — Frontend: sin selector, con nota y estados de ámbito.** DADO un Bodeguero con sede,
  ENTONCES ve «Datos de tu sede: {nombre de la sede}.», no ve un selector/desplegable de sede ni
  envía `sede_id`/`departamento_id`/`institucion_id`, y la petición sigue siendo el único
  `GET /dashboard/`. DADO un Solicitante con departamento y sede, ENTONCES ve «Tickets de tu
  departamento: {nombre}; stock y alertas de la sede: {nombre}.», no ve «Actividad Reciente» y no
  consulta `/inventario/movimientos`. DADO un Bodeguero sin sede, ENTONCES ve el aviso informativo
  «Tu usuario no tiene una sede asignada. Los indicadores aparecen en cero hasta que un
  administrador te asigne una sede.», los indicadores en cero y ningún dato institucional; el
  aviso **no** usa `role="alert"` ni ofrece «Reintentar». DADO un Solicitante sin departamento
  (403), ENTONCES no ve el dashboard y su estado de error (`role="alert"` con «Reintentar») muestra
  «Tu usuario no tiene un departamento asignado. El dashboard no está disponible hasta que un
  administrador te asigne uno.». DADO un Solicitante con departamento sin sede (409), ENTONCES no
  ve el dashboard y su estado de error (`role="alert"` con «Reintentar») muestra «La sede de tu
  departamento no está asignada. El dashboard de stock y alertas no está disponible hasta que un
  administrador la asigne.»; el 409 es de la lectura de stock/alertas, no de los tickets. En ambos
  casos la UI no muestra el `detail` crudo. DADO el Administrador, ENTONCES no ve nota. DADO el
  Superadmin, ENTONCES no accede al dashboard: su entrada es `/control/dashboard` y `/dashboard`
  está retirado (017). La nota es texto visible, no depende solo del color, no es un control y no
  agrega una clave de icono; se conservan carga, vacío, error, refresco de la 028 y accesibilidad.
  - *Verificación prevista:* `dashboard.component.spec.ts` con identidades falsas del Bodeguero,
  Solicitante, Administrador, Bodeguero sin sede y Solicitante sin departamento/sin sede; aserciones
  concretas: el texto exacto de la nota del Bodeguero y del Solicitante; el aviso del Bodeguero sin
  sede con `[role="alert"]` **ausente** y los KPI en cero; el 403 y el 409 resueltos con
  `httpMock.expectOne('/dashboard/').flush({detail: …}, {status: 403|409})`, el texto exacto anterior
  dentro de `[role="alert"]` y el dashboard **no** renderizado; el Administrador sin nota. La
  retirada del Superadmin se acredita en los specs de la 017 (`superficies-retiradas.spec.ts`,
  `app.routes.spec.ts`), no se duplica aquí. `dashboard.service.spec.ts` (sin params/headers/body de
  ámbito); `ng test --watch=false --browsers=ChromeHeadless` y `ng build`.
  - **Evidencia:** `dashboard.component.spec.ts` → **36 SUCCESS** focalizados (30 previos + 6
  AC-26): `AC-26: el Bodeguero con sede ve la nota de su sede y no tiene selector`,
  `AC-26: el Solicitante ve la nota de departamento y sede, sin actividad ni historial`,
  `AC-26: el Administrador no ve nota de alcance`,
  `AC-26: el Bodeguero sin sede ve el aviso informativo con los KPI en cero y sin role="alert"`,
  `AC-26: el 403 del Solicitante sin departamento…` y
  `AC-26: el 409 del departamento sin sede…` (texto propio y reintento que relee);
  `dashboard.service.spec.ts` sin params/headers/body. Manual: **0** `<select>`, única petición
  `GET /dashboard/` sin query string y sin `/inventario/movimientos`; notas literales observadas.
  Build **391,87 kB**; `ng test` **957 SUCCESS**.

- [x] **AC-27 — Verificación y evidencia de la enmienda.** DADO el cierre de la enmienda, ENTONCES se
  documentan: `pytest` del backend (suite completa y los casos nuevos de
  `test_dashboard_analitico.py` y `test_dashboard_service.py`), `ng test` del frontend
  (`dashboard.component.spec.ts`) y `ng build`; el contrato **77/79** y el OpenAPI de
  `GET /dashboard/` (200/401/403/409); el recorrido manual en **4200** con Bodeguero,
  Solicitante, Administrador y Superadmin —este último **403 sin dashboard** (017)— y la semilla
  vigente (tabla de §10.7) y el humo en **8080** tras `docker compose -f docker-compose.yml build frontend`
  + `up -d frontend` —la nota es cambio de frontend y la imagen está congelada—; la evidencia se
  registra en `evidencia/enmienda-dashboard-sede-departamento.md` y se revisa la coherencia
  documental de `AGENTS.md`/`MEMORY.md`/skills (§8.7). Ningún AC se marca hasta que la evidencia
  exista; la enmienda no se declara cerrada en este documento.
  - *Verificación prevista:* los comandos de `AGENTS.md` §5 y §8.5; el registro de evidencia con
    las cifras reales observadas, no las históricas de §8/AC-16.
  - **Evidencia (04/Dic/2026):** suites registradas en E04D-4/E04D-5 y no reejecutadas en el cierre
    documental: `pytest -q` **2635 passed / 145 skipped / 0 failed** (355,57 s; gated no
    configurados en la sesión y el alcance es ORM, sin SQL específico nuevo) y `ng test` **957
    SUCCESS / 0 failed**; `ng build` **391,87 kB** (108,30 kB transfer). Contrato **77/79**,
    `GET /dashboard/` **200/401/403/409** y **0** parámetros. Manual 4200 y humo 8080 tras rebuild
    (imagen `sha256:1869baab49d4…`, `main-WPBKPP63.js`, `chunk-AHGUDPJD.js`): Bodeguero 12
    **452/2/3/1** + 3 de actividad y nota; Admin 13 **572/6/7/3**; Solicitante **452/0/1/1** sin
    actividad y con nota; Superadmin `/control/dashboard` y `/dashboard` → `/acceso-denegado`.
    Evidencia completa en `evidencia/enmienda-dashboard-sede-departamento.md`, incluida la
    **limitación parcial aceptada** del usuario 16: su login no se pudo automatizar, la vista se
    hizo con el usuario 11 (cuyo `usuario.sede_id=2` enmascara la prueba departamental) y la fila
    16 no se observó en UI; su **452/0/1/1** se sostiene por SQL y por los tests de E04D-2/E04D-4.
    Grep §8.7 sin referencias obsoletas. **Veredicto `@reviewer` APROBADO (05/Dic/2026):
    AC-17…AC-26 acreditados y AC-27 parcial aceptado** por la limitación del usuario 16 (usuario 11
    + SQL/tests). La enmienda queda cerrada.

### 10.7 Verificación prevista y evidencia

#### Tests

| Ámbito | Archivo | Qué debe cubrir |
|---|---|---|
| Backend HTTP | `backend/tests/funcional/integracion/test_dashboard_analitico.py` | AC-17…AC-25: Bodeguero por sede en los cinco bloques; Solicitante por departamento/sede; Administrador intacto; Superadmin **403** (017); no fuga; parámetros adversariales; 200/403/409; contrato 77/79 y DTO. |
| Backend servicio | `backend/tests/funcional/integracion/test_dashboard_service.py` | AC-17…AC-25: filtros por sede/departamento en los cinco helpers; `total_departamentos` del Solicitante = 1 (su departamento), no los de la sede; bordes sin sede/sin departamento; intersección institucional. |
| Backend contrato | `backend/tests/no_funcional/seguridad/test_permisos.py`, `test_permisos_endpoints.py` | Matriz **77**, OpenAPI **79**, operación `GET /dashboard/` para Administrador/Bodeguero/Solicitante (Superadmin excluido y 403) y sin params; 409 del departamento sin sede documentado. |
| Frontend | `frontend/src/app/features/dashboard/dashboard.component.spec.ts` | AC-21/AC-26: nota del Bodeguero y del Solicitante, aviso sin sede (no error), errores 403/409 con texto propio, sin selector, sin actividad para el Solicitante, sin params, Administrador sin nota, Superadmin no accede (017), carga/vacío/error y accesibilidad. |
| Frontend servicio | `frontend/src/app/features/dashboard/services/dashboard.service.spec.ts` | Regresión: una sola lectura tipada, sin params/headers/body de ámbito. |

Comandos: `cd backend && pytest`; `cd frontend && npx ng test --watch=false
--browsers=ChromeHeadless` (con `CHROME_BIN` a Edge) y `npx ng build`. La suite backend puede
requerir los gated de PostgreSQL solo si la implementación usa SQL específico; el alcance de esta
enmienda es filtros ORM, así que la suite SQLite es la principal.

> **Nota de vigencia:** las referencias históricas de §7/§8 a
> `test_dashboard_permite_a_los_cuatro_roles` y a una matriz de cuatro roles quedaron superadas
> por la **017**: el contrato vigente es **Administrador, Bodeguero y Solicitante** con dashboard y
> **Superadmin 403**. El nombre vigente de esos casos es
> `test_dashboard_permite_a_los_tres_roles_institucionales` y
> `test_operacion_dashboard_declarada_solo_para_los_roles_institucionales`. No se reescribe §7/§8;
> esta nota y §10.8 fijan la lectura vigente.

**Tests existentes que cambian (o se remiten a la 017).** No se reescriben los históricos de §7/§8;
estos son los que la implementación debe ajustar:

- `test_dashboard_analitico.py::test_kpi_tickets_activos_solicitante_cuenta_solo_los_propios`:
  el Solicitante ya no cuenta «solo los propios»; en el fixture pasa de **2** (propios) a **4**
  (departamento, con los de colegas). El nombre puede conservarse o renombrarse a
  `..._cuenta_los_de_su_departamento`.
- `test_dashboard_analitico.py::test_rol_limitado_solo_ve_su_institucion_y_el_parametro_ajeno_se_ignora`:
  el Bodeguero necesita una sede en el fixture y las cifras de su sede; el parámetro
  `?institucion_id=` sigue ignorándose. Administrador y Solicitante conservan su caso, con el
  alcance nuevo del Solicitante.
- `test_dashboard_analitico.py::test_cruce_de_umbral_por_movimiento_real_no_persiste_alertas`:
  las cifras del Bodeguero pasan de **2/3** a **1/2** en el escenario; la no persistencia de
  alertas no cambia.
- `test_dashboard_analitico.py::test_kpi_tickets_activos_excluye_solo_el_nombre_literal_cerrado`:
  se amplía a la regla vigente de la 013 D-12/AC-22, que excluye `Cerrado` **y `Anulado`**; los
  nombres con otro casing siguen contando.
- `test_superadmin_*`: `test_dashboard_superadmin_recibe_403_sin_datos_ac_15`,
  `test_kpi_departamentos_superadmin_recibe_403_ac_15`,
  `test_superadmin_unidades_en_stock_recibe_403_ac_15` y
  `test_superadmin_filas_de_alertas_y_actividad_recibe_403_ac_15` **siguen 403 y no se tocan**;
  no se usan como evidencia de esta enmienda.
- `test_dashboard_service.py::test_tickets_activos_solicitante_cuenta_solo_los_propios`: pasa de
  propios a departamento, igual que el caso HTTP. `test_alcance_institucional_global_para_superadmin`
  es histórico del servicio global y **no forma parte de esta enmienda**: no se usa como evidencia
  del dashboard HTTP.
- `dashboard.component.spec.ts`: la identidad auxiliar por defecto es `Superadmin`, que ya no tiene
  dashboard; se cambia a una identidad con dashboard (p. ej. `Administrador`) para los casos
  generales y se usan identidades explícitas de Bodeguero/Solicitante para las notas y los estados
  de ámbito. El Superadmin se remite a `superficies-retiradas.spec.ts`/`app.routes.spec.ts` (017).
- `test_dashboard_analitico.py::test_dashboard_permite_a_los_tres_roles_institucionales` y
  `::test_dashboard_solicitante_no_expone_actividad`: usan `datos_base`, cuyo departamento tiene
  `sede_id=NULL`; con D-12/AC-24 el Solicitante recibe **409**, no 200. Hay que sembrar la sede con
  `asegurar_sede_de_departamento`
  (`backend/tests/funcional/integracion/_soporte_sede_011.py`) o usar `escenario_kpi` para los
  casos 200; el caso sin sede se afirma como **409**. No se pueden mantener como «no se toca».

#### Recorrido manual 4200/8080 con la semilla vigente

La semilla es la vigente (`016.1`: 8 tickets en `INST-001`, stock en `stock_sede`, movimientos solo
en Sede Maipu). Las cifras de §8/AC-16 son históricas de la fuente anterior a la 011/026 y **no**
se usan como baseline. El recorrido debe confirmar:

| Rol / identidad | Unidades | Tickets activos | Departamentos | Alertas | Actividad | Nota |
|---|---:|---:|---:|---:|---|---|
| **Bodeguero** usuario 12 (Sede Maipu, dep. 6) | **452** | **2** (#1, #4; #7/#8 cerrados) | **3** (dep. 2, 4, 6) | **1** (Rotulador Marcador, 12 = mín. 12) | **3**, todas de Sede Maipu | «Datos de tu sede: Sede Maipu.» |
| **Solicitante** usuario 16 (dep. 6, Sede Maipu; `usuario.sede_id=NULL`) | **452** | **0** (el dep. 6 solo tiene el #8, cerrado) | **1** (su departamento, D-10) | **1** (la misma de Sede Maipu) | **No disponible** (sin sección) | «Tickets de tu departamento: Biblioteca; stock y alertas de la sede: Sede Maipu.» |
| **Administrador** usuario 13 (`INST-001`) | **572** | **6** (#1…#6) | **7** | **3** (Sede 1: prod. 7 y 8; Sede 2: prod. 9) | **3** | Sin nota |
| **Superadmin** | — | — | — | — | — | **403 sin dashboard (017)**; `/control/dashboard` |

Notas del recorrido:

- El Bodeguero no debe ver las alertas de Sede 1 (productos 7 y 8), los departamentos 1, 3, 5 y 7
  ni los tickets activos #2, #3, #5 y #6. El Administrador sí los ve.
- La semilla solo tiene movimientos de Sede Maipu; por eso las tres filas de actividad del
  Bodeguero son de su sede y coinciden en número con las del Administrador. La exclusión de una
  sede distinta se acredita en prueba con un movimiento sembrado en Sede 1; el manual confirma que
  todas las filas mostradas son «Sede Maipu».
- El Solicitante no debe ver la sección «Actividad Reciente» ni disparar
  `GET /inventario/movimientos`; su KPI de tickets es **0** porque el único ticket de su
  departamento (#8) está cerrado, no porque la lectura de la 007 le oculte el departamento.
- **Semilla del Solicitante:** el usuario 11 de la semilla tiene `usuario.sede_id=2` además de
  `departamento.sede_id=2`, lo que puede enmascarar un bug que use `usuario.sede_id` en lugar del
  departamento. El manual preveía al **usuario 16** (`ri.nilo@duocuc.cl`, dep. 6,
  `usuario.sede_id=NULL`, sede del departamento 2); su login no se pudo automatizar (cuenta Clerk
  sin `+clerk_test`), así que E04D-6 usó al usuario 11 **solo para la vista** y registró la
  limitación como parcial aceptada. No se modifica la semilla.
- El Bodeguero sin sede no está en la semilla (todos los Bodegueros tienen sede). Su caso se
  acredita por API/servicio (**200 con los cuatro KPI en cero**, sin movimientos) y por la prueba
  de componente con una identidad sin sede; el aviso es informativo, no un error. Si se dispone de
  una identidad sin sede en la base de desarrollo, se contrasta por API.
- El Solicitante con departamento sin sede no está en la semilla. Su caso se acredita por
  API/servicio (**409 de la lectura de stock/alertas, no de tickets**, con
  `{"detail": "El departamento del solicitante no tiene una sede asignada"}`); el dashboard no se
  muestra y el frontend lo presenta como error de ámbito, sin datos institucionales.
- **Superadmin:** no se recorre el dashboard; se comprueba que `GET /dashboard/` responde **403**
  (017), que la matriz lo excluye y que su entrada es `/control/dashboard` (`/dashboard` retirado).
- **8080:** la nota es un cambio de frontend de producción; hay que reconstruir la imagen
  (`docker compose -f docker-compose.yml build frontend` + `up -d frontend`) y hacer el humo con
  el bundle nuevo. Sin reconstruir, 8080 muestra la vista anterior y el recorrido no acredita
  AC-26.
- **4200:** recorrido funcional con Bodeguero, Solicitante, Administrador y Superadmin (403) y la
  semilla; la evidencia registra las cifras reales observadas y cualquier desviación (por ejemplo,
  si la base no se recreó), igual que en la 007.

La evidencia se guarda en `docs/spec/features/009-dashboard-analitico-alertas/evidencia/
enmienda-dashboard-sede-departamento.md` (creada en E04D-6). El cierre de la enmienda exigió las
tareas de su `tasks.md` (E04D-1…E04D-7, ejecutadas), todos los AC con evidencia, `pytest` y `ng test`
verdes, `ng build` limpio, contrato 77/79 y los dos puertos recorridos; `MEMORY.md` y `roadmap.md`
registran la enmienda **cerrada el 05/Dic/2026 con `@reviewer` APROBADO** (AC-27 parcial aceptado).

### 10.8 Superación y vigencia

| Elemento de la 009 | Estado tras la enmienda |
|---|---|
| **§3** (ámbito institucional en servidor para Administrador, Bodeguero y Solicitante) | **Vigente como frontera externa** para Administrador, Bodeguero y Solicitante; el Superadmin se rige por la **017** (403). Para el Bodeguero y el Solicitante se lee con el ámbito de sede/departamento de esta enmienda, sin reescribir el texto. |
| **D-3** (ámbito institucional de Administrador, Bodeguero y Solicitante; Solicitante solo sus tickets) | **Superado por esta enmienda para el Bodeguero y el Solicitante** por D-8/D-9; la **017** ya superó la parte del Superadmin (dashboard retirado, **403**). El Administrador conserva la institución. La prohibición de aceptar el ámbito desde el cliente y el 403 de ámbito no resoluble siguen vigentes. |
| **AC-8** (rol limitado no ve otra institución; Bodeguero no ve movimientos de INST-B; sin parámetro que amplíe) | **Vigente en la frontera institucional y en la prohibición de parámetros**; **superado en el alcance** para el Bodeguero (su sede, no su institución) y el Solicitante (departamento/sede). La no fuga entre instituciones se conserva y se refuerza en AC-23. |
| **AC-9** (Solicitante solo sus tickets; Administrador y Bodeguero por institución) | **Superado para el Solicitante** (departamento, D-9) y **para el Bodeguero** (sede, D-8). El Administrador conserva su conteo; el Superadmin no tiene dashboard (**403**, 017). |
| **AC-10** (Solicitante ve KPI y alertas institucionales, sin actividad) | **Superado en los KPI y alertas**: tickets y departamentos por departamento (D-9/D-10), stock y alertas por la sede de su departamento; **vigente la ausencia de actividad** y el 403 de `GET /inventario/movimientos`. |
| **Tabla de actores §4** | **Superadas las líneas del Bodeguero y del Solicitante**; la de Administrador sigue; la de Superadmin queda fuera del dashboard (**403**, 017). |
| **D-4 #1/#2/#3** | Se leen con el ámbito de esta enmienda: #1 conserva su fórmula; #2 conserva la fórmula de estado (**`Cerrado` y `Anulado`**, 013 D-12/AC-22) pero la cláusula «solo sus propios tickets» del Solicitante queda superada por D-9; #3 conserva el conteo por PK para Administrador y Bodeguero, y para el Solicitante vale **1** (D-10); el Superadmin no tiene dashboard (017). La fuente `stock_sede`, la criticidad y el `total_alertas = len(alertas)` no cambian. |
| **§6 (regla del KPI de departamentos)** | Para el Solicitante se lee con D-10 (**1**, su departamento); para Administrador y Bodeguero se conserva el conteo por PK con los departamentos sin stock. El Superadmin no aplica (017). |
| **D-5** | Vigente para Administrador y Bodeguero: la actividad sigue siendo de la auditoría, con top 10/orden; el Bodeguero la ve de su sede y el Solicitante no la consulta. El Superadmin no tiene dashboard (017). |
| **D-6** | Vigente en su principio: no hay tabla/columna de alertas; el modelo vigente es el de **22** entidades y no se toca. |
| **D-7** | Superado en su «la Sede no se anticipa» por la **011**, que ya introdujo `sede` y `stock_sede`; esta enmienda no reabre D-7 y usa el ámbito de sede vigente. |
| **AC-4, AC-5, AC-12, AC-13** | Vigentes: la criticidad por pareja sede-producto, el mismo conjunto de alertas, la no persistencia y la ausencia de tabla/columna de alertas no cambian. |
| **AC-1, AC-2 (resto), AC-3 (resto; el Solicitante se lee con D-10 = 1), AC-6, AC-11, AC-14, AC-15, AC-16** | Vigentes con el ámbito de esta enmienda; **AC-2 se lee con `Cerrado` y `Anulado`** (013 D-12/AC-22); AC-11 (403 institucional) se conserva; AC-14/AC-16 se leen con el contrato **77/79** (200/401/403/409) y el cierre propio de la enmienda. **AC-7 y la parte global de AC-14/AC-16 son históricas**: la **017** retiró el dashboard del Superadmin y no se reabre. |
| **007, 011, 016, 017, 018, 004 §9, 028, 029** | Citadas como precedentes; no se reabren. La **017** retiró el dashboard del Superadmin (**403**, superficie `/control/*`); la 011 AC-11 y la 007 D-23 dejan de leerse como «KPI del dashboard institucional por diseño» **solo** para el Bodeguero y el Solicitante; el resto de sus reglas sigue. |

No se reescribe el texto histórico de la 009: las líneas superadas conservan su redacción y su
evidencia; esta §10 es la regla vigente para el Bodeguero y el Solicitante, el Administrador
conserva la 009 y el Superadmin se rige por la 017.

### 10.9 Restricciones de la enmienda

- Clerk sigue siendo la única autoridad de autenticación; no se emite ni acepta JWT local HS256.
- La autorización real es del servidor; la nota y el aviso del frontend son presentación y no
  sustituyen la matriz ni el ámbito de los servicios.
- El ámbito se deriva de la identidad (`usuario.sede_id`, `departamento.sede_id`, departamento
  actual del autor) y de la sesión del tenant; nunca de `sede_id`, `departamento_id` ni
  `institucion_id` del cliente.
- No se crea persistencia de alertas; `movimiento_inventario` sigue siendo la auditoría inmutable y
  `stock_sede` el único saldo.
- No se cambia el modelo vigente (**22** entidades; **26/23** tablas; token `016.1`) ni se incorpora
  stock por departamento; si una implementación posterior lo exigiera, debe detenerse y pedir la
  justificación y aprobación documental en `stack.md`.
- La criticidad sigue siendo `stock_actual <= producto.stock_minimo` por pareja sede-producto
  (011), con la exclusión de productos/categorías retirados (014); no se introducen umbrales
  configurables.
- El KPI de departamentos del Solicitante vale **1** (su propio departamento), no el conteo de la
  sede; las unidades y alertas siguen siendo de la sede de su departamento porque `stock_sede` es
  por sede.
- El Superadmin no tiene dashboard: `GET /dashboard/` responde **403** (017 D-9/AC-15), la matriz lo
  excluye y su superficie es `/control/*`; no se reabre la 017 ni se modifica la matriz.
- El Bodeguero sin sede no se interpreta como «toda la institución» ni como `sede_id IS NULL`; el
  Solicitante sin departamento no se interpreta como un ámbito global; el departamento sin sede no
  se interpreta como stock cero.
- **Cierre documental:** `stack.md` ya describe el dashboard vigente (Superadmin **403** de la 017 y
  ámbito por sede/departamento de esta enmienda); el plan §7 y las tareas E04D-1…E04D-7 se
  ejecutaron y la enmienda fue **validada por `@reviewer` (APROBADO, 05/Dic/2026)**, con **AC-27
  parcial aceptado** por la limitación del usuario 16.
