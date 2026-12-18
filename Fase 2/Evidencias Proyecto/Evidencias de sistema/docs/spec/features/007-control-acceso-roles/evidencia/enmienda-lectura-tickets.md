# Feature 007 — Evidencia de la enmienda de lectura por sede y departamento (AC-43 y AC-53 manuales)

Spec: [`../spec.md`](../spec.md) · Tareas: [`../tasks.md`](../tasks.md) · Plan: [`../plan.md`](../plan.md)

Esta evidencia cubre la **enmienda** de lectura por sede y departamento. Acredita **manualmente
AC-43 y AC-53** con la semilla recreada en 4200 y 8080; el resto de AC-35…AC-53 se acredita con
tests y contrato en `spec.md`. No reescribe la evidencia histórica del cierre de la 007 ni la de
la enmienda de autoatribución.

## 1. Contexto y ejecución

- **Fecha:** 03/Dic/2026, 17:05–17:20 (-03:00).
- **Alcance:** recorrido manual de `/tickets` y `/tickets/{id}` con los tres perfiles de la
  semilla, sobre una **base canónica recreada** y en los **dos puertos** (4200 dev server y 8080
  imagen vigente).
- **Precondición autorizada:** reset de la base de desarrollo (`down -v` + `up -d`). La base
  previa era el snapshot del 03/Dic con **10 tickets** en `INST-001` (#9/#10 residuales de
  pruebas anteriores); no se usó para acreditar.
- La enmienda es **backend-only**: no hay cambios de frontend de producción ni de DDL/semilla.

## 2. Suites y contrato (línea base del cierre)

Resultados ya registrados en E03D-6/E03D-7, no reejecutados en esta tarea:

| Verificación | Resultado | Referencia |
|---|---|---|
| `pytest -q` completo (SQLite) | **2611 passed / 145 skipped / 0 failed** | E03D-6, 03/Dic/2026 |
| `ng test --watch=false --browsers=ChromeHeadless` (Edge) | **951 SUCCESS / 0 failed** | E03D-7, 03/Dic/2026 |
| `ng build` | **Initial total 391,87 kB**, `main-4UARFUHH.js` (34,62 kB) | E03D-7 |
| Matriz de permisos | **77** | E03D-6 |
| `/openapi.json` | **79** operaciones (**77** v1), 67 paths | E03D-5/E03D-6 |

Comprobación en vivo de esta tarea: `GET http://localhost:8000/openapi.json` devuelve
**67 paths / 79 operaciones / 65 paths v1 / 77 operaciones v1**, sin delta. `GET /health` y
`GET /ready` responden **200**.

## 3. Semilla recreada

Comandos ejecutados en `Fase 2/Evidencias Proyecto/Evidencias de sistema/`:

```
docker compose -f docker-compose.yml down -v
docker compose -f docker-compose.yml up -d
```

`db`, `redis`, `backend` y `frontend` quedaron **healthy** (17:06–17:07). La semilla creó los
esquemas de tenant y la topología de instituciones sin errores.

Verificación en PostgreSQL (`compustock_db`, base `apt_erp`, esquema
`tenant_inst_001_038aa2a9`):

```
select count(*) from tenant_inst_001_038aa2a9.ticket;  -- 8
```

| Ticket | Autor (usuario) | Departamento | Sede | Estado observado en UI |
|---|---|---|---|---|
| #1 | Diego Munoz (2) | Secretaria (2) | Sede Maipu | En Revisión |
| #2 | Isabel Contreras (5) | Docencia (5) | Sede Providencia | En Revisión |
| #3 | Valentina Reyes (3) | Administracion (3) | Sede Providencia | En Revisión |
| #4 | Diego Munoz (2) | Secretaria (2) | Sede Maipu | En Revisión |
| #5 | Valentina Reyes (3) | Administracion (3) | Sede Providencia | En Curso |
| #6 | Camila Fernandez (1) | Direccion (1) | Sede Providencia | En Curso |
| #7 | Sebastian Gutierrez (4) | RRHH (4) | Sede Maipu | Cerrado |
| #8 | Andres Vargas (6) | Biblioteca (6) | Sede Maipu | Cerrado |

Cuentas usadas (semilla, mismas de AC-43/AC-53):

| Perfil | Correo | Usuario local |
|---|---|---|
| Bodeguero Maipú | `bodeguero.test+clerk_test@example.com` | 12, Roberto Diaz, Sede Maipu |
| Administrador | `admin020.test+clerk_test@example.com` | 13, Admin QA, Direccion |
| Solicitante dep. 6 | `solicitante.test+clerk_test@example.com` | 11, Paula Rojas, Biblioteca, Sede Maipu |

## 4. Puertos, imagen y bundle

- **4200 (dev server):** no estaba levantado. Se inició con
  `npx ng serve --port 4200` (PID 11824, log en `%TEMP%\ng-serve-4200.log`); compilación
  completa y respuesta **200** desde las 17:12:19. Sirve el código actual del repositorio.
- **8080 (imagen):** contenedor `compustock_frontend`, imagen
  **`sha256:ef048adb0a9a6f13aa4f26b732107dd38630f7801c33609e0a0b115ae42567e9`**
  (`evidenciasproyecto-frontend`, creada 2026-12-03T02:08:32Z), bundle **`main-4UARFUHH.js`**
  (el mismo de E03D-7; `frontend/dist/frontend-app/browser/main-4UARFUHH.js`, 34.615 bytes).
  El `up -d` recreó el contenedor desde la imagen existente, **sin reconstruirla**.
- **Decisión de no reconstruir 8080:** `git status --porcelain -- frontend/src` está **vacío**
  (ni producción ni specs cambiaron en la enmienda) y el bundle del 8080 coincide con el build
  de E03D-7. El backend sí corre el código actual porque el contenedor monta `./backend/app` y
  `uvicorn --reload` (AGENTS.md §5).
- El humo del 8080 se hizo por `/tickets` y por **URL directa** al detalle (nginx `try_files`).

## 5. Recorrido manual en 4200

Observación con MCP `chrome-devtools`: snapshots de accesibilidad, texto visible y registro de
red. Sesiones Clerk reales con la tarjeta prebuilt: para Bodeguero y Solicitante Clerk pidió el
factor de contraseña y se usó **«Use another method» → «Email code»**; para el Administrador
resolvió directo al código. En todos los casos se ingresó el código de prueba **424242**. No se
transcriben tokens ni secretos.

### 5.1 Administrador (`admin020.test+clerk_test@example.com`)

| Comprobación | Resultado observado |
|---|---|
| `/tickets` | Enlaces a **#1, #2, #3, #4, #5, #6, #7 y #8**; sin nota de sede |
| Nota «Solo se muestran los pedidos de tu sede…» | **Ausente** |
| `/tickets/2` | Página de detalle con «Toner urgente para impresora»; `GET /api/v1/tickets/2` → **200** |

### 5.2 Bodeguero Maipú (`bodeguero.test+clerk_test@example.com`, usuario 12)

| Comprobación | Resultado observado |
|---|---|
| `/tickets` | Enlaces solo a **#1, #4, #7 y #8**; sin #2, #3, #5 ni #6 |
| Nota de alcance | **«Solo se muestran los pedidos de tu sede: Sede Maipu.»** |
| `/tickets/2` | «Ticket no encontrado»; `GET /api/v1/tickets/2` → **404** (historial también 404) |
| `/tickets/1` | Detalle con «Resmas para sala de computacion»; `GET /api/v1/tickets/1` → **200** |

### 5.3 Solicitante del departamento 6 (`solicitante.test+clerk_test@example.com`, usuario 11)

| Comprobación | Resultado observado |
|---|---|
| `/tickets` | Enlace solo a **#8**; sin #1…#7 y sin nota de sede |
| Autor en el tablero | **«Vargas, Andres · Biblioteca»**; no aparece `Usuario #6` |
| `/tickets/8` | Detalle con «Rotuladores para inventario» y autor «Vargas, Andres»; `GET /api/v1/tickets/8` → **200** |
| Acciones de dueño | **No** hay acciones visibles de editar, anular ni confirmar entrega; solo «Cerrar sesión» de la barra. Los botones de diálogos cerrados no se muestran |
| Nota del rol | «Este pedido está Cerrado y pendiente de confirmación de entrega por el Solicitante dueño: las demás acciones del ciclo de vida no aplican.» |

## 6. Humo en 8080 (misma imagen, backend actualizado por volumen)

Mismas cuentas y sesiones, origin `http://localhost:8080`:

| Perfil | `/tickets` | Detalle |
|---|---|---|
| Bodeguero Maipú | **#1, #4, #7, #8** y nota «Solo se muestran los pedidos de tu sede: Sede Maipu.» | `/tickets/2` → **404** «Ticket no encontrado»; `/tickets/1` → **200** |
| Administrador | **#1…#8**, sin nota de sede | `/tickets/2` → **200** |
| Solicitante dep. 6 | solo **#8**, autor «Vargas, Andres», sin `Usuario #6` | `/tickets/8` → **200**, sin acciones visibles de editar/anular/confirmar entrega |

La navegación directa a `/tickets/8` y `/tickets/2` en 8080 respondió con la vista Angular
(no 404 de nginx), confirmando el `try_files` de la imagen.

## 7. Limitaciones e incidencias

- **Sin capturas:** la evidencia es observación textual/estructurada del navegador (snapshot de
  accesibilidad y peticiones de red del MCP) más consultas a la base; no se adjuntan imágenes ni
  se inventan observaciones.
- **8080 backend-only:** el frontend no se reconstruyó porque no hay diff de `frontend/src`; la
  imagen y el bundle servidos se documentan en §4. El humo valida la vista vigente contra el
  backend actualizado por volumen.
- **Fila del Solicitante de AC-43:** el guion de AC-43 nombra a `diego.munoz` (usuario 2,
  dep. 2) y espera #1/#4; el recorrido usó al Solicitante del departamento 6 (usuario 11) del
  guion de AC-53 (#8). El comportamiento de lectura por departamento queda acreditado por AC-53
  y por los tests, pero la fila literal de AC-43 no se ejecutó; no se inventa.
- **Sesión previa del navegador:** al abrir el navegador había una sesión persistida del
  Administrador (misma instancia dev de Clerk). Se usó para el recorrido de ese rol en 4200 y
  luego se cerró sesión antes de entrar como Bodeguero y Solicitante; no se reutilizó una sesión
  para otro rol.
- **Docker Desktop** estaba detenido al inicio; se inició y los cuatro contenedores quedaron
  **healthy**. Durante el arranque el backend apareció unos segundos `unhealthy` antes de quedar
  `healthy`; sin impacto funcional.
- **Sin escrituras:** el recorrido solo leyó listas y detalles. Al terminar, `INST-001` seguía con
  **8 tickets** (ids 1–8) y los mismos autores/sedes.
- El dev server de 4200 queda en ejecución para una eventual confirmación visual del usuario.

## 8. Resultado

- **AC-43:** Bodeguero Maipú ve #1/#4/#7/#8, `/tickets/2` → 404 y `/tickets/1` → 200; el
  Administrador ve #1…#8 y `/tickets/2` → 200; el Solicitante del departamento 6 ve solo #8.
- **AC-53:** el Solicitante ve #8 (autor usuario 6, Bodeguero de Biblioteca), abre su detalle
  (200) sin acciones de dueño y el tablero resuelve «Vargas, Andres»; #1…#7 quedan fuera.
- Ambos AC se verificaron con la semilla canónica recreada y en **4200 y 8080**. Sin incidencias
  funcionales. El marcado de AC-35…AC-53, el roadmap y `MEMORY.md` se actualizaron en E03D-9.

## 9. Cierre documental (E03D-9)

- **AC:** AC-35…AC-53 quedan `[x]` en [`../spec.md`](../spec.md) con evidencia verificable.
  AC-42 es una acreditación **de contrato** (matriz **77** / OpenAPI **79**) y AC-53 una
  acreditación **manual** (esta evidencia); AC-40 se acredita por regresión y AC-43 conserva la
  salvedad de §7 sobre su fila del Solicitante.
- **Suites:** no se reejecutaron en E03D-9. Se reutilizan `pytest` **2611 passed / 145 skipped /
  0 failed** (E03D-6), `ng test` **951 SUCCESS / 0 failed** y build **391,87 kB**
  (`main-4UARFUHH.js`) (E03D-7); gated PostgreSQL no se ejecutó porque la enmienda no toca DDL.
- **Alcance del diff:** solo documentación (`spec.md`, `tasks.md`, `roadmap.md`, `MEMORY.md`, esta
  evidencia y el estado de la nota 004 §9.9); sin código, tests, frontend, DDL ni semilla.
- **Estado:** enmienda **cerrada el 04/Dic/2026** con veredicto de `@reviewer` **APROBADO**
  (C6 `[x]`).

## 10. Veredicto de `@reviewer` y cierre (04/Dic/2026)

- **Veredicto:** **APROBADO** sobre los **19 AC** (AC-35…AC-53), todos con evidencia.
- **Acreditación:** **17 AC plenamente acreditados**; **AC-40 y AC-43 parciales aceptados, no
  bloqueantes**:
  - **AC-40** se acredita **por regresión** de casos existentes: no hay un caso que enumere el
    conjunto del Administrador con las dos sedes y el `sede_id` nulo, y la inclusión se deduce de
    que el Administrador no recibe predicado de sede.
  - **AC-43** se acreditó con el **usuario 11 (departamento 6**, Paula Rojas) en lugar de
    `diego.munoz` (usuario 2, dep. 2); la salvedad queda registrada en §7 y no se inventa la fila
    literal del guion.
- **Cierre:** la enmienda queda cerrada el 04/Dic/2026. No se añaden capturas ni se alteran las
  observaciones del 03/Dic/2026.
