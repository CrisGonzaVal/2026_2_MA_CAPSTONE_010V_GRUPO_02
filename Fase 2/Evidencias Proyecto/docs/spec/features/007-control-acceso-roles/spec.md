# Feature 007: Control de acceso por roles y retiro de credenciales locales

**Estado:** Cerrada y verificada; con enmiendas posteriores cerradas (22/Oct/2026 y
26/Nov/2026) y enmienda post-cierre **cerrada (04/Dic/2026) con `@reviewer` APROBADO**
(17 AC plenamente acreditados; **AC-40 y AC-43 parciales aceptados**, no bloqueantes)

**Release:** 2.0 — Sprint 3  
**Tipo:** Autorización y saneamiento de credenciales

> **Enmienda posterior al cierre (22/Oct/2026):** la Feature 007 permanece cerrada y
> verificada. Esta enmienda posterior solo ajusta presentación/contrato de alta de ticket;
> no cambia la matriz de roles, DDL, dependencias ni permisos por operación.

> **Enmienda posterior al cierre (26/Nov/2026):** la Feature 007 sigue cerrada y verificada
> en su alcance original. Esta segunda enmienda restringe la fila de `POST /tickets/` de la
> matriz al **Solicitante** y supera el alcance de roles de AC-6, AC-18 y AC-20; no cambia nada
> más de la matriz, el DDL, las dependencias, la autenticación ni las capacidades. Ver
> «Enmienda posterior al cierre: alta de tickets reservada al Solicitante — 26/Nov/2026», al
> final de §7.

> **Enmienda post-cierre aprobada (03/Dic/2026):** la Feature 007 sigue cerrada y verificada
> en su alcance original. Esta tercera enmienda amplía la **lectura** de tickets: el
> **Bodeguero** queda acotado a su **sede** y el **Solicitante** a los pedidos de su
> **departamento**; la **escritura** del Solicitante sigue reservada al **dueño**. No cambia
> la matriz, el contrato estructural, el DDL ni el frontend de producción; queda **cerrada el
> 04/Dic/2026 con `@reviewer` APROBADO** (17 AC plenamente acreditados; **AC-40 y AC-43
> parciales aceptados**, no bloqueantes). Ver «Enmienda post-cierre (03/Dic/2026): lectura de
> tickets — Bodeguero por sede, Solicitante por departamento», al final de §7.

## 1. Problema

La Feature 006 incorporó Clerk como autoridad de autenticación y expone el rol local
resuelto en la identidad autenticada. Sin embargo, dicho rol todavía es informativo:
las rutas de negocio permiten acceso a cualquier usuario con sesión y los permisos
no se verifican al invocar directamente la API. Esto deja expuestas operaciones
administrativas, de bodega y de solicitud a identidades que no deberían utilizarlas.

Además, el campo `usuario.password` conserva credenciales de texto plano que no se
usan desde la integración con Clerk. Mantenerlas en el esquema, semilla y contratos
de usuario crea una copia innecesaria y riesgosa.

## 2. Objetivo

Autorizar las operaciones y vistas de Compustock ERP según el rol local de la identidad
autenticada, tanto en la navegación como en las solicitudes directas a la API; denegar
el acceso no permitido con una respuesta comprensible. Retirar el campo de contraseña
local del modelo funcional y de las bases, preservando los demás datos existentes.

## 3. Alcance

### Dentro

- Roles presentes en la semilla: `Superadmin`, `Administrador`, `Bodeguero` y
  `Solicitante`. Se mantienen como roles distintos; `Admin` es solo una abreviatura
  documental de `Administrador`, no un alias ni una normalización runtime.
- Aplicar la política de roles a las rutas de Angular y a las operaciones de negocio
  de backend. La política no confía en que la interfaz o el guard oculten operaciones.
- Acceso global del Superadmin. Administrador y Bodeguero quedan limitados a su propia
  institución para tickets, inventario y movimientos; Solicitante consulta el inventario
  de su institución derivada de su departamento.
- Acceso del Administrador a usuarios y departamentos de su institución; sus lecturas de
  instituciones se limitan a la propia.
- Acceso de Bodeguero a dashboard, inventario y gestión operativa de tickets, incluido
  Kanban, cambios de estado y despacho, limitado a su institución.
- Acceso de Solicitante a dashboard, consulta de inventario/catálogo y creación y
  consulta únicamente de sus propios tickets. No administra usuarios, cambia estados
  ni despacha.
- El catálogo de productos/categorías y `stock_total` en `GET /tickets/catalogos` son
  globales en 007; el particionamiento institucional se implementa en 008.
- Restricción de `POST /usuarios/`: Administrador solo puede asignar `Bodeguero` o
  `Solicitante`; Superadmin puede asignar cualquiera de los cuatro roles.
- Denegación de navegación o solicitud de negocio a identidades con rol distinto al
  requerido, sin alterar el flujo de autenticación Clerk existente.
- Retiro de `usuario.password` de la definición de esquema, datos semilla, modelo
  funcional, contrato de creación de usuario y fixtures/pruebas que lo envían o
  requieren.
- Migración SQL reproducible para eliminar la columna de bases existentes sin perder
  las demás filas ni datos. Las nuevas instalaciones se crean desde el esquema y la
  semilla ya sin ese campo.

### Fuera

- Particionamiento lógico completo del SaaS, incluido el particionamiento del catálogo
  y stock, y aprovisionamiento/gestión del ciclo de vida de instituciones. Los límites
  operativos institucionales expresamente definidos en 007 sí están dentro.
- Gestión completa del ciclo de vida de usuarios (edición, borrado y aprovisionamiento)
  y cambios a la autoridad Clerk. La autorización de la creación existente y la
  restricción del rol asignable por Administrador sí son alcance de 007.
- Permisos granulares configurables por institución o usuario; esta entrega usa roles
  de catálogo.
- Cambios de interfaz ajenos a navegación/denegación por rol, como rediseños o nuevas
  capacidades operativas.
- Borrado de usuarios, migración de contraseñas a hashes o autenticación local como
  alternativa a Clerk.

## 4. Actores

- **Superadmin**: administrador global; accede a las áreas permitidas a los roles
  administrativos y puede consultar/modificar datos de cualquier institución.
- **Administrador Institucional (`Administrador`)**: gestiona usuarios y catálogos, y
  accede a las áreas concedidas, limitado a su institución en los datos operativos.
- **Bodeguero**: opera inventario y flujo de tickets, incluyendo preparación y despacho,
  únicamente en su institución.
- **Solicitante**: consulta catálogo/inventario de su institución y gestiona la creación
  y consulta de sus propios tickets.

## 5. Decisiones

### D-1 — Los cuatro nombres de rol son identidades distintas

`Superadmin` y `Administrador` no se colapsan en un alias. `Admin` en el roadmap es una
abreviatura documental del rol local `Administrador`; no existe alias ni normalización
runtime. Se conservan los cuatro roles de la semilla.

### D-2 — La autorización se exige en cliente y servidor

Los guards mejoran la navegación, pero no constituyen una frontera de seguridad: un
usuario puede llamar la API sin usar Angular. Por ello, una operación no autorizada
queda denegada también por backend, manteniendo Clerk como requisito previo.

### D-3 — La matriz de permisos es explícita por operación

La fila de `POST /tickets/` conserva la matriz aprobada, con la semántica de
autoatribución establecida por la enmienda posterior de 22/Oct/2026; los roles permitidos
no cambian.

**Transcripción histórica:** la fila de `POST /tickets/` refleja la regla posterior de
autoatribución de la enmienda de 22/Oct/2026; no hubo cambio de roles permitidos.

La política de permisos y el límite institucional se describen operación por operación
en la matriz siguiente. Superadmin tiene alcance global. Administrador y Bodeguero solo
operan tickets, inventario y movimientos de su institución; Administrador también queda
limitado en usuarios/departamentos y consulta de instituciones. Solicitante consulta
existencias de su institución. El catálogo maestro de productos/categorías y
`stock_total` de `GET /tickets/catalogos` permanecen globales en 007 porque el modelo no
asigna institución a producto/categoría y el agregado suma inventario de todas las sedes.
Ese `stock_total` no representa stock institucional. El particionamiento de catálogo y
stock pertenece a Feature 008. La autorización se aplica en backend incluso si la ruta
o el control de interfaz resulta accesible.

| Operación | Superadmin | Administrador | Bodeguero | Solicitante |
|---|---|---|---|---|
| `GET /auth/me` | ✅ | ✅ | ✅ | ✅ |
| `GET/POST /usuarios/` y catálogos de apoyo (`/roles`, `/departamentos`, `/instituciones`) | ✅; asigna cualquier rol | ✅; usuarios/departamentos acotados, roles compartidos, instituciones solo propia; solo asigna Bodeguero/Solicitante | ❌ 403 | ❌ 403 |
| `GET /inventario/categorias`, `/productos`, `/existencias`, `/stock` | ✅ | ✅; catálogo maestro compartido, existencias/stock propios | ✅; catálogo maestro compartido, existencias/stock propios | ✅ solo lectura; catálogo maestro compartido, existencias/stock propios |
| `POST /inventario/productos` | ✅ | ✅, catálogo compartido | ❌ 403 | ❌ 403 |
| `GET /inventario/movimientos` y `POST /inventario/movimientos` | ✅ | ✅, solo inventario propio | ✅, solo inventario propio | ❌ 403 |
| `GET /tickets/catalogos` | ✅; productos y stock globales; solicitantes globales | ✅; productos y `stock_total` globales, solicitantes de institución propia | ✅; productos y `stock_total` globales, solicitantes de institución propia | ✅; productos y `stock_total` globales; solicitantes solo su identidad |
| `GET /tickets/` | ✅ | ✅, tickets de institución propia | ✅, tickets de institución propia | ✅, solo propios |
| `POST /tickets/` | ❌ 403 desde Feature 008/017 | ✅; autoatribución de sesión, `usuario_id` opcional e ignorado si se envía | ✅; autoatribución de sesión, `usuario_id` opcional e ignorado si se envía | ✅; siempre a su nombre, `usuario_id` opcional e ignorado si se envía |

> **Nota de enmienda:** esta fila mantiene los permisos preexistentes, pero su semántica
> de atribución sustituye la decisión histórica de elegir solicitante en D-3.
| `POST /tickets/{id}/despacho` y `PATCH /tickets/{id}/estado` | ✅ | ✅, tickets e inventario propios | ✅, tickets e inventario propios | ❌ 403 |

Las solicitudes con parámetros `departamento_id` de otra institución para
`/inventario/existencias` o `/stock` responden 403 para los roles limitados; no se
silencia ni se aplica un filtro alternativo. Los catálogos de prioridad/estado y roles
son compartidos.

> **Superación de la fila `POST /tickets/` (26/Nov/2026).** La fila de `POST /tickets/` de
> esta tabla es **histórica**: la enmienda del 26/Nov/2026 la restringe a **solo
> `Solicitante`**. La tabla, la nota de autoatribución y la evidencia de AC-18/AC-20 se
> conservan como registro; la regla vigente está en «Enmienda posterior al cierre: alta de
> tickets reservada al Solicitante — 26/Nov/2026», al final de §7.

> **Superación de la lectura por rol (03/Dic/2026).** Las lecturas de `GET /tickets/`,
> `GET /tickets/{id}` y `GET /tickets/{id}/historial` son **históricas** en su alcance: el
> Bodeguero pasa a leer solo **su sede** (no toda su institución) y el Solicitante pasa a leer
> los pedidos de **su departamento** (no solo los suyos), mientras la escritura del Solicitante
> sigue siendo del **dueño**. `GET /tickets/catalogos` **no cambia para el Bodeguero** (sigue
> institucional, D-23); para el Solicitante, solo la lista `solicitantes` pasa a su
> departamento (AC-48). La institución sigue siendo la frontera externa. La tabla, sus filas y
> su evidencia se conservan como registro; la regla vigente está en «Enmienda post-cierre
> (03/Dic/2026): lectura de tickets — Bodeguero por sede, Solicitante por departamento», al
> final de §7.

### D-4 — Límites institucionales desde 007

La institución de Administrador, Bodeguero y Solicitante se determina mediante
`usuario.departamento_id` → `departamento.institucion_id`. Administrador y Bodeguero
solo leen/operan inventario, movimientos y tickets de esa institución. El Administrador
además limita usuarios/departamentos a la misma institución e instituciones consultadas
a la propia. Solicitante solo consulta inventario de su institución y sus propios
tickets. En lecturas de `/inventario/existencias` y `/stock`, `departamento_id` ajeno
responde 403, no se filtra silenciosamente.

El catálogo maestro de producto/categoría no tiene pertenencia institucional en el
esquema y permanece compartido. `stock_total` en el catálogo de tickets también es un
agregado global de todas las sedes, no un valor institucional. Feature 008 definirá el
particionamiento lógico integral y el alcance institucional definitivo del catálogo y
stock.

Si Administrador, Bodeguero o Solicitante carecen de departamento o no se puede resolver
su institución, las operaciones que requieren ese ámbito responden HTTP 403. Nunca se
concede alcance global ni se omite el filtro. Superadmin es el único rol global.

### D-5 — Denegación de permiso y ocultación de ticket ajeno

Una sesión ausente o no válida mantiene el comportamiento de autenticación existente
(401). Una identidad autenticada sin permiso general para la operación recibe 403. Si
una operación de ticket permitida para el rol busca un ticket inexistente o un ticket
ajeno al Solicitante, responde 404 en ambos casos para no revelar su existencia. En
Angular, una ruta no permitida muestra estado dedicado de acceso denegado y no redirige
a login ni ejecuta la operación.

### D-6 — La asignación de rol respeta la autoridad del creador

En `POST /usuarios/`, Superadmin puede asignar cualquiera de los cuatro roles.
Administrador solo puede asignar `Bodeguero` o `Solicitante`; si intenta asignar
`Superadmin` o `Administrador`, la API responde 403 y no crea el usuario. La regla no
cambia el contrato de `TicketCrear`; la gestión completa de usuarios queda fuera.

### D-7 — La contraseña local se elimina, no se sustituye

Clerk es la única autoridad de autenticación; no se conserva ni se crea un hash local.
La columna deja de formar parte de los registros de usuario y se retira mediante una
migración reproducible, ya que alterar solamente el DDL no actualizaría bases
previamente inicializadas.

### Enmienda D-8 — Todo ticket queda atribuido a la identidad autenticada

Para cada rol autorizado a ejecutar `POST /tickets/` según la matriz vigente, el servidor
establece `usuario_id` con la identidad autenticada, sin aceptar selección de solicitante.
El campo de payload `usuario_id` pasa a opcional y cualquier valor recibido se ignora
silenciosamente: omitirlo no es 422, enviar otro valor no es 403, y un valor inexistente o
ajeno no produce 404 por usuario. La regla de pertenencia institucional ahora se aplica a
la identidad del actor/autor, no a un usuario seleccionado; la matriz de permisos no se
abre a roles nuevos ni a operaciones antes denegadas.

**Por qué:** la autoría debe corresponder a la sesión que realiza la acción. El selector
contradice esa regla para Administrador/Bodeguero y era redundante para Solicitante, a
quien el servidor ya autoatribuía.

### Enmienda D-9 — El formulario identifica al autor sin permitir elegirlo

La UI de creación no presenta selector ni control editable `usuario_id`; muestra como
información no editable el nombre, apellido y correo de `AutenticacionService.identidad()`
(respuesta `/auth/me`). Esa identidad no contiene departamento, por lo que no se añade una
consulta adicional ni se afirma que el campo muestre el nombre departamental. El catálogo
`solicitantes` se conserva para listados y detalle, aunque deje de poblar selector de alta.

**Por qué:** interfaz y contrato deben expresar la misma autoría inmutable y evitar una
opción visual que el servidor no debe honrar.

### Enmienda D-10 — El ámbito organizacional del alta sigue a la identidad

El ticket se ancla a institución y departamento de la identidad de sesión; su instantánea
de sede sale del `departamento.sede_id` de esa identidad. Si el departamento no tiene sede,
el alta responde 409 sin fallback, también para Administrador o Bodeguero; si tiene sede,
se crea usando esa sede. La semilla vigente tiene departamentos con sede para todos sus
Administradores y Bodegueros de roles 2 y 3 (usuarios 1, 3, 4, 10 y 6, 7, 12); los
Bodegueros 6, 7 y 12 tienen además asignación de usuario a sede, pero esa asignación no
sustituye la regla de sede del departamento del alta. Superadmin conserva el 403 de la
matriz actual de Feature 008/017.

**Por qué:** el contexto efectivo se deriva del usuario local y no puede seleccionarse en
el cuerpo. `_sede_vigente_de_solicitante` sigue tomando la sede del departamento del
usuario autor.

## 6. Reglas del flujo

1. La identidad debe autenticarse con Clerk y vincularse al usuario local conforme a
   Feature 006.
2. La autorización obtiene el rol local; valores desconocidos, ausentes o no resolubles
   no conceden permisos.
3. En Angular, una navegación de negocio requiere sesión. Si el rol no está permitido,
   la ruta no se activa y se presenta el estado de acceso denegado.
4. En backend, cada operación compara rol y acción antes de ejecutar lecturas o
   mutaciones. La denegación no cambia datos.
5. Para Administrador, Bodeguero y Solicitante, las operaciones con datos
   institucionales requieren resolver su institución desde el departamento; si falla,
   responden 403. Solo Superadmin tiene alcance global.
6. Administrador y Bodeguero acceden a tickets, inventario y movimientos solo de su
   institución. Administrador también limita usuarios/departamentos a esa institución.
   Solicitante consulta inventario de su institución y solo sus tickets. Los parámetros
   de departamento ajeno en `/inventario/existencias` o `/stock` responden 403.
7. El catálogo de productos/categorías y `stock_total` en `/tickets/catalogos` son
   globales en 007; el total agrega todas las sedes y no se presenta como stock
   institucional. El particionamiento corresponde a 008.
8. Solicitante solo consulta tickets propios. Al crear, todo rol autorizado queda
   atribuido a su identidad autenticada: `usuario_id` es opcional y, si se envía, se
   ignora sin error. La institución y sede del ticket se derivan de esa identidad; una
   sede departamental ausente conserva el 409 de Feature 011. Superadmin continúa sin
   permiso para el alta. En `GET /tickets/catalogos`, `solicitantes` se conserva según el
   alcance vigente del rol; la lista no constituye autoridad de autoría.
9. Un Solicitante sin permiso general para PATCH estado o despacho recibe 403. En
   operaciones de ticket permitidas, un ticket ajeno e inexistente responden ambos 404.
10. En `POST /usuarios/`, Administrador solo asigna Bodeguero o Solicitante; Superadmin
    puede asignar cualquiera de los roles. La restricción no implica especificar alta o
    edición completa de usuarios.
11. La migración de contraseña elimina únicamente la columna obsoleta y deja inalterados
    usuarios, relaciones, roles y demás atributos.

## 7. Criterios de aceptación

### Roles y navegación

- **AC-1** DADO QUE la identidad tiene uno de los cuatro roles (`Superadmin`,
  `Administrador`, `Bodeguero`, `Solicitante`), ENTONCES se reconoce de forma
  diferenciada. `Admin` es solo abreviatura documental de `Administrador`, sin alias ni
  normalización runtime. Un rol ausente/desconocido no concede acceso.
- **AC-2** DADO QUE una persona autenticada navega a una sección permitida por su
  matriz, ENTONCES la ruta se activa; si no está permitida, no se activa y aparece el
  estado dedicado de acceso denegado, sin cerrar sesión ni redirigir a login.
- **AC-3** `Superadmin` y `Administrador` pueden acceder a dashboard, inventario,
  tickets y administración, conforme al límite institucional de AC-8. `Bodeguero` puede
  acceder a dashboard, inventario y operaciones de tickets, sin administración y solo
  sobre su institución. `Solicitante` puede acceder a dashboard, consulta de inventario,
  catálogo y creación/consulta de sus tickets, pero no a administración, Kanban, cambio
  de estado ni despacho.
- **AC-4** DADO QUE no existe sesión Clerk válida, CUANDO se intenta entrar a una ruta
  de negocio, ENTONCES se conserva la redirección existente a `/login` con retorno; la
  política de roles no suplanta ni debilita la autenticación.
- **AC-5** La tabla de rutas de interfaz es: `dashboard` (Superadmin, Administrador,
  Bodeguero, Solicitante), `inventario` (los cuatro, con alcance institucional según
  AC-8), `tickets` (los cuatro, con capacidades según AC-3/AC-6/AC-7) y
  `administracion` (Superadmin y Administrador). `/` conserva su redirección a
  `dashboard`, `/login` queda fuera del guard y `/health` sigue público sin cambio.

### Autorización de API y propiedad

- **AC-6** DADO QUE el rol es `Solicitante`, CUANDO ejecuta `GET /tickets/`, ENTONCES
  recibe solo tickets propios. CUANDO un rol autorizado ejecuta `POST /tickets/`,
  ENTONCES el ticket se atribuye a la identidad autenticada, con payload `usuario_id`
  opcional e ignorado si se envía, sin 422/403 ni 404 por ese campo incluso si su valor
  es inexistente o ajeno. Administrador y Bodeguero crean bajo su propia identidad y el
  ámbito institucional/sede se deriva de ella; Superadmin conserva 403 conforme a la
  matriz. No se permite elegir otro autor. Si el departamento de sesión carece de sede,
  el alta conserva 409; con sede, usa esa sede. Si Solicitante invoca `PATCH /tickets/{id}/estado` o
  `POST /tickets/{id}/despacho`, recibe 403 por falta de permiso general. Si una
  operación de ticket permitida intenta acceder a un ticket existente de otro usuario,
  recibe 404 igual que para un id inexistente y no modifica datos. Esta formulación de
  autoatribución reemplaza la decisión histórica de conservar `TicketCrear` obligatorio
  para otros roles y permitirles elegir solicitante.
- **AC-7** DADO QUE el rol es `Bodeguero`, ENTONCES puede listar, actualizar estado y
  despachar tickets, y leer/operar inventario y movimientos, solo dentro de su
  institución. Si intenta administrar usuarios o crear productos, backend responde 403.
- **AC-8** DADO QUE el rol es `Superadmin`, ENTONCES tiene alcance global para las
  operaciones permitidas. DADO QUE el rol es `Administrador` o `Bodeguero`, sus
  operaciones institucionales de tickets, inventario y movimientos se limitan a su
  institución; Administrador limita también usuarios/departamentos y solo consulta su
  institución en `/instituciones`. Solicitante consulta existencias de su institución y
  tickets propios. Un `departamento_id` ajeno en `/inventario/existencias` o `/stock`
  responde 403. Si la institución de Administrador, Bodeguero o Solicitante no se puede
  resolver para una operación institucional, responde 403. Solo Superadmin es global.
- **AC-9** La matriz de D-3 es el contrato backend por operación. Sesión ausente/no
  válida responde 401; rol sin permiso general responde 403. Para una operación de
  ticket permitida, ticket ajeno a Solicitante e id inexistente responden 404. En
  `/tickets/catalogos`, productos/categorías y `stock_total` son globales para todos los
  roles autorizados; `stock_total` suma todas las sedes y no se presenta como dato
  institucional. `solicitantes` para Solicitante contiene únicamente su identidad; para
  otros roles se conserva la lista de lectura dentro del alcance aplicable. La lista no
  alimenta la autoría del alta (enmienda D-9); Superadmin sigue sin permiso a la operación.
- **AC-10** En `POST /usuarios/`, Administrador puede crear usuarios con rol
  `Bodeguero` o `Solicitante`; si intenta asignar `Superadmin` o `Administrador`, recibe
  HTTP 403 y no se crea usuario. Superadmin puede asignar cualquiera de los cuatro
  roles. La autorización no cambia el contrato de creación para Superadmin en otros
  aspectos y no amplía el alcance a edición/gestión completa de usuarios.

### Retiro de contraseña local y coherencia

- **AC-11** En una instalación nueva, el esquema no declara `usuario.password` y la
  semilla inserta usuarios sin columna ni valores de contraseña. Los comentarios de la
  semilla no afirman que la autenticación sea decorativa ni que la contraseña se migre
  posteriormente. El docstring de `TicketDespacho` no califica la autenticación como
  decorativa y el de `role.guard.ts` no lo describe como inerte ni pospone su política
  de roles a una implementación futura.
- **AC-12** El modelo funcional y el contrato de creación de usuario no declaran ni
  requieren contraseña; las pruebas/fixtures crean usuarios sin contraseña y no
  transmiten credenciales locales. Ninguna ruta de autenticación consulta esa columna.
- **AC-13** DADA una base existente con usuarios y columna `usuario.password`, CUANDO se
  ejecuta la migración SQL versionada, ENTONCES la columna se elimina, preservando
  usuarios, claves/relaciones y demás tablas; repetirla o ejecutarla sobre una base ya
  actualizada no causa pérdida adicional ni falla por ausencia previa de la columna.
- **AC-14** Después de la migración, Clerk, `/auth/me`, autorización y operaciones de
  usuario funcionan sin consultar ni depender de `usuario.password`.

### Verificación y cierre

- **AC-15** Las pruebas backend comprueban permisos permitidos/denegados por rol y
  operación, 401/403/404, ausencia de mutación ante denegación, propiedad y atribución de
  tickets, compatibilidad aditiva de `TicketCrear` (`usuario_id` opcional e ignorado para
  todos los roles autorizados), alcance
  institucional de Administrador/Bodeguero/Solicitante, restricción de roles asignables,
  filtro de solicitantes, stock de catálogo global y 403 si no se resuelve institución.
  Las pruebas frontend cubren guards, espera de identidad/rol y acceso denegado; las
  pruebas de contrato describen las denegaciones pertinentes.
- **AC-16** La verificación de migración demuestra que conserva usuarios y relaciones,
  elimina `usuario.password` y se puede aplicar nuevamente con seguridad. `pytest` y
  `ng test` permanecen verdes.
- **AC-17** El cierre registra evidencia verificable por AC, revisa el contrato de API
  y realiza recorridos en 4200 y 8080, reconstruyendo frontend antes de comprobarlo.
  Conforme a AGENTS.md §8.7, revisa `AGENTS.md`, `MEMORY.md` y `.agents/skills/` para
  actualizar referencias obsoletas; AC-11 cubre los comentarios/docstrings identificados.

### Evidencia de verificación al cierre

Suites finales (T13): backend `pytest` → **377 passed, 2 warnings**; frontend
`ng test --watch=false --browsers=ChromeHeadless` (Edge 155) → **140 SUCCESS**; build de
producción frontend OK (T11, 320.55 kB) y reconstruido en la imagen `sha256:3862981…` que
sirve el 8080.

| AC | Evidencia |
|---|---|
| AC-1 | Backend: `test_permisos.py::test_cuatro_roles_exactos_sin_alias_admin`, `::test_rol_desconocido_responde_403`, `::test_rol_ausente_responde_403`; literales sin alias en `backend/app/core/permisos.py` (`RolConocido`) y `frontend/src/app/core/auth/roles.ts`. Frontend: `role.guard.spec.ts::compara el rol exacto: \`Admin\` no es un alias de \`Administrador\``, `::deniega un rol ausente/desconocido`. |
| AC-2 | Frontend: `role.guard.spec.ts` (espera identidad, activa permitido, no activa rol distinto, `::ante denegación no redirige a login ni cierra la sesión`); `acceso-denegado.component.spec.ts` (estado dedicado, vuelve al dashboard sin enlazar a `/login`); `app.routes.spec.ts::expone el estado de acceso denegado sin exigir rol`. `RolGuard` en `frontend/src/app/core/guards/role.guard.ts` devuelve `RUTA_ACCESO_DENEGADO` sin activar la ruta. |
| AC-3 | `app.routes.spec.ts::permite dashboard, inventario y tickets a los cuatro roles (AC-5)`, `::restringe administración a Superadmin y Administrador (AC-3, AC-5)`; `tickets.component.spec.ts::oculta las operaciones de Kanban al Solicitante`, `::ofrece las operaciones de Kanban a Bodeguero, Administrador y Superadmin`. |
| AC-4 | `app.routes.spec.ts::protege las rutas de negocio con el guard de autenticación`, `::expone /login sin guard`; `AutenticacionGuard` conservado redirige a `/login` con retorno (regresión intacta desde 006). |
| AC-5 | `app.routes.spec.ts::conserva la redirección de la raíz a dashboard (AC-5)`, `::no expone ninguna ruta de registro`; `test_permisos_endpoints.py::test_rutas_publicas_no_exigen_sesion` (`/health`, `/docs`, `/openapi.json`). |
| AC-6 | Evidencia vigente tras la enmienda (Actualización 22/Oct/2026: reescritura ejecutada; caso renombrado en la enmienda 03/Dic/2026): `test_tickets_alcance.py::test_solicitante_lista_su_departamento_y_no_tickets_ajenos`, `::test_solicitante_crea_y_se_atribuye_su_identidad`, `::test_roles_autorizados_atienden_la_identidad_de_sesion` (payload con `usuario_id` omitido, propio, ajeno e inexistente → 201 y autoría de sesión), `::test_administrador_ignora_solicitante_de_otra_institucion_y_atribuye_a_sesion`, `::test_administrador_crea_para_solicitante_propio_201`; más PATCH/despacho ajenos (`::test_administrador_patch_ticket_ajeno_404_sin_mutar`, `::test_bodeguero_despacho_ticket_ajeno_404_sin_mutar`) y permisos. |
| AC-7 | `test_permisos_endpoints.py::test_rol_sin_permiso_recibe_403` (Bodeguero en usuarios/productos → 403); `test_ambito_institucional.py::test_bodeguero_ajeno_existencias_solo_su_institucion`, `::test_movimientos_bodeguero_solo_su_institucion`, `::test_registrar_movimiento_en_inventario_ajeno_responde_403_sin_mutar`; `test_tickets_alcance.py::test_bodeguero_lista_solo_los_tickets_de_su_sede_ac_35` (vigente desde la enmienda 03/Dic/2026; sustituye al retirado en E03D-1 `test_bodeguero_lista_solo_su_institucion`), `::test_bodeguero_retiro_propio_200_sigue_transaccional` (histórico; antes `test_bodeguero_despacho_propio_200_sigue_transaccional`). |
| AC-8 | `test_ambito_institucional.py::test_administrador_existencias_acota_a_su_institucion`, `::test_superadmin_existencias_es_global`, `::test_existencias_departamento_ajeno_responde_403`, `::test_rol_limitado_sin_institucion_resoluble_responde_403`, `::test_instituciones_administrador_solo_la_propia`, `::test_usuarios_administrador_solo_su_institucion`; `test_tickets_alcance.py::test_administrador_lista_solo_su_institucion`; `ambito_service.py` deriva `usuario → departamento → institución` y 403 si no resuelve. |
| AC-9 | `test_permisos.py::test_matriz_cubre_exactamente_las_operaciones_de_d3`, `::test_sin_sesion_responde_401`, `::test_denegacion_autenticada_es_403_y_no_401`, `::test_dependencia_concede_o_deniega_segun_matriz` (parametrizado por operación/rol); `test_permisos_endpoints.py::test_inventario_de_rutas_igual_a_la_matriz_d3`, `::test_denegacion_no_muta_datos`; `test_tickets_alcance.py::test_catalogo_solicitante_solo_su_departamento` (renombrado en la enmienda 03/Dic/2026), `::test_catalogo_productos_y_stock_siguen_globales`. La semántica de `solicitantes` del catálogo es consulta, no selección para alta (enmienda). |
| AC-10 | `test_rol_asignable_usuarios.py::test_administrador_crea_usuario_con_rol_permitido`, `::test_administrador_no_puede_asignar_rol_prohibido` (403 sin creación), `::test_superadmin_puede_asignar_cualquiera_de_los_cuatro_roles`; regla en `usuario_service.py`, no en el router. |
| AC-11 | `database/01_esquema.sql` y `database/02_datos_semilla.sql` sin columna/valores `password` (10 usuarios de semilla intactos); comentario de autenticación "decorativa" de la semilla y docstring de `TicketDespacho` corregidos; verificado contra PostgreSQL 16 real (T7). |
| AC-12 | `test_retiro_password.py` (3 tests): `Usuario` sin columna, `UsuarioCrear` sin campo, `UsuarioRespuesta` sin publicar `password`; grep de runtime sin dependencia de `usuario.password`. |
| AC-13 | `database/99_migracion_retiro_password.sql` (`ALTER TABLE usuario DROP COLUMN IF EXISTS password`). Verificado en vivo (T13) sobre `compustock_db`/`apt_erp`: la tabla `usuario` queda con `usuario_id, nombre, apellido, correo, departamento_id, rol_id` (sin `password`); **12 usuarios y 10 tickets intactos**; segunda ejecución con `ON_ERROR_STOP=1` → `NOTICE: column "password" ... does not exist, skipping`, exit 0 (idempotente); instalación limpia verificada en T8. |
| AC-14 | `/auth/me` en vivo (Bearer real) → 200 con `IdentidadAutenticadaRespuesta`; autorización y operaciones de usuario corren sin consultar `password`; recorrido funcional 4200 (T12) con sesiones Clerk reales por rol. |
| AC-15 | Backend `pytest` **1405 passed / 77 skipped / 0 failed** (gated PG16 **1482 / 0 skipped / 0 failed**); frontend `ng test` **470 SUCCESS / 0 FAILED** (guards, espera de identidad/rol, acceso denegado y capacidades); OpenAPI en vivo publica `HTTPBearer` y 401/403 por operación (`test_permisos_endpoints.py::test_openapi_*`). Cobertura vigente de autoatribución del alta: `test_tickets_alcance.py::test_roles_autorizados_atienden_la_identidad_de_sesion`, `::test_solicitante_crea_y_se_atribuye_su_identidad`, `::test_administrador_ignora_solicitante_de_otra_institucion_y_atribuye_a_sesion`, `::test_administrador_crea_para_solicitante_propio_201`, y los de propiedad/403 (PATCH/despacho ajenos); UI en `tickets.component.spec.ts`. Actualización 22/Oct/2026: reescritura ejecutada; ver AC-18–AC-20. |
| AC-16 | Migración PostgreSQL verificada en vivo con conservación de conteos/IDs y repetición segura (AC-13); `pytest` 377 y `ng test` 140 verdes. |
| AC-17 | Este cierre: evidencia por AC, contrato `/openapi.json` (HTTPBearer + 401/403) comprobado en vivo, recorridos 4200 (funcional, escrituras reales) y 8080 (humo sobre imagen reconstruida `sha256:3862981…`, ruta directa `/acceso-denegado` → 200), y grep §8.7 sobre `AGENTS.md`/`MEMORY.md`/`.agents/skills/` con correcciones aplicadas. |

### Enmienda posterior al cierre: autoría de alta de tickets — 22/Oct/2026

#### Problema

El selector de solicitante permitía emitir tickets a nombre de otra persona, incongruente
con la identidad que inicia sesión. Para Solicitante ya era ineficaz porque el backend
sobreescribía el valor con su propia identidad; para Administrador y Bodeguero habilitaba
una autoría ajena.

#### Qué cambia

El backend autoatribuye incondicionalmente a la identidad autenticada en todos los roles
que ya están autorizados a crear tickets. `usuario_id` pasa a opcional: se acepta payload
sin ese campo y se ignora cualquier valor enviado, sin 422/403 ni 404 por referencia de
usuario. La UI sustituye el selector por un campo informativo no editable con nombre,
apellido y correo de la identidad de sesión; en esa fecha `/auth/me` no incluía
departamento, por lo que no se muestra ni se consulta de forma adicional. (Desde la
enmienda AC-22 de la Feature 008, 20/Nov/2026, el contrato sí lo publica; el modal
conserva el mismo bloque informativo.)

#### Qué no cambia

No cambia la matriz de permisos ni se concede `POST /tickets/` a Superadmin, que conserva
403 según Feature 008/017. El catálogo `solicitantes` sigue en `GET /tickets/catalogos`
para listados/detalle; solo deja de poblar selector de creación. No cambia el resto de
`crear_ticket`: productos, prioridad, estado, transacción, detalles, historial y validación
de sede. La institución y sede se derivan de la identidad de sesión; sin sede en su
departamento el alta responde 409, con sede procede si las demás reglas se cumplen.

#### Por qué una enmienda

Es un ajuste posterior de contrato de autoría y presentación de un flujo ya cerrado; no
amplía ni redistribuye permisos y no requiere DDL ni dependencias. Se conserva la evidencia
de cierre original, marcando para reescritura únicamente las afirmaciones que el nuevo
contrato invalida.

#### Criterios de aceptación de la enmienda (AC-18–AC-20)

- **AC-18 — Atribución incondicional.** DADO Administrador o Bodeguero con permiso vigente, CUANDO crea un ticket sin `usuario_id` o incluye un valor propio, ajeno o inexistente, ENTONCES una solicitud válida responde **201** y `ticket.usuario_id` es el de la identidad de sesión; el valor enviado se ignora sin 422/403 ni 404 por ese campo. Institución y sede se derivan del usuario de sesión. Superadmin conserva 403 y la matriz no cambia.
  - *Evidencia (observada 22/Oct/2026):* `test_tickets_alcance.py::test_roles_autorizados_atienden_la_identidad_de_sesion` (Administrador/Bodeguero/Solicitante con `usuario_id` omitido, propio, ajeno e inexistente → 201 y autoría de sesión), `::test_administrador_ignora_solicitante_de_otra_institucion_y_atribuye_a_sesion`, `::test_administrador_crea_para_solicitante_propio_201`, `::test_solicitante_crea_y_se_atribuye_su_identidad`; `test_tickets_institucional.py::test_solicitante_ignora_usuario_ajeno_y_conserva_autoatribucion` y `::test_crear_ticket_con_producto_ajeno_404_sin_parcial` (404 de producto conservado); `test_modal_ticket.py::test_ticket_con_usuario_inexistente_se_ignora_y_atiende_a_la_sesion`. Suites: SQLite **1405 passed / 77 skipped / 0 failed**, gated PostgreSQL 16 **1482 passed / 0 skipped / 0 failed**. Contrato: `TicketCrear.required` sin `usuario_id`, campo documentado como ignorado y `POST /tickets/` sin 404 por usuario; matriz **62** operaciones y Superadmin 403. Recorrido 4200: tickets 11 (usuario 13) y 12 (usuario 11) con body sin `usuario_id` → 201. Evidencia: [`evidencia/README.md`](evidencia/README.md).
- **AC-19 — Presentación del autor y catálogo.** DADO el modal de creación con identidad disponible, CUANDO presenta el autor, ENTONCES muestra en solo lectura nombre, apellido y correo de sesión; no hay selector ni control editable `usuario_id`, y el POST no requiere/envía ese campo. `GET /tickets/catalogos` conserva `solicitantes` para listados/detalle, pero no se usa como selector de autoría.
  - *Evidencia (observada 22/Oct/2026):* `tickets.component.spec.ts` cubre identidad visible en solo lectura, ausencia del selector y del control `usuario_id`, y body sin ese campo; `ng test` **470 SUCCESS / 0 FAILED** (Edge 155) y `ng build` limpio (`main-QNRFXFUT.js`). El catálogo `GET /tickets/catalogos` conserva `solicitantes` (`test_modal_ticket.py::test_catalogos_responde_200_con_las_cuatro_listas`, `::test_solicitantes_traen_departamento_y_orden_por_apellido`) y alimenta listados/detalle, no el alta. Recorrido 4200: campo «Solicitante (sesión)» con nombre y correo de la identidad, sin selector; POST sin `usuario_id`. Humo 8080 tras rebuild con el mismo campo. Evidencia: [`evidencia/README.md`](evidencia/README.md).
- **AC-20 — Herencia del ámbito y sede.** DADO Administrador o Bodeguero cuya identidad está vinculada a un departamento con sede, CUANDO crea un ticket válido, ENTONCES el ticket y su instantánea de sede corresponden al departamento autenticado. Si no hay sede asignada, responde 409 sin ticket ni detalle parcial. No se usa `usuario.sede_id` como sustituto de `departamento.sede_id`.
  - *Evidencia (observada 22/Oct/2026):* `test_tickets_alcance.py::test_departamento_sin_sede_responde_409_sin_ticket_detalle_ni_historial` y `test_ticket_sede_011.py::test_crear_ticket_sin_sede_de_departamento_afecta_a_todos_los_roles_creadores` (409 sin ticket ni detalle), frente a `test_ticket_sede_011.py::test_crear_ticket_almacena_la_sede_del_departamento` (201 con la sede del departamento). En 4200 y en BD: Administrador (usuario 13, Dirección) → ticket 11 con `sede_id 1`; Solicitante (usuario 11, Biblioteca) → ticket 12 con `sede_id 2`; sin usar `usuario.sede_id`. Evidencia: [`evidencia/README.md`](evidencia/README.md).

> **Nota de superación de AC-18 y AC-20 (26/Nov/2026).** Ambos criterios y su evidencia se
> conservan como **registro histórico** de lo observado el 22/Oct/2026. Desde la enmienda del
> 26/Nov/2026, Administrador y Bodeguero reciben **403** en `POST /tickets/`: los 201 de esos
> roles quedan como registro y los tests vivos dejan de reproducirlos. En su alcance de roles,
> la misma superación alcanza la frase de AC-6 que describe el alta de Administrador y
> Bodeguero. La regla de autoatribución del alta (D-8) sigue vigente para el único rol
> autorizado, el Solicitante.

#### Evidencia anterior afectada

En AC-6, AC-15 y su tabla de evidencia queda obsoleto el test histórico del `usuario_id`
obligatorio (hoy eliminado); también cambia la expectativa de
`test_administrador_crea_para_solicitante_propio_201`. La evidencia de AC-9 que describe
`solicitantes` seleccionables se debe limitar al alcance del catálogo y no a la autoría del
POST. Los tests de permisos denegados, propiedad del listado y matriz permanecen válidos.
Toda evidencia nueva quedó reescrita tras la enmienda en la fase de implementación.

**Actualización 22/Oct/2026:** reescritura ejecutada; la evidencia observada de AC-18…AC-20
está en los propios AC y en [`evidencia/README.md`](evidencia/README.md).

### Enmienda posterior al cierre: alta de tickets reservada al Solicitante — 26/Nov/2026

> **Qué enmienda.** No reescribe el cierre ni la evidencia de AC-1…AC-20. Restringe **una
> fila existente** de la matriz de D-3: `POST /api/v1/tickets/` pasa de
> `{Administrador, Bodeguero, Solicitante}` a `{Solicitante}`. No agrega ni retira
> operaciones, no toca DDL, semilla, versión de esquema, autenticación, capacidades, modelo
> de datos ni servicios. Convierte en regla de servidor lo que el 25/Nov/2026 solo se hizo en
> la interfaz.

#### Problema

El 25/Nov/2026 se ocultó «+ Crear pedido» a Administrador y Bodeguero **solo en la UI**
(`ROLES_CREACION_TICKETS = ['Solicitante']`), mientras la API siguió admitiendo a los tres
roles. Esa demo dejó dos verdades: la vista dice una cosa y la matriz otra. Cualquier cliente
fuera de Angular puede crear un ticket con un rol que la vista ya no ofrece; la enmienda de
22/Oct/2026 (AC-18) verificó y documentó ese 201 para Administrador y Bodeguero, así que no
es una sospecha.

El hueco no es cosmético. Un ticket creado por Administrador o Bodeguero queda atribuido a
esa identidad y hereda la sede e institución del departamento de esa identidad, que no es el
de un funcionario solicitante que demanda para el suyo. Eso produce demanda falsa en el
tablero y en Compras (020/021), y un pedido sin dueño Solicitante que pueda confirmar la
entrega (013 AC-43). Además, ocultar un botón no autoriza: la frontera es la API.

#### Qué cambia

- La fila `POST /api/v1/tickets/` de `MATRIZ_PERMISOS` queda en **solo `Solicitante`**. La
  matriz conserva **75** operaciones: cambian los roles de una entrada existente, no su
  número.
- Administrador y Bodeguero pasan de 201 a **403** por matriz; Superadmin sigue en 403.
- El 403 se resuelve antes de validar el cuerpo, con JSON parseable, y no deja filas nuevas.
- La descripción de la operación en `/openapi.json` declara que solo el Solicitante crea.
- La UI deja de describirse como demo: el botón ya estaba oculto y solo se actualizan los
  comentarios y los títulos de pruebas. **No** se añade una guarda de apertura del modal.
- Se actualizan el docstring de `crear_ticket` (que aún enumera los tres roles), las notas de
  la 003 y la transcripción de la 012, y al implementar `MEMORY.md` y el roadmap.

#### Qué no cambia

- El servicio de alta: autoatribución de sesión, `usuario_id` opcional e ignorado, institución
  y sede derivadas de la identidad, `Pendiente` por nombre canónico, validaciones,
  transacción e historial de creación.
- `GET /tickets/catalogos` y su lista `solicitantes`; el listado, el detalle, el historial, el
  tablero y sus filtros.
- Aprobación, despacho, rechazo, anulación, edición, `PATCH /estado` y confirmación de
  entrega, con sus roles actuales.
- La capacidad `tickets`, que sigue gateando el alta como condición adicional.
- El contrato declarado: `POST /api/v1/tickets/` publica `201, 401, 403, 404 y 422`; el 409
  sigue apareciendo **solo en la descripción** y esta enmienda no añade ni retira respuestas.
- DDL, datos semilla, versión `026.0`, tablas, entidades, autenticación Clerk y el conjunto
  cerrado de capacidades.
- Los tickets existentes y su autoría: no se reasignan, no se anulan y no se borran.

#### Por qué una enmienda

La matriz por operación es el artefacto de la 007 (D-3) y esta decisión no crea operaciones,
flujo, DDL ni capacidades: ajusta los roles de una fila y su contrato. Tramitarlo como feature
independiente (se descartó la carpeta 028) duplicaría la fuente de verdad y sugeriría un
alcance nuevo que no existe. La enmienda conserva el cierre original, anota la superación de
AC-6/AC-18/AC-20 y deja una única regla vigente.

#### Decisiones de la enmienda

##### D-11 — Solo el Solicitante emite pedidos de insumo

El único rol autorizado a `POST /api/v1/tickets/` es `Solicitante`. La denegación es por rol:
no depende del payload, la institución, el departamento ni el ticket.

**Por qué:** la constitución asigna al Solicitante la emisión de requerimientos para su
departamento; el Bodeguero abastece y el Administrador administra. Un ticket de esos roles no
representa la demanda de un Solicitante, ensucia la cobertura de Compras y nace sin dueño que
pueda confirmar la entrega (013 AC-43). La regla también elimina la duplicidad «la vista dice
una cosa, la API otra», que es exactamente lo que una matriz central existe para evitar.

##### D-12 — La matriz es la frontera; el servicio de alta no repite el rol

La restricción vive en la fila de la matriz y en la dependencia de autorización del endpoint.
El servicio que persiste el ticket sigue siendo agnóstico del rol: autoatribuye la identidad
recibida y no vuelve a preguntar si es Solicitante.

**Por qué:** la 007 fija que la política es central y explícita por operación (D-3) y que los
servicios reciben la identidad ya resuelta, no flags de confianza. Duplicar la regla en el
servicio crearía dos fuentes que pueden divergir y rompería dos casos legítimos: las pruebas
que ejercen el servicio directamente y la creación interna de tickets sin sesión (el ticket
automático de la 016), que no tiene un rol de sesión que consultar.

**Alternativa descartada:** añadir un `if rol != Solicitante` dentro de `crear_ticket`. Se
descarta por duplicación, por acoplar la persistencia a un rol y por bloquear la creación
interna futura.

##### D-13 — El 403 de matriz es anterior al payload con JSON parseable

Con un cuerpo **JSON parseable**, el 403 de matriz se resuelve antes de la validación del
contrato: Administrador y Bodeguero reciben 403 aunque el payload tenga asunto corto,
`detalles` vacío, cantidad no positiva, campo extra o `estado_id` ausente. No se abre
transacción y no hay filas nuevas. Un cuerpo que **no** es JSON parseable puede producir 422
antes de que se resuelvan las dependencias; queda fuera de esta garantía y no se reordena
nada para cambiarlo.

**Por qué:** fail closed sin filtrar la forma del contrato ni dejar escritura parcial. La
ausencia de escritura no se promete por un `rollback`, sino porque la petición no llega al
servicio.

##### D-14 — La capacidad `tickets` sigue siendo un gating adicional

Con `tickets` habilitada, el Solicitante crea y Administrador/Bodeguero siguen en 403 por
matriz. Con `tickets` apagada, el Solicitante también recibe 403. La capacidad describe la
disponibilidad funcional de la institución (012 D-6); el rol describe quién puede ejecutar la
operación.

**Por qué:** son ejes ortogonales. Convertir la capacidad en la regla de rol obligaría a que
una institución «apagara» el alta para impedir que su Administrador cree tickets, que es un
error de modelado y una regresión del gating existente.

##### D-15 — La UI es espejo; el cambio se limita a lo ya oculto y a sus comentarios

«+ Crear pedido» se muestra solo al Solicitante; el botón ya está oculto desde el
25/Nov/2026. Administrador y Bodeguero conservan el acceso a `/tickets`, el tablero y el
detalle, y no tienen ningún otro control visible que abra el modal. El Solicitante conserva
el botón, el modal y el envío sin `usuario_id`. **No** se añade una guarda de apertura dentro
del componente.

**Por qué:** retirar `/tickets` a Administrador y Bodeguero les quitaría la aprobación, el
despacho, el rechazo y la consulta, que sí les corresponden. Una guarda de apertura
duplicaría en la vista una defensa que no es la frontera y añadiría superficie sin valor de
seguridad; la regla se prueba en la API.

##### D-16 — Los tickets históricos no se tocan

Los tickets creados antes por Administrador o Bodeguero conservan su autor, institución, sede,
detalles e historial y se operan según su estado con las reglas vigentes. Ninguno de esos
pedidos admite confirmación de entrega si su dueño no es Solicitante, como ya documenta la 013
AC-43.

**Por qué:** la autoría es un hecho histórico y la trazabilidad es un principio inmutable del
sistema (`constitucion.md` §4, principio 2). Reasignar autores para «arreglar» el pasado
falsificaría la auditoría. Esta enmienda cambia quién puede crear, no quién creó.

##### D-17 — Superación histórica de 003 AC-33 y 007 AC-6/AC-18/AC-20, sin reescribir la evidencia

La regla de autoatribución sigue vigente y ahora se aplica al único rol autorizado: el
Solicitante. Lo que queda **superado** es el alcance de roles: la 003 AC-33 y su evidencia de
201 para Administrador/Bodeguero; la 007 AC-18 y AC-20; y la frase de AC-6 que describe el
alta de Administrador y Bodeguero. La transcripción histórica de D-3 y toda la evidencia
observada el 22/Oct/2026 se conservan como registro, con su nota de superación; no se
reescriben ni se borran.

**Por qué:** el SDD mantiene la trazabilidad de las decisiones. Cambiar el pasado ocultaría
que el sistema admitió esos 201 y por qué se retiraron. La nota de superación permite leer la
historia sin confundirla con la regla vigente.

##### D-18 — Alta del Bodeguero por sede y ticket automático 016: fuera de alcance

El Bodeguero no gana aquí ninguna capacidad de alta, ni siquiera acotada a su sede. Cuando se
implemente, será una operación y un flujo propios (reposición por sede), con su spec, y no una
reapertura silenciosa de `POST /tickets/` para ese rol. El ticket automático por stock mínimo
pertenece a la 016 y se apoya en el servicio de alta, que D-12 mantiene independiente del rol.

**Por qué:** mezclar ambas cosas reintroduciría la ambigüedad que esta enmienda cierra y
obligaría a decidir hoy reglas de reposición (sede destino, cantidades, aprobación) que no
están definidas. La fila única del alta queda limpia: Solicitante, y nada más.

#### Reglas del flujo de la enmienda

| Rol | `POST /api/v1/tickets/` | Efecto |
|---|---|---|
| **Solicitante** | **201** con payload válido y capacidad `tickets` habilitada; 422/404/409 según las reglas vigentes del alta | Ticket y detalles en una sola transacción, con autoría, institución y sede de la identidad de sesión, estado `Pendiente` y su fila de historial de creación |
| **Administrador** | **403** por matriz | Ninguna fila nueva en ticket, detalle ni historial |
| **Bodeguero** | **403** por matriz | Ninguna fila nueva en ticket, detalle ni historial |
| **Superadmin** | **403** por matriz (sin cambio desde 008/017) | Ninguna fila nueva en ticket, detalle ni historial |

**Precedencia de las respuestas que esta enmienda fija.** 1) **401** sin `Authorization` o con
Bearer inválido o expirado. 2) **403** por capacidad `tickets` apagada o por rol fuera de la
matriz; con JSON parseable, el cuerpo no se valida. 3) **422** de forma del payload, solo para
el Solicitante con la capacidad habilitada. 4) **404** de referencia inexistente o producto
ajeno. 5) **409** de precondición del alta. 6) **201** persistido. Un JSON **malformado** puede
responder 422 antes del paso 2; no se promete 403 en ese caso. La institución inactiva se
documenta aparte porque no sigue este orden.

**Institución inactiva.** `get_current_user` resuelve la identidad; la inactividad se detecta
después, en `get_db_negocio` → `resolver_contexto_solicitud`. En `POST /tickets/`,
`requiere_operacion` se resuelve antes que `get_db_negocio`: un Administrador o Bodeguero de
institución inactiva recibe **403 por matriz**; un Solicitante, que sí pasa la matriz, alcanza
el **401** del contexto de tenant. No se reordena ninguna dependencia ni se cambia la
autenticación.

#### Criterios de aceptación de la enmienda (AC-21–AC-34)

- **AC-21 — Alta del Solicitante.** DADO un Solicitante autenticado, con la capacidad
  `tickets` habilitada, un departamento con sede y un payload válido (prioridad existente,
  `estado_id` de `Pendiente`, asunto, descripción y al menos un detalle de un producto de su
  institución), CUANDO invoca `POST /api/v1/tickets/`, ENTONCES responde **201** con el read
  model; el ticket queda con `usuario_id` de la sesión, la institución y la sede del
  departamento, estado `Pendiente` y una fila de historial de creación con origen nulo y el
  actor de sesión. Si el payload trae `usuario_id` (propio, ajeno o inexistente), se ignora
  sin 422/403/404 por ese campo. SI el payload es inválido para el contrato, ENTONCES 422; SI
  una referencia no existe o el producto es de otra institución, 404; SI el estado no es
  `Pendiente`, el producto no está disponible o falta la sede, 409; en los tres casos sin
  escritura.
- **AC-22 — Administrador denegado sin efectos.** DADO un Administrador autenticado con la
  capacidad `tickets` habilitada, CUANDO invoca `POST /api/v1/tickets/` con un payload JSON
  parseable y válido para el contrato, ENTONCES responde **403** con el mensaje estándar de
  permiso insuficiente, sin datos del payload, y las cuentas de ticket, detalle e historial de
  creación son idénticas antes y después. Aplica también al Administrador autor de tickets
  históricos.
- **AC-23 — Bodeguero denegado sin efectos.** DADO un Bodeguero autenticado con la capacidad
  `tickets` habilitada, CUANDO invoca `POST /api/v1/tickets/` con un payload JSON parseable y
  válido para el contrato, ENTONCES **403** con el mensaje estándar y cero filas nuevas en
  ticket, detalle e historial.
- **AC-24 — El 403 precede al payload con JSON parseable.** DADO un Administrador o un
  Bodeguero autenticado, CUANDO envía un cuerpo **JSON parseable** pero inválido para el
  contrato (asunto de menos de 3 caracteres, `detalles` vacío, cantidad no positiva, campo
  extra o `estado_id` ausente), ENTONCES responde **403**, no 422/404/409, y no escribe nada.
  La misma petición con un Solicitante y la capacidad habilitada responde el 422/404/409 que
  corresponda. Un cuerpo que **no** es JSON parseable puede responder 422 antes de las
  dependencias; esta garantía no lo cubre y no se reordena nada para conseguirlo.
- **AC-25 — Superadmin sin cambio.** DADO un Superadmin autenticado, CUANDO invoca
  `POST /api/v1/tickets/` con un cuerpo JSON parseable, válido o inválido para el contrato,
  ENTONCES **403** por matriz y cero filas nuevas. La enmienda no le concede nada ni le quita
  nada respecto de 008/017.
- **AC-26 — Sesión ausente o inválida.** DADO una petición sin `Authorization` o con un Bearer
  inválido o expirado, CUANDO invoca `POST /api/v1/tickets/`, ENTONCES **401** y sin
  escritura. La enmienda no promete 401 para otros escenarios: la institución inactiva se rige
  por AC-27. No se cambia la autenticación ni el orden de las dependencias.
- **AC-27 — Institución inactiva tal como es.** DADO una identidad cuya institución está
  inactiva, CUANDO invoca `POST /api/v1/tickets/`, ENTONCES: el Administrador y el Bodeguero
  reciben **403 por matriz**, porque `requiere_operacion` se resuelve antes de `get_db_negocio`;
  el Solicitante, que sí pasa la matriz, alcanza el **401** del contexto de tenant al no
  resolverse su institución activa. En ambos casos no hay escritura. Este es el comportamiento
  vigente; la enmienda no lo altera ni reordena dependencias.
- **AC-28 — Capacidad `tickets` deshabilitada.** DADO un Solicitante autenticado y la
  capacidad `tickets` deshabilitada, CUANDO invoca `POST /api/v1/tickets/` con un payload
  válido, ENTONCES **403** por capacidad y sin escritura; al rehabilitarla, el mismo caso con
  el resto de las condiciones de AC-21 responde **201**. DADO un Administrador o Bodeguero con
  la capacidad deshabilitada, ENTONCES **403** igualmente. La capacidad no concede la
  operación a ningún rol: con `tickets` habilitada, Administrador y Bodeguero siguen en 403.
- **AC-29 — Matriz y contrato publicados.** DADO la matriz central y `/openapi.json`, CUANDO
  se consultan, ENTONCES `POST /api/v1/tickets/` declara exactamente `{Solicitante}`; la
  matriz sigue con **75** operaciones (cambian los roles de una entrada, no el número); OpenAPI
  publica **77 operaciones** (75 v1 + `GET /` + `/health`). `POST /api/v1/tickets/` declara
  `201, 401, 403, 404 y 422`; el 409 sigue **solo en la descripción** y no se añade ni se
  retira ninguna respuesta en esta enmienda. La descripción afirma que solo el Solicitante
  crea y no insinúa tres roles. Sin operaciones, capacidades, versiones, tablas ni columnas
  nuevas; `response_model` y códigos de éxito no cambian.
- **AC-30 — El resto de operaciones de tickets no cambia.** DADO Administrador y Bodeguero,
  CUANDO ejercen sus operaciones de tickets, ENTONCES conservan la lectura de tickets,
  catálogos, detalle e historial de su institución; el Administrador conserva aprobación,
  despacho, rechazo, anulación y edición según su rol y `PATCH /estado`; el Bodeguero conserva
  despacho y rechazo y sigue recibiendo 403 en el `PATCH`; ambos siguen recibiendo 403 en el
  alta. El Solicitante conserva la lectura de lo propio, la edición/anulación de lo suyo y la
  confirmación de entrega. Ninguna otra fila de la matriz cambia de roles.
- **AC-31 — Tickets históricos intactos.** DADO un ticket existente creado por un
  Administrador o un Bodeguero, CUANDO se consulta o se opera según su estado, ENTONCES
  conserva autor, institución, sede, detalles e historial, y su ciclo de vida funciona como
  hoy (aprobación, despacho, rechazo o anulación por quien corresponda; sin confirmación de
  entrega si su dueño no es Solicitante, como fija 013 AC-43). La enmienda no reasigna autores
  ni modifica, anula o borra tickets existentes.
- **AC-32 — La interfaz como espejo.** DADO la vista `/tickets` renderizada para cada rol,
  CUANDO se inspeccionan sus controles visibles, ENTONCES «+ Crear pedido» aparece solo al
  Solicitante; Administrador y Bodeguero no ven el botón ni ningún otro control visible que
  abra el modal. Administrador y Bodeguero siguen entrando a `/tickets`, ven el tablero y
  abren el detalle con sus acciones. El Solicitante conserva el botón, el modal y el envío sin
  `usuario_id`. No se añade una guarda de apertura en el componente: la frontera es la API y
  el cambio de UI se limita a lo ya oculto y a sus comentarios.
- **AC-33 — Pruebas actualizadas sin pérdida de cobertura.** DADO la suite completa, CUANDO se
  ejecuta `pytest` y `ng test`, ENTONCES las **seis** transcripciones independientes de la
  matriz reflejan `POST /api/v1/tickets/ → {Solicitante}`: los cinco
  `backend/tests/no_funcional/seguridad/test_permisos*.py` (`test_permisos.py`,
  `test_permisos_008.py`, `test_permisos_010.py`, `test_permisos_012.py`,
  `test_permisos_endpoints.py`) y `test_ciclo_vida_autorizacion_013.py`, que también
  transcribe la fila con tres roles. `test_permisos_008.py` conserva su regla de que el
  Administrador mantiene las operaciones de `OPERACIONES_AJUSTADAS` **salvo esta excepción
  documentada**. `test_correlacion_024.py`, que hoy espera 400/401/422 con el cliente legacy,
  pasa a esperar **403**. Las altas vivas de las suites usan una identidad/cliente
  **Solicitante**; los fixtures históricos de tickets con autoría de Administrador o Bodeguero
  que prueban AC-43 se siembran por ORM (patrón de
  `test_ciclo_vida_confirmacion_013.py`), no se convierten en altas de Solicitante. Las suites
  que siembran por ORM o no hacen POST de tickets —cobertura 021, Compras— no se ven
  afectadas. No se borra cobertura: la autoatribución sigue probada con el Solicitante y se
  añaden los 403 de Administrador y Bodeguero con payload válido e inválido y la comprobación
  de cero filas. Ambas suites quedan en verde.
- **AC-34 — Coherencia documental.** DADO un grep de cierre sobre `docs/`, `backend/` y
  `frontend/`, CUANDO se buscan las afirmaciones de que el alta admite tres roles o de que la
  restricción es solo presentación, ENTONCES ninguna queda vigente: se actualizan los
  comentarios de `frontend/src/app/core/auth/roles.ts` y
  `frontend/src/app/features/tickets/tickets.component.ts`, el docstring de `crear_ticket` en
  `backend/app/services/ticket_service.py` (que aún enumera Administrador/Bodeguero/
  Solicitante), la nota de la 003 y la transcripción de
  `docs/spec/features/012-gestion-administrativa/diseno-tecnico.md` que lista los tres roles
  para `POST /tickets/` (o se declara que los diseños históricos no son normativos y quedan
  fuera del grep). `docs/spec/roadmap.md` registra la enmienda en la fila de la 007 y no anuncia
  una feature 028; `MEMORY.md` sustituye la nota de demo del 25/Nov/2026 y la mención «028–029»
  de los próximos pasos. La enmienda no se cierra como 028: pertenece a la 007.

#### Impacto en pruebas de la enmienda

- **Altas por HTTP con el cliente legacy (Administrador) o con cliente parametrizado por
  rol:** `test_smoke.py`, `test_transaccion_ticket.py`, `test_modal_ticket.py`,
  `test_tablero_kanban.py`, `test_despacho_transaccional.py`,
  `test_ciclo_vida_alta_inicial_013.py`, `test_ciclo_vida_historial_013.py`,
  `test_flujo_aprobacion_entrega_013.py`, `test_ticket_proceso_013.py`,
  `test_ticket_sede_011.py`, `test_historial_movimientos.py`,
  `test_validacion_entradas_027.py`, `test_tickets_alcance.py`,
  `test_tickets_institucional.py` y `test_correlacion_024.py`. Requieren revisión y, donde
  corresponda, una identidad/cliente Solicitante; `test_correlacion_024.py` pasa además a
  esperar 403.
- **Fixtures históricos:** los tickets con autoría de Administrador o Bodeguero que sostienen
  AC-43 se siembran por ORM (patrón de `test_ciclo_vida_confirmacion_013.py`), no se recrean
  con el alta del Solicitante.
- **Sin impacto:** `test_cobertura_021.py` y las suites de Compras siembran por ORM o no hacen
  POST de tickets; no crean tickets con la identidad legacy.
- **Mejora opcional, no AC:** centralizar `RESTRINGIDAS_013`, hoy repetido en varias
  transcripciones, evitaría una copia más al añadir restricciones futuras. No es requisito de
  esta enmienda.

#### Evidencia de la enmienda

Evidencia observada al cierre del **26/Nov/2026**; no se inventa ninguna observación. Los
recorridos de 4200 y 8080 usaron sesiones Clerk reales de la instancia dev (sin secretos).

| AC | Estado | Evidencia |
|---|---|---|
| AC-21 | Verificado | `backend/tests/funcional/integracion/test_alta_solo_solicitante_007.py` (**41 casos / 17 funciones**): 201 con read model y autoría de sesión (`usuario_id` omitido, propio, ajeno o inexistente), estado `Pendiente`, institución, sede del departamento e historial de creación; 422/404/409 sin escritura. **4200 (26/Nov/2026):** el Solicitante (Paula Rojas, `usuario_id=11`) creó el pedido **#11** desde el modal; en BD `usuario_id=11`, `estado_id=1`, `sede_id=2`, `institucion_id=INST-001`, 1 detalle y 1 fila de historial. **8080:** `POST /api/v1/tickets/` con sesión de Solicitante → **201**, ticket **#10** con la misma autoría, estado y sede. |
| AC-22 | Verificado | `test_alta_solo_solicitante_007.py::test_administrador_y_bodeguero_reciben_403_sin_escribir_ac_22_ac_23`. En vivo con sesión Clerk real: **8080** Administrador (Cristian González) → **403** `{"detail":"Permiso insuficiente para la operacion"}` y conteos SQL ticket/detalle/historial **9/9/8** idénticos antes y después; **4200** Administrador (cuenta QA `admin020.test`) → **403** con el mismo mensaje y tablero de 4 columnas accesible. |
| AC-23 | Verificado | Mismo test de `test_alta_solo_solicitante_007.py`. En vivo: **8080** y **4200** Bodeguero (Roberto Díaz) → **403** estándar; conteos **10/10/9** sin cambios; `/tickets` conserva el tablero y el detalle #2 con «Rechazar». |
| AC-24 | Verificado | `test_alta_solo_solicitante_007.py::test_el_403_precede_al_payload_invalido_parseable_ac_24` (Administrador/Bodeguero × 5 cuerpos JSON parseables inválidos) y `::test_solicitante_con_payload_invalido_recibe_422_sin_escribir_ac_21_ac_24`. En vivo, Admin y Bodeguero con cuerpo `{}` (parseable, inválido) recibieron **403**, no 422, y sin filas. |
| AC-25 | Verificado | `test_alta_solo_solicitante_007.py::test_superadmin_recibe_403_con_json_parseable_ac_25` (cuerpo válido + 5 inválidos): **403** por matriz y cero filas. |
| AC-26 | Verificado | `backend/tests/no_funcional/seguridad/test_institucion_inactiva_012.py` (**9 casos / 7 funciones**; 3 variantes nuevas): sin `Authorization`, Bearer ilegible y Bearer expirado → **401** con `WWW-Authenticate: Bearer` y conteos de alta sin cambios. |
| AC-27 | Verificado | `test_institucion_inactiva_012.py::test_alta_con_institucion_inactiva_conserva_403_de_matriz_y_401_del_tenant_ac_27`: con institución inactiva, Administrador y Bodeguero → **403** por matriz; Solicitante → **401** del contexto de tenant; sin escritura y sin reordenar dependencias. |
| AC-28 | Verificado | `test_alta_solo_solicitante_007.py::test_capacidad_tickets_apagada_deniega_y_al_rehabilitarla_crea_ac_28`: capacidad apagada → 403 para Solicitante, Administrador y Bodeguero sin filas; rehabilitada → **201** del Solicitante. |
| AC-29 | Verificado | `test_alta_solo_solicitante_007.py::test_la_matriz_reserva_el_alta_al_solicitante_ac_29` (`MATRIZ_PERMISOS[...] == {Solicitante}`, **75** operaciones) y `::test_openapi_del_alta_conserva_el_contrato_y_declara_el_rol_ac_29`. **`/openapi.json` en vivo (8000):** **75** operaciones `/api/v1` + `GET /` + `GET /health` = **77**; `POST /api/v1/tickets/` declara **201, 401, 403, 404 y 422**; el **409 solo aparece en la descripción**; la descripción afirma que «solo el Solicitante» crea y que Administrador, Bodeguero y Superadmin reciben 403. |
| AC-30 | Verificado | **137 casos** en las suites de ciclo de vida/despacho/confirmación (`test_tickets_alcance.py`, `test_tablero_kanban.py`, `test_despacho_transaccional.py`, `test_ciclo_vida_historial_013.py`, `test_ticket_proceso_013.py`, `test_ciclo_vida_confirmacion_013.py`, `test_flujo_aprobacion_entrega_013.py`) verdes. En 4200/8080, Administrador y Bodeguero conservan tablero, detalle y acciones; el Bodeguero mantiene «Rechazar» y `PATCH /estado` sigue reservado al Administrador. |
| AC-31 | Verificado | `test_alta_solo_solicitante_007.py::test_ticket_historico_de_autor_administrador_conserva_su_autoria_ac_31` y `::test_ticket_historico_de_autor_bodeguero_conserva_su_autoria_ac_31` (sembrados por ORM; autor, institución, sede, detalles e historial intactos); `test_ciclo_vida_confirmacion_013.py::test_un_pedido_creado_por_un_administrador_no_admite_confirmacion_ac_43` y `test_flujo_aprobacion_entrega_013.py::test_tickets_historicos_sin_rol_solicitante_quedan_despachados_sin_confirmacion`. |
| AC-32 | Verificado | `ng test` **639 SUCCESS** (Edge 158; nunca `npm test`) y `roles.spec.ts`/`tickets.component.spec.ts` conservan botón visible/oculto por rol. **4200 y 8080:** «+ Crear pedido» visible solo al Solicitante, oculto a Administrador y Bodeguero, que siguen entrando a `/tickets` con tablero y detalle; el modal muestra «Solicitante (sesión)» sin control `usuario_id` y el alta no envía ese campo. **Corrección post-validación (26/Nov/2026):** rebuild real **sin caché** de 8080 (`build --no-cache frontend` + `up -d --force-recreate frontend`), imagen **2026-11-26T17:43:22Z = 14:43 -03** posterior a los archivos del 26/Nov 03:57, contenedor `healthy` y bundle **`main-GULMVWMA.js`** (mismo hash: el delta de UI eran solo comentarios). Humo repetido con los tres roles: Administrador y Bodeguero sin «+ Crear pedido», con tablero y detalle operativos y `POST` real **403**; Solicitante con botón, modal «Solicitante (sesión)» sin `usuario_id` y alta **201** (#12). |
| AC-33 | Verificado | Seis transcripciones con `POST /api/v1/tickets/ → {Solicitante}`: `test_permisos.py`, `test_permisos_008.py`, `test_permisos_010.py`, `test_permisos_012.py`, `test_permisos_endpoints.py` y `test_ciclo_vida_autorizacion_013.py`; `test_ciclo_vida_autorizacion_014.py` y `test_filtros_inventario_018.py` reutilizan la restricción; `test_correlacion_024.py` espera **403**. Altas vivas con cliente Solicitante e históricos por ORM. `pytest` **2024 passed / 112 skipped**; `ng test` **639 SUCCESS**. **Corrección post-validación (26/Nov/2026):** focal `test_alta_solo_solicitante_007.py` **41 passed**, grupo `tests/no_funcional/seguridad` **463 passed** y `ng test` **639 SUCCESS** reejecutados sobre el árbol corregido. |
| AC-34 | Verificado | Grep de cierre `sigue admitiendo\|tres roles\|solo presentación\|demo 25/Nov\|028` sin afirmaciones vigentes sobre el alta (las menciones restantes son históricas o notas de superación). Comentarios actualizados en `roles.ts`, `tickets.component.ts`, `roles.spec.ts` y `tickets.component.spec.ts`; docstring de `crear_ticket`; notas de 003 y 012; `MEMORY.md` con la regla y sin feature 028; `roadmap.md` registra la enmienda y su cierre sin abrir feature nueva. `docs/informes/_generar_informe.py` y el `Informe_Flujos_Actores.docx` regenerado ya no atribuyen «Crear pedido» a Administrador/Bodeguero. **Corrección post-validación (26/Nov/2026):** el comentario de `permisos.py` sobre el alta se alineó con D-13/AC-24 (403 de matriz con JSON parseable; un JSON malformado puede responder 422 antes de las dependencias) y la evidencia de rebuild/humo de 8080 se corrigió con la imagen real y los tres roles. |

### Enmienda post-cierre (03/Dic/2026): lectura de tickets — Bodeguero por sede, Solicitante por departamento

> **Qué enmienda.** La Feature 007 sigue cerrada y verificada en su alcance original. Esta
> enmienda aditiva lleva al **servidor** dos reglas de **lectura**: (a) para el rol exacto
> **`Bodeguero`**, `GET /api/v1/tickets/`, `GET /api/v1/tickets/{ticket_id}`,
> `GET /api/v1/tickets/{ticket_id}/historial` y `POST /api/v1/tickets/{ticket_id}/rechazo`
> quedan acotados a la sede de su identidad (`usuario.sede_id`); y (b) para el
> **Solicitante**, `GET /api/v1/tickets/`, `GET /api/v1/tickets/{ticket_id}`,
> `GET /api/v1/tickets/{ticket_id}/historial` y `GET /api/v1/tickets/catalogos` pasan de
> «solo sus tickets» a los pedidos y usuarios de su **departamento**, mientras
> `PUT /tickets/{id}`, `POST /tickets/{id}/anulacion` y
> `POST /tickets/{id}/confirmacion-entrega` siguen reservados al **dueño**. No cambia la
> matriz (**77** operaciones), el número de operaciones de `/openapi.json` (**79**), los DTO,
> el DDL, la semilla, la versión ni la autenticación; solo cambian el alcance en los
> servicios, las descripciones de las operaciones afectadas y las pruebas. **Aprobada el
> 03/Dic/2026; implementada y recorrida; pendiente del veredicto de `@reviewer`.**

#### Problema

El Bodeguero es el único rol operativo que ya trabaja por sede: la 013 acota el retiro a la
sede del pedido y responde 409/404 según corresponda; la 016 cuenta el badge de acciones solo
sobre su sede; la 018 aplica fail-closed al Bodeguero sin sede en inventario. La lectura y el
rechazo de pedidos, en cambio, siguen acotados solo por institución. En una institución con
dos sedes, el Bodeguero de Maipú recibe por `GET /tickets/` los **10** pedidos de `INST-001`
de la base vigente —los **8** de la semilla canónica—, no solo los de su sede; puede abrir
por API o por URL directa el detalle y el historial de un pedido de Providencia; y puede
rechazar un pedido de esa sede si está en `EnRevision`.

El filtro de la enmienda §9 de la 004 solo oculta tarjetas en el cliente. No es una frontera
de seguridad y su propio D-18 registró el residual como aceptado: «la API sigue devolviendo
al Bodeguero los tickets de su institución; cerrarlo sería una feature de autorización
aparte». La contradicción es visible: el tablero del Bodeguero de Maipú muestra **4 de 8** en
la semilla —**6 de 10** en la base vigente—; el retiro de un pedido de Providencia responde
404 y el badge no cuenta los `EnCurso` de esa sede (#5 y #6); pero la API y la URL directa
del detalle sí entregan el pedido (#2, por ejemplo) y el rechazo de un `EnRevision` ajeno sí
muta. No falta información ni un parámetro: la identidad ya resuelve `usuario.sede_id` y
`/auth/me` publica la sede.

En el mismo flujo, el Solicitante vive la limitación inversa: `GET /tickets/`, el detalle y
el historial solo le devuelven sus propios pedidos, y
`GET /tickets/catalogos.solicitantes` solo contiene su identidad. En una institución con
departamentos, su tablero no le permite coordinar los pedidos de su propio departamento ni
ver quién emitió cada uno. Si el listado se ampliara sin tocar el catálogo, el tablero caería
en «Usuario #id» para los pedidos de colegas. La escritura ya está bien separada: el detalle
calcula `esDueno` y oculta editar, anular y confirmar cuando el autor no es el usuario de la
sesión; la API responde 404 a las escrituras de un ticket ajeno. Lo que falta es la lectura
por departamento y el catálogo de nombres, sin tocar la autoría.

#### Objetivo

Que el **Bodeguero** solo pueda listar, ver el detalle, ver el historial y rechazar pedidos de
**su sede** (`usuario.sede_id`), con la misma frontera que ya usan el retiro (013), el badge
(016) y el inventario (018); que el Bodeguero sin sede quede fail-closed en esas cuatro
superficies; y que el filtro de presentación de la 004 se mantenga como defensa en
profundidad.

Que el **Solicitante** pueda listar, ver el detalle y ver el historial de todos los pedidos
cuyo autor pertenece a su **departamento** —incluidos los de colegas y los de otros roles del
mismo departamento—, con el catálogo `solicitantes` acotado a ese departamento para resolver
los nombres; que **editar, anular y confirmar entrega** sigan siendo exclusivos del **dueño**;
y que el badge de la 016 siga contando solo sus confirmaciones pendientes. La pertenencia se
toma del departamento **actual del autor** (`Usuario.departamento_id`), sin instantánea ni
DDL: si el autor cambia de departamento, sus pedidos se leen desde el nuevo. Un Solicitante
sin departamento responde **403** en toda operación de tickets (D-31), sin cambiar la regla
de escritura del dueño cuando sí tiene departamento. Administrador y Superadmin conservan su
alcance. Sin cambios estructurales de contrato, DDL, matriz, OpenAPI, DTO ni modelo.

#### Qué cambia

- `_acotar_consulta_tickets` añade, **solo para `Bodeguero`**,
  `Ticket.sede_id == identidad.usuario.sede_id`. Afecta a `GET /tickets/` y al contador
  `GET /tickets/acciones-pendientes`, que comparte el helper. Sin sede y con institución
  resoluble, el conjunto es vacío: no se traduce a `IS NULL` ni cae a la institución; sin
  institución, responde **403** (D-4).
- `_verificar_alcance_de_ticket` añade, **solo para `Bodeguero`**, la comprobación de sede
  sobre el ticket concreto: otra sede → **404** idéntico al inexistente; en detalle,
  historial y rechazo, `sede_id` nulo también es **404**; en el retiro, la ausencia de sede
  del ticket conserva el **409** de la 013 y solo la sede distinta es **404**.
- Se actualizan las descripciones OpenAPI de las operaciones afectadas: `GET /tickets/`,
  `GET /tickets/{id}`, `GET /tickets/{id}/historial` y `POST /tickets/{id}/rechazo` pasan de
  «Administrador y Bodeguero, los de su institución» a decir que el Bodeguero ve y rechaza
  solo los de su sede; el Administrador conserva su institución. En las mismas tres lecturas,
  el Solicitante pasa de «solo sus tickets» a «los de su departamento»; `GET /tickets/catalogos`
  pasa de «solicitantes solo su identidad» a «solicitantes de su departamento»; y
  `GET /tickets/acciones-pendientes` aclara que el Solicitante sigue contando solo lo suyo.
- `_acotar_consulta_tickets` añade, para el **Solicitante**, el join al autor y el filtro
  `Usuario.departamento_id == identidad.usuario.departamento_id`. Afecta al listado y a la
  consulta del badge. Sin departamento, la guardia interna evita `IS NULL`, pero la operación
  responde **403** antes (D-31) y nunca `200 []`.
- `_verificar_alcance_de_ticket` distingue **lectura** de **escritura** para el Solicitante:
  en lectura (detalle e historial) comprueba el departamento actual del autor; en escritura
  (editar, anular y confirmar entrega) conserva la comprobación de propiedad
  (`ticket.usuario_id`). El modo es explícito y por defecto **escritura**; solo detalle e
  historial pasan lectura. Un ticket de un colega del mismo departamento responde **200** en
  lectura y **404** en escritura. Sin departamento, responde **403** antes de la propiedad,
  el estado o la mutación. El retiro del Bodeguero no usa este modo: conserva su comprobación
  de sede antes del helper para no convertir el **409** del ticket sin sede en 404.
  Bodeguero y Administrador conservan sus comprobaciones.
- `_acotar_consulta_solicitantes` añade, para el **Solicitante**, el filtro por
  `Usuario.departamento_id` de su identidad; el catálogo devuelve todos los usuarios del
  departamento (cualquier rol), no solo los de rol Solicitante. Sin departamento, la guardia
  interna evita `IS NULL`; el endpoint responde **403** antes (D-31) y nunca `200` con
  `solicitantes: []`. Administrador y Bodeguero conservan el catálogo institucional.
- Se actualizan los docstrings de `_acotar_consulta_tickets`,
  `_verificar_alcance_de_ticket`, `listar_tickets`, `contar_acciones_pendientes` y
  `obtener_ticket_detalle`, que aún describen «Solicitante solo sus tickets» y «Bodeguero su
  institución», para reflejar el alcance nuevo.
- Se añaden las pruebas de integración y regresión, y una nota aditiva en la §9.9 de la 004.

#### Qué no cambia

- La matriz de D-3: **77** operaciones, los mismos roles y las mismas rutas.
  `/openapi.json` sigue con **79** operaciones, sin parámetros, DTO, campos ni códigos nuevos.
  Las cifras **75/77** de AC-29 (26/Nov/2026) son históricas; el baseline vigente es **77/79**
  por la 016 y esta enmienda no lo altera.
- El retiro (`POST /tickets/{id}/retiro`) conserva la 013: **409** si el Bodeguero no tiene
  sede (antes de mirar el ticket), **409** si el ticket no tiene sede y **404** si es de otra
  sede.
- Aprobación, `PATCH /estado`, confirmación de entrega, edición y anulación no admiten
  Bodeguero en la matriz; la rama de sede es inerte en ellas y no cambia sus respuestas.
- Administrador: sigue viendo todos los tickets de su institución, incluidas todas las sedes
  y los `sede_id` nulos. Solicitante: amplía solo la **lectura** a su departamento; la
  escritura sigue siendo del dueño y el alta sigue autoatribuida a su identidad. Superadmin:
  403 en lectura de negocio (017).
- La escritura del Solicitante: `PUT /tickets/{id}`, `POST /tickets/{id}/anulacion` y
  `POST /tickets/{id}/confirmacion-entrega` conservan la propiedad como frontera; un ticket
  de un colega responde 404 sin mutar. No se cambia la autoría del alta.
- El detalle ya calcula `esDueno` y oculta editar, anular y confirmar cuando el Solicitante no
  es el autor (`ticket-detalle.component.ts`); no hay cambio de producción en el frontend.
- El catálogo de solicitantes para Administrador y Bodeguero, el KPI de pedidos activos del
  dashboard, la campana/notificaciones, Compras/Inventario y la audiencia del hub SSE de la
  028 (la lectura de departamento no amplía los frames ni las notificaciones).
- El frontend de producción: el filtro de la 004 §9 se conserva como defensa en profundidad y
  sigue siendo **solo del Bodeguero**. No hay componentes, rutas, guards, plantillas ni
  estilos nuevos.
- DDL, `database/01_esquema.sql`, `02_datos_semilla.sql`, token `016.1`, conteos 26/23 y 22
  entidades de dominio. `Ticket` no gana `departamento_id` ni instantánea de departamento.

#### Por qué una enmienda

Es un ajuste de alcance de datos sobre operaciones que ya existen, no una operación nueva. La
matriz describe operación × rol, no el ámbito de los datos; el ámbito ya vive en los servicios
(007 D-4) y la sede del Bodeguero y el departamento del Solicitante son predicados de lectura,
no columnas nuevas. Registrarlo como feature
independiente duplicaría la fuente de verdad y sugeriría un alcance que no existe —no hay
DDL, capacidad, rol ni endpoint nuevos—. La lectura por departamento del Solicitante es la
misma clase de ajuste: reutiliza el join al autor y el catálogo existente, no crea una
operación ni cambia la autoría. La 004 ya había registrado el residual del Bodeguero en su
D-18; la 007 es el lugar donde vive la autorización y donde se anotan ambos cierres.

#### Decisiones de la enmienda

##### D-19 — El alcance de sede se aplica en los dos helpers centrales, con el rol exacto `Bodeguero`

`_acotar_consulta_tickets` resuelve el conjunto (lista y contador de acciones) y
`_verificar_alcance_de_ticket` resuelve el acceso a un ticket concreto (detalle, historial,
rechazo y retiro). No se añade un `if` por endpoint ni se confía en que la vista oculte.
El helper recibe un **modo explícito**; para el Solicitante el valor por defecto es
**escritura** (propiedad) y solo detalle e historial pasan modo lectura. Una llamada nueva no
amplía la lectura por accidente; Bodeguero y Administrador conservan sus comprobaciones.
`Admin` no es alias: solo el literal `Bodeguero` activa la rama; un rol ausente o desconocido
no obtiene alcance.

**Por qué:** una sola definición evita que una de las cuatro superficies quede fuera; el
helper ya es el punto donde viven la institución y la propiedad. La regla se cumple en el
servidor incluso si un cliente llama la API sin Angular.

**Descartada:** filtros por endpoint —cuatro copias y una vía fácil de olvidar—; filtrar solo
el listado —deja detalle, historial y rechazo abiertos—.

##### D-20 — La sede operativa es `usuario.sede_id`, y su ausencia es fail-closed

Para el Bodeguero, la sede sale de `identidad.usuario.sede_id`, no de
`departamento.sede_id` ni de `sede_del_alcance_por_rol` (helper de `inventario_service` que
responde 409). Un Bodeguero sin sede no se interpreta como «sin filtro» ni como «sede
nula»: la lista queda vacía y el acceso a un ticket concreto en detalle, historial y rechazo
responde **404** (el retiro conserva su **409** de la 013). La implementación **no** puede
traducir el filtro a `Ticket.sede_id IS NULL` ni aceptar `None == None` como coincidencia; un
ticket con `sede_id` nulo no es de la sede de nadie.

**Por qué:** 013, 016 y 018 ya usan `usuario.sede_id`; el departamento del Bodeguero puede no
coincidir o no existir y crearía una segunda verdad. `== None` en SQLAlchemy y
`None == None` en Python son las dos trampas que convertirían el fail-closed en fuga: la
primera devolvería los tickets sin sede y la segunda aceptaría un ticket nulo para un
Bodeguero sin sede.

**Descartada:** `departamento.sede_id` —inconsistente con 013/016/018—; fallback a la
institución —devuelve pedidos ajenos—; 403/409 en la lista —rompe el estado de presentación
de la 004 y convierte un rol válido en error—.

##### D-21 — La lista del Bodeguero es solo su sede; sin sede, `200 []`

`GET /tickets/` devuelve al Bodeguero únicamente los tickets de su institución cuyo `sede_id`
—la instantánea del pedido desde la 011— coincide con `usuario.sede_id`; excluye otras sedes y
`sede_id` nulo. Sin sede, la respuesta
es `200 []`, no 403/409, sin fallback y sin `sede_id IS NULL`. El filtro `estado_id` y el
orden no amplían el alcance. La nota/aviso de la 004 §9 sigue siendo la presentación de ese
estado.

**Por qué:** una lista no puede expresar un 404 por fila; el 403 negaría un rol permitido y
el 409 impediría distinguir «sin pedidos» de «sin sede». La 004 ya definió el vacío con aviso
y la 018 usa fail-closed sin ámbito sustituto.

**Descartada:** devolver 403/409 —degrada la vista y contradice la presentación aprobada—;
devolver los nulos —viola AC-34 de la 004—; fallback institucional —fuga—.

##### D-22 — Detalle, historial y rechazo: 404 de ocultamiento; el retiro conserva 409/404

Para el Bodeguero, un ticket de otra sede, uno con `sede_id` nulo o uno inexistente responde
**404** idéntico en `GET /tickets/{id}`, `GET /tickets/{id}/historial` y
`POST /tickets/{id}/rechazo`; el rechazo no escribe estado, historial, notificación ni stock.
El 404 de sede precede a las validaciones de estado y motivo: un ticket `EnCurso` de otra
sede también responde 404, no 409. El retiro no cambia: sin sede del actor → **409** antes de
mirar el ticket; ticket sin sede → **409**; ticket de otra sede → **404** (013
D-30/AC-55/AC-56). El helper **no** equipara «ticket sin sede» con «ticket de otra sede» en el
retiro: la 013 fijó 409 para el primero y 404 para el segundo, y esa distinción se conserva;
en detalle, historial y rechazo ambos casos son 404. El retiro **no** usa el modo
lectura/escritura del Solicitante: usa su propia comprobación de sede antes de invocar el
helper, o una variante que preserve ese orden, para que la rama de sede nueva no convierta en
404 el ticket sin sede antes del 409 de la 013. La regresión son los cuatro casos de
`test_retiro_sede_013.py`.

**Por qué:** D-5 de la 007 fija el 404 para no revelar existencia; una mutación no autorizada
no debe dejar rastro. El retiro ya tiene su propia semántica y no se reescribe.

**Descartada:** 403 —revela que el ticket existe y rompe el criterio de ocultación—; 409 para
otra sede —revela existencia y confunde con una precondición—; comprobar sede después del
estado —un ticket ajeno en `EnCurso` revelaría su existencia con 409—.

##### D-23 — Administrador y Superadmin conservan su alcance

Administrador: todos los tickets de su institución, incluidas todas las sedes y los
`sede_id` nulos; su detalle e historial siguen 200 dentro de la institución y 404 fuera.
Superadmin: conserva el 403 de las lecturas de negocio (017) y no gana alcance. El Solicitante
se rige por D-26…D-31: lectura de su departamento y escritura del dueño. El catálogo de
solicitantes sigue institucional para el Bodeguero: es consulta, no pedido; el KPI de pedidos
activos del dashboard sigue institucional por diseño y la campana no cambia.

**Por qué:** el recorte por sede no se extiende a otros roles; el Administrador necesita la
vista institucional y el Solicitante tiene su propia regla de lectura. Acotar el catálogo del
Bodeguero o el dashboard excede el pedido y cambiaría contratos no implicados.

**Descartada:** recortar al Administrador por sede —le impediría gestionar su institución—;
acotar el catálogo del Bodeguero —consulta, no pedido—.

##### D-24 — Sin cambios estructurales de contrato, matriz, DDL ni frontend en el alcance del Bodeguero

La matriz sigue con **77** operaciones y `/openapi.json` con **79**; no se agregan rutas,
roles, capacidades, parámetros, DTO, campos, códigos de respuesta ni operaciones. En el
contrato, solo cambian las descripciones de las operaciones afectadas por el alcance del
Bodeguero para decir «Bodeguero, los de su sede»; la parte del Solicitante se detalla en
D-30. No se acepta `sede_id` ni `institucion_id` desde el cliente: la sede sale de la
identidad. El
frontend de producción no cambia; el filtro de la 004 §9 se conserva como defensa en
profundidad. DDL, semilla, token `016.1` y modelo quedan intactos.

**Por qué:** la matriz describe operación y rol, no el ámbito de los datos; el ámbito ya se
resuelve en los servicios (007 D-4) y un parámetro de sede permitiría al cliente elegir el
alcance (008/010 lo prohíben). Retirar el filtro de la 004 eliminaría una defensa ya probada y
reabriría esa enmienda.

**Descartada:** agregar `?sede_id` —contrato y autorización nuevos—; mover el filtro de la
004 al servidor y borrar el del cliente —pierde defensa en profundidad y reabre la 004—.

##### D-25 — La enmienda cierra el residual de la 004 §9 D-18, sin reabrir la 004

El D-18 de la 004 aceptó que la API siguiera devolviendo al Bodeguero los pedidos de su
institución y remitió el cierre a una «feature de autorización aparte». Este es ese cierre,
registrado donde vive la autorización (007) y no como una feature nueva: no hay operación,
rol, capacidad ni DDL nuevos. La 004 conserva su §9 y su filtro de presentación; solo se
añade una nota aditiva en §9.9 que registra el cierre del residual. La 013 (retiro), la 016
(badge) y la 018 (fail-closed) quedan como precedentes citados, sin reescribirse.

**Por qué:** una feature nueva sin operaciones ni esquema duplicaría la fuente de verdad y
sugeriría un alcance que no existe; el SDD conserva la historia de la 004 y anota la
superación.

**Descartada:** reescribir D-18 o el cierre de la 004 —borraría la trazabilidad—; abrir una
feature 030 —artefacto innecesario para un ajuste de alcance—.

##### D-26 — El Solicitante lee por el departamento actual del autor, no por una instantánea

Para el Solicitante, `GET /tickets/`, `GET /tickets/{id}` y
`GET /tickets/{id}/historial` se acotan al **departamento actual del autor** del pedido
(`Usuario.departamento_id`, con join a `Usuario`), no al `usuario_id` del actor. `Ticket` no
tiene `departamento_id` y no se le añade: no hay columna, instantánea ni backfill. Si el autor
cambia de departamento, sus pedidos pasan a leerse desde el departamento nuevo; la
instantánea exigiría un cambio de modelo y queda fuera de alcance. La institución/tenant sigue
siendo la frontera externa: el join se ejecuta en la sesión del tenant y un pedido de otra
institución no entra. Si el **autor** del ticket no resuelve departamento, el ticket no entra
en el conjunto y el detalle/historial responde 404; si el **actor** no resuelve departamento,
la operación conserva el **403** de D-4 en toda operación de tickets (D-31). En ningún caso se
usa `IS NULL` como coincidencia.

**Por qué:** el tablero del Solicitante coordina el trabajo de su departamento; el autor es la
única fuente de pertenencia departamental en el modelo actual. Filtrar por `usuario_id` deja
la lectura en «solo los míos» y no resuelve el problema.

**Descartada:** añadir `ticket.departamento_id` o una instantánea al alta —DDL, backfill y
regla de negocio nuevos—; filtrar por la sede del departamento —la sede no identifica al
departamento y el Solicitante puede no tener `usuario.sede_id`—.

##### D-27 — La escritura del Solicitante sigue siendo del dueño

`PUT /tickets/{id}`, `POST /tickets/{id}/anulacion` y
`POST /tickets/{id}/confirmacion-entrega` conservan la comprobación
`ticket.usuario_id == identidad.usuario.usuario_id`: un ticket de un colega del mismo
departamento responde **404** idéntico al inexistente, sin mutar estado, `fecha_cierre`,
historial, notificaciones, stock ni eventos. La ampliación de lectura no concede escritura.
El helper central debe distinguir **modo lectura** (departamento) de **modo escritura**
(dueño); no se añade un `if` por endpoint. Sin departamento, la escritura responde **403** de
D-4 antes de la propiedad o el estado y no muta (D-31). La confirmación de entrega conserva
además su comprobación explícita de propiedad, que ya existe. Bodeguero y Administrador
conservan sus comprobaciones (sede e institución).

**Por qué:** la petición separa explícitamente lectura y escritura; la autoría es un hecho y
no se delega. D-5 de la 007 fija el 404 de ocultamiento. El detalle ya oculta las acciones al
no-dueño, pero la frontera real es la API.

**Descartada:** permitir escritura a todo el departamento —cambiaría la autoría y exigiría
reglas nuevas—; responder 403 en lugar de 404 —revelaría que el ticket existe y rompería el
criterio de ocultación—; duplicar la comprobación en cada endpoint —cuatro copias que pueden
divergir—.

##### D-28 — El catálogo `solicitantes` del Solicitante se acota a su departamento

`GET /tickets/catalogos.solicitantes` devuelve al Solicitante los **usuarios de su
departamento** —identificador, nombre, apellido, correo y nombre del departamento—, no solo
su identidad. Incluye a **todos** los usuarios del departamento, cualquiera sea su rol,
porque un pedido del departamento puede estar autorizado por un Bodeguero o Administrador
(por ejemplo, el ticket #8 de la semilla, autor usuario 6). Sin departamento, el catálogo
conserva el **403** de 007 D-4 y no se habilita; no se devuelve una lista vacía ni se cambia
el contrato. La lista conserva el nombre `solicitantes` y el DTO `SolicitanteRespuesta`; solo
cambia su contenido. El DTO conserva `correo`: el Solicitante ve el correo de los usuarios de
su departamento, una exposición intra-departamento necesaria para el mismo contrato y sin
campo nuevo. El vacío de `_acotar_consulta_solicitantes` es una guardia interna para no
construir un `IS NULL`; el endpoint responde 403 antes de exponerlo. Para Administrador y
Bodeguero el catálogo conserva su alcance institucional.

**Por qué:** el tablero resuelve el nombre del autor con `catalogos.solicitantes`; si el
catálogo solo trae al Solicitante, los pedidos de colegas se pintan como «Usuario #id». El
catálogo es un dato de **lectura**: no selecciona autor ni concede capacidad de alta; el alta
sigue autoatribuida.

**Descartada:** añadir `autor_nombre` a `TicketRespuesta` —cambio de contrato para resolver
una presentación—; incluir solo usuarios de rol Solicitante —dejaría fuera a los autores de
otros roles del departamento—; dejar el catálogo como está —«Usuario #id» en el tablero—.

##### D-29 — El badge de la 016 sigue contando solo al dueño

`GET /tickets/acciones-pendientes` conserva para el Solicitante el conteo de **sus** pedidos
`Cerrado` sin confirmar (`accion_pendiente == confirmar_entrega`). Los pedidos de colegas del
mismo departamento que ahora aparecen en la lectura **no cuentan**: la matriz pura de
`_calcular_accion_pendiente` sigue comprobando `ticket.usuario_id`. Administrador y Bodeguero
conservan sus conteos. El prefiltro SQL de lectura puede devolver pedidos de departamento; el
conteo final no cambia. La descripción de la operación se aclara, sin operación ni parámetro
nuevos.

**Por qué:** el badge es una acción personal, no una carga de trabajo del departamento; contar
confirmaciones ajenas ofrecería una acción que el Solicitante no puede ejecutar. La 016 AC-27
fija que el contador es del dueño.

**Descartada:** contar todo el departamento —invitaría a confirmar pedidos ajenos—; quitar el
badge al Solicitante —perdería su acción legítima—.

##### D-30 — Sin cambios de contrato, DDL, matriz ni frontend en la lectura del Solicitante

Para la lectura del Solicitante, la matriz sigue con **77** operaciones y `/openapi.json`
con **79**; no se agregan rutas, roles, capacidades, parámetros, DTO, campos, códigos de
respuesta ni operaciones. Solo cambian las descripciones de las operaciones afectadas y se
aclara la del badge. DDL, semilla, token
`016.1`, tablas, entidades y modelo quedan intactos. El frontend de producción no cambia: el
tablero no agrega un filtro de departamento (el servidor ya acota la lectura), el detalle ya
oculta las acciones de no-dueño y no hay componentes, rutas, guards, plantillas ni estilos
nuevos. El filtro de la 004 §9 se conserva como defensa en profundidad y sigue siendo **solo
del Bodeguero**. El hub SSE de la 028 y la campana no amplían su audiencia: `pedidos` sigue
llegando al dueño y a Administrador/Bodeguero; la lectura de departamento no crea frames ni
notificaciones nuevas.

**Por qué:** el alcance de lectura se resuelve en los servicios, no en el cliente; un
parámetro `departamento_id` o `sede_id` permitiría al cliente elegir el ámbito. El detalle ya
es correcto para no-dueño y el tablero ya muestra lo que la API devuelve. Cambiar la audiencia
del SSE o la campana excede la lectura y abriría otra feature.

**Descartada:** agregar `?departamento_id` —contrato y autorización nuevos—; filtrar en el
tablero del Solicitante —duplicaría la regla y ocultaría datos ya acotados—; cambiar el SSE o
la campana para todo el departamento —fuera de alcance—.

##### D-31 — Solicitante sin departamento: 403 en toda operación de tickets

Si la identidad del Solicitante no resuelve departamento —estado defensivo, porque la 012
exige departamento al alta y el modelo lo declara `NOT NULL`—, **toda operación de tickets
responde 403** de 007 D-4: lista, badge, catálogo, detalle, historial y escrituras. La
institución no se resuelve (`usuario → departamento → institución`) y el 403 precede a
cualquier comprobación de propiedad, estado o motivo y a cualquier mutación, de modo que no
queda un commit seguido de 403. El 403 aplica a **tickets existentes**: el código carga el
ticket y conserva el **404 de un id inexistente** antes de invocar el helper; no se reordena
la carga ni se exige 403 para un id que no existe. No hay `200 []`, `{total: 0}`, 404 de
ticket existente ni `solicitantes: []` para ese rol. El vacío de
`_acotar_consulta_solicitantes` es solo una guardia interna para no construir un `IS NULL`;
nunca es una respuesta 200. El frontend muestra el **error de carga del tablero (catálogo
incluido)**, no un tablero vacío.

**Por qué:** D-4 ya fija el 403 cuando la institución de un rol limitado no se resuelve; el
Solicitante sin departamento no puede resolverla, y el catálogo es una lectura institucional
completa (productos, estados y prioridades, no solo `solicitantes`). Prometer un 200 vacío o
un 404 por operación contradiría el orden real del código (`_institucion_para_acciones` antes
del helper) y dejaría escrituras que podrían alcanzar el `commit` antes de un 403.

**Descartada:** `200 []`/`{total: 0}` en lectura —falsearía la disponibilidad y no es lo que
resuelve la institución—; 404 en detalle/historial —ocultaría que el problema es el 403 de
D-4—; permitir escrituras al dueño sin departamento —podría dejar un commit seguido de 403—;
200 con `solicitantes: []` en el catálogo —ocultaría que la institución no se resuelve y
cambiaría el contrato—.

#### Reglas del flujo de la enmienda

| Operación | Bodeguero con sede | Bodeguero sin sede |
|---|---|---|
| `GET /api/v1/tickets/` | **200** con solo los tickets de su institución y `sede_id == usuario.sede_id`; ni otras sedes ni `sede_id` nulo | **200 `[]`**; sin fallback ni error |
| `GET /api/v1/tickets/{id}` | **200** si es de su sede e institución; **404** idéntico si es de otra sede, nulo o inexistente | **404** |
| `GET /api/v1/tickets/{id}/historial` | **200** con sus transiciones si es de su sede; **404** idéntico en otro caso | **404** |
| `POST /api/v1/tickets/{id}/rechazo` | **200** si es de su sede y `EnRevision` con motivo válido; **404** sin mutar si es de otra sede o nula, cualquiera sea su estado | **404** sin mutar |
| `POST /api/v1/tickets/{id}/retiro` | Sin cambio 013: **404** si es de otra sede; **409** si el ticket no tiene sede | **409** antes de revelar el ticket |

La columna «sin sede» presupone **institución resoluble** en las filas de lectura y badge
(AC-35/AC-41). En el retiro, `registrar_retiro_ticket` llama primero a
`sede_del_alcance_por_rol` y responde **409** si el Bodeguero no tiene sede, antes de resolver
la institución; con sede, una institución no resoluble responde **403** al invocar el helper.
No se exige 403 en el retiro sin declarar ese orden.

**Reglas del Solicitante.**

| Operación | Solicitante con departamento | Solicitante sin departamento |
|---|---|---|
| `GET /api/v1/tickets/` | **200** con todos los tickets cuyo autor pertenece a su departamento, incluidos los de colegas y los de otros roles del mismo departamento; no otros departamentos ni otra institución | **403** de 007 D-4; sin datos |
| `GET /api/v1/tickets/{id}` | **200** si el autor es de su departamento; **404** si es de otro departamento, otra institución o inexistente | **403** de 007 D-4; sin datos |
| `GET /api/v1/tickets/{id}/historial` | **200** si el autor es de su departamento; **404** en otro caso | **403** de 007 D-4; sin datos |
| `PUT /api/v1/tickets/{id}` (editar) | **200** solo si es dueño y `EnRevision`; **404** si es de un colega; el resto de reglas de la 013 se conserva | **403** de 007 D-4 antes de mutar |
| `POST /api/v1/tickets/{id}/anulacion` | **200** solo si es dueño y el estado lo admite; **404** si es de un colega; el resto de reglas de la 013 se conserva | **403** de 007 D-4 antes de mutar |
| `POST /api/v1/tickets/{id}/confirmacion-entrega` | **200** solo si es dueño, `Cerrado` y sin confirmación previa; **404** si es de un colega | **403** de 007 D-4 antes de mutar |
| `GET /api/v1/tickets/catalogos` | `solicitantes` con todos los usuarios de su departamento | **403** de 007 D-4; sin contrato nuevo |
| `GET /api/v1/tickets/acciones-pendientes` | Cuenta solo sus `Cerrado` sin confirmar | **403** de 007 D-4; sin datos |

El rechazo (`POST /tickets/{id}/rechazo`) sigue reservado a Bodeguero y Administrador: el
Solicitante recibe **403** por matriz. Las escrituras del Solicitante no cambian de roles ni
de códigos: solo se separa la comprobación de lectura (departamento) de la de escritura
(dueño). El Administrador conserva todas sus operaciones y el Bodeguero, las suyas.

Las demás operaciones que usan `_verificar_alcance_de_ticket` no admiten Bodeguero en la
matriz: `PATCH /estado` y aprobación son del Administrador; confirmación de entrega, del
Solicitante dueño; edición y anulación, de Administrador/Solicitante. La rama de sede es
inerte allí y no cambia sus respuestas. `POST /retiro` es la única excepción que ya tenía su
propia comprobación y conserva su orden.

**Precedencia de respuestas.** 1) **401** sin sesión o con Bearer inválido. 2) **403** por
matriz, capacidad o institución no resoluble en cualquier operación de tickets del
Solicitante sin departamento, antes de mutar. 3) **404** de sede, de departamento o de ticket
inexistente en detalle, historial y escrituras del Solicitante. 4) **409** de estado, o de
sede del actor/ticket en el retiro, según el orden propio de la 013. 5) **200** de lectura o
mutación. El 404 de lectura o de propiedad no revela si el ticket existe. Para el Solicitante,
el rechazo y el `PATCH /estado` siguen en **403** por matriz. Para el Solicitante sin
departamento, el **403 de D-31 se aplica a un ticket existente**; un id inexistente conserva
el **404** de la carga previa y no se reordena esa comprobación.

#### Criterios de aceptación de la enmienda (AC-35–AC-53)

> **Registro de evidencia (03/Dic/2026).** Los diecinueve criterios quedan `[x]`. AC-35…AC-52 se
> acreditan con tests —salvo el recorrido de AC-43—, sobre backend `pytest` **2611 passed /
> 145 skipped / 0 failed** (E03D-6) y frontend `ng test` **951 SUCCESS / 0 failed** (E03D-7);
> AC-40 es una regresión de casos existentes; **AC-42 es una acreditación de contrato**
> (matriz **77** y `/openapi.json` **79**, con descripciones y DTO intactos) y **AC-53 es una
> acreditación manual** (semilla recreada, 4200 y 8080), igual que la parte de recorrido de
> AC-43. La evidencia del manual vive en
> [`evidencia/enmienda-lectura-tickets.md`](evidencia/enmienda-lectura-tickets.md). El
> **`@reviewer` emitió APROBADO el 04/Dic/2026**: 19/19 AC con evidencia, **17 plenamente
> acreditados** y **AC-40/AC-43 parciales aceptados, no bloqueantes**. AC-40 se acredita **por
> regresión** de casos existentes (no hay un caso que enumere el conjunto del Administrador con
> las dos sedes y el `sede_id` nulo) y AC-43 se acreditó con el **usuario 11 (departamento 6)**
> en lugar de `diego.munoz` (usuario 2, dep. 2), según registra la evidencia. La enmienda queda
> **cerrada**; la 007 conserva su cierre histórico.

- [x] **AC-35 — Lista del Bodeguero acotada a su sede.** DADO un Bodeguero con `usuario.sede_id`
  y una institución resoluble, CUANDO invoca `GET /api/v1/tickets/`, ENTONCES recibe **solo**
  los tickets de su institución cuyo `sede_id` coincide con el suyo; no recibe los de otra
  sede ni los de `sede_id` nulo, y `estado_id`/orden no amplían el conjunto. SI el Bodeguero
  no tiene sede, ENTONCES **200** con `[]`, sin `sede_id IS NULL`, sin fallback a la
  institución y sin 403/409 por ausencia de sede. SI su institución no se resuelve, conserva
  el **403** de 007 D-4.
  - *Evidencia (verificada 03/Dic/2026):* `test_tickets_alcance.py::test_bodeguero_lista_solo_los_tickets_de_su_sede_ac_35`, `::test_bodeguero_lista_excluye_tickets_con_sede_nula_ac_35`, `::test_bodeguero_lista_estado_no_amplia_el_alcance_ac_35`, `::test_bodeguero_sin_sede_lista_vacia_sin_fallback_ac_35_ac_39`; el 403 sin institución resoluble en `::test_bodeguero_institucion_no_resoluble_con_sede_403_ac_51`. Suite completa **2611 passed / 145 skipped / 0 failed**.
- [x] **AC-36 — Detalle con ocultamiento por sede.** DADO un Bodeguero con sede, CUANDO
  `GET /api/v1/tickets/{id}` apunta a un ticket de su sede e institución, ENTONCES **200**
  con el detalle; SI el ticket es de otra sede, tiene `sede_id` nulo o no existe, ENTONCES
  **404** idéntico, sin cabecera, items ni nombres. Un ticket de otra institución sigue
  **404** aunque su `sede_id` coincida.
  - *Evidencia:* `test_tickets_alcance.py::test_bodeguero_detalle_de_su_sede_200_ac_36`, `::test_bodeguero_detalle_de_otra_sede_404_ac_36` (404 idéntico al inexistente; también con `sede_id` nulo y con otra institución de la misma sede).
- [x] **AC-37 — Historial con ocultamiento por sede.** DADO un Bodeguero con sede, CUANDO
  `GET /api/v1/tickets/{id}/historial` apunta a un ticket de su sede e institución, ENTONCES
  **200** con sus transiciones (lista vacía si no tiene); SI el ticket es de otra sede, tiene
  `sede_id` nulo o no existe, ENTONCES **404** idéntico, sin revelar transiciones. Un ticket
  de otra institución sigue **404**.
  - *Evidencia:* `test_tickets_alcance.py::test_bodeguero_historial_de_su_sede_200_ac_37`, `::test_bodeguero_historial_de_otra_sede_404_ac_37` (404 idéntico, sin transiciones reveladas).
- [x] **AC-38 — Rechazo por sede, sin mutación.** DADO un Bodeguero con sede, CUANDO
  `POST /api/v1/tickets/{id}/rechazo` apunta a un ticket de otra sede o con `sede_id` nulo,
  ENTONCES **404** sin mutar: estado, `fecha_cierre`, historial, notificaciones, stock y
  eventos quedan idénticos, sin importar que el ticket esté en `EnRevision` o `EnCurso`.
  CUANDO el ticket es de su sede y está en `EnRevision` con motivo válido, ENTONCES **200**
  con `Anulado`, una fila de historial con actor y motivo, y el resto del comportamiento de
  la 013/016. SI el Bodeguero no tiene sede, ENTONCES **404** sin mutar.
  - *Evidencia:* `test_tickets_alcance.py::test_bodeguero_rechazo_de_su_sede_en_revision_200_ac_38`, `::test_bodeguero_rechazo_de_otra_sede_404_sin_mutar_ac_38` (otra sede, `EnCurso` de otra sede y `sede_id` nulo → 404 sin estado, historial ni avisos).
- [x] **AC-39 — Bodeguero sin sede: fail-closed completo.** DADO un Bodeguero sin
  `usuario.sede_id` y con institución resoluble, CUANDO lista → **200 `[]`**; detalle e
  historial → **404**; rechazo → **404** sin mutar; ENTONCES nunca coincide con un ticket de
  `sede_id` nulo ni con la institución completa. CUANDO retira, ENTONCES conserva la 013:
  **409** si el actor no tiene sede (antes de revelar el ticket) y **409** si el ticket no
  tiene sede; **404** si el ticket es de otra sede. La lista y el contador de acciones no
  convierten la ausencia de sede en `IS NULL`.
  - *Evidencia:* `test_tickets_alcance.py::test_bodeguero_sin_sede_detalle_historial_rechazo_404_ac_39`, `::test_bodeguero_sin_sede_retiro_conserva_409_y_otra_sede_404_ac_39` y `test_retiro_sede_013.py` (sus cinco casos verdes, incluido `::test_el_actor_sin_sede_responde_409_antes_que_el_ticket_ajeno_ac_39`); el contador sin sede en `test_acciones_pendientes_016.py::test_bodeguero_sin_sede_no_cuenta_con_institucion_resoluble_ac_41` y `::test_bodeguero_no_cuenta_un_ticket_sin_sede_ac_41`.
- [x] **AC-40 — Administrador y Superadmin conservan su alcance.** DADO el Administrador,
  ENTONCES su lista conserva todos los tickets de su institución —todas las sedes y los
  `sede_id` nulos— y su detalle/historial sigue **200** dentro de la institución y **404**
  fuera. DADO el Superadmin, ENTONCES conserva **403** en lista, detalle, historial y rechazo
  (017). La regresión del Bodeguero y del Solicitante frente a otras instituciones se
  acredita en AC-51; sus alcances se fijan en AC-35…AC-43 y AC-44…AC-53. Ningún rol gana o
  pierde operaciones.
  - *Evidencia (regresión):* `test_tickets_alcance.py::test_administrador_lista_solo_su_institucion` (incluye el ticket institucional y excluye `INST-002`), `::test_superadmin_recibe_403_en_listado_ac_15`, `::test_catalogo_administrador_solo_su_institucion` y `::test_catalogo_superadmin_recibe_403_ac_15`; el detalle del Administrador dentro de su institución se conserva en `test_ciclo_vida_autorizacion_013.py::test_administrador_y_bodeguero_leen_el_detalle_de_su_institucion_ac_19`. **Salvedad registrada:** no existe un caso que enumere el conjunto del Administrador con las dos sedes y el `sede_id` nulo; la inclusión se deduce de que el Administrador no recibe predicado de sede.
- [x] **AC-41 — Regresión del badge de la 016 (AC-27).** DADO un Bodeguero con sede, CUANDO
  invoca `GET /api/v1/tickets/acciones-pendientes`, ENTONCES sigue contando solo los
  `EnCurso` con stock de su sede y su institución con `kanban`; los de otra sede y los de
  `sede_id` nulo no cuentan; **sin sede y con institución resoluble** responde `{total: 0}`;
  **sin institución resoluble** responde **403** de 007 D-4. El Administrador (`EnRevision`)
  y el Solicitante dueño (`Cerrado` sin confirmar) conservan sus conteos. El prefiltro SQL de
  `_acotar_consulta_tickets` no cambia el número de consultas ni el resultado del AC-27 de la
  016.
  - *Evidencia:* `test_acciones_pendientes_016.py::test_bodeguero_sin_sede_no_cuenta_con_institucion_resoluble_ac_41`, `::test_bodeguero_no_cuenta_un_ticket_sin_sede_ac_41`, `::test_bodeguero_sin_institucion_403_ac_41` y `::test_bodeguero_no_cuenta_el_pedido_de_otra_sede`; `::test_solicitante_no_dueno_no_cuenta` conserva el badge del Solicitante.
- [x] **AC-42 — Contrato y documentación de la enmienda (ambos roles).** DADA la matriz y
  `/openapi.json`, ENTONCES siguen **77** y **79**, sin operaciones, parámetros, DTO, campos
  ni códigos nuevos; las descripciones de lista, detalle, historial, catálogo y rechazo
  reflejan el alcance de cada rol y `GET /tickets/` conserva solo `estado_id`;
  `TicketRespuesta` y `TicketDetalleRespuesta` no cambian; no se acepta `sede_id`,
  `departamento_id` ni `institucion_id` del cliente. DDL, semilla, token `016.1`, 26/23
  tablas, 22 entidades y `Ticket` sin `departamento_id` quedan intactos. La §9.9 de la 004
  registra el cierre del residual y la lectura de AC-33/§9.2/§9.5 sin reabrir la 004. El
  frontend de producción no cambia; las pruebas se acreditan en AC-52.
  - *Evidencia — acreditación de contrato (no manual):* `test_permisos.py::test_matriz_de_permisos_sin_cambio_77_ac_42` y `test_permisos_endpoints.py::test_openapi_descripciones_de_lectura_por_sede_y_departamento_ac_42`; `app.openapi()` y el `/openapi.json` en vivo (8000) dan 67 paths / **79** operaciones / **77** v1, sin delta, `GET /tickets/` solo con `estado_id` y `TicketCrear`/`TicketEditar` sin `sede_id`, `departamento_id` ni `institucion_id`. La nota de la 004 §9.9 se conserva sin reabrir la 004; `stack.md` §5 mantiene el 403 de ámbito no resoluble.
- [x] **AC-43 — Recorrido manual 4200/8080 con la semilla recreada.** DADA la aplicación con
  sesión real de Bodeguero de Maipú (usuario 12,
  `bodeguero.test+clerk_test@example.com`), Administrador y Solicitante, y la **semilla
  canónica recreada** (`down -v` + `up -d` o `reset-db`), ENTONCES se cumple lo siguiente:

| Escenario | Bodeguero Maipú | Administrador | Solicitante |
|---|---|---|---|
| Semilla canónica (8 tickets de `INST-001`) | lista **#1, #4, #7, #8**; no ve #2, #3, #5 ni #6; `/tickets/2` → **404**; `/tickets/1` → **200** | lista **#1…#8**; `/tickets/2` → **200** | `diego.munoz` (usuario 2, dep. 2): lista **#1, #4**; `/tickets/1` → **200**; `/tickets/2` → **404** |

La vista del Bodeguero conserva la nota de la 004 §9 y no aparece un selector de sede. El
8080 sirve el build vigente de la 004; como esta enmienda no toca frontend de producción, no
se reconstruye la imagen y el humo es de API/vista por la URL directa del detalle. El
03/Dic/2026 la base de desarrollo se **recreó con la semilla canónica** (`down -v` + `up -d`):
`INST-001` tiene **8** tickets (ids 1–8) y ya no existen #9/#10; el snapshot previo de
10 tickets no se usó para acreditar.
  - *Evidencia — acreditación manual (03/Dic/2026):* base **recreada** (`down -v` + `up -d`; `INST-001` con **8** tickets) y recorrido en **4200 y 8080**, sin capturas (observación textual y de red). Bodeguero Maipú (usuario 12): **#1/#4/#7/#8**, nota «Solo se muestran los pedidos de tu sede: Sede Maipu», `/tickets/2` **404** y `/tickets/1` **200**. Administrador: **#1…#8**, `/tickets/2` **200** y sin nota. **Desviación registrada:** la fila del Solicitante del guion (`diego.munoz`, usuario 2, dep. 2) no se ejecutó literalmente; el rol se recorrió con el usuario 11 (dep. 6) del guion de AC-53. Evidencia: [`evidencia/enmienda-lectura-tickets.md`](evidencia/enmienda-lectura-tickets.md) §5, §6 y §7.

- [x] **AC-44 — Lista del Solicitante por departamento.** DADO un Solicitante con departamento,
  CUANDO invoca `GET /api/v1/tickets/`, ENTONCES recibe **todos** los tickets cuyo autor
  pertenece **actualmente** a su departamento, incluidos los de colegas y los de otros roles
  del mismo departamento; no recibe los de otros departamentos ni de otra institución;
  `estado_id` y orden no amplían el conjunto. No es «solo los suyos». SI no tiene
  departamento, ENTONCES **403** de 007 D-4 (D-31), no `200 []` ni una lista vacía.
  - *Evidencia:* `test_tickets_alcance.py::test_solicitante_lista_todos_los_tickets_de_su_departamento_ac_44` (conjunto exacto del departamento, con colegas y el Administrador del departamento) y `::test_solicitante_lista_excluye_otros_departamentos_e_instituciones_ac_44`; el 403 sin departamento en `::test_solicitante_sin_departamento_403_en_lectura_ac_50`.
- [x] **AC-45 — Detalle del Solicitante por departamento.** DADO un Solicitante con departamento,
  CUANDO `GET /api/v1/tickets/{id}` apunta a un ticket cuyo autor es de su departamento,
  ENTONCES **200** con el detalle; SI el autor es de otro departamento, el ticket es de otra
  institución o no existe, ENTONCES **404** idéntico, sin cabecera, items ni nombres. La
  lectura no concede escritura (AC-47).
  - *Evidencia:* `test_tickets_alcance.py::test_solicitante_detalle_de_su_departamento_200_ac_45` y `::test_solicitante_detalle_de_otro_departamento_404_ac_45` (404 idéntico al inexistente).
- [x] **AC-46 — Historial del Solicitante por departamento.** DADO un Solicitante con
  departamento, CUANDO `GET /api/v1/tickets/{id}/historial` apunta a un ticket cuyo autor es
  de su departamento, ENTONCES **200** con sus transiciones (lista vacía si no tiene); SI el
  autor es de otro departamento, el ticket es de otra institución o no existe, ENTONCES
  **404** idéntico, sin revelar transiciones.
  - *Evidencia:* `test_tickets_alcance.py::test_solicitante_historial_de_su_departamento_200_ac_46` y `::test_solicitante_historial_de_otro_departamento_404_ac_46` (404 idéntico, sin transiciones reveladas).
- [x] **AC-47 — Escrituras del Solicitante solo del dueño.** DADO un Solicitante con
  departamento, CUANDO `PUT /api/v1/tickets/{id}`,
  `POST /api/v1/tickets/{id}/anulacion` o
  `POST /api/v1/tickets/{id}/confirmacion-entrega` apuntan a un ticket de un colega del
  mismo departamento, ENTONCES **404** idéntico al inexistente y sin mutar: estado,
  `fecha_cierre`, historial, notificaciones, stock y eventos quedan idénticos. CUANDO el
  ticket es suyo, las mismas operaciones conservan su comportamiento y códigos actuales
  (200/404/409/422 según estado y payload). La propiedad precede a las validaciones de estado
  y motivo. SI no tiene departamento, ENTONCES **403** de 007 D-4 antes de cualquier
  comprobación de propiedad o mutación (D-31), no 404 ni una escritura parcial.
  - *Evidencia:* `test_tickets_alcance.py::test_solicitante_no_edita_anula_ni_confirma_ticket_de_colega_404_sin_mutar_ac_47` y `::test_solicitante_conserva_escrituras_de_su_ticket_ac_47`; los casos de no-dueño de `test_ciclo_vida_edicion_013.py`, `test_ciclo_vida_confirmacion_013.py` y `test_flujo_aprobacion_entrega_013.py` siguen en 404.
- [x] **AC-48 — Catálogo `solicitantes` del Solicitante por departamento.** DADO un Solicitante
  con departamento, CUANDO invoca `GET /api/v1/tickets/catalogos`, ENTONCES `solicitantes`
  incluye a **todos** los usuarios de su departamento (identificador, nombre, apellido,
  correo y nombre del departamento), no solo su identidad y no solo el rol Solicitante; no
  incluye otros departamentos. El tablero resuelve el nombre del autor de un ticket de un
  colega y no cae en `Usuario #id`. SI no tiene departamento, ENTONCES el catálogo conserva
  el **403** de 007 D-4 (D-31); no se promete una lista vacía.
  - *Evidencia:* `test_tickets_alcance.py::test_catalogo_solicitante_incluye_su_departamento_ac_48` y `::test_catalogo_solicitante_excluye_otros_departamentos_ac_48`; `test_modal_ticket.py::test_catalogo_solicitante_incluye_su_departamento_ac_48` y `test_tickets_institucional.py::test_catalogo_solicitante_incluye_su_departamento_ac_48`; `test_modal_ticket.py::test_catalogos_responde_200_con_las_cuatro_listas` conserva el contrato y `test_tickets_alcance.py::test_solicitante_sin_departamento_403_en_lectura_ac_50` cubre el 403 del catálogo.
- [x] **AC-49 — Badge del Solicitante solo del dueño (016 AC-27).** DADO un Solicitante con
  departamento, CUANDO invoca `GET /api/v1/tickets/acciones-pendientes`, ENTONCES sigue
  contando solo **sus** `Cerrado` sin confirmar; los de colegas del mismo departamento no
  cuentan; sin departamento responde **403** de 007 D-4, no `{total: 0}`. El Administrador y
  el Bodeguero conservan sus conteos. El prefiltro de lectura no cambia el resultado del
  AC-27 de la 016.
  - *Evidencia:* `test_acciones_pendientes_016.py::test_badge_solicitante_solo_sus_confirmaciones_ac_49` y `::test_solicitante_sin_departamento_403_en_badge_ac_49`; `::test_solicitante_no_dueno_no_cuenta` se conserva y el Bodeguero mantiene los casos de AC-41.
- [x] **AC-50 — Solicitante sin departamento: 403 en toda operación de tickets.** DADO un
  Solicitante sin departamento, CUANDO invoca lista, badge, catálogo, detalle, historial,
  edición, anulación o confirmación de entrega, ENTONCES **403** de 007 D-4, sin datos y sin
  mutación; el 403 aplica a **tickets existentes**, mientras un id inexistente conserva el
  **404** de la carga previa. No hay `200 []`, `{total: 0}`, 404 de ticket existente ni
  `solicitantes: []`. La institución no se resuelve (`usuario → departamento → institución`) y
  el 403 precede a cualquier escritura, de modo que no queda un commit seguido de 403. El
  frontend muestra el **error de carga del tablero (catálogo incluido)**, no un tablero vacío.
  El Bodeguero sin sede sigue su regla propia (D-21/D-22 y AC-39), no esta. La 012 exige
  departamento al alta; el estado es defensivo.
  - *Evidencia:* `test_tickets_alcance.py::test_solicitante_sin_departamento_403_en_lectura_ac_50` (lista, badge, catálogo, detalle e historial con el mismo 403), `::test_solicitante_sin_departamento_403_en_escrituras_sin_mutar_ac_50` (edición, anulación y confirmación 403 sin mutar) y `::test_solicitante_sin_departamento_id_inexistente_404_ac_50` (id inexistente conserva 404). El frontend mantiene el error de carga del tablero en `tickets.component.spec.ts::debe exponer el error del tablero si falla el arranque` y `::debe exponer errorCatalogos al abrir el modal si el catalogo no se cargo`, sin casos nuevos.
- [x] **AC-51 — Aislamiento institucional del Bodeguero y del Solicitante (complementa AC-40).**
  DADO el Bodeguero, ENTONCES un ticket de otra institución responde **404** aunque su
  `sede_id` coincida y conserva solo su sede (AC-35…AC-43). DADO el Solicitante, ENTONCES un
  ticket de otra institución responde **404** y conserva lectura de su departamento y
  escritura del dueño (AC-44…AC-53). El Administrador y el Superadmin se acreditan en AC-40.
  Ningún rol gana o pierde operaciones.
  - *Evidencia:* `test_tickets_alcance.py::test_aislamiento_institucional_solicitante_y_bodeguero_404_ac_51` (404 aunque `sede_id` coincida) y `::test_bodeguero_institucion_no_resoluble_con_sede_403_ac_51`.
- [x] **AC-52 — Pruebas y frontend del alcance del Solicitante.** DADO el conjunto de pruebas,
  ENTONCES `pytest` incorpora AC-44…AC-51 y ajusta los casos existentes de lista, catálogo,
  detalle e historial del Solicitante y del Bodeguero sin sede; `ng test` sigue en verde sin
  cambios de producción en el frontend; el detalle ya oculta las acciones de no-dueño. El
  contrato y el delta **77/79** se acreditan en AC-42, sin repetirlos aquí.
  - *Evidencia:* `pytest` **2611 passed / 145 skipped / 0 failed** (E03D-6) con los casos de AC-44…AC-51; `ng test --watch=false --browsers=ChromeHeadless` (Edge) **951 SUCCESS / 0 failed** y `ng build` **391,87 kB** (`main-4UARFUHH.js`) (E03D-7); `ticket-detalle.component.spec.ts` conserva «EnRevision · Solicitante no dueño: ninguna acción y la nota explica el rol» y «Cerrado · Solicitante no dueño: sin acciones y la nota pide la confirmación del dueño»; `git status --short -- frontend/src` vacío. E03D-9 no reejecuta suites (solo documentación).
- [x] **AC-53 — Recorrido manual 4200/8080 con la semilla recreada.** DADA la aplicación con
  sesión real de un Solicitante del departamento 6 —usuario 11
  (`solicitante.test+clerk_test@example.com`, Paula Rojas) o usuario 16 (`ri.nilo@duocuc.cl`,
  Ricardo Nilo)—, del Administrador y del Bodeguero de Maipú (usuario 12,
  `bodeguero.test+clerk_test@example.com`), y la **semilla canónica recreada** (`down -v` +
  `up -d` o `reset-db`), ENTONCES se cumple lo siguiente:

| Escenario | Solicitante dep. 6 | Administrador | Bodeguero Maipú |
|---|---|---|---|
| Semilla canónica (8 tickets de `INST-001`) | lista **#8** (autor usuario 6, Bodeguero, dep. 6, Biblioteca, Sede Maipu); no ve #1…#7; `/tickets/8` → **200**; el tablero muestra el nombre del autor (**Vargas, Andres**) y no `Usuario #6`; sin acciones de dueño en #8 | lista **#1…#8** | lista **#1, #4, #7, #8** |

En la semilla, los tickets #9 y #10 pertenecen a `INST-002`, **no** a Maipú ni al departamento
6; `INST-001` tiene **8** tickets. El #8 es del usuario 6 (departamento 6, Biblioteca, Sede
Maipu). El Bodeguero de Maipú es el usuario 12 y los Solicitantes del departamento 6 son los
usuarios 11 y 16. El detalle de #8 se abre y **no** muestra editar, anular ni confirmar,
porque el autor es el usuario 6 y la sesión no es el dueño. El 8080 sirve el build vigente de
la 004; como esta enmienda no toca frontend de producción, no se reconstruye la imagen y el
humo es de API/vista por la URL directa del detalle. El 03/Dic/2026 la base de desarrollo se
**recreó con la semilla canónica** (`down -v` + `up -d`): `INST-001` tiene **8** tickets
(ids 1–8) y ya no existen #9/#10; el snapshot previo de 10 tickets no se usó para acreditar.
  - *Evidencia — acreditación manual (03/Dic/2026):* semilla **recreada** (`down -v` + `up -d`; `INST-001` con **8** tickets) y recorrido en **4200 y 8080**, sin capturas. Solicitante del departamento 6 (usuario 11): lista solo **#8**, autor «Vargas, Andres» (no `Usuario #6`), `/tickets/8` **200** y **sin** acciones de dueño (editar, anular, confirmar entrega); #1…#7 fuera. Administrador **#1…#8** y Bodeguero Maipú **#1/#4/#7/#8**. Evidencia: [`evidencia/enmienda-lectura-tickets.md`](evidencia/enmienda-lectura-tickets.md) §5.3, §6 y §8.

#### Superación histórica de AC-6, AC-7, AC-9 y AC-30, sin reescribir la evidencia

Quedan superadas, **solo para el Bodeguero y solo en lo que respecta a la lectura de
tickets**, las formulaciones de AC-6, AC-7 y AC-9 que le atribuyen «los de su institución»
sin el recorte de sede. La frase de AC-7 «puede listar, actualizar estado y despachar tickets
[…] solo dentro de su institución» conserva su registro histórico; para la lectura, «de su
institución» pasa a «de su sede». Las referencias de AC-9 y de la matriz de D-3 a la lectura
institucional del Bodeguero se leen con el mismo recorte; la regla 6 de §6 («tickets solo de
su institución») se lee, para el Bodeguero, como «solo de su sede» dentro de la institución.
Las capacidades de escritura del Bodeguero siguen las que ya fijaron la 013 y la 017, sin
cambio. AC-8 sigue vigente como frontera institucional externa para el Bodeguero.

Quedan superadas, **solo para el Solicitante y solo en la lectura**, la frase de AC-6
«Solicitante recibe solo tickets propios», la de AC-8 sobre «tickets propios» y la parte de
AC-9 «`solicitantes` para Solicitante contiene únicamente su identidad». **AC-7 es del
Bodeguero y no aplica al Solicitante**: no se usa para esta superación. También se supera, en
lectura, la frase de D-4 «Solicitante […] sus propios tickets» y la de D-5 «ticket ajeno al
Solicitante 404». D-4 sigue vigente como frontera institucional y para el **403** de una
identidad sin institución resoluble —incluido el Solicitante sin departamento—; D-5 sigue
vigente para la **escritura** (404 de ticket ajeno) y para el 404 de lectura de otro
departamento o institución. Las cláusulas de 404 de AC-6 («ticket existente de otro usuario») y
AC-9 («ticket ajeno a Solicitante») se leen como **escritura** y como **lectura fuera del
departamento o de la institución**; el detalle/historial de un colega del mismo departamento
es **200** (AC-45/AC-46). El riesgo de §8 «Solicitante accede a ticket ajeno» se lee como
«escritura de ticket ajeno»: la lectura de un ticket del mismo departamento es la excepción
autorizada. La regla nueva es: **lectura = departamento; escritura = dueño; sin departamento
= 403**. La formulación de §3 «consulta únicamente de sus propios tickets», la descripción de
§4 y las reglas 6 y 8 de §6 («Solicitante solo consulta tickets propios») se leen, para la
lectura, como «consulta los de su departamento»; la escritura y el alta no cambian. AC-6
conserva su regla de autoatribución del alta y su nota histórica; AC-8 sigue vigente como
frontera externa. El resto se conserva: la 016 mantiene el badge del dueño y la 012 exige
departamento al alta.

**AC-30 queda superado en su parte de lectura de tickets.** La frase «conservan la lectura de
tickets, detalle e historial de su institución» (sin «catálogos») y «el Solicitante conserva
la lectura de lo propio» se sustituyen por AC-35…AC-53: Bodeguero = sede; Solicitante =
departamento; escritura = dueño; sin departamento = 403. La lectura de catálogos del Bodeguero
**no cambia** (sigue institucional, D-23); solo la lista `solicitantes` del Solicitante pasa a
su departamento (AC-48). Su parte de **escritura del dueño** (edición, anulación y
confirmación de lo propio; aprobación, despacho, rechazo y `PATCH` según rol; 403 del alta) se
conserva como registro histórico.

El resto de la 007 se conserva, con las excepciones de lectura ya enumeradas —AC-6, AC-8,
AC-9, AC-30, D-4/D-5 y §8—: matriz, 401/403/404, autenticación Clerk, alta del Solicitante,
retiro de contraseña, navegación y evidencias. No se reescribe el texto histórico de
AC-6/AC-7/AC-8/AC-9, AC-30, D-4/D-5 ni §8; la regla vigente es D-19…D-31 y AC-35…AC-53.

Precedentes citados, sin reescribirse: la 013 acota el retiro a la sede del pedido y conserva
409/404; la 016 cuenta el badge del Bodeguero solo sobre su sede y el del Solicitante solo
sobre sus pedidos; la 018 aplica fail-closed al Bodeguero sin sede en inventario; la 012
exige departamento al alta del Solicitante; y la 004 §9 conserva su filtro de presentación
como defensa en profundidad y sigue siendo solo del Bodeguero. Su D-18 queda superado **solo**
en el residual de autorización que aceptó; la presentación no se toca.

#### Verificación y evidencia esperada

La evidencia se registrará en
`docs/spec/features/007-control-acceso-roles/evidencia/enmienda-lectura-tickets.md`, sin
mezclarla con el `README.md` del cierre original. Los nombres de los casos son **previstos**;
`plan.md` y `tasks.md` concretarán el orden TDD y los comandos sin alterar el qué de estos AC.

| AC | Archivo previsto | Casos previstos |
|---|---|---|
| AC-35 | `backend/tests/funcional/integracion/test_tickets_alcance.py` | `test_bodeguero_lista_solo_los_tickets_de_su_sede_ac_35`, `test_bodeguero_lista_excluye_tickets_con_sede_nula_ac_35`, `test_bodeguero_sin_sede_lista_vacia_sin_fallback_ac_35_ac_39` |
| AC-36 | `backend/tests/funcional/integracion/test_tickets_alcance.py` | `test_bodeguero_detalle_de_otra_sede_404_ac_36`, `test_bodeguero_detalle_de_su_sede_200_ac_36` |
| AC-37 | `backend/tests/funcional/integracion/test_tickets_alcance.py` | `test_bodeguero_historial_de_otra_sede_404_ac_37`, `test_bodeguero_historial_de_su_sede_200_ac_37` |
| AC-38 | `backend/tests/funcional/integracion/test_tickets_alcance.py` | `test_bodeguero_rechazo_de_otra_sede_404_sin_mutar_ac_38`, `test_bodeguero_rechazo_de_su_sede_en_revision_200_ac_38` |
| AC-39 | `backend/tests/funcional/integracion/test_tickets_alcance.py` y `test_retiro_sede_013.py` | `test_bodeguero_sin_sede_detalle_historial_rechazo_404_ac_39`, `test_bodeguero_sin_sede_retiro_conserva_409_y_otra_sede_404_ac_39`; los cuatro casos de `test_retiro_sede_013.py` siguen verdes |
| AC-40 | `backend/tests/funcional/integracion/test_tickets_alcance.py` | `test_administrador_y_superadmin_conservan_su_alcance_ac_40` |
| AC-41 | `backend/tests/funcional/integracion/test_acciones_pendientes_016.py` | `test_el_alcance_por_sede_no_cambia_el_conteo_del_bodeguero_ac_41`, `test_bodeguero_sin_institucion_403_ac_41`; se conservan `test_bodeguero_no_cuenta_el_pedido_de_otra_sede` y los conteos de Administrador y Solicitante |
| AC-42 | `backend/tests/funcional/integracion/test_tickets_alcance.py`, `backend/tests/no_funcional/seguridad/test_permisos.py` y `test_permisos_endpoints.py` | `test_openapi_descripciones_de_lectura_por_sede_y_departamento_ac_42`, `test_matriz_de_permisos_sin_cambio_77_ac_42`; los conteos 77/79 de las suites de seguridad siguen verdes |
| AC-43 | Manual 4200 y 8080 con semilla recreada | Tabla de AC-43; observación textual y de red del navegador (MCP), sin capturas |
| AC-44 | `backend/tests/funcional/integracion/test_tickets_alcance.py` | `test_solicitante_lista_todos_los_tickets_de_su_departamento_ac_44`, `test_solicitante_lista_excluye_otros_departamentos_e_instituciones_ac_44`, `test_solicitante_sin_departamento_403_ac_44_ac_50` |
| AC-45 | `backend/tests/funcional/integracion/test_tickets_alcance.py` | `test_solicitante_detalle_de_su_departamento_200_ac_45`, `test_solicitante_detalle_de_otro_departamento_404_ac_45` |
| AC-46 | `backend/tests/funcional/integracion/test_tickets_alcance.py` | `test_solicitante_historial_de_su_departamento_200_ac_46`, `test_solicitante_historial_de_otro_departamento_404_ac_46` |
| AC-47 | `backend/tests/funcional/integracion/test_tickets_alcance.py`, `test_ciclo_vida_edicion_013.py` y `test_ciclo_vida_confirmacion_013.py` | `test_solicitante_no_edita_anula_ni_confirma_ticket_de_colega_404_sin_mutar_ac_47`, `test_solicitante_conserva_escrituras_de_su_ticket_ac_47`; los casos de no-dueño de las suites 013 siguen en 404 |
| AC-48 | `backend/tests/funcional/integracion/test_tickets_alcance.py` y `test_modal_ticket.py` | `test_catalogo_solicitante_incluye_su_departamento_ac_48`, `test_catalogo_solicitante_excluye_otros_departamentos_ac_48`; el contrato del catálogo conserva sus cuatro listas |
| AC-49 | `backend/tests/funcional/integracion/test_acciones_pendientes_016.py` | `test_badge_solicitante_solo_sus_confirmaciones_ac_49`; se conserva `test_solicitante_no_dueno_no_cuenta` |
| AC-50 | `backend/tests/funcional/integracion/test_tickets_alcance.py` | `test_solicitante_sin_departamento_403_en_toda_operacion_ac_50`; el tablero muestra el error de carga del tablero (catálogo incluido), no un tablero vacío |
| AC-51 | `backend/tests/funcional/integracion/test_tickets_alcance.py` | `test_aislamiento_institucional_solicitante_y_bodeguero_404_ac_51` |
| AC-52 | `backend/tests/funcional/integracion/test_tickets_alcance.py`, `test_acciones_pendientes_016.py` y `frontend/src/app/features/tickets/ticket-detalle.component.spec.ts` | Suites focales de AC-44…AC-51; `ng test` sin cambios de producción. El contrato 77/79 se acredita en AC-42 |
| AC-53 | Manual 4200 y 8080 con semilla recreada | Tabla de AC-53; observación textual y de red del navegador (MCP), sin capturas |

> **Nombres definitivos (03/Dic/2026).** La evidencia de cada AC, arriba, registra los nombres
> vigentes. No existen casos con los nombres previstos de AC-40, AC-41, AC-44 y AC-50
> (`test_administrador_y_superadmin_conservan_su_alcance_ac_40`,
> `test_el_alcance_por_sede_no_cambia_el_conteo_del_bodeguero_ac_41`,
> `test_solicitante_sin_departamento_403_ac_44_ac_50` y
> `test_solicitante_sin_departamento_403_en_toda_operacion_ac_50`): AC-40 es una regresión
> cubierta por casos existentes y AC-41/AC-44/AC-50 se repartieron en los casos citados.
> `test_bodeguero_lista_solo_su_institucion` fue retirado en E03D-1 y lo sustituyen los casos
> de AC-35.

**Impacto en pruebas existentes.** Los helpers que construyen un Bodeguero sin `sede_id`
(`_soporte_ciclo_vida_013.cliente_con_rol` → `_soporte_sede_011.cliente`) deben recibir
`sede_id=datos["sede_id"]` en los casos que esperan 200; de lo contrario, el nuevo
fail-closed los convierte en 404 (o 409 en el retiro). Revisar:
`test_ciclo_vida_autorizacion_013.py::test_administrador_y_bodeguero_leen_el_detalle_de_su_institucion_ac_19`
(rama Bodeguero), `test_ciclo_vida_flujo_013.py::test_rechazo_por_bodeguero_desde_enrevision_es_200_ac_3`,
`test_ciclo_vida_aprobacion_013.py::test_el_bodeguero_conserva_despacho_y_rechazo_ac_49`,
`test_ciclo_vida_historial_013.py::test_anulacion_y_rechazo_suman_exactamente_una_fila_ac_9`
(rama rechazo), los casos con Bodeguero de `test_ciclo_vida_confirmacion_013.py`,
`test_tablero_kanban.py` (listados con Bodeguero) y
`test_tickets_alcance.py::test_bodeguero_lista_solo_su_institucion` (retirado en E03D-1 y
sustituido por los casos de AC-35, que ya pasan `sede_id`). Los casos cuyo actor es Administrador
no cambian. Las suites de la 016 que ya asignan
`sede_id` al Bodeguero (`test_notificaciones_anulacion_016.py`,
`test_acciones_pendientes_016.py`) se conservan como regresión.

**Impacto en pruebas del Solicitante.**
`test_tickets_alcance.py::test_solicitante_lista_su_departamento_y_no_tickets_ajenos` y
`::test_catalogo_solicitante_solo_su_departamento` (reescritos en E03D-6 desde las
expectativas históricas «solo sus tickets»/«solo su identidad») afirman el conjunto del
departamento. En `ambito_tickets`, el catálogo del Solicitante
incluirá también al Administrador del mismo departamento; el test debe afirmar el conjunto
del departamento, no una sola identidad. `test_modal_ticket.py` conserva la forma del
catálogo; si usa un cliente Solicitante, su lista pasa de una identidad a los usuarios de su
departamento.
`test_ciclo_vida_autorizacion_013.py::test_solicitante_lee_su_detalle_y_no_el_ajeno_ac_19`
debe reescribirse: en `datos_013`, el «ajeno» actual (`datos_013["usuario_id"]`) es el
Administrador del **mismo** departamento y pasará a **200**; el 404 se conserva con un ticket
de otro departamento o de otra institución. Las pruebas de escritura de
no-dueño (`test_ciclo_vida_edicion_013.py`, `test_ciclo_vida_confirmacion_013.py`,
`test_flujo_aprobacion_entrega_013.py`) siguen en 404 porque la escritura no cambia.
`test_acciones_pendientes_016.py::test_solicitante_no_dueno_no_cuenta` se conserva: el badge
sigue siendo del dueño. El caso de AC-50 debe verificar **403** en lista, badge, catálogo,
detalle, historial y escrituras, sin mutación; el tablero del Solicitante sin departamento
muestra el error de carga del tablero (catálogo incluido), no un tablero vacío. En frontend,
`ticket-detalle.component.spec.ts` ya cubre «Solicitante no dueño: ninguna acción» y «Cerrado
· Solicitante no dueño»; no se requieren casos nuevos salvo que el implementador detecte un
hueco.

**Fixtures de alcance por sede/departamento.** `ambito_tickets` necesitará una **segunda sede
de `INST-001`** para AC-36/37/38 y un **segundo departamento de `INST-001`** para AC-44, de
modo que el 200/404 se pruebe por sede/departamento y no solo por institución. Sin esas
fixtures, los casos de otra sede o departamento se confundirían con el aislamiento
institucional.

Comandos previstos:

```
cd backend
.venv\Scripts\python.exe -m pytest tests/funcional/integracion/test_tickets_alcance.py -q
.venv\Scripts\python.exe -m pytest -q

cd frontend
$env:CHROME_BIN = "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
npx ng test --watch=false --browsers=ChromeHeadless
npx ng build
```

No hay cambios de frontend de producción: el filtro de la 004 §9 se conserva, el tablero del
Solicitante pinta lo que la API ya acota y el detalle ya oculta las acciones de no-dueño;
`ng test` no incorpora casos nuevos. El Solicitante sin departamento muestra el **error de
carga del tablero (catálogo incluido)**, no un tablero vacío. La API se prueba con `pytest` y, en el recorrido manual,
con la URL directa del detalle (`/tickets/2` para el Bodeguero y el Administrador, `/tickets/8`
para el Solicitante del departamento 6). En 8080 no se reconstruye el frontend porque no
cambió; el backend del contenedor monta `./backend/app` y recarga.

#### Fuera de alcance explícito

- Cambiar la autoría de las escrituras: el Solicitante no edita, anula ni confirma pedidos de
  colegas; el alta sigue autoatribuida. El catálogo para Administrador y Bodeguero tampoco
  cambia.
- Cambiar el KPI de pedidos activos del dashboard, la campana/notificaciones,
  Compras/Inventario o sus contratos; ampliar la audiencia del SSE de la 028 o de la campana a
  todo el departamento.
- Cambiar el detalle de la 004, su filtro de presentación o su D-18 más allá de la nota
  aditiva de §9.9; reabrir o reescribir la 004. Su filtro sigue siendo **solo del Bodeguero**.
- Cambiar la matriz (77), OpenAPI (79), los DTO, los códigos de respuesta, el DDL, la semilla,
  el token `016.1`, las tablas o las entidades; añadir `departamento_id` a `Ticket` o una
  instantánea/backfill de departamento.
- Aceptar `sede_id`, `departamento_id`, `institucion_id` o cualquier parámetro de ámbito desde
  el cliente; agregar un selector de sede/departamento o una opción «Todas las sedes».
- Abrir una segunda conexión SSE o cambiar el hub de la 028, sus frames, dominios o
  publicación.
- Cualquier cambio de frontend de producción: componentes, rutas, guards, plantillas,
  estilos, catálogo de iconos o marca. Excepción mínima: si una prueba demuestra que el
  detalle no oculta una acción de no-dueño, se corrige en el punto exacto y se justifica; no
  es un rediseño.
- Cambiar la autenticación Clerk, las capacidades o los roles; crear un alias `Admin`.
- Reescribir tickets, asignar sede a tickets con `sede_id` nulo o reasignar autores.
- Reabrir o reescribir la 013, la 016 o la 018; solo se citan como precedentes.
- Cambiar `POST /tickets/{id}/retiro` o su semántica 409/404.

**Dudas abiertas:** ninguna. El `GET /tickets/catalogos` de un Solicitante sin departamento
conserva el **403** de 007 D-4 (D-31/AC-50), sin 200 con `solicitantes: []`. Se mantienen las
decisiones ya fijadas: un ticket con `sede_id` nulo es **404** en detalle, historial y
rechazo, y **409** en retiro; un Bodeguero **con sede e institución no resoluble** responde
**403** en las operaciones que resuelven institución; el **retiro sin sede** responde **409**
(013, `sede_del_alcance_por_rol` antes de institución); el **rechazo sin sede o de otra sede**
responde **404** (D-22/AC-38) con institución resoluble; un Solicitante sin departamento
responde **403** en toda operación de tickets **sobre tickets existentes** (lista, badge,
catálogo, detalle, historial y escrituras), antes de mutar, mientras un **id inexistente
conserva el 404** de la carga previa; las escrituras de un ticket de colega responden **404**
sin mutar.

**Estado de la enmienda:** **cerrada el 04/Dic/2026 con `@reviewer` APROBADO** (C6 `[x]`):
19/19 AC con evidencia, **17 plenamente acreditados** y **AC-40 y AC-43 parciales aceptados, no
bloqueantes** —AC-40 por regresión; AC-43 con el usuario 11, dep. 6, en lugar de
`diego.munoz`—. AC-35…AC-53 están marcados con evidencia en esta spec (AC-42 es de contrato y
AC-53 de recorrido manual). Los AC originales conservan su evidencia histórica y la 007
mantiene su cierre histórico.

## 8. Riesgos y mitigaciones

- **Confundir nombres de rol o asumir tres roles:** mantener explícitos los cuatro
  valores; `Admin` es abreviatura documental, no un alias runtime.
- **Permitir acceso vía llamada directa:** aplicar denegación de rol en backend,
  independientemente del guard.
- **Solicitante accede a ticket ajeno:** comprobar propiedad en operaciones permitidas y
  responder 404 igual que para ticket inexistente; operaciones no permitidas responden
  403.
- **Filtrado institucional incompleto:** aplicar límites derivados del usuario a
  inventario, movimientos y tickets para los roles limitados. No presentar el
  `stock_total` global de catálogo como institucional; catálogo/stock se particionan en
  008.
- **Exposición de datos del catálogo o escalada de rol:** limitar el catálogo de lectura
  conforme al rol y restringir roles asignables por Administrador;
  verificar denegación 403.
- **Migración destructiva o no idempotente:** retirar solo la columna y probar
  preservación de datos y repetición segura antes de cerrar.
- **Matriz incompleta:** AC-9 exige matriz completa de operación/rol; no deducir permisos
  solo del nombre de una pantalla.

## 9. Restricciones y aclaraciones abiertas

- Clerk permanece como única autoridad de autenticación; la autorización usa el rol
  local ya resuelto en Feature 006.
- 007 implementa límites institucionales para Administrador, Bodeguero y Solicitante en
  datos operativos. El catálogo de productos/categorías y `stock_total` de
  `/tickets/catalogos` son globales; Feature 008 implementa el particionamiento integral
  del catálogo y stock.
- La institución se deriva del departamento obligatorio del usuario local. Si el
  vínculo no se resuelve para Administrador, Bodeguero o Solicitante en una operación
  institucional, se deniega con 403; no se eleva el alcance.
- La migración SQL versionada debe preservar los datos; su mecanismo y ubicación se
  resolverán en el plan técnico. No se permite descartar o reinicializar la base como
  sustituto de la migración.
- No se guardan secretos ni contraseñas reales en esta especificación.

> **Nota de enmienda (26/Nov/2026, Feature 013 §10).** La matriz central de la 013 conserva
> **75** operaciones (baseline 013; vigente **72** por la enmienda externa de la 012 del
> 27/Nov/2026), con tres ajustes de la enmienda: `POST /api/v1/tickets/{ticket_id}/retiro` queda
> **solo Bodeguero** (clave renombrada desde `/despacho`, que desaparece) y
> `POST /api/v1/inventario/movimientos` queda **solo Bodeguero**; `POST /…/anulacion` conserva
> `{Administrador, Solicitante}`. Las filas históricas de despacho (`{Administrador, Bodeguero}`)
> y de movimientos (`{Administrador, Bodeguero}`) quedan **superadas** por esas dos entradas. El
> espejo del frontend usa `ROLES_RETIRO_TICKETS` y `puedeRegistrarRetiro` (solo Bodeguero), y
> `puedeAnularTicket` conserva Administrador/Solicitante. No cambian la autenticación ni las
> capacidades. Detalle en `../013-ciclo-vida-ticket/spec.md` §10 (D-30/D-31, AC-55, AC-64).
