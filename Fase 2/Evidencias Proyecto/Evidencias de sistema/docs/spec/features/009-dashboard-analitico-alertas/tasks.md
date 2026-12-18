# Feature 009 — Tareas

Spec: [`spec.md`](spec.md) · Plan: [`plan.md`](plan.md)

> Ejecutar en orden. Las tareas son acotadas a sesiones de implementación; primero se escriben pruebas observables (TDD) y después se implementan los contratos necesarios. Si el código contradice la spec aprobada o requiere modelo, migración, persistencia de alertas o ampliar permisos del Solicitante, detenerse y consultar.

## Tareas de implementación

- [x] **T1 — Especificar pruebas HTTP de contrato, permisos y casos base**
  - Archivos: `backend/tests/funcional/integracion/test_dashboard_analitico.py` (nuevo), `backend/tests/no_funcional/seguridad/test_permisos_endpoints.py`.
  - Escribir primero casos rojos para GET consolidado, response model/status, sin datos, roles permitidos, Solicitante sin actividad y mantenimiento de 403 en `/inventario/movimientos`; ampliar matriz independiente de referencia.
  - **AC:** AC-10, AC-13, AC-14.
  - **Verificación:** las pruebas nuevas fallan solo por la ruta/contrato todavía inexistentes (no por imports, fixture inválido ni errores de sintaxis).
  - **Hecho cuando:** el conjunto rojo fija ruta, roles, 200/401/403 y el no cambio del permiso vigente de movimientos.

- [x] **T2 — Probar primero reglas de KPI y filas críticas**
  - Archivos: `backend/tests/funcional/integracion/test_dashboard_analitico.py`.
  - Cubrir unidades totales, tickets excluidos solo por nombre literal «Cerrado», departamentos contados por PK incluso sin inventario, filas críticas M-1/M/M+1/min=0, homónimos y ausencia de producto sin inventario.
  - **AC:** AC-1, AC-2, AC-3, AC-4.
  - **Verificación:** pytest rojo por ausencia del servicio/endpoint, con fixtures válidas y expectativas observables por HTTP.
  - **Hecho cuando:** cada borde del conteo está representado por datos semilla diferenciables sin IDs fijos.

- [x] **T3 — Probar primero aislamiento, atribución y cambio de umbral sin alertas persistidas**
  - Archivos: `backend/tests/funcional/integracion/test_dashboard_analitico.py`, `backend/tests/conftest.py` solo si se requieren fixtures reutilizables adicionales.
  - Cubrir dos instituciones, homónimos, filtros de los cuatro roles, ámbito irresoluble 403, lista KPI-alertas idéntica, cruce del umbral por movimiento real y conteo/auditoría sin filas de alerta duplicadas. Comprobar que el escalar global de unidades puede sumar instituciones, y que filas de alerta/actividad conservan atribución.
  - **AC:** AC-5, AC-7, AC-8, AC-11, AC-12, AC-13.
  - **Verificación:** casos rojos con assertions contra respuesta HTTP y conteos auditables; ninguna prueba depende de que SQLite acredite una constraint PostgreSQL no relacionada.
  - **Hecho cuando:** todas las garantías multiinstitución y de ausencia de persistencia tienen una expectativa reproducible.

- [x] **T4 — Probar primero actividad, límite, orden y permiso de Solicitante**
  - Archivos: `backend/tests/funcional/integracion/test_dashboard_analitico.py`.
  - Sembrar movimientos con fechas iguales/distintas y dos instituciones. Verificar los diez más recientes en orden fecha DESC/id DESC, campos de ubicación/institución y 403 directo de Solicitante al historial existente.
  - **AC:** AC-6, AC-7, AC-10.
  - **Verificación:** pytest rojo por endpoint ausente, no por fecha o fixture; prueba directa de movimientos conserva 403 en estado actual.
  - **Hecho cuando:** hay asserts de límite, orden determinista y no exposición a Solicitante.

- [x] **T5 — Definir contrato Pydantic del dashboard**
  - Archivos: `backend/app/schemas/dashboard_schema.py` (nuevo).
  - Implementar DTOs de KPI, fila crítica, movimiento resumido y respuesta consolidada según el plan; tipos explícitos, sin `from_attributes` para datos agregados, listas vacías válidas y nombres en español.
  - **AC:** AC-1, AC-5, AC-6, AC-7, AC-13.
  - **Verificación:** pruebas de serialización/schema y OpenAPI apuntan a los campos y tipos esperados; ningún campo de ticket personal se expone.
  - **Hecho cuando:** el contrato Pydantic representa todas las secciones, institución por fila y `actividad_disponible`.

- [x] **T6 — Implementar el servicio agregado, ámbito y read models**
  - Archivos: `backend/app/services/dashboard_service.py` (nuevo), `backend/app/services/ambito_service.py` y `inventario_service.py` solo si se justifica helper compartible.
  - Implementar `obtener_dashboard_analitico()` con queries SQLAlchemy ORM/Core: resolver ámbito con helper existente; sumar stock; contar tickets por estado literal y alcance vigente; contar departamentos por PK; construir una sola lista crítica con regla por fila; actividad opcional y limitada a 10 para roles autorizados; atribución institucional por fila para Superadmin. Reutilizar `es_stock_critico`; no cambiar endpoints actuales ni persistir alertas.
  - **AC:** AC-1…AC-12.
  - **Verificación:** ejecutar pruebas HTTP T1–T4, probar sin datos/ámbito irresoluble/homónimos y comparar conteo KPI de alertas con la lista. Inspección de queries confirma que el servicio no descarga tickets completos ni tiene n+1 por filas.
  - **Hecho cuando:** la suite de casos de servicio/end-to-end queda verde y no hay SQL raw, lógica de negocio en routers ni lecturas globales por fallo de ámbito.

- [x] **T7 — Publicar endpoint protegido y registrar la operación de matriz**
  - Archivos: `backend/app/api/v1/endpoints/dashboard.py` (nuevo), `backend/app/api/v1/api.py`, `backend/app/core/permisos.py`.
  - Añadir `GET /api/v1/dashboard/`, `DashboardAnaliticoRespuesta`, `200` explícito, descripción OpenAPI, 401/403 documentados y dependencia `requiere_operacion`. Agregar solo la operación dashboard para `_TODOS`; conservar sin cambios la entrada de `GET /api/v1/inventario/movimientos` (Solicitante excluido). Router delgado; delega al servicio.
  - **AC:** AC-8, AC-10, AC-11, AC-13, AC-14.
  - **Verificación:** `pytest` de endpoint/matriz/roles; inspeccionar `/openapi.json` con 200, response model, parámetros inexistentes, 401/403; invocar historial como Solicitante y confirmar 403.
  - **Hecho cuando:** el conjunto de rutas reales y la matriz de referencia independiente coinciden y todos los casos de autorización pasan.

- [x] **T8 — Añadir tipos TypeScript y servicio HTTP tipado**
  - Archivos: `frontend/src/app/shared/interfaces/index.ts`, `frontend/src/app/features/dashboard/services/dashboard.service.ts` (nuevo), `frontend/src/app/features/dashboard/services/dashboard.service.spec.ts` (nuevo).
  - Reflejar el DTO Pydantic en interfaces TypeScript `snake_case` y crear una llamada única `obtenerDashboard()` al endpoint; no enviar institución/departamento ni reutilizar historial de movimientos.
  - **AC:** AC-7, AC-8, AC-13, AC-15.
  - **Verificación:** `HttpTestingController` verifica método/URL/respuesta, ausencia de params, headers de ámbito y body; respuesta con datos se transmite íntegra.
  - **Hecho cuando:** prueba del servicio pasa y tipos reflejan el schema backend sin alias/campos inferidos.

- [x] **T9 — Probar primero la vista de dashboard y estados por rol**
  - Archivos: `frontend/src/app/features/dashboard/dashboard.component.spec.ts` (nuevo).
  - Crear casos de integración standalone con servicio simulado/HTTP testing para KPI/etiqueta exacta, alertas, actividad, placeholder ausente, carga, vacío, error/reintento, Superadmin atribuido y Solicitante sin movimientos ni llamada al endpoint de historial.
  - **AC:** AC-1, AC-5…AC-10, AC-15.
  - **Verificación:** test inicialmente rojo por template/componente aún con datos estáticos y sin service; fixture cubre identidad/roles en el formato del servicio de autenticación.
  - **Hecho cuando:** assertions del DOM y del número de peticiones fijan el comportamiento esperado sin depender de estilo frágil.

- [x] **T10 — Integrar componente y template Angular con datos reales**
  - Archivos: `frontend/src/app/features/dashboard/dashboard.component.ts`, `frontend/src/app/features/dashboard/dashboard.component.html`.
  - Cargar la respuesta consolidada con estado `signal()` para carga/datos/error, valores derivados `computed()` cuando corresponda y reintento. Reemplazar KPI; retirar placeholder de sedes; presentar lista única de alertas; representar actividad solo si `actividad_disponible`; conservar lista vacía explícita para roles autorizados; no mostrar muestras ni solicitudes de movimientos para Solicitante.
  - **AC:** AC-1, AC-5…AC-10, AC-15.
  - **Verificación:** pruebas de componente T9 pasan; template usa Tailwind, estructura accesible y errores con `role="alert"`; compilación Angular sin NgModule ni paquete nuevo.
  - **Hecho cuando:** dashboard responde a DTO y estados sin valores quemados, y no incluye el placeholder ni tráfico histórico para Solicitante.

- [x] **T11 — Ejecutar suites y consolidar pruebas de contrato/regresión**
  - Archivos: backend tests de dashboard/permisos y pruebas frontend del dashboard; fixtures solo si el descubrimiento exige arreglos estrictamente compartidos.
  - Ejecutar suites completas y ajustar únicamente fixtures/contratos afectados; comprobar no regresión en `/inventario/movimientos`, tickets, ámbitos existentes y rutas del dashboard.
  - **AC:** AC-1…AC-15.
  - **Verificación:** `cd backend && pytest`; Edge vía `$env:CHROME_BIN = "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"`, luego `cd frontend && npx ng test --watch=false --browsers=ChromeHeadless`.
  - **Hecho cuando:** pytest y ng test completos terminan en verde, las pruebas gated PostgreSQL se reportan por separado si `POSTGRES_TEST_URL` está configurado y no quedan regresiones de matriz.

## Checks de cierre

- [x] **T12 — Revisar contrato y registrar evidencia AC-1…AC-15**
  - Archivos: `docs/spec/features/009-dashboard-analitico-alertas/spec.md` (solo evidencia, sin alterar requisitos).
  - Revisar `/openapi.json`, matriz, pytest, ng test, casos de dos instituciones, umbral, 403 Solicitante, no persistencia de alertas, placeholder y estado de error/vacío; registrar evidencia concreta por AC.
  - **AC:** AC-1…AC-15.
  - **Verificación:** evidencia vinculada a test/comando/respuesta/recorrido y no por inferencia; revisión explícita de que Superadmin tiene escalar global único, filas con atribución, departamentos sin inventario contados y movimientos no autorizados a Solicitante.
  - **Hecho cuando:** cada AC aplicable tiene evidencia comprobable y el contrato publicado coincide con DTO y permisos aprobados.

- [x] **T13 — Suites completas y recorrido funcional en 4200**
  - Archivos: ninguno salvo registrar evidencia en spec y actualizar `MEMORY.md` cuando se cierre.
  - Ejecutar suites completas; recorrer el dashboard real en 4200 con Superadmin, Administrador/Bodeguero y Solicitante; contrastar métricas/alertas con datos persistidos, asegurar atribución global, ámbito local, «Unidades en Stock», retiro placeholder y no actividad para Solicitante.
  - **AC:** AC-1…AC-12, AC-15, AC-16.
  - **Verificación:** evidencia de sesión/rol y consultas API/DB no sensibles, salida pytest/ng test y estados UI; verificar además la lectura directa 403 de movimientos para Solicitante.
  - **Hecho cuando:** recorrido funcional contra puerto 4200 y backend actual documenta los casos de rol/ámbito y su correspondencia con datos reales.

- [x] **T14 — Reconstruir frontend y ejecutar humo en 8080**
  - Archivos: ninguno salvo registrar evidencia en spec.
  - Ejecutar `docker compose -f docker-compose.yml build frontend` seguido de `docker compose -f docker-compose.yml up -d frontend`; comprobar build producción, ruta dashboard en nginx y flujo básico con build recién creado.
  - **AC:** AC-15, AC-16.
  - **Verificación:** comprobar que `index.html` y bundles corresponden a la imagen nueva, vista real, KPI/alertas visibles y navegación responde; no reutilizar imagen pre-feature.
  - **Hecho cuando:** la imagen reconstruida sirve el dashboard de la 009 y el humo queda documentado.

- [x] **T15 — Cierre documental, memoria y roadmap condicionado**
  - Archivos: `docs/spec/features/009-dashboard-analitico-alertas/spec.md`, `tasks.md`, `MEMORY.md`, `docs/spec/roadmap.md`; revisión de `AGENTS.md` y `.agents/skills/` según corresponda.
  - Actualizar evidencia AC, todas las casillas de tareas, MEMORY.md y grep de coherencia documental; revisar afirmaciones/rutas al cerrar. Solo marcar Feature 009 `[x]` en roadmap tras completar el resto de verificaciones exigidas por AGENTS §8.5 y recibir validación correspondiente.
  - **AC:** AC-16.
  - **Verificación:** verificar tareas previas `[x]`, evidencia de todos los AC, suites verdes, recorrido 4200/8080, OpenAPI/matriz y resultados de grep en alcance del proyecto.
  - **Hecho cuando:** feature declarada cerrada solo con evidencia integral; `roadmap.md` no se marca antes de cumplir todos los checks.

### Lista de cierre obligatoria

- [x] `pytest` backend completo verde: **540 passed, 0 failed, 5 skipped** (+ gated PostgreSQL **5 passed** con `POSTGRES_TEST_URL`).
- [x] `ng test` frontend completo verde usando Edge, `--watch=false --browsers=ChromeHeadless`: **172 SUCCESS, 0 FAILED**; `ng build` limpio.
- [x] Recorrido funcional en 4200 documentado con datos reales y roles/ámbitos: Administrador 626/5/7/3, Superadmin 646/5/10/3 (atribución multiinstitución), Bodeguero 626/5/7/3, Solicitante 626/0/7/3 sin actividad y 403 en historial.
- [x] Reconstrucción `docker compose -f docker-compose.yml build frontend` + `up -d frontend` y humo 8080 documentados (imagen nueva `sha256:11a287959b12…`; bundles `main-A4LYVLW7.js`/`chunk-S2G2JRYD.js`).
- [x] `/openapi.json` y matriz central revisados; Solicitante conserva 403 en movimientos (`GET /dashboard/` → 4 roles; matriz de 21 operaciones).
- [x] `MEMORY.md` actualizado al terminar la feature, sin superar ~50 líneas ni guardar datos sensibles.
- [x] Grep de coherencia documental en alcance conforme a `AGENTS.md` §8.7 (sin referencias obsoletas tras retirar el placeholder de Sedes).
- [x] `[ ]` → `[x]` en `roadmap.md` (Feature 009) tras cumplir las verificaciones de `AGENTS.md` §8.5 y la validación del reviewer; el coordinator/reviewer valida el cierre.

## Tareas de la enmienda §10 (aprobada 04/Dic/2026)

> Estas tareas **no reabren** T1–T15 ni la 017/018. Las menciones históricas de T1–T15 a cuatro
> roles, al ámbito global del Superadmin o a «solo los propios» del Solicitante quedan superadas
> para el dashboard por la spec §10 y el plan §7. Cada `E04D-*` es una sesión de `@implementer`; la
> spec §10 y el plan §7 son la referencia. No marcar `[x]` sin la evidencia indicada. **Ningún AC
> se marca como verificado en este documento**; la enmienda fue validada por `@reviewer`
> (**APROBADO, 05/Dic/2026**) y cerrada, con **AC-27 parcial aceptado**.

- [x] **E04D-1 — Escribir primero las pruebas rojas del alcance y los bordes**
  - **Depende de:** spec §10 aprobada (04/Dic/2026); T1–T15 históricas cerradas; no depende de la 017.
  - **Alcance:** ajustar `backend/tests/funcional/integracion/test_dashboard_analitico.py` y
    `test_dashboard_service.py`: Bodeguero por sede en los cinco bloques; Solicitante por
    departamento/sede y `total_departamentos=1`; Admin institución; Superadmin 403; 200/vacío del
    Bodeguero sin sede; 403 del Solicitante sin departamento; 409 del departamento sin sede con
    `detail`; parámetros adversarios ignorados; OpenAPI 409. Ajustar los casos existentes
    `test_kpi_tickets_activos_solicitante_cuenta_solo_los_propios` (2→4),
    `test_rol_limitado_solo_ve_su_institucion_y_el_parametro_ajeno_se_ignora` (Bodeguero con sede),
    `test_cruce_de_umbral_por_movimiento_real_no_persiste_alertas` (2/3→1/2) y
    `test_kpi_tickets_activos_excluye_solo_el_nombre_literal_cerrado` (añadir `Anulado`).
    `test_dashboard_permite_a_los_tres_roles_institucionales` y
    `test_dashboard_solicitante_no_expone_actividad` usan `datos_base` (departamento sin sede):
    sembrar con `asegurar_sede_de_departamento` de
    `backend/tests/funcional/integracion/_soporte_sede_011.py` o usar `escenario_kpi` para los
    casos 200, y añadir el caso 409. No tocar `test_superadmin_*`; no reabrir
    `test_permisos_endpoints.py`.
  - **Hecho cuando:** las pruebas nuevas/ajustadas fallan por la capacidad de alcance ausente (no
    por imports, fixtures o sintaxis) y fijan los textos/valores de AC-17…AC-25.
  - **AC:** AC-17, AC-18, AC-19, AC-20, AC-21, AC-22, AC-23, AC-24, AC-25.
  - **Evidencia:** salida `pytest` roja de los casos nombrados y lista de casos añadidos/ajustados;
    sin marcar AC.
  - **Ejecutado (04/Dic/2026):** suite completa `pytest -q --tb=no` →
    **18 failed, 2617 passed, 145 skipped**. Los 18 fallos son exactamente los casos rojos de
    alcance añadidos/ajustados (ninguno por import, fixture o sintaxis) y no hay fallos colaterales
    (2617 = 2611 previos + 6 regresiones nuevas verdes). Archivos: los dos tests indicados; sin
    cambios en `backend/app/`, `frontend/` ni `database/`; sin AC marcados.
    **Rojos HTTP:** `test_dashboard_solicitante_sin_sede_de_departamento_responde_409`,
    `test_openapi_del_dashboard_documenta_409_sin_operacion_nueva`,
    `test_kpi_tickets_activos_solicitante_cuenta_los_de_su_departamento`,
    `test_rol_limitado_solo_ve_su_institucion_y_el_parametro_ajeno_se_ignora[Bodeguero|Solicitante]`,
    `test_bodeguero_ve_su_sede_en_los_cinco_bloques`,
    `test_bodeguero_de_la_sede_bodega_no_ve_la_sede_operaciones`,
    `test_bodeguero_sin_sede_devuelve_ceros_y_listas_vacias`,
    `test_kpi_tickets_activos_solicitante_incluye_otros_roles_y_excluye_otro_departamento`,
    `test_solicitante_ve_unidades_y_alertas_de_la_sede_de_su_departamento` y
    `test_cruce_de_umbral_por_movimiento_real_no_persiste_alertas`.
    **Rojos servicio:** `test_tickets_activos_solicitante_cuenta_los_de_su_departamento`,
    `test_tickets_activos_solicitante_incluye_otros_roles_y_excluye_otro_departamento`,
    `test_bodeguero_ve_su_sede_en_los_cinco_bloques`,
    `test_bodeguero_de_la_sede_bodega_no_ve_la_sede_operaciones`,
    `test_bodeguero_sin_sede_devuelve_dto_vacio`,
    `test_solicitante_ve_unidades_y_alertas_de_la_sede_de_su_departamento` y
    `test_solicitante_departamento_sin_sede_responde_409`.
    **Verdes de regresión:** Admin institucional (HTTP/servicio), Superadmin 403, exclusión de
    `Anulado`, parámetros adversarios ignorados, Bodeguero sin sede con institución irresoluble
    (403) y los 200 con sede sembrada (`test_dashboard_permite_a_los_tres_roles_institucionales`,
    `test_dashboard_solicitante_no_expone_actividad`).

- [x] **E04D-2 — Implementar el alcance por sede/departamento en el servicio**
  - **Depende de:** E04D-1.
  - **Alcance:** `backend/app/services/dashboard_service.py`: resolver el rol exacto
    `Bodeguero`/`Solicitante` después de `alcance_institucional`; Bodeguero con `usuario.sede_id`
    (sin sede → DTO vacío 200 sin consultas); Solicitante con `Departamento` actual, 403 sin
    departamento y 409 sin sede de departamento; pasar `sede_id`/`departamento_id` a
    `_sumar_unidades_en_stock`, `_contar_tickets_activos`, `_contar_departamentos`,
    `_listar_alertas` y `_listar_actividad`. Bodeguero: tickets por `Ticket.sede_id` e
    intersección institucional; Solicitante: tickets por `Usuario.departamento_id` del autor,
    `total_departamentos=1`, sin actividad. Sin N+1, sin params del cliente, sin cambiar
    `dashboard_schema.py`, `permisos.py`, la criticidad, el top 10 ni `_dashboard_global`.
  - **Hecho cuando:** los casos de servicio de E04D-1 quedan verdes; el Bodeguero sin sede no
    consulta stock/tickets/departamentos; el Solicitante devuelve 403/409 correctos; la inspección
    confirma una consulta por bloque y ninguna descarga de tickets.
  - **AC:** AC-17, AC-18, AC-19, AC-20, AC-21, AC-23, AC-24.
  - **Evidencia:** `pytest tests/funcional/integracion/test_dashboard_service.py` y casos HTTP de
    servicio; diff del servicio; sin cambios de modelo/DDL.
  - **Ejecutado (04/Dic/2026):** `backend/app/services/dashboard_service.py` resuelve el alcance por
    rol tras `alcance_institucional` con `_resolver_alcance_por_rol` (Bodeguero = `usuario.sede_id`
    con cortocircuito `_dashboard_vacio` si falta; Solicitante = `db.get(Departamento)` → 403 sin
    departamento y 409 `"El departamento del solicitante no tiene una sede asignada"` sin sede;
    Admin sin filtros) y pasa `sede_id`/`departamento_id`/`fijo` a los cinco helpers. Tickets del
    Bodeguero por `Ticket.sede_id` + intersección institucional; del Solicitante por join al autor y
    `Usuario.departamento_id`; departamentos del Solicitante fijos en 1; stock/alertas del
    Solicitante por la sede de su departamento; actividad del Bodeguero por su sede; Solicitante sin
    actividad. Sin cambios en DTO, endpoint, permisos, matriz, DDL ni frontend; sin AC marcados.
    **Focal:** `pytest tests/funcional/integracion/test_dashboard_analitico.py
    test_dashboard_service.py` → **70 passed, 1 failed** (solo el OpenAPI 409 de E04D-3); los 17
    rojos de comportamiento de E04D-1 quedan verdes.
    **Suite completa:** **2633 passed, 145 skipped, 2 failed**. Además del OpenAPI 409 de E04D-3,
    queda roja `test_ciclo_vida_dashboard_013.py::test_kpi_del_solicitante_no_cuenta_sus_anulados_ac_22`,
    que fija el alcance «solo sus propios tickets» superado por D-9: su departamento tiene 3 activos
    (EnCurso + `anulado` en minúsculas del Solicitante + EnRevision de la Administradora) frente a
    los 2 que espera. No se ajustó por el alcance acotado de E04D-2 («no tocar tests salvo los de
    E04D-1»); el ajuste de esa aserción corresponde a **E04D-4** («tests estrictamente afectados por
    la enmienda») y se reporta como desviación.


- [x] **E04D-3 — Actualizar descripciones del endpoint y documentar el 409**
  - **Depende de:** E04D-2.
  - **Alcance:** `backend/app/api/v1/endpoints/dashboard.py`: descripciones del alcance por rol
    (Bodeguero sede; Solicitante departamento/sede/1; Admin institución; Superadmin 403) y respuesta
    **409** en `responses` con
    `{"detail": "El departamento del solicitante no tiene una sede asignada"}`. Sin endpoint,
    query param, DTO, campo ni rol nuevos; sin tocar `permisos.py`; `DashboardAnaliticoRespuesta`
    intacta; 77/79 sin cambio de conteo.
  - **Hecho cuando:** `/openapi.json` publica 200/401/403/409, la descripción refleja los ámbitos y
    el 409; el contrato del DTO no cambia; `test_dashboard_analitico.py` de contrato queda verde.
  - **AC:** AC-24, AC-25.
  - **Evidencia:** `app.openapi()`/`/openapi.json`, diff del endpoint, prueba OpenAPI del 409 y
    `test_permisos_endpoints.py` como regresión (sin modificar).
  - **Ejecutado (04/Dic/2026):** `dashboard.py` declara el ámbito vigente en la descripción
    (Admin institución; Bodeguero su sede y 200 con ceros si no tiene; Solicitante tickets de su
    departamento + stock/alertas de la sede y `total_departamentos=1`; Superadmin 403 de la 017) y
    publica 200/401/403/409 con el `detail` del 409 como ejemplo; sin tocar servicio, tests, DTO,
    permisos ni conteos. **Verificación:** OpenAPI 409 + `test_permisos_endpoints.py` → **236
    passed**; `test_dashboard_analitico.py` + `test_dashboard_service.py` → **71 passed**; contrato
    **77/79** y `parameters=[]`. Sin AC marcados.

- [x] **E04D-4 — Regresión backend, Superadmin 403 y contrato 77/79**
  - **Depende de:** E04D-3.
  - **Alcance:** ejecutar la suite backend completa; comprobar que `GET /dashboard/` sigue con los
    tres roles institucionales, que el Superadmin recibe 403 (017) y que `test_superadmin_*` y
    `test_permisos_endpoints.py` no se reabren. Confirmar matriz **77**, OpenAPI **79**, DTO sin
    cambios, 409 documentado y ausencia de DDL/modelo/semilla nuevos. Ajustar solo fixtures/tests
    estrictamente afectados por la enmienda.
  - **Hecho cuando:** `pytest` completo verde (con gated reportados si aplica), matriz 77/OpenAPI 79,
    403 de Superadmin y 409 documentado; sin regresiones en tickets/inventario/movimientos.
  - **AC:** AC-22, AC-25, AC-27 (parte de suites/contrato).
  - **Evidencia:** salida `pytest`, contraste `app.openapi()`/matriz y `git diff` sin
    `database/`, modelos ni `permisos.py`.
  - **Ejecutado (04/Dic/2026):** suite completa `pytest -q` → **2635 passed, 145 skipped, 0 failed**
    (355,57 s); los 2 rojos previstos (OpenAPI 409 de E04D-3 y el KPI del Solicitante de la 013)
    quedan verdes. Único test ajustado:
    `test_ciclo_vida_dashboard_013.py::test_kpi_del_solicitante_no_cuenta_sus_anulados_ac_22`
    pasa a la lectura departamental (2 → **3**: EnCurso + `anulado` minúscula del Solicitante +
    EnRevision de la Administradora; `Cerrado`/`Anulado` excluidos), con docstring y mensaje
    actualizados a la 009 §10 D-9; el nombre del test se conserva por la referencia de la 013. Sin
    cambios en producción, DTO, matriz, OpenAPI, DDL, semilla ni frontend. **Contrato:** matriz
    **77**, `/openapi.json` **79** operaciones (77 v1 + `/` + `/health`); `GET /api/v1/dashboard/`
    publica **200/401/403/409** y la matriz solo concede Administrador/Bodeguero/Solicitante
    (Superadmin ausente). **403 del Superadmin:** 59 casos `-k "superadmin or Superadmin"` verdes en
    `test_dashboard_analitico.py`, `test_dashboard_service.py` y `test_permisos_endpoints.py` (este
    último sin modificar). `git status` sin `database/`, `app/models/`, `permisos.py` ni
    `dashboard_schema.py`. Sin AC marcados.

- [x] **E04D-5 — Frontend: nota, aviso y errores de ámbito**
  - **Depende de:** E04D-3 (contrato 403/409) y E04D-1 (textos/AC).
  - **Alcance:** `frontend/src/app/features/dashboard/dashboard.component.ts` y `.html`: inyectar
    `AutenticacionService`, derivar la nota/aviso de §7.5, mapear 403/409 a los mensajes propios con
    `role="alert"` y «Reintentar», mantener el aviso del Bodeguero sin sede como informativo (sin
    `role="alert"`), sin selector/params. Ajustar `dashboard.component.spec.ts`: identidad auxiliar
    con sede/departamento, identidad por defecto con dashboard (no Superadmin), textos exactos,
    `flush` 403/409, `[role="alert"]` para errores y ausente para el aviso, sin
    `/inventario/movimientos`. No tocar `dashboard.service`, `shared/interfaces`, `roles.ts` ni
    `app.routes.ts`.
  - **Hecho cuando:** `ng test` focalizado y completo en verde; `ng build` limpio; los casos de
    AC-26 cubren nota, aviso, 403, 409, sin selector y sin params.
  - **AC:** AC-21, AC-25, AC-26.
  - **Evidencia:** `dashboard.component.spec.ts` y `dashboard.service.spec.ts`,
    `ng test --watch=false --browsers=ChromeHeadless`, `ng build`; sin cambios de rutas/roles.
  - **Ejecutado (04/Dic/2026):** `dashboard.component.ts` inyecta `AutenticacionService` y deriva
    `notaAlcance` («Datos de tu sede: {nombre}.» para Bodeguero con sede; «Tickets de tu
    departamento: {nombre}; stock y alertas de la sede: {nombre}.» para Solicitante con
    departamento y sede; el Administrador no la recibe) y `avisoSedeNoAsignada` (Bodeguero sin
    sede). `.html` pinta la nota y el aviso dentro del estado con datos, junto al encabezado: el
    aviso es `role="status"` informativo con icono existente `alerta` tamaño 20, **sin**
    `role="alert"` ni «Reintentar»; el error conserva `role="alert"` + «Reintentar». `cargar()`
    recibe `HttpErrorResponse` y mapea 403 del Solicitante a «Tu usuario no tiene un departamento
    asignado…» y 409 a «La sede de tu departamento no está asignada…», sin mostrar el `detail`
    crudo; un 403 de otro rol conserva el mensaje recuperable genérico. Sin selector, sin
    parámetros, sin clave nueva de `ICONOS`, sin `styles`/`<style>`, solo Tailwind; sin cambios en
    `dashboard.service`, `shared/interfaces`, `roles.ts`, `app.routes.ts` ni backend.
    **Frontend focal:** `ng test --watch=false --browsers=ChromeHeadless` sobre
    `dashboard.component.spec.ts` → **36 SUCCESS, 0 FAILED** (30 previos + 6 nuevos AC-26:
    Bodeguero con sede/sin selector, Solicitante con nota y sin actividad, Administrador sin nota,
    Bodeguero sin sede con aviso/KPI en cero/`[role="alert"]` ausente, 403 y 409 con texto propio,
    `role="alert"` y reintento que relee). La identidad auxiliar por defecto pasa de `Superadmin` a
    `Administrador` y `crearIdentidad` acepta `sede`/`departamento`. **Suite completa:** **957
    SUCCESS, 0 FAILED** (951 previas + 6). **Build:** `npx ng build` limpio; total inicial
    **391.87 kB** raw / **108.30 kB** transfer; chunk lazy `dashboard-component`
    `chunk-AHGUDPJD.js` **10.24 kB** raw / **3.23 kB** transfer. `git diff --stat -- frontend/src`
    → solo `dashboard.component.{ts,html,spec.ts}` (+302/−9). Sin AC marcados.

- [x] **E04D-6 — Recorrido manual 4200/8080 y evidencia propia**
  - **Depende de:** E04D-4 y E04D-5.
  - **Alcance:** recrear la semilla, recorrer **4200** con Bodeguero 12 (452/2/3/1 + actividad 3),
    Solicitante 16 (`ri.nilo@duocuc.cl`, dep. 6, `usuario.sede_id=NULL`; 452/0/1/1, sin actividad),
    Admin 13 (572/6/7/3) y Superadmin (403). Reconstruir el frontend y hacer humo en **8080**,
    porque el componente/template cambian. Registrar la evidencia en
    `docs/spec/features/009-dashboard-analitico-alertas/evidencia/enmienda-dashboard-sede-departamento.md`.
  - **Hecho cuando:** las cifras coinciden con la tabla manual, el Solicitante usa la sede de su
    departamento, el aviso/errores se ven como se especifica, 8080 sirve el bundle nuevo y la
    evidencia recoge comandos/resultados/desviaciones.
  - **AC:** AC-17…AC-27 (parte manual).
  - **Evidencia:** transcripción del recorrido 4200/8080, respuestas API, ID/hash del build y
    archivo de evidencia; sin capturas si no se aportan.
  - **Ejecutado (04/Dic/2026):** semilla recreada (`down -v` + `up -d`): token `016.1`, **8
    tickets**, #8 = usuario 6, dep. 6, Sede Maipu, Cerrado; usuario 16 con `usuario.sede_id=NULL`
    y sede de departamento 2. **4200:** Bodeguero 12 **452/2/3/1** + nota «Datos de tu sede: Sede
    Maipu.» + 3 movimientos de su sede + 1 alerta, sin «Providencia» ni selector; Administrador 13
    **572/6/7/3**, sin nota; Solicitante **452/0/1/1** con nota y sin actividad; Superadmin →
    `/control/dashboard`, y `/dashboard` → `/acceso-denegado`. **8080:** reconstruido
    (`build frontend` + `up -d`), imagen **`sha256:1869baab49d4…`**, bundle
    **`main-WPBKPP63.js`** + `chunk-AHGUDPJD.js` (contiene la nota); el humo repitió las mismas
    cifras y notas con los tres perfiles y el Superadmin. **Limitaciones:** sin capturas; el login
    del usuario 16 no es automatizable (no es cuenta `+clerk_test`), por lo que la vista se hizo
    con el usuario 11 y se registra que su `usuario.sede_id=2` enmascara la prueba; la fila 16 no
    se observó en la UI ni se inventa (su 452/0/1/1 se sostiene por SQL y tests de E04D-2/E04D-4).
    Contrato vivo: **77/79**, dashboard **200/401/403/409**, 0 parámetros. Evidencia en
    `evidencia/enmienda-dashboard-sede-departamento.md`. Sin AC marcados.

- [x] **E04D-7 — Cierre documental de la enmienda**
  - **Depende de:** E04D-6.
  - **Alcance:** revisar que `tasks.md` E04D-1…E04D-7 y los checks de cierre estén completos; llevar
    a `spec.md` §10 la evidencia AC-17…AC-27 (sin marcar antes); actualizar `MEMORY.md` y
    `roadmap.md` solo al final; ejecutar el grep de coherencia de `AGENTS.md` §8.7; confirmar que no
    se reabrió la 017/018, no hay DDL/modelo nuevo y la matriz sigue 77/79.
  - **Hecho cuando:** todos los checks de «Cierre de la enmienda» están `[x]`, el reviewer valida y
    `roadmap.md` se marca solo después; sin AC marcados por adelantado.
  - **AC:** AC-27.
  - **Evidencia:** diff documental, grep, suites y manual ya registrados; veredicto del reviewer.
  - **Ejecutado (04/Dic/2026):** `spec.md` §10.6 marca **AC-17…AC-27** con evidencia concreta de
    tests, contrato y manual, y registra la **limitación parcial aceptada** del usuario 16 (login no
    automatizable; vista con el usuario 11, `usuario.sede_id=2`; cifras 452/0/1/1 sostenidas por SQL
    y tests). `roadmap.md` (fila 009) y `MEMORY.md` registran la enmienda como **implementada y
    recorrida; pendiente `@reviewer`**, sin declararla cerrada. `stack.md` ya no describe un
    dashboard global del Superadmin: la variante de la 009 declara el **403** de la 017 y el alcance
    por sede/departamento de esta enmienda. **Grep §8.7:** sin referencia a una Feature 031, sin
    «Superadmin dashboard» vigente, sin **75/77** ni **661/7/10/6** como baseline del dashboard y sin
    tests retirados presentados como vigentes; los únicos `031` son datos SVG del skill
    `diagram-design`. Suites y manual **reutilizados** de E04D-4/E04D-5/E04D-6, sin reejecutar.
    `git diff --check` limpio. No se reabrió la 017/018; sin código, tests, DDL ni frontend.
    **Veredicto:** `@reviewer` **APROBADO (05/Dic/2026)**; AC-27 parcial aceptado. Enmienda cerrada.

### Cierre de la enmienda

Completado tras E04D-1…E04D-7; los AC se marcaron en la spec solo al tener evidencia. Las dos
últimas casillas se cerraron con el veredicto de `@reviewer`.

- [x] AC-17…AC-27 con evidencia concreta en `spec.md` §10 (tests, comandos, respuestas, manual).
- [x] `pytest` backend completo verde: **2635 passed / 145 skipped / 0 failed** (E04D-4,
  04/Dic/2026, 355,57 s); gated PostgreSQL no configurados en la sesión y el alcance es ORM, sin SQL
  específico nuevo.
- [x] `ng test --watch=false --browsers=ChromeHeadless` (Edge vía `CHROME_BIN`) y `ng build`
  limpios: **957 SUCCESS / 0 failed** y build **391,87 kB** (E04D-5, 04/Dic/2026).
- [x] Contrato `GET /dashboard/` con **200/401/403/409**, matriz **77**, `/openapi.json` **79**,
  403 del Superadmin y `detail` del 409 documentado; DTO sin cambios.
- [x] Manual 4200/8080 con la semilla: Bodeguero 12 **452/2/3/1** + actividad **3**; Solicitante 16
  **452/0/1/1** sin actividad; Admin 13 **572/6/7/3**; Superadmin **403**; 8080 con rebuild.
  **Limitación parcial aceptada:** login del usuario 16 no automatizable; vista con el usuario 11.
- [x] Evidencia en
  `docs/spec/features/009-dashboard-analitico-alertas/evidencia/enmienda-dashboard-sede-departamento.md`.
- [x] `MEMORY.md` y `roadmap.md` actualizados con el estado implementado/recorrido y pendiente de
  `@reviewer`; grep de coherencia §8.7 ejecutado.
- [x] Sin reabrir 017/018, sin DDL/modelo/semilla nuevos, sin dependencias nuevas: verificado;
  `@reviewer` **APROBADO (05/Dic/2026)**.
- [x] AC y enmienda declarados cerrados solo con todo lo anterior; este documento no los marca.
  `@reviewer` **APROBADO (05/Dic/2026)**: AC-17…AC-26 acreditados y **AC-27 parcial aceptado**
  (usuario 16 no observado en UI; usuario 11 + SQL/tests).
