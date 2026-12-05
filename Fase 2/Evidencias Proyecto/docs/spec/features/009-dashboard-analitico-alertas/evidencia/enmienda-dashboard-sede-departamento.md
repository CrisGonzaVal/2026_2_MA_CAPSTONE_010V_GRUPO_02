# Feature 009 — Evidencia de la enmienda del dashboard por sede y departamento

Spec: [`../spec.md`](../spec.md) §10 · Plan: [`../plan.md`](../plan.md) §7 · Tareas:
[`../tasks.md`](../tasks.md) · Tareas: **E04D-6 — recorrido manual** y **E04D-7 — cierre documental**.

Esta evidencia registra el **recorrido manual** de la enmienda y su **cierre documental**. La
acreditación de AC-17…AC-27 y su evidencia por AC viven en `spec.md` §10.6. La enmienda quedó
**implementada y recorrida** el 04/Dic/2026 y **cerrada** el 05/Dic/2026 con `@reviewer`
**APROBADO** (AC-27 parcial aceptado).

## 1. Contexto y ejecución

- **Fecha:** 04/Dic/2026, 17:04–17:20 (-03:00).
- **Alcance:** recrear la semilla canónica, recorrer el dashboard en **4200** con Bodeguero,
  Administrador, Solicitante y Superadmin, reconstruir el frontend y repetir el humo en **8080**.
- **Precondición autorizada:** reset de la base de desarrollo (`down -v` + `up -d`). La base
  previa no se usó para acreditar.
- **Cambio que motiva el rebuild:** la enmienda modifica `dashboard.component.ts` y
  `dashboard.component.html` (nota/aviso de alcance y errores 403/409). El backend se actualiza
  solo por el volumen `./backend/app` + `uvicorn --reload`; el frontend de 8080 es una imagen
  congelada y **exige reconstrucción**.
- **Naturaleza del recorrido:** solo lectura (listas y el dashboard). No se crearon ni
  modificaron tickets, stock, movimientos ni usuarios.

## 2. Suites y contrato (línea base de E04D-4/E04D-5)

Resultados ya registrados en las tareas previas; **no se reejecutaron** en E04D-6:

| Verificación | Resultado | Referencia |
|---|---|---|
| `pytest -q` completo (SQLite) | **2635 passed / 145 skipped / 0 failed** (355,57 s) | E04D-4, 04/Dic/2026 |
| `ng test --watch=false --browsers=ChromeHeadless` (Edge) | **957 SUCCESS / 0 failed** | E04D-5, 04/Dic/2026 |
| `ng build` de producción | **Initial total 391,87 kB** raw / 108,30 kB transfer | E04D-5 y rebuild de E04D-6 |
| Matriz de permisos | **77** operaciones | E04D-4 |
| `/openapi.json` | **79** operaciones (**77** v1 + `/` + `/health`) | E04D-4 |

Comprobación en vivo de esta tarea contra `http://localhost:8000/openapi.json`:

- **79** operaciones totales y **77** bajo `/api/v1/`; sin delta.
- `GET /api/v1/dashboard/` publica **200, 401, 403 y 409**, con **0 parámetros**.
- `GET /api/v1/dashboard/` sin token → **401**.
- `GET /health` y `GET /ready` → **200**.

## 3. Semilla recreada

Comandos ejecutados en la raíz del proyecto:

```
docker compose -f docker-compose.yml down -v
docker compose -f docker-compose.yml up -d
```

`db`, `redis`, `backend` y `frontend` quedaron **healthy**. La base quedó en el token
**`016.1`** (`control.version_esquema`) y con la semilla vigente de `INST-001`.

Verificación en PostgreSQL (`compustock_db`, base `apt_erp`, esquema
`tenant_inst_001_038aa2a9`):

| Ticket | Autor (usuario) | Departamento | Sede | Estado |
|---|---|---|---|---|
| #1 | Diego Munoz (2) | Secretaria (2) | Sede Maipu | EnRevision |
| #2 | Isabel Contreras (5) | Docencia (5) | Sede Providencia | EnRevision |
| #3 | Valentina Reyes (3) | Administracion (3) | Sede Providencia | EnRevision |
| #4 | Diego Munoz (2) | Secretaria (2) | Sede Maipu | EnRevision |
| #5 | Valentina Reyes (3) | Administracion (3) | Sede Providencia | EnCurso |
| #6 | Camila Fernandez (1) | Direccion (1) | Sede Providencia | EnCurso |
| #7 | Sebastian Gutierrez (4) | RRHH (4) | Sede Maipu | Cerrado |
| #8 | **Andres Vargas (6)** | **Biblioteca (6)** | **Sede Maipu** | **Cerrado** |

Total: **8 tickets** (ids 1–8). El **#8** es el único del departamento 6 y está **Cerrado**.

Identidades usadas:

| Perfil | Correo | Usuario local | Departamento | `usuario.sede_id` |
|---|---|---|---:|---|
| Bodeguero Maipú | `bodeguero.test+clerk_test@example.com` | 12, Roberto Diaz | 6 (Biblioteca) | 2 (Sede Maipu) |
| Administrador | `admin020.test+clerk_test@example.com` | 13, Admin QA | 1 (Direccion) | `NULL` |
| Solicitante (vista) | `solicitante.test+clerk_test@example.com` | 11, Paula Rojas | 6 (Biblioteca) | **2 (enmascara la prueba)** |
| Solicitante (objetivo) | `ri.nilo@duocuc.cl` | 16, Ricardo Nilo | 6 (Biblioteca) | **`NULL`** |
| Superadmin | `superadmin.test+clerk_test@example.com` | Identidad de `control` | — | — |

El usuario **16** cumple el caso de la spec §10.7: departamento 6, `usuario.sede_id = NULL` y
sede del departamento **2 (Sede Maipu)**. No se modificó la semilla.

## 4. Puertos, imagen y bundle

- **4200 (dev server):** no estaba levantado. Se inició con
  `Start-Process cmd.exe '/c npx ng serve --port 4200'` (PID 1392; log en
  `%TEMP%\ng-serve-4200.log`). Compilación completa en **51,114 s** y `GET /` → **200**.
  Sirve el código actual del repositorio. Queda en ejecución para una eventual confirmación
  visual del usuario.
- **8080 (imagen):** al empezar servía la imagen anterior
  **`sha256:ef048adb0a9a…`** (creada 02/Dic/2026), sin la nota de alcance.
- **Rebuild ejecutado:**
  `docker compose -f docker-compose.yml build frontend` (build de Angular **148,197 s**) y
  `docker compose -f docker-compose.yml up -d frontend` (contenedor recreado y **healthy**).
- **Imagen nueva:** **`sha256:1869baab49d4…`**
  (`evidenciasproyecto-frontend:latest`, creada 2026-12-04T17:12:00-03:00).
- **Bundle nuevo:** `main-WPBKPP63.js` (34,62 kB raw), Initial total **391,87 kB**; chunk lazy
  `dashboard-component` → **`chunk-AHGUDPJD.js`** (10,24 kB raw / 3,23 kB transfer).
- **Verificación del bundle servido:**
  - `GET http://localhost:8080/` referencia **`main-WPBKPP63.js`**.
  - `GET http://localhost:8080/chunk-AHGUDPJD.js` contiene las cadenas
    `nota-alcance`, `Datos de tu sede` y `Tickets de tu departamento`.
  - `GET /` y `GET /dashboard` → **200** (el `try_files` de nginx resuelve la ruta Angular).

Sin el rebuild, 8080 seguía sirviendo la plantilla anterior (`main-4UARFUHH.js`); con él sirve
la vista de la enmienda.

## 5. Recorrido manual en 4200

Observación con el MCP `chrome-devtools`: snapshots de accesibilidad, texto visible y registro
de red. Sesiones Clerk reales de la instancia dev. Bodeguero, Solicitante y Superadmin usaron
**«Use another method» → «Email code»**; el Administrador resolvió directo al código de email.
En todos los casos el código de prueba fue **424242**. No se transcriben tokens ni secretos.

### 5.1 Administrador — usuario 13

| Comprobación | Resultado observado |
|---|---|
| Identidad | «Admin QA» · `admin020.test+clerk_test@example.com` · rol **Administrador** |
| KPI | **572 / 6 / 7 / 3** |
| Alertas | **3**: Toner Negro 26A (Sede Providencia, 3/10), Grapadora Estandar (Sede Providencia, 1/5) y Rotulador Marcador (Sede Maipu, 12/12) |
| Actividad | **3** filas, todas de Sede Maipu |
| Nota de alcance | **Ausente** (el Administrador conserva la institución) |
| Selector | **0** elementos `<select>` en la vista |
| Red | `GET /api/v1/dashboard/` → **200**, sin query string |

### 5.2 Bodeguero — usuario 12 (Sede Maipu)

| Comprobación | Resultado observado |
|---|---|
| Identidad | «Roberto Diaz» · `bodeguero.test+clerk_test@example.com` · rol **Bodeguero** · Sede Maipu |
| KPI | **452 / 2 / 3 / 1** |
| Alertas | **1**: Rotulador Marcador (Sede Maipu, 12/12); **no** aparecen las dos de Sede Providencia |
| Actividad | **3** filas, todas de Sede Maipu |
| Nota de alcance | **«Datos de tu sede: Sede Maipu.»** |
| Otras sedes | El texto visible **no contiene «Providencia»** |
| Selector | **0** elementos `<select>` |
| Red | `GET /api/v1/dashboard/` → **200**, sin query string; sin llamada a `/inventario/movimientos` |

### 5.3 Solicitante — usuario 11 (salvedad de la spec §10.7)

El login del usuario **16** (`ri.nilo@duocuc.cl`) **no se pudo automatizar**: su cuenta existe
en Clerk, pero no es una cuenta de prueba `+clerk_test`; el flujo ofrece contraseña o un código
enviado al correo real. No se dispone de la contraseña y no se envió el código para no usar un
correo real. Se aplicó la salvedad autorizada: el **usuario 11**
(`solicitante.test+clerk_test@example.com`) **solo para la vista**.

| Comprobación | Resultado observado |
|---|---|
| Identidad | «Paula Rojas» · `solicitante.test+clerk_test@example.com` · rol **Solicitante** · Departamento Biblioteca |
| KPI | **452 / 0 / 1 / 1** |
| Alertas | **1**: Rotulador Marcador (Sede Maipu, 12/12) |
| Actividad | Sección **«Actividad Reciente» ausente**; no se dispara `/inventario/movimientos` |
| Nota de alcance | **«Tickets de tu departamento: Biblioteca; stock y alertas de la sede: Sede Maipu.»** |
| Selector | **0** elementos `<select>` |
| Red | `GET /api/v1/dashboard/` → **200**, sin query string; sin `/inventario/movimientos` |

**Limitación registrada:** el usuario 11 tiene `usuario.sede_id = 2`, igual que la sede de su
departamento, así que esta vista **no demuestra por sí sola** que el servidor use
`departamento.sede_id` y no `usuario.sede_id`. La fila del usuario 16 **no se observó en la UI**
y no se transcribe como si se hubiera hecho. Su resultado esperado (452/0/1/1) se sostiene con la
verificación SQL de §7 y con los tests de E04D-2/E04D-4.

### 5.4 Superadmin

| Comprobación | Resultado observado |
|---|---|
| Tras iniciar sesión | Redirección a **`/control/dashboard`** («Dashboard SaaS»: 4 instituciones, contadores de la plataforma) |
| Acceso directo a `/dashboard` | Redirección a **`/acceso-denegado`** («Tu rol actual no tiene permiso para ver esta sección») |
| Dashboard de negocio | **No renderizado**: no aparece «Unidades en Stock» ni los KPI de inventario |
| `GET /api/v1/dashboard/` | **403** acreditado por la regresión de E04D-4 (matriz sin Superadmin); el recorrido observa la redirección, que es la otra forma admitida por la tarea |

## 6. Humo en 8080 (imagen reconstruida)

Mismas cuentas y sesiones, origin `http://localhost:8080`:

| Perfil | KPI observado | Nota | Actividad | Otros |
|---|---|---|---|---|
| Bodeguero 12 | **452 / 2 / 3 / 1** | «Datos de tu sede: Sede Maipu.» | 3 filas, Sede Maipu | 1 alerta; sin «Providencia»; 0 selectores |
| Administrador 13 | **572 / 6 / 7 / 3** | Ausente | 3 filas, Sede Maipu | 3 alertas (2 Providencia + 1 Maipu); 0 selectores |
| Solicitante 11 | **452 / 0 / 1 / 1** | «Tickets de tu departamento: Biblioteca; stock y alertas de la sede: Sede Maipu.» | **No se pinta**; sin `/inventario/movimientos` | 1 alerta; 0 selectores |
| Superadmin | — | — | — | `/control/dashboard`; `/dashboard` → `/acceso-denegado`; sin dashboard de negocio |

Las peticiones del dashboard en 8080 también fueron `GET /api/v1/dashboard/` → **200**, sin
query string. El bundle servido es el nuevo (`main-WPBKPP63.js`, `chunk-AHGUDPJD.js`), por lo
que el humo acredita la vista de la enmienda y no la imagen anterior.

## 7. Cruce con la base (no sustituye la observación UI)

Consultas de solo lectura sobre `tenant_inst_001_038aa2a9`:

| Métrica | Valor |
|---|---:|
| Unidades en stock de Sede Maipu (sede 2) | **452** |
| Unidades en stock de Sede Providencia (sede 1) | 120 |
| Unidades en stock de la institución | **572** |
| Tickets activos de Sede Maipu (`Cerrado`/`Anulado` excluidos) | **2** |
| Tickets activos de la institución | **6** |
| Departamentos de Sede Maipu | **3** |
| Departamentos de la institución | **7** |
| Alertas de Sede Maipu (producto/categoría activos, `stock_actual <= stock_minimo`) | **1** |
| Alertas de la institución | **3** |
| Tickets activos del departamento 6 | **0** |
| Tickets totales / movimientos totales | **8 / 3** |

El usuario 16 conserva `departamento_id = 6`, `sede_id = NULL` y rol 4; el departamento 6
pertenece a la sede 2. La base terminó el recorrido **sin escrituras**: seguían los **8 tickets**
(ids 1–8) y los **3 movimientos** de la semilla.

## 8. Notas, avisos e incidencias

- **Notas observadas:** la del Bodeguero y la del Solicitante coinciden literalmente con la
  spec §10 (incluido el punto final). El Administrador no recibe nota.
- **Aviso de sede no asignada:** no se puede observar con la semilla, porque todos los
  Bodegueros tienen sede. Su comportamiento (200 con ceros, aviso informativo sin
  `role="alert"` y sin «Reintentar») está cubierto por `dashboard.component.spec.ts` (E04D-5);
  no se inventa una identidad ni una observación.
- **Errores 403/409 de ámbito:** las identidades de borde (Solicitante sin departamento o con
  departamento sin sede) no están en la semilla. Sus textos y `role="alert"` están cubiertos por
  los specs de componente (E04D-5); el 409 está además en OpenAPI y en los tests HTTP.
- **Sesiones persistidas:** al abrir el navegador había una sesión previa del Administrador en
  4200 y otra del Superadmin en 8080 (de recorridos anteriores). Se usaron solo para una primera
  lectura y se cerraron; **todas las observaciones finales de §5 y §6 se repitieron con inicio de
  sesión explícito** del perfil correspondiente. No se reutilizó una sesión para otro rol.
- **Incidencias:** tras «Cerrar sesión» apareció un `401` en consola por una lectura del dashboard
  que se resolvía cuando la sesión ya había terminado; no tuvo impacto funcional y no se
  reprodujo con la sesión activa. No se observaron errores de consola durante el uso normal del
  dashboard.
- **Sin capturas:** la evidencia es textual/estructurada (snapshots de accesibilidad, texto
  visible y red). No se adjuntan imágenes ni se inventan observaciones.

## 9. Resultado

- **4200:** Bodeguero **452/2/3/1** con nota y actividad de su sede; Administrador
  **572/6/7/3** sin nota; Solicitante (usuario 11, con la salvedad de §5.3) **452/0/1/1** sin
  actividad; Superadmin redirigido a `/control/dashboard`, sin dashboard de negocio.
- **8080:** humo repetido con los tres perfiles y el Superadmin sobre la **imagen reconstruida**
  (`sha256:1869baab49d4…`, `main-WPBKPP63.js`, `chunk-AHGUDPJD.js`), con las mismas cifras y
  notas.
- **Semilla:** 8 tickets en `INST-001`, ticket #8 (usuario 6, departamento 6, Sede Maipu,
  Cerrado), token `016.1`, 8/3 tickets/movimientos al terminar.
- **E04D-6:** recorrido manual completado y documentado. **E04D-7:** cierre documental ejecutado;
  AC-17…AC-27 marcados en `spec.md` §10.6 con esta evidencia. La enmienda quedó cerrada con el
  veredicto de `@reviewer` (05/Dic/2026).

## 10. Cierre documental (E04D-7, 04/Dic/2026)

- **AC-17…AC-27:** marcados en `spec.md` §10.6 con evidencia por AC de los tests HTTP/servicio, los
  specs de componente y este recorrido. No se reejecutaron suites en el cierre documental: se
  reutilizan **2635 passed / 145 skipped / 0 failed** (E04D-4) y **957 SUCCESS** (E04D-5); `ng
  build` **391,87 kB**; contrato **77/79** con `GET /dashboard/` **200/401/403/409** y 0 parámetros.
- **Limitación parcial aceptada:** el login del usuario 16 no es automatizable (cuenta Clerk sin
  `+clerk_test`); la vista se hizo con el usuario 11, cuyo `usuario.sede_id=2` coincide con la sede
  de su departamento y enmascara la prueba departamental. La fila 16 **no se observó en la UI** y
  su **452/0/1/1** se sostiene por la consulta SQL de §7 y por los tests de E04D-2/E04D-4.
- **Cobertura de bordes no sembrados:** el aviso del Bodeguero sin sede y los errores 403/409 de
  ámbito no tienen identidad en la semilla; se acreditan por tests de componente/HTTP y por OpenAPI,
  no por observación manual inventada.
- **Grep §8.7:** sin referencias a una Feature 031, sin «Superadmin dashboard» vigente en
  `stack.md`, sin **75/77** ni **661/7/10/6** como baseline del dashboard y sin tests retirados
  presentados como vigentes.
- **Estado:** enmienda **cerrada (05/Dic/2026)** con `@reviewer` **APROBADO**: AC-17…AC-26
  acreditados y **AC-27 parcial aceptado**.

## 11. Veredicto y cierre (05/Dic/2026)

- **`@reviewer`:** **VEREDICTO: APROBADO** (05/Dic/2026). **AC-17…AC-26 acreditados** con la
  evidencia de `spec.md` §10.6, los tests de back/front, el contrato 77/79 y este recorrido.
- **AC-27 parcial aceptado:** el login del usuario 16 (`ri.nilo@duocuc.cl`) no se pudo automatizar
  (cuenta Clerk sin `+clerk_test`); la vista manual del Solicitante se hizo con el usuario 11, cuyo
  `usuario.sede_id=2` enmascara el ámbito departamental. La fila 16 **no se observó en UI** y su
  **452/0/1/1** se sostiene por la consulta SQL de §7 y por los tests de E04D-2/E04D-4.
- **Cierre:** enmienda cerrada el **05/Dic/2026**; `spec.md` (cabecera y §10), `tasks.md`,
  `roadmap.md` y `MEMORY.md` registran el cierre. Sin capturas nuevas: esta evidencia no inventa
  observaciones de UI.
