# Feature 029: Marca e iconografía de CompuStock ERP

**Estado:** aprobada (30/Nov/2026); enmienda de librería (30/Nov/2026); enmienda de cierre (30/Nov/2026); **enmienda de estados de carga (02/Dic/2026)**
**ACs:** **39** — AC-1…AC-21 originales + AC-22…AC-39 de la enmienda de estados de carga
**Release:** 2.0 — Sprint 7 (incremento visual transversal; no altera el orden de 015/016)
**Tipo:** Identidad de marca + biblioteca de iconos + limpieza del shell; sin cambios de API, modelo de datos ni permisos
**Sucede a:** Feature 028 (cerrada el 28/Nov/2026); la 016 está cerrada (30/Nov/2026) y no se reabre
**Hito:** 2 — 11/Dic/2026

> **Enmienda de cierre (30/Nov/2026).** Se incorpora a la spec el **pulido de marca posterior a
> T13** que ya está en el árbol (paleta `#1a5296`/`#f7faff`, apariencia de Clerk y ajustes de la
> campana) y se **restaura el favicon con fondo blanco redondeado** (`rect rx=14`), revirtiendo la
> composición transparente que llegó a estar en el árbol. No se añaden AC nuevos: se ajustan
> AC-2/AC-3/AC-4 y se revalida la suite, `tsc` y el build sobre el árbol actual.

> **Enmienda de estados de carga (02/Dic/2026).** La 029 incorpora los **esqueletos de carga** de
> cinco vistas (dashboard, catálogo de inventario, tablero de pedidos, detalle de pedido y lista de
> órdenes de compra) y el componente compartido `app-esqueleto` con seis variantes. Añade
> **AC-22…AC-39** y **D-15…D-25**, y deja una segunda pasada de once vistas declarada y fuera de
> esta entrega. No reabre la 029: no cambia marca, iconografía, paleta, shell, API, modelo de datos,
> permisos ni dependencias. La relación con la 015 y la 030 se conserva: no altera su orden ni el
> contrato de despliegue.
>
> **Estado (02/Dic/2026):** **029 cerrada** (AC-1…AC-39, T1–T21) con la validación y el recorrido
> autenticado del usuario; la enmienda EC se cerró el mismo día y no se reabre.

> **Enmienda de librería (30/Nov/2026).** Se descarta `@lucide/angular@1.84.0` (la última
> publicada): su plantilla usa `@for (...; track child[1]['key'] ?? $index)` y el compilador de
> Angular **18.2.14** transforma el `??` en `tmp_4_0`, que la función `track` no resuelve
> (`ReferenceError: tmp_4_0 is not defined`). El fallo es un bug del compilador de Angular 18 con
> `??` dentro de `track` y se reproduce con una plantilla mínima sin Lucide. T1 quedó bloqueada
> (7 specs de render rojos; suite **867/874**). El usuario aprobó el **30/Nov/2026** cambiar a
> **`@ng-icons/core@31.4.0` + `@ng-icons/lucide@31.4.0`**. `@lucide/angular` fue la elección
> inicial y se retira al implementar esta enmienda; el mapa semántico de §6.5 no cambia.

> **Relación con 015 y 016.** La 029 es un **incremento visual transversal**: no reabre la 016
> (notificaciones) ni altera el orden de la 015 (informes). La campana de la 016 es una de las
> superficies afectadas: su contrato, servicio y panel no se modifican; solo cambia el glifo que
> pinta. La fila de la 029 en `roadmap.md` se agrega **al cerrar**, no en esta fase.

## 1. Problema

### 1.1 Los emojis no son un sistema de iconos

La interfaz usa emojis como iconos en el shell, el dashboard, el tablero, el detalle, la campana,
los dos logins y la vista de acceso denegado. Un emoji no es un activo de diseño controlado:

- **Se dibuja distinto en cada sistema.** Windows (Segoe UI Emoji), macOS (Apple Color Emoji) y
  Linux (Noto Color Emoji) tienen trazos, colores y métricas diferentes. La misma vista cambia
  según la máquina y las capturas de evidencia no son comparables.
- **No hereda el color del texto.** Un emoji a color no se puede alinear con la paleta de Tailwind
  ni teñir con `currentColor`; en una insignia ámbar, verde o azul el glifo introduce colores
  ajenos.
- **No tiene una escala tipográfica estable.** Su tamaño y su ancho dependen de la fuente del
  sistema; un `text-xl` no garantiza un icono de 20 px ni un alineado óptico consistente entre
  navegadores.
- **Mezcla decoración y significado.** El mismo glifo puede ser decorativo en un botón y portador
  de sentido en una insignia; sin una regla explícita, el lector de pantalla recibe ruido o pierde
  información.
- **No es marca.** El isotipo de CompuStock hoy es una caja (`📦`) y el login un cuadrado azul con
  el mismo emoji. El producto tiene logos propios y no los usa.

### 1.2 La marca existe en los archivos, pero no en el producto

`docs/imagenes/` contiene doce SVG en cuatro variantes (normal, azul, blanco y negativo): isotipo
220×220, nombre 460×76 y logo completo 460×300. Ninguno se sirve en la aplicación:

- El sidebar muestra un emoji y el texto «CompuStock», no el logo.
- El login institucional y el de control muestran el mismo cuadrado con emoji.
- La pestaña conserva el favicon por defecto de Angular y el título `FrontendApp`; el documento
  declara `lang="en"`.
- No hay una fuente única de rutas de marca: cualquier cambio futuro obligaría a buscar `<img>` y
  clases por todas las vistas.

### 1.3 El shell arrastra señales que ya no aportan

- La píldora **«SaaS Multi-tenant Activo»** de la cabecera es un texto estático: no se deriva de
  ningún estado verificable y compite visualmente con los badges de institución, sede y
  departamento, que sí son contexto real del usuario.
- El **rol** vive en la cabecera como «Rol: …», lejos del nombre y el correo que ya se muestran en
  el bloque de identidad del sidebar. La misma identidad queda partida en dos lugares del shell.
- La cabecera debe conservar el título de la aplicación, el contexto institucional y la campana;
  la identidad personal pertenece al sidebar.

### 1.4 Lo que ya existe y hace viable la solución

- Angular 18 standalone con Tailwind: los iconos y la marca se resuelven con componentes
  standalone y clases utilitarias, sin `NgModule` ni CSS quemado.
- `shared/config/` y `shared/components/` son el lugar natural para centralizar catálogos y
  wrappers reutilizables.
- `AppComponent.rolLegible()` ya existe y la identidad local ya expone nombre, correo y rol; mover
  el rol no requiere lógica nueva.
- Los logos de `docs/imagenes/` están listos y solo hay que copiar las cuatro variantes que se
  usan; `frontend/public/` se sirve en la raíz del build.
- La campana de la 016 ya tiene un mapa de glifos por tipo de notificación y el tablero un mapa de
  presentación por `accion_pendiente`: ambos son el punto exacto donde una clave semántica
  sustituye al emoji.
- La suite de frontend cubre el shell, los dos logins, el dashboard, el tablero, el detalle, la
  campana y el acceso denegado; las pruebas que afirman glifos son pocas y localizables.

## 2. Objetivo

Unificar la identidad visual del frontend: que la marca oficial aparezca en el sidebar, en los dos
logins y en la pestaña; que ningún emoji ni glifo tipográfico siga funcionando como icono de
interfaz; y que el código quede factorizado para que un futuro rediseño se resuelva en **dos
catálogos y dos wrappers**, sin tocar las features.

Al cierre:

1. **Cero emojis y glifos tipográficos usados como icono** (`&times;`, `&larr;`) en templates y
   mapas de presentación: todos los iconos se pintan con una librería ligera, a través de un
   catálogo semántico y un wrapper tipado.
2. **La marca oficial está en el producto**: sidebar (expandido y colapsado), login institucional,
   login de control, favicon y título de la pestaña.
3. **El shell queda limpio**: desaparece la píldora «SaaS Multi-tenant Activo» y el rol pasa al
   bloque de identidad del sidebar, debajo del nombre y el correo; los badges institucionales y la
   campana se conservan.
4. **Un rediseño futuro no toca las features**: cambiar la librería, un glifo, un tamaño o una ruta
   de marca se hace en los catálogos y los wrappers, no en las vistas.
5. **La entrega se verifica**: `ng test` y `ng build` en verde dentro de presupuesto, recorrido en
   4200, humo en 8080 reconstruido y convención documentada.

## 3. Alcance

### 3.1 Dentro de alcance

- **Dependencia de iconos:** `@ng-icons/core@31.4.0` (MIT) y `@ng-icons/lucide@31.4.0`
  (ISC) como únicas librerías nuevas del frontend, con su entrada en `package.json` y en el
  lockfile.
- **Catálogo semántico de iconos** en `shared/config/iconos.ts`: mapa
  `clave → definición de icono de @ng-icons/lucide`, tipo `NombreIcono` derivado de las claves y
  reexportación de `NgIcon` y `provideIcons` de `@ng-icons/core`.
- **Wrapper `app-icono`** standalone y tipado, con `nombre`, `tamano` y `grosor`; `NgIcon` en sus
  imports, `provideIcons(ICONOS)` en sus providers, sin registro global y con `aria-hidden` por
  defecto (la librería v31 lo aplica y el host lo refuerza).
- **Catálogo de marca** en `shared/config/marca.ts`: mapa `variante → ruta pública` y tipo
  `VarianteMarca`.
- **Wrapper `app-marca`** standalone, con `variante` y `alt`; tamaño controlado por clases Tailwind
  en el host.
- **Cuatro assets de marca** copiados a `frontend/public/marca/` con nombres estables, más
  `favicon.svg` y `favicon.ico` derivados del isotipo.
- **Login institucional:** logo completo a color centrado y `<h1 class="sr-only">CompuStock ERP</h1>`.
- **Login de control:** logo completo azul centrado y `<h1>Portal de control</h1>` conservado.
- **Sidebar:** isotipo directo sobre `slate-950` (sin contenedor blanco) y, al expandir, wordmark
  negativo; colapsado, solo el isotipo. El encabezado del sidebar ajusta padding/ancho para que el
  contenedor del isotipo y el botón de alternancia quepan en `w-20` (ajuste del 02/Dic/2026).
- **Sustitución de todos los emojis de UI y de los glifos tipográficos usados como icono**
  (`&times;` en `tickets` y `ticket-detalle`, `&larr;` en `ticket-detalle` y `producto-detalle`)
  por claves semánticas en: shell, dashboard, tablero, detalle del pedido, detalle del producto,
  campana, los dos logins y acceso denegado.
- **Limpieza del shell:** retiro de la píldora «SaaS Multi-tenant Activo» y traslado del rol al
  bloque de identidad del sidebar, como tercera línea bajo nombre y correo.
- **`index.html`:** `lang="es"`, título `CompuStock ERP`, los dos favicons y `theme-color`. Es la
  superficie de la pestaña: `lang` declara el idioma del documento, `theme-color` tiñe la barra del
  navegador con el azul institucional y el título y el favicon identifican el producto; los `title`
  de ruta no cambian.
- **Pruebas:** specs nuevos de `app-icono` y `app-marca`; actualización de las aserciones de emoji
  de tablero y campana; nueva aserción DOM de píldora y rol en el shell.
- **Documentación:** convención «iconos y marca solo vía catálogo + wrapper» en `stack.md` y
  `AGENTS.md` §6; al cierre, `MEMORY.md` y la fila de la 029 en `roadmap.md`.

### 3.2 Fuera de alcance

- **Backend, base de datos, API, permisos, matriz, capacidades o autenticación.** No se toca
  **código** fuera de `frontend/`; solo se actualiza la documentación de cierre indicada
  (`stack.md`, `AGENTS.md`, `MEMORY.md`, `roadmap.md`).
- **Rediseño del layout, la navegación o las rutas.** No hay cambios de layout general; solo el
  encabezado del sidebar ajusta padding/ancho para que el contenedor del isotipo y el botón de
  alternancia quepan en `w-20`. No se agregan, quitan ni reordenan ítems del menú; no cambian los
  `title` de ruta de Angular (solo el `<title>` base de `index.html`).
- **Nuevas vistas, modales, animaciones, modo oscuro o temas.** No se introduce un sistema de
  theming.
- **Diseño de un logo nuevo o conversión del wordmark a curvas.** Los SVG se usan tal como están;
  el wordmark sigue siendo `<text>` (ver riesgo R-1).
- **Cambios en el `<h1>` de la cabecera** («Sistema de Gestión de Insumos») ni en los badges de
  institución, sede y departamento.
- **Cambios en los textos, la semántica o los `aria-label` existentes** más allá de lo necesario
  para que el icono sea decorativo.
- **La campana, sus servicios, su panel o el hub de la 028.** Solo cambia el glifo que pinta.
- **Reescribir los `title` de ruta** (`Iniciar sesión | CompuStock`, `Portal de control |
  CompuStock`, etc.).
- **Copiar los doce SVG de `docs/imagenes/`**: solo entran las cuatro variantes usadas y los dos
  favicons.
- **El estado de la 016 y el orden de la 015.** La 029 no reabre la 016 ni altera el orden de la
  015.

## 4. Decisiones

### D-1 — `@ng-icons` es la única familia de iconos; no se usa una fuente ni Material

Se adopta **`@ng-icons/core@31.4.0`** (MIT) y **`@ng-icons/lucide@31.4.0`** (ISC) como
biblioteca de iconos del frontend, con versión exacta. `@ng-icons/core` declara peer
`@angular/core >=18` y `NgIcon` es standalone desde 18.0.0; `@ng-icons/lucide` aporta las
definiciones del set Lucide con los exports `lucide<Name>`. La v31 pone `aria-hidden` por defecto;
`provideIcons` se registra en los `providers` del componente y `<ng-icon>` acepta `name`
(`IconType`), `size` (string, p. ej. `'20px'`) y `strokeWidth` (string | number).

**Historial (por qué no se usa `@lucide/angular`).** La elección inicial fue
`@lucide/angular@1.84.0`, pero es incompatible en runtime con Angular **18.2.14** (última 18.x):
su plantilla usa `@for (...; track child[1]['key'] ?? $index)`; el compilador de Angular 18
transforma el `??` en `tmp_4_0` y la función `track` no lo resuelve (`ReferenceError: tmp_4_0 is
not defined`). Se reproduce con una plantilla mínima sin Lucide, así que es un bug del compilador
de Angular 18, no del catálogo. T1 quedó bloqueada (7 specs de render rojos; suite 867/874;
`tsc` en verde) y el usuario aprobó el 30/Nov/2026 el cambio a `@ng-icons`. `@lucide/angular` se
desinstala al implementar esta enmienda; no conviven dos librerías.

**Por qué:** el icono se vuelve un SVG inline que hereda `currentColor`, se alinea con la caja del
texto y se dimensiona por `size`, sin depender de la fuente del sistema. Las definiciones se
importan una a una y el tree-shaking conserva solo las usadas; no hay `NgModule`, hoja de estilos
externa ni registro global en el bootstrap. Ambas licencias son permisivas y la huella de
dependencias es acotada para Angular 18.

**Alternativas descartadas:** `lucide-angular` v0 (legado basado en `NgModule` y otra API);
parchear o vendorizar `@lucide/angular` (frágil: obliga a mantener un fork del paquete); subir
Angular para adoptar una versión más nueva de `@ng-icons` (fuera de alcance: reabriría 006/007 y
el resto del stack); SVG copiados a mano por vista (duplicación y mantenimiento manual);
`@angular/material` (peso, theming y un sistema de componentes que el proyecto no usa); una fuente
de iconos (FOUT, ligaduras, dependencia de red, accesibilidad y alineado impredecibles).

**Restricción de convivencia:** no se instala `lucide-angular` ni se mantiene la librería anterior
en paralelo. `@ng-icons` se fija en **31.4.0** porque la versión 36 exige Angular ≥22; la
actualización de la librería queda para cuando se suba Angular. Si la 31.4.0 fallara con Angular
18.2.14, se detiene la implementación y se consulta; no se cambia de librería en silencio.

### D-2 — Un catálogo semántico es la única puerta a `@ng-icons`

`shared/config/iconos.ts` define:

- `ICONOS`: mapa de **clave semántica → definición de icono** de `@ng-icons/lucide`, declarado con
  `as const satisfies Record<string, IconDefinition>` (donde `IconDefinition` es el tipo de
  definición de icono que exporte `@ng-icons/core`; su nombre exacto se confirma en T1).
- `NombreIcono = keyof typeof ICONOS`: unión cerrada de claves.
- La reexportación de `NgIcon` y `provideIcons` de `@ng-icons/core` para que el wrapper no importe
  los paquetes.

Es el **único archivo del proyecto que importa `@ng-icons/core` y `@ng-icons/lucide`**. Las claves
son lenguaje del dominio (`pedidos`, `inventario`, `confirmar`, `espera`), no nombres de glifo; dos
claves pueden apuntar a la misma definición cuando el significado es distinto (por ejemplo
`retirar` y `retirado` usan `lucidePackage`).

**Por qué:** cambiar de librería, renombrar un icono o corregir un glifo se resuelve en un archivo;
las features consumen claves y el compilador verifica que existan. La reexportación de `NgIcon` y
`provideIcons` mantiene una única frontera con los paquetes y permite sustituirlos sin tocar el
wrapper.

**Alternativa descartada:** nombres de icono como `string` con un registro global en el bootstrap —
el error se descubre en runtime y el arranque queda acoplado a una lista de iconos. El registro de
esta feature (`provideIcons(ICONOS)`) vive en los `providers` del wrapper, no en el bootstrap.
**Alternativa descartada:** importar las definiciones `lucide*` directamente en cada plantilla — la
dependencia se dispersa y el rediseño vuelve a tocar todas las vistas.

### D-3 — Un wrapper `app-icono` tipado, con `NgIcon` y `provideIcons` local

`shared/components/icono/icono.component.ts` expone:

```html
<app-icono nombre="inventario" [tamano]="20" [grosor]="2" />
```

- `nombre`: `NombreIcono` obligatorio; un valor fuera de la unión **no compila**.
- `tamano`: número en píxeles, 20 por defecto; se pasa como `size` con el sufijo `px`.
- `grosor`: número de trazo, 2 por defecto; se pasa como `strokeWidth`.
- Host `inline-flex shrink-0`, `data-icono="<nombre>"` y `aria-hidden="true"`.
- `imports: [NgIcon]` y `providers: [provideIcons(ICONOS)]`.
- Renderiza
  `<ng-icon [name]="nombre()" [size]="tamano() + 'px'" [strokeWidth]="grosor()" />`; hereda
  `currentColor`; la librería v31 pone `aria-hidden` por defecto y el wrapper lo refuerza.
- **No** usa `provideLucideIcons` ni un registro global de nombres: `provideIcons(ICONOS)` vive en
  los `providers` del propio wrapper.

**Por qué:** las features no conocen `@ng-icons`, no eligen tamaños por vista y no repiten
atributos de accesibilidad. El wrapper es el único lugar donde se decide el tamaño por defecto, el
grosor y el tratamiento decorativo; el `data-icono` permite que las pruebas verifiquen la clave
semántica sin depender del dibujo interno de la librería.

**Alternativa descartada:** usar `<ng-icon>` directo en cada plantilla — más ruido, un `name` de
tipo `string` sin unión cerrada y tamaños dispersos. **Alternativa descartada:** una directiva por
icono — no aporta nada frente a un mapa.

### D-4 — Un catálogo de marca y un wrapper `app-marca`

`shared/config/marca.ts` define `MARCAS` (`as const`) con las cuatro variantes usadas y
`VarianteMarca = keyof typeof MARCAS`. Las rutas del mapa son las **públicas** (`marca/isotipo.svg`),
relativas a la raíz servida; el archivo fuente vive en `frontend/public/marca/`. El prefijo
`public/` no viaja a la URL.

`shared/components/marca/marca.component.ts` expone:

```html
<app-marca variante="logo-completo" alt="" />
```

- `variante`: `VarianteMarca` obligatoria.
- `alt`: texto obligatorio; puede ser vacío cuando la marca es decorativa porque un texto cercano
  ya nombra el producto.
- Host `inline-flex shrink-0` y `data-variante="<variante>"`.
- `img` con `h-full w-auto max-w-full object-contain`, `[src]="MARCAS[variante()]"` y
  `[alt]="alt()"`.
- El tamaño se controla con clases Tailwind en el host (`h-9`, `h-6`, `h-28`), nunca con estilos
  inline.

**Por qué:** las vistas no escriben rutas de assets ni repiten el tratamiento del `img`; un cambio
de archivo o de lockup se hace en el catálogo. El host como caja de tamaño permite que el mismo
componente sirva para el badge, el wordmark y el login sin variantes de código.

**Alternativas descartadas:** `<img src="...">` en cada vista (rutas dispersas y sin
`object-contain` común); componentes SVG inline (aumentan el bundle, pierden la caché del asset y
duplican el SVG); `background-image` en CSS (sin `alt`, sin semántica de imagen).

### D-5 — Cuatro assets con nombres estables y favicon derivado del isotipo

Se copian solo los cuatro SVG que se usan, con nombres estables y en minúsculas:

| Origen en `docs/imagenes/` | Destino en `frontend/public/marca/` |
|---|---|
| `logos variantes normal/compustock_erp_icono.svg` | `isotipo.svg` |
| `logos variantes negativo/compustock_erp_nombre_negativo.svg` | `logotipo-negativo.svg` |
| `logos variantes normal/compustock_erp_logo_completo_svg.svg` | `logo-completo.svg` |
| `logos variantes azul/compustock_erp_logo_completo_azul.svg` | `logo-completo-azul.svg` |

Los originales de `docs/imagenes/` no se modifican. El favicon se compone como **fondo blanco
redondeado** (`rect` de 64×64 con `rx=14`) con el isotipo embebido (56×56, margen 4 px), sin
referencias externas dentro del SVG: `favicon.svg` para navegadores modernos y `favicon.ico`
multiuso (16/32/48) como respaldo, generado con Edge y Pillow sin agregar dependencias al proyecto.
La composición transparente se descarta: pierde contraste en pestañas oscuras y deja el isotipo sin
superficie de marca.

`index.html` pasa a `lang="es"`, `<title>CompuStock ERP</title>`, los dos `<link rel="icon">` y
`<meta name="theme-color">` con el azul institucional (`#1a5296`).

**Por qué:** `public/` se copia a la raíz del build, así que las rutas son estables y cacheables, y
el favicon puede resolverse sin depender del bundler. Copiar solo lo usado evita doce archivos
muertos y un `docs/imagenes/` que no es un directorio de assets de la SPA.

**Alternativas descartadas:** importar los SVG por el bundler (nombres con hash, incómodo para el
favicon y para una ruta que debe ser estable); copiar los doce archivos (peso y confusión);
favicon transparente (se pierde sobre pestañas oscuras, ver R-2).

### D-6 — Sidebar: isotipo directo sobre el fondo y wordmark negativo al expandir

- **Expandido (`w-64`):** contenedor transparente de `h-9 w-9` con el isotipo a color directamente
  sobre el fondo `slate-950` (sin `bg-white`, `shadow` ni `p-1`) + `logotipo-negativo` a su lado.
  Una sola unidad expone el nombre accesible «CompuStock ERP»; el resto es decorativo.
- **Colapsado (`w-20`):** solo el isotipo; conserva el nombre accesible. El contenedor de 36 px se
  mantiene para alinear con el wordmark y el botón de alternancia.
- Tamaños: contenedor de `h-9` (36 px); wordmark de `h-6` (24 px).
- El encabezado del sidebar se ajusta para que el contenedor y el botón de alternancia quepan en
  `w-20` sin recorte, solapamiento ni scroll horizontal; el botón de alternancia nunca se oculta.

**Por qué:** el usuario validó el isotipo directo sobre `slate-950` (02/Dic/2026); el contenedor
blanco se retiró y el contraste se comprobó visualmente en 4200/8080. El wordmark negativo está
diseñado para fondo oscuro. A `h-6`, el wordmark mide ~145 px y entra en el ancho útil de `w-64`
junto al isotipo y al botón.

**Alternativas descartadas:** contenedor blanco (`bg-white`/`shadow`/`p-1`) —descartado por el
usuario en el ajuste del 02/Dic/2026—; logo completo en la barra (vertical y desproporcionado);
texto «CompuStock» junto al isotipo (no es la marca oficial y no resuelve el rediseño).

### D-7 — Logins: logo completo y un `h1` que conserva la semántica

- **Login institucional:** `logo-completo` a color, centrado, con host `h-28`; el `<h1>` visible se
  sustituye por `<h1 class="sr-only">CompuStock ERP</h1>`. El wordmark del logo queda como imagen
  decorativa (`alt=""`) porque el `h1` ya nombra el producto.
- **Login de control:** `logo-completo-azul`, centrado, con host `h-28`; el `<h1>` visible sigue
  siendo «Portal de control». Como ese `h1` nombra el portal y no el producto, el logo conserva
  `alt="CompuStock ERP"`.
- **Apariencia de Clerk:** ambos logins pasan `APARIENCIA_INICIO_SESION` (exportada por
  `core/services/auth.service.ts`) a `montarInicioSesion(nodo, { appearance })`, con
  `variables.colorPrimary = '#1a85b3'` (azul intermedio del logo; ver §13.14), `elements.logoBox`
  oculto y `elements.rootBox/cardBox = 'w-full'`; la tarjeta ocupa el ancho y el botón primario usa
  ese azul.
- En ambos se conservan el contenedor de Clerk y el subtítulo.

**Por qué:** el lockup completo es la pieza de marca para una pantalla de entrada; la variante azul
distingue el portal de control sin introducir otro logo. Mantener un `h1` (visible o `sr-only`)
conserva la estructura accesible y permite que la prueba existente del login institucional siga
pasando (`toContain('CompuStock')`). La apariencia de Clerk evita que la UI prebuilt introduzca un
azul ajeno y una tarjeta más estrecha que el contenedor de la vista.

**Alternativas descartadas:** usar solo el isotipo (pierde el wordmark); repetir el nombre en texto
visible y en el logo (duplicación); cambiar el `h1` institucional por un `div` (pierde el
encabezado).

### D-8 — Shell: se retira la píldora SaaS y el rol baja al bloque de identidad

- Se elimina el `<span>` **«SaaS Multi-tenant Activo»** de la cabecera.
- Se elimina el `<span>` **«Rol: …»** de la cabecera.
- El rol pasa a ser la **tercera línea** del bloque de identidad del sidebar, dentro de
  `@if (sidebarAbierto())`: `nombreCompleto`, `correoLocal`, `rolLegible`. Se conserva el prefijo
  «Rol:» y el marcador «—» cuando el rol no está disponible.
- No cambia la lógica de identidad: `rolLegible()` ya existe. El único cambio de TS es el literal
  `AppComponent.titulo`, que pasa a «CompuStock ERP» y se usa como nombre accesible de la marca. El
  bloque de identidad recibe un anclaje estable (`data-testid`) para la prueba DOM.
- Se conservan el `<h1>` de la cabecera, los badges «Institución:», «Sede:» y «Departamento:» y la
  campana como **último hijo** de `header div.justify-end`.

**Por qué:** la píldora es un texto estático que no representa un estado del sistema y compite con
el contexto real; el rol pertenece a la identidad personal que ya vive en el sidebar. Colapsado, el
bloque no se muestra, igual que el nombre y el correo; el rol no se duplica en la cabecera.

**Alternativas descartadas:** dejar el rol en la cabecera (identidad partida); convertirlo en un
badge más (ruido y competencia con institución/sede/departamento); un tooltip sobre el avatar
(información no visible y no accesible por teclado en todos los casos).

### D-9 — Escala óptica única: 16, 20 y 28; trazo 2

Los iconos usan tres tamaños y un solo grosor:

| Contexto | Tamaño |
|---|---|
| Navegación, menú, campana, filas de notificación, cierre de sesión y cierre de los modales de pedido | **20** |
| Iconos inline junto a texto: insignias de acción, avisos de stock/entrega, cerrar panel de notificaciones, volver | **16** |
| KPI del dashboard y glifo grande de acceso denegado | **28** |

El valor por defecto del wrapper es 20 y el grosor por defecto es 2. El color siempre viene de
`currentColor`; el wrapper no fija `fill` ni `color`.

**Por qué:** 20 px coincide con el `text-xl` actual de la navegación y de la campana; 16 px es la
escala de un icono que acompaña texto pequeño; 28 px conserva el peso óptico de las tarjetas KPI,
cuyo contenedor `p-3` no cambia. Una escala cerrada evita que cada vista elija un tamaño distinto.

**Alternativa descartada:** dejar que cada plantilla pase el tamaño que quiera — deriva visual y
pruebas frágiles.

### D-10 — Accesibilidad: el icono es decorativo; el significado vive en el texto

Todos los iconos de esta feature son **decorativos**: acompañan un texto visible o un control con
`aria-label`, no son la única fuente de información. El wrapper mantiene `aria-hidden="true"` y no
ofrece una etiqueta propia. La marca expone **un solo nombre accesible** por unidad: el `h1` en el
login institucional y el `alt` del logo en el de control. En el sidebar, expandido, el
`logotipo-negativo` lleva `alt="CompuStock ERP"` (`[alt]="titulo"`) y el isotipo del contenedor
`alt=""`; colapsado, el isotipo lleva `alt="CompuStock ERP"` (`[alt]="titulo"`). Nunca dos
imágenes con el mismo `alt` en el mismo bloque ni dos nombres accesibles simultáneos.

**Por qué:** un icono decorativo con `alt` o `aria-label` duplica el anuncio del lector de pantalla;
un icono que es la única información necesita texto, no un `aria-label` inventado. La regla de un
solo nombre evita que la marca se anuncie dos veces.

**Alternativas descartadas:** poner `alt` a todos los iconos (ruido); usar `aria-label` en los SVG
en lugar de en el control (duplicación); ocultar la marca a los lectores (pierde el nombre del
producto en el sidebar colapsado).

### D-11 — Sin cambios de backend, API, modelo ni permisos; layout general intacto

La feature es **exclusivamente de frontend visual**. No toca `backend/`, `database/`, la matriz de
permisos, los contratos, las rutas, los guards ni la navegación. Sin cambios de layout general:
solo el encabezado del sidebar ajusta padding/ancho para que el contenedor del isotipo y el botón
de alternancia quepan en `w-20`. No agrega, quita ni reordena ítems del menú; solo cambia el glifo
que los acompaña.

**Por qué:** es un incremento transversal de identidad, no una feature de negocio; mantenerlo
acotado reduce el riesgo antes del Hito 2 y evita reabrir contratos ya cerrados.

**Alternativa descartada:** aprovechar para rediseñar el shell o las vistas — alcance no pedido y
superficie de regresión innecesaria.

### D-12 — La convención se documenta como norma, no como memoria

Al cerrar, `docs/spec/stack.md` y `AGENTS.md` §6 incorporan la convención **«iconos y marca solo
vía catálogo + wrapper»**: `iconos.ts` es la única puerta a `@ng-icons`, `marca.ts` la única fuente
de rutas de marca y las features consumen `app-icono`/`app-marca`. `MEMORY.md` y `roadmap.md` se
actualizan en el cierre, no en esta fase.

**Por qué:** una skill o un agente que no conoce la convención volverá a importar `@ng-icons` o a
pegar un `<img>`; la norma debe vivir en los documentos que se leen al inicio de cada tarea, no solo
en la memoria de estado. `MEMORY.md` es estado y decisiones, no norma.

**Alternativa descartada:** dejarlo documentado solo en `MEMORY.md` o en la spec de la 029 — se
pierde al compactar la memoria y no guía a futuras implementaciones.

### D-13 — Las pruebas afirman la clave semántica, no el glifo

El wrapper emite `data-icono="<clave>"` y `data-variante="<variante>"`. Las pruebas nuevas y las
actualizadas verifican la presencia de esa clave (y el `aria-hidden`), no el dibujo interno del
SVG. Las aserciones de emoji se reemplazan por aserciones de clave.

**Por qué:** si mañana cambia `@ng-icons` por otra librería o se cambia el glifo de una clave, la
prueba sigue midiendo el contrato correcto. Afirmar el path del SVG o el emoji ata la suite a una
implementación concreta.

**Alternativa descartada:** snapshots de SVG — frágiles, ruidosos y ajenos al comportamiento.

### D-14 — Paleta de marca y apariencia de Clerk

La identidad visual usa una paleta cerrada: **primario `#1a5296`** y **superficie `#f7faff`**. El
primario se aplica a botones, pestañas, focus rings, enlaces y tintes de estado; la superficie, a
fondos de vistas y logins. Las superficies afectadas son dashboard, inventario, tickets, compras,
administración, control y shell. La apariencia de Clerk de D-7 es la excepción acotada: usa el azul
intermedio del logo (`colorPrimary: '#1a85b3'`) y oculta `logoBox` (ver §13.14); el primario general
no cambia.

El pulido ya está presente en el árbol posterior a T13; esta decisión lo incorpora a la spec como
requisito. No cambia la estructura, la navegación, los permisos ni el layout general.

**Por qué:** una paleta única evita que `blue-600/700` y los valores por defecto de Clerk introduzcan
azules ajenos en una misma pantalla; el usuario ya validó el resultado en 8080 y la revalidación
solo debe confirmarlo.

**Alternativas descartadas:** mantener `blue-600/700` por vista (deriva y contraste desigual);
introducir un sistema de theming (fuera de alcance); dejar la paleta solo en `MEMORY.md` (no es
norma).

## 5. Criterios de aceptación

Cada criterio se numera `AC-n` y conserva entre paréntesis la referencia del encargo (`A1`, `B1`,
etc.) para trazabilidad.

### Bloque A — Marca

- [x] **AC-1 (A1)** DADO un usuario autenticado con el sidebar expandido (`w-64`), CUANDO se
      renderiza el encabezado del sidebar, ENTONCES se ve el isotipo a color directamente sobre el
      fondo `slate-950`, dentro de un contenedor transparente `h-9 w-9` sin `bg-white`, `shadow` ni
      `p-1` (ajuste del 02/Dic/2026, §13.15), y, a su lado, el wordmark `logotipo-negativo`; CUANDO
      el sidebar se colapsa (`w-20`), ENTONCES se ve solo el isotipo, sin wordmark. En ambos estados
      el contenedor del isotipo y el botón de alternancia caben dentro del ancho del aside sin
      recorte, solapamiento ni scroll horizontal (`scrollWidth <= clientWidth`), y la unidad de
      marca expone un único nombre accesible «CompuStock ERP», que es el valor de
      `AppComponent.titulo` (wordmark en expandido, isotipo en colapsado).
  - **Verificación prevista:** spec de `AppComponent` con los dos estados y con
    `expect(component.titulo).toEqual('CompuStock ERP')`; inspección de
    `scrollWidth`/`clientWidth` del `<aside>`; recorrido visual a 1366 y 1024 px.
  - **Evidencia (02/Dic/2026):** `app.component.spec.ts` cubre isotipo en ambos estados, wordmark
    solo expandido, contenedor sin `bg-white`/`shadow`/`p-1` (ajuste §13.15), `titulo` y nombre
    accesible; recorrido 4200/8080 validado por el usuario a 1366 y 1024 px.

- [x] **AC-2 (A2)** DADO el login institucional, CUANDO se abre `/login`, ENTONCES se muestra
      `logo-completo` a color, centrado y con host `h-28`, sin el emoji; el `<h1>` es `sr-only` y
      su texto es exactamente «CompuStock ERP»; el logo es decorativo (`alt=""`) porque el `h1`
      ya nombra el producto; el contenedor de Clerk y el subtítulo «Inicia sesión para continuar»
      se conservan; Clerk recibe `APARIENCIA_INICIO_SESION` (`colorPrimary: '#1a85b3'`,
      `rootBox/cardBox: 'w-full'` y `logoBox` oculto; ver §13.14).
  - **Verificación prevista:** DOM del `LoginComponent`; `login.component.spec.ts` **debe afirmar**
    `app-marca[data-variante="logo-completo"]`, el `h1` sr-only «CompuStock ERP» y la apariencia de
    Clerk (`colorPrimary`, `rootBox/cardBox` y `logoBox` oculto); la prueba existente sigue pasando
    (`toContain('CompuStock')`); recorrido en 4200.
  - **Evidencia (02/Dic/2026):** `login.component.spec.ts` afirma `logo-completo`, `h1` sr-only,
    `colorPrimary '#1a85b3'`, `rootBox/cardBox w-full` y `logoBox` oculto; `/login` validado en
    4200 y 8080.

- [x] **AC-3 (A3)** DADO el login de control, CUANDO se abre `/control`, ENTONCES se muestra
      `logo-completo-azul` centrado y con host `h-28`, sin el emoji; el `<h1>` visible sigue siendo
      «Portal de control»; el logo expone `alt="CompuStock ERP"` (el `h1` nombra el portal, no el
      producto); el contenedor de Clerk y el subtítulo se conservan; Clerk recibe la misma
      `APARIENCIA_INICIO_SESION`.
  - **Verificación prevista:** DOM del `ControlLoginComponent`; `control-login.component.spec.ts`
    **debe afirmar** `app-marca[data-variante="logo-completo-azul"]`, el `h1` «Portal de control» y
    la apariencia de Clerk; recorrido en 4200.
  - **Evidencia (02/Dic/2026):** `control-login.component.spec.ts` afirma `logo-completo-azul`, el
    `h1`, `logoBox` oculto y `colorPrimary '#1a85b3'`; `/control` validado en 4200 y 8080.

- [x] **AC-4 (A4)** DADO el archivo `index.html` y una pestaña abierta en la aplicación, CUANDO se
      inspecciona el documento, ENTONCES `index.html` declara `lang="es"`, contiene
      `<title>CompuStock ERP</title>` y `<meta name="theme-color" content="#1a5296">`; la pestaña
      muestra el isotipo sobre **fondo blanco redondeado (`rect rx=14`)** en tema claro y oscuro (la
      composición transparente se descarta), no se produce un 404 al pedir `favicon.svg` ni
      `favicon.ico`, y las rutas conservan sus títulos actuales.
  - **Verificación prevista:** lectura de `index.html` (no de los `title` de ruta); pestaña en Edge
    con tema claro y oscuro; pestañas de red sin 404; `dist/` contiene ambos favicons; tamaños de
    referencia 3.686 B (SVG) y 5.077 B (ICO), o el equivalente con el mismo fondo blanco.
  - **Evidencia (02/Dic/2026):** `index.html` con `lang="es"`, título y `theme-color`; `favicon.svg`
    (3.686 B) y `favicon.ico` (6.279 B) servidos sin 404 y con fondo blanco; pestaña validada por el
    usuario en tema claro y oscuro.

- [x] **AC-5 (A5)** El sidebar y los dos logins pintan la marca con `<app-marca>`; las únicas
      rutas de marca de las vistas viven en `MARCAS` (`marca.ts`) y las únicas rutas literales de
      favicon viven en `index.html`. No hay `<img>` de marca en las plantillas de las vistas y
      features: el único `<img>` de marca es el interno de `app-marca`; en
      `frontend/public/marca/` solo están los cuatro assets usados.
  - **Verificación prevista:** grep de `<img>` de marca **fuera** del wrapper (`app-marca`), y de
    `public/marca`, `isotipo.svg`, `logo-completo` y `logotipo-negativo` fuera de `marca.ts` e
    `index.html`; listado del directorio.
  - **Evidencia (02/Dic/2026):** grep sin `<img>` de marca fuera de `app-marca` y sin rutas
    literales fuera de `marca.ts`/`index.html` en vistas; `public/marca/` contiene los cuatro
    assets usados.

### Bloque B — Iconografía

- [x] **AC-6 (B1)** Existe un único catálogo semántico `ICONOS` con todas las claves que usa la
      aplicación; `NombreIcono` se deriva de sus claves y cada valor es una definición de icono de
      `@ng-icons/lucide` (`as const satisfies Record<string, IconDefinition>`, donde
      `IconDefinition` es el tipo de definición que exporte `@ng-icons/core`). No hay un segundo
      mapa de iconos ni un registro global (`provideLucideIcons`).
  - **Verificación prevista:** lectura de `iconos.ts`; grep de `@ng-icons/core` y
    `@ng-icons/lucide` (solo `iconos.ts`); grep de `provideLucideIcons` (sin resultados); spec del
    wrapper.
  - **Evidencia (02/Dic/2026):** `iconos.ts` es el único importador de `@ng-icons` (33 claves,
    `as const satisfies`), `NombreIcono` se deriva del catálogo y no hay `provideLucideIcons`.

- [x] **AC-7 (B2)** `<app-icono>` acepta `nombre` (`NombreIcono`), `tamano` (número, 20 por
      defecto) y `grosor` (número, 2 por defecto); renderiza un `<ng-icon>` con `name`, `size`
      (`'<n>px'`) y `strokeWidth`; declara `NgIcon` en `imports` y `provideIcons(ICONOS)` en
      `providers`; el host es `inline-flex shrink-0`, el color se hereda de `currentColor` y tanto
      el host como el icono quedan `aria-hidden="true"`. No importa `@ng-icons` fuera del catálogo.
  - **Verificación prevista:** `icono.component.spec.ts`: clave válida, tamaño por defecto y
    explícito, grosor, `aria-hidden`, host, `data-icono` y `ng-icon`.
  - **Evidencia (02/Dic/2026):** `icono.component.spec.ts` en verde: `name`, `size` `'20px'`/`'28px'`,
    `strokeWidth`, `aria-hidden` en host e icono, `data-icono` y host `inline-flex shrink-0`.

- [x] **AC-8 (B3)** Ninguna feature importa `@ng-icons/core` ni `@ng-icons/lucide`, ningún
      componente fuera de `shared/config/iconos.ts` importa definiciones sueltas y ninguna
      plantilla escribe rutas de `public/marca/`. Las features consumen `app-icono` y `app-marca`;
      no hay `provideLucideIcons` ni un registro global de iconos.
  - **Verificación prevista:** grep de `@ng-icons` (solo `iconos.ts`); grep de `provideLucideIcons`
    (sin resultados); grep de rutas de marca (solo `marca.ts` e `index.html`); revisión de imports
    en `features/`.
  - **Evidencia (02/Dic/2026):** grep de `@ng-icons` solo en `iconos.ts`; sin
    `provideLucideIcons`; rutas de marca solo en `marca.ts`/`index.html`; las features consumen
    `app-icono`/`app-marca`.

- [x] **AC-9 (B4)** SI se usa un `nombre` que no pertenece a `NombreIcono`, ENTONCES la compilación
      falla; no se admite `string` ni un icono por defecto silencioso. La comprobación negativa
      queda acreditada sin dejar código inválido en la suite.
  - **Verificación prevista:** sonda de compilación negativa en el plan (fixture temporal o
    `// @ts-expect-error` que falla si el tipo se relaja); `ng build` y `ng test`.
  - **Evidencia (02/Dic/2026):** `icono.tipos.spec.ts` mantiene la sonda negativa y
    `npx tsc -p tsconfig.spec.json --noEmit` pasa; `ng build` falla si la unión se relaja.

- [x] **AC-10 (B5)** Todos los iconos de la UI son decorativos: el host de `app-icono` y el
      `<ng-icon>` renderizado llevan `aria-hidden="true"` (la librería v31 lo pone por defecto y
      el wrapper lo refuerza) y el nombre accesible de cada control sigue en su texto visible o en
      su `aria-label`. Ningún icono introduce texto para el lector de pantalla.
  - **Verificación prevista:** DOM de las vistas tocadas; specs de wrapper y de los componentes;
    revisión de `aria-label` existentes.
  - **Evidencia (02/Dic/2026):** `icono.component.spec.ts` afirma `aria-hidden` en host e icono; los
    controles conservan texto visible o `aria-label` y ningún icono aporta texto accesible.

- [x] **AC-11 (B6)** La escala es coherente: 20 px en navegación, menú, campana, filas de
      notificación, cierre de sesión y cierre de los modales de pedido; 16 px en iconos inline de
      insignias, avisos, botones secundarios, cierre del panel de notificaciones y volver; 28 px en
      los KPI del dashboard y en el glifo de acceso denegado; grosor 2. No quedan
      `text-xl`/`text-2xl` dimensionando emojis. El dashboard y el acceso denegado afirman al menos
      un `data-icono` en sus specs.
  - **Verificación prevista:** DOM con `[tamano]`/atributos del SVG; `dashboard.component.spec.ts`
    y `acceso-denegado.component.spec.ts` deben afirmar al menos un `data-icono`; revisión visual
    del dashboard, tablero, detalle, campana, acceso denegado y producto-detalle; la paleta
    `#1a5296`/`#f7faff` y la apariencia de Clerk se revisan en 4200/8080; grep de emojis y de
    `&times;`/`&larr;`.
  - **Evidencia (02/Dic/2026):** `dashboard.component.spec.ts` y
    `acceso-denegado.component.spec.ts` afirman `data-icono`; escala 16/20/28 y trazo 2 en los
    wrappers; recorrido 4200/8080 validado sin emojis ni glifos tipográficos visibles.

- [x] **AC-12 (B7)** Existen specs nuevos de ambos wrappers: `icono.component.spec.ts` (`ng-icon`,
      clave válida, `size` `'20px'`/`'28px'`, `strokeWidth`, `aria-hidden`, host y `data-icono`) y
      `marca.component.spec.ts` (variante, ruta, `alt`, clases del `img`, host y `data-variante`).
  - **Verificación prevista:** `ng test` con ambos archivos; revisión de las aserciones.
  - **Evidencia (02/Dic/2026):** `icono.component.spec.ts`, `icono.tipos.spec.ts` y
    `marca.component.spec.ts` en verde, con 54 specs bajo `frontend/src/app`.

- [x] **AC-13 (B8)** Las aserciones de emoji se sustituyen por aserciones de clave semántica:
      `tickets.component.spec.ts` (4 casos de presentación —`aprobar`, `retirar`,
      `confirmar_entrega`, `esperar_stock`— con 6 líneas de aserción, incluida la de la franja) y
      `campana-notificaciones.component.spec.ts` (2 líneas: `🆕` y `🤝`). Ningún spec conserva un
      emoji de UI y ninguno depende del path interno del SVG. Tampoco queda ningún `&times;` ni
      `&larr;` usado como icono en las plantillas `*.html`.
  - **Verificación prevista:** `ng test`; grep de emojis por rangos Unicode
    (`[\x{1F300}-\x{1FAFF}\x{2600}-\x{27BF}]`, con PCRE2) y de `&times;`/`&larr;` en `*.html`; las
    flechas `→`/`←` de textos y comentarios no cuentan; DOM con `app-icono[data-icono="…"]`.
  - **Evidencia (02/Dic/2026):** specs de tickets y campana afirman `data-icono`; grep sin emojis de
    UI ni `&times;`/`&larr;` en `*.html`; ningún spec conserva un emoji de UI.

### Bloque C — Limpieza del shell

- [x] **AC-14 (C1)** DADO el shell autenticado, ENTONCES el texto «SaaS Multi-tenant Activo» no
      existe en el DOM y no hay ningún elemento que lo reemplace como píldora estática.
  - **Verificación prevista:** aserción DOM en `app.component.spec.ts`; recorrido en 4200.
  - **Evidencia (02/Dic/2026):** `app.component.spec.ts` («retira la píldora SaaS del DOM») en
    verde; recorrido 4200/8080 confirmado por el usuario.

- [x] **AC-15 (C2)** DADO el shell autenticado con el sidebar expandido, ENTONCES el bloque de
      identidad muestra, en este orden, nombre completo, correo local y rol («Rol: …») como tercera
      línea; el rol **no** aparece en la cabecera. Con el sidebar colapsado, el bloque completo no
      se muestra. `rolLegible()` no cambia y no se agrega lógica de identidad.
  - **Verificación prevista:** aserción DOM con `data-testid` del bloque; comparación de índices de
    nombre, correo y rol; `expect(header.textContent).not.toContain('Rol:')`; spec de
    `AppComponent`.
  - **Evidencia (02/Dic/2026):** `app.component.spec.ts` cubre orden nombre/correo/rol, ausencia de
    «Rol:» en cabecera y bloque oculto con sidebar colapsado; recorrido 4200/8080 validado.

- [x] **AC-16 (C3)** Los badges «Institución:», «Sede:» y «Departamento:» siguen renderizándose
      según el rol, el `<h1>` de la cabecera sigue siendo «Sistema de Gestión de Insumos» y la
      campana sigue siendo el **último hijo** de `header div.justify-end`; la prueba de la 016
      (`lastElementChild === 'APP-CAMPANA-NOTIFICACIONES'`) sigue pasando.
  - **Verificación prevista:** `app.component.spec.ts`; recorrido con los cuatro roles; revisión
    del DOM del header.
  - **Evidencia (02/Dic/2026):** `app.component.spec.ts` conserva badges por rol, `<h1>` «Sistema de
    Gestión de Insumos» y campana como `lastElementChild`; recorrido con los cuatro roles validado.

### Bloque D — Cierre

- [x] **AC-17 (D1)** La suite completa de frontend termina en verde con los specs nuevos y las
      aserciones actualizadas: `ng test --watch=false --browsers=ChromeHeadless` (con
      `CHROME_BIN` apuntando a Edge en esta máquina), sin fallos ni specs omitidos por error.
  - **Verificación prevista:** salida completa de `ng test`; conteo de `SUCCESS` y `FAILED`.
  - **Evidencia (02/Dic/2026):** `npx ng test --watch=false --browsers=ChromeHeadless` con Edge:
    **951 SUCCESS / 0 failed** (54 specs). Los **17** casos por encima de los **934** del cierre EC
    corresponden a la Feature 031 en curso; no son de la 029.

- [x] **AC-18 (D2)** `ng build` compila sin errores ni advertencias de presupuesto y el bundle
      inicial queda **por debajo de 400 kB** (línea base 372,32 kB). Las únicas dependencias nuevas
      son `@ng-icons/core@31.4.0` (MIT) y `@ng-icons/lucide@31.4.0` (ISC); no se instala
      `lucide-angular` ni otra librería de iconos.
  - **Verificación prevista:** `ng build`; lectura de la tabla de bundles; `git diff` de
    `package.json` y `package-lock.json`; `npm ls @ng-icons/core @ng-icons/lucide`.
  - **Evidencia (02/Dic/2026):** build de producción limpio, `Initial total` **391,87 kB** y bundle
    **`main-4UARFUHH.js`** (34.615 B); solo `@ng-icons/core@31.4.0` y
    `@ng-icons/lucide@31.4.0` como dependencias nuevas.

- [x] **AC-19 (D3)** El recorrido funcional en **4200** cubre: sidebar expandido y colapsado sin
      desborde, los dos logins, favicon y título, dashboard, tablero, detalle, campana y acceso
      denegado; no quedan emojis ni glifos usados como icono visibles y la consola no muestra
      errores.
  - **Verificación prevista:** recorrido manual del usuario con los cuatro roles; captura o
    confirmación; consola limpia.
  - **Evidencia (02/Dic/2026):** recorrido del usuario en 4200 con los cuatro roles: sidebar
    expandido/colapsado sin desborde, `/login` y `/control`, favicon y título, dashboard, tablero,
    detalle, campana y acceso denegado; sin emojis ni glifos usados como icono y consola limpia.

- [x] **AC-20 (D4)** El **8080** refleja la feature tras reconstruir la imagen
      (`docker compose -f docker-compose.yml build frontend` + `up -d --force-recreate frontend`):
      la marca, los iconos, el favicon y el título se sirven desde el build de producción y el
      flujo básico responde.
  - **Verificación prevista:** reconstrucción de la imagen; hash del bundle e id de la imagen en la
    evidencia; humo autenticado en 8080.
  - **Evidencia (02/Dic/2026):** imagen **`ef048adb0a9a`**, bundle **`main-4UARFUHH.js`** (34.615 B,
    SHA-256 `83d53d82e4496e0fe6263bc819deffd3d2eac0774fec1b934ff93de869e02e78`) e `Initial total`
    **391,87 kB**; contenedor healthy. El chunk del login **`chunk-SQQCQMY7.js`** (SHA-256
    `fc547727abe56deb25189946b47c9b7b7633fce1b4a2b01f594b19735e887f97`) contiene
    `colorPrimary '#1a85b3'` y `logoBox` oculto; `/login`, `/control`, `/dashboard`, `/inventario`,
    `/tickets`, `/tickets/1`, `/compras`, `favicon.svg` y `favicon.ico` responden **200**.

- [x] **AC-21 (D5)** `docs/spec/stack.md` y `AGENTS.md` §6 documentan la convención «iconos y
      marca solo vía catálogo + wrapper» (`iconos.ts` único importador de `@ng-icons`, `marca.ts`
      única fuente de rutas, features solo con `app-icono`/`app-marca`). Al cerrar se actualizan
      `MEMORY.md` y `roadmap.md`; la 029 no reabre la 016 ni altera el orden de la 015.
  - **Verificación prevista:** grep de la convención en ambos documentos; revisión del diff de
    `MEMORY.md` y `roadmap.md` en el cierre.
  - **Evidencia (02/Dic/2026):** `docs/spec/stack.md` §1.5 y `AGENTS.md` §6 documentan la
    convención; `MEMORY.md` y `roadmap.md` actualizados con la 029 cerrada, sin reabrir la 016 ni
    alterar el orden de la 015/030.

## 6. Contratos de UI

### 6.1 Catálogo de iconos — `shared/config/iconos.ts`

```ts
import {
  NgIcon,
  provideIcons,
  type IconDefinition,
} from '@ng-icons/core';
import {
  lucideArrowLeft,
  lucideBan,
  lucideBell,
  lucideBuilding2,
  lucideChartColumn,
  lucideCircleCheck,
  lucideCircleX,
  lucideClipboardList,
  lucideClock,
  lucideHandshake,
  lucideHourglass,
  lucideInbox,
  lucideLock,
  lucideLogOut,
  lucideMenu,
  lucideNetwork,
  lucidePackage,
  lucidePackageCheck,
  lucidePackageMinus,
  lucidePackagePlus,
  lucidePencil,
  lucideReceiptText,
  lucideRefreshCw,
  lucideSettings,
  lucideSparkles,
  lucideTicket,
  lucideTriangleAlert,
  lucideX,
} from '@ng-icons/lucide';

export const ICONOS = {
  menu: lucideMenu,
  panel: lucideChartColumn,
  inventario: lucidePackage,
  compras: lucideClipboardList,
  ordenes: lucideReceiptText,
  recepcion: lucideInbox,
  pedidos: lucideTicket,
  administracion: lucideSettings,
  instituciones: lucideNetwork,
  salir: lucideLogOut,
  campana: lucideBell,
  cerrar: lucideX,
  departamentos: lucideBuilding2,
  alerta: lucideTriangleAlert,
  entrada: lucidePackagePlus,
  salida: lucidePackageMinus,
  espera: lucideHourglass,
  retirar: lucidePackage,
  confirmar: lucideCircleCheck,
  reloj: lucideClock,
  exito: lucideCircleCheck,
  entregado: lucidePackageCheck,
  nuevo: lucideSparkles,
  editar: lucidePencil,
  aprobado: lucideCircleCheck,
  retirado: lucidePackage,
  confirmado: lucideHandshake,
  anulado: lucideBan,
  rechazado: lucideCircleX,
  actualizado: lucideRefreshCw,
  desbloqueado: lucideInbox,
  candado: lucideLock,
  volver: lucideArrowLeft,
} as const satisfies Record<string, IconDefinition>;

export type NombreIcono = keyof typeof ICONOS;

export { NgIcon, provideIcons };
```

`IconDefinition` es el nombre esperado del tipo de definición de icono en `@ng-icons/core`
31.4.0; si el paquete exporta otro alias, T1 usa el real. Los nombres `lucide*` se confirman en T1
contra el paquete instalado; si falta alguno, el implementador se detiene y consulta.

Reglas del catálogo:

1. Es el **único archivo que importa `@ng-icons/core` y `@ng-icons/lucide`**.
2. Las claves son semánticas y estables; la definición `@ng-icons/lucide` es un detalle de
   implementación.
3. Dos claves pueden compartir definición (`retirar`/`retirado` → `lucidePackage`), pero no se
   colapsan en una sola clave si el significado difiere.
4. No se importa el paquete completo ni un barril de todos los iconos: solo las definiciones
   usadas, para conservar el tree-shaking.
5. El registro `provideIcons(ICONOS)` se declara en los `providers` del wrapper, no en el
   bootstrap.

### 6.2 Wrapper `<app-icono>` — `shared/components/icono/icono.component.ts`

| Entrada | Tipo | Obligatoria | Default | Efecto |
|---|---|---|---|---|
| `nombre` | `NombreIcono` | Sí | — | Elige la definición registrada con `provideIcons(ICONOS)` |
| `tamano` | `number` | No | `20` | Se pasa a `size` como `'<n>px'` |
| `grosor` | `number` | No | `2` | Se pasa a `strokeWidth` |

Contrato:

- Componente standalone, `ChangeDetectionStrategy.OnPush`.
- Host: `inline-flex shrink-0`, `data-icono="<nombre>"` y `aria-hidden="true"`.
- `imports: [NgIcon]` y `providers: [provideIcons(ICONOS)]`.
- Render: `<ng-icon [name]="nombre()" [size]="tamano() + 'px'" [strokeWidth]="grosor()" />`;
  hereda `currentColor`; la librería v31 pone `aria-hidden` por defecto y el host lo refuerza.
- No usa `provideLucideIcons`, no acepta un `string` libre en `nombre` (`NombreIcono` es la unión
  cerrada) y no define colores.
- No conoce rutas de assets ni la marca.

### 6.3 Catálogo de marca y `<app-marca>`

```ts
export const MARCAS = {
  isotipo: 'marca/isotipo.svg',
  'logotipo-negativo': 'marca/logotipo-negativo.svg',
  'logo-completo': 'marca/logo-completo.svg',
  'logo-completo-azul': 'marca/logo-completo-azul.svg',
} as const;

export type VarianteMarca = keyof typeof MARCAS;
```

| Entrada | Tipo | Obligatoria | Efecto |
|---|---|---|---|
| `variante` | `VarianteMarca` | Sí | Elige la ruta del catálogo |
| `alt` | `string` | Sí | Texto alternativo; `''` si es decorativa |

Contrato:

- Componente standalone, `ChangeDetectionStrategy.OnPush`.
- Host: `inline-flex shrink-0`, `data-variante="<variante>"`.
- `img`: `h-full w-auto max-w-full object-contain`, `[src]="MARCAS[variante()]"` y
  `[alt]="alt()"`.
- Tamaño por clases del host (`h-9`, `h-6`, `h-28`); nunca por `width`/`height` inline ni por
  estilos quemados.
- No define sombras, fondos ni bordes: eso pertenece a la vista que lo contiene (el contenedor
  transparente del sidebar es de la vista, no del wrapper).

### 6.4 Assets, favicon e `index.html`

| Asset público | Composición | Uso |
|---|---|---|
| `marca/isotipo.svg` | Copia de `compustock_erp_icono.svg` | Isotipo del sidebar y favicon |
| `marca/logotipo-negativo.svg` | Copia de `compustock_erp_nombre_negativo.svg` | Sidebar expandido |
| `marca/logo-completo.svg` | Copia de `compustock_erp_logo_completo_svg.svg` | Login institucional |
| `marca/logo-completo-azul.svg` | Copia de `compustock_erp_logo_completo_azul.svg` | Login de control |
| `favicon.svg` | Isotipo embebido sobre cuadrado blanco redondeado (`rect rx=14`) | Pestaña (navegadores modernos) |
| `favicon.ico` | 16/32/48 generado desde el SVG, con el mismo fondo blanco | Pestaña (respaldo) |

`index.html`:

```html
<html lang="es">
  <head>
    <meta charset="utf-8">
    <title>CompuStock ERP</title>
    <base href="/">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <meta name="theme-color" content="#1a5296">
    <link rel="icon" type="image/svg+xml" href="favicon.svg">
    <link rel="icon" type="image/x-icon" href="favicon.ico">
  </head>
  <body>
    <app-root></app-root>
  </body>
</html>
```

Reglas:

1. Las rutas del mapa son relativas a la raíz servida (`marca/...`), no a `public/`.
2. El SVG del favicon no referencia archivos externos: el isotipo se embebe.
3. No se copian los doce SVG: solo las cuatro variantes usadas y los dos favicons.
4. Los SVG de `docs/imagenes/` son la fuente y no se editan.

### 6.5 Mapa cerrado de iconos

| Contexto | Emoji actual | Clave semántica | Lucide |
|---|---|---|---|
| Menú | ☰ | `menu` | `menu` |
| Dashboard / Dashboard SaaS | 📊 | `panel` | `chart-column` |
| Inventario / stock | 📦 | `inventario` | `package` |
| Compras | 📋 | `compras` | `clipboard-list` |
| Órdenes de compra | 🧾 | `ordenes` | `receipt-text` |
| Recepción | 📥 | `recepcion` | `inbox` |
| Pedidos | 🎫 | `pedidos` | `ticket` |
| Administración | ⚙️ | `administracion` | `settings` |
| Instituciones | 🛰️ | `instituciones` | `network` |
| Cerrar sesión | ⎋ | `salir` | `log-out` |
| Campana | 🔔 | `campana` | `bell` |
| Cerrar panel o modal | ✕ / `&times;` | `cerrar` | `x` |
| Departamentos | 🏢 | `departamentos` | `building-2` |
| Alertas | ⚠️ | `alerta` | `triangle-alert` |
| Movimiento entrada | 📦 | `entrada` | `package-plus` |
| Movimiento salida | 📤 | `salida` | `package-minus` |
| Acción aprobar | ⏳ | `espera` | `hourglass` |
| Acción retirar | 📦 | `retirar` | `package` |
| Confirmar entrega | ✅ | `confirmar` | `circle-check` |
| Esperar stock | ⏱ | `reloj` | `clock` |
| Stock disponible | ✅ | `exito` | `circle-check` |
| Entregado | 📦 | `entregado` | `package-check` |
| Notificación creada | 🆕 | `nuevo` | `sparkles` |
| Notificación editada | ✏️ | `editar` | `pencil` |
| Notificación aprobada | ✅ | `aprobado` | `circle-check` |
| Notificación retirada | 📦 | `retirado` | `package` |
| Notificación confirmada | 🤝 | `confirmado` | `handshake` |
| Notificación anulada | 🚫 | `anulado` | `ban` |
| Notificación rechazada | ⛔ | `rechazado` | `circle-x` |
| Cambio de estado | 🔄 | `actualizado` | `refresh-cw` |
| Desbloqueada | 📥 | `desbloqueado` | `inbox` |
| Acceso denegado | 🔒 | `candado` | `lock` |
| Volver | ↩ / `&larr;` | `volver` | `arrow-left` |

La columna «Lucide» es el **nombre kebab del icono** en `@ng-icons/lucide`; el export real es
`lucide<Name>` (`chart-column` → `lucideChartColumn`, `package-check` → `lucidePackageCheck`,
`log-out` → `lucideLogOut`, `arrow-left` → `lucideArrowLeft`). No se mezclan nombres de export y
nombres kebab sin esta aclaración: `ICONOS` referencia siempre el export `lucide…`, nunca el kebab.
Los nombres exactos se confirman en T1 contra el paquete instalado; si falta alguno, el
implementador se detiene y consulta. El mapa de claves semánticas no cambia por la enmienda.

Los glifos `&times;` y `&larr;` usados como icono se resuelven con las claves existentes `cerrar` y
`volver`; el mapa no crece por ellos. El `&rarr;` de «de → a» es texto y no se migra.

Este mapa es **cerrado**: no se inventan claves fuera de esta tabla; si una vista necesita un
icono nuevo, se agrega aquí y a `ICONOS` con su justificación.

### 6.6 Superficies, tamaños y archivos

| Superficie | Archivo(s) | Marca / iconos | Tamaño |
|---|---|---|---|
| Marca del sidebar | `app.component.html` | `isotipo`, `logotipo-negativo` | Contenedor `h-9`; wordmark `h-6` |
| Navegación del sidebar | `app.component.html` | `menu`, `panel`, `inventario`, `compras`, `ordenes`, `recepcion`, `pedidos`, `administracion`, `instituciones`, `salir` | 20 |
| Cabecera | `app.component.html` | Sin píldora ni rol; campana intacta | — |
| Login institucional | `features/auth/login.component.html` | `logo-completo` | `h-28` |
| Login de control | `features/control/control-login.component.html` | `logo-completo-azul` | `h-28` |
| Dashboard | `features/dashboard/dashboard.component.html` | `inventario`, `pedidos`, `departamentos`, `alerta`; `entrada`/`salida` | 28 / 16 |
| Tarjeta y modales de pedido | `features/tickets/tickets.component.ts` y `.html` | `espera`, `retirar`, `confirmar`, `reloj`; `cerrar` (20) en los modales | 16 / 20 |
| Detalle del pedido | `features/tickets/ticket-detalle.component.html` | `exito`, `entregado`; `volver` (16) y `cerrar` (20) | 16 / 20 |
| Detalle del producto | `features/inventario/producto-detalle.component.html` | `volver` | 16 |
| Campana y panel | `shared/components/campana-notificaciones/*` | `campana`, `cerrar`; `nuevo`…`desbloqueado` | 20 / 16 |
| Acceso denegado | `features/acceso-denegado/acceso-denegado.component.html` | `candado`, `volver` | 28 / 16 |
| Pestaña | `index.html` + `public/` | Favicon del isotipo | 16/32 |

### 6.7 Contrato del shell

- **Cabecera:** `<h1>Sistema de Gestión de Insumos</h1>` se conserva; `header div.justify-end`
  contiene los badges «Institución:», «Sede:» y «Departamento:» (según rol) y la campana como
  **último hijo**. No contiene la píldora SaaS ni «Rol: …».
- **Bloque de identidad del sidebar:** dentro de `@if (sidebarAbierto())`, en orden:
  `nombreCompleto`, `correoLocal`, `Rol: {{ rolLegible() ?? '—' }}`. Lleva
  `data-testid="identidad-sidebar"` para la prueba DOM.
- **Marca del sidebar:** `app-marca` con `isotipo` dentro del contenedor transparente y `app-marca`
  con `logotipo-negativo` al expandir. Expandido: `logotipo-negativo` con `alt="CompuStock ERP"`
  (`[alt]="titulo"`) e isotipo con `alt=""`; colapsado: isotipo con `alt="CompuStock ERP"`.
  Nunca hay dos imágenes con el mismo `alt` en el mismo bloque.
- **Toggle:** el botón con `aria-label="Mostrar u ocultar el menu lateral"` y `app-icono
  nombre="menu"` sigue visible en ambos estados.

## 7. Reglas del sistema visual

1. **Cero emojis de UI.** Ningún template ni mapa de presentación usa emojis como icono ni
   `&times;`/`&larr;` como icono. Los glifos tipográficos que no son iconos (por ejemplo `—`) y las
   flechas `→`/`←` escritas dentro de un texto (por ejemplo «origen → destino») no se ven
   afectados; el `&larr;` de un control «Volver» sí es icono y se migra a `volver`. La verificación
   usa los rangos Unicode `[\x{1F300}-\x{1FAFF}\x{2600}-\x{27BF}]` y busca `&times;`/`&larr;` en
   `*.html`.
2. **Una sola puerta a `@ng-icons`.** `@ng-icons/core` y `@ng-icons/lucide` solo se importan en
   `iconos.ts`; las definiciones sueltas no se importan fuera del catálogo.
3. **Una sola fuente de rutas de marca.** `marca.ts` es la única fuente; las vistas usan
   `app-marca`. Las únicas rutas literales de favicon viven en `index.html`.
4. **El icono es decorativo.** `aria-hidden="true"` en el host y por defecto en la librería v31;
   el significado está en el texto o en el `aria-label` del control. La marca expone un solo nombre
   accesible por unidad.
5. **El color viene del contexto.** El wrapper no fija `fill` ni `color`; el SVG hereda
   `currentColor`.
6. **Escala cerrada 16/20/28 y trazo 2.** No se dimensionan iconos con `text-*`.
7. **Las claves son semánticas.** El nombre de la clave describe el dominio, no el dibujo.
8. **El shell conserva su estructura.** Título de la cabecera, badges y campana al final; el rol
   vive en el sidebar.
9. **Sin cambios de navegación.** No se agregan, quitan ni reordenan ítems, rutas ni guards.
10. **Un rediseño se hace en los catálogos y wrappers.** Si una feature necesita tocar `@ng-icons`,
    una ruta de asset o un tamaño ad hoc, la convención se está rompiendo.
11. **Paleta de marca y apariencia de Clerk.** El primario es `#1a5296` y la superficie `#f7faff`;
    botones, pestañas, focus rings, dashboard, inventario, tickets, compras, administración, control
    y shell usan esa paleta. Los dos logins pasan `APARIENCIA_INICIO_SESION` a Clerk
    (`colorPrimary: '#1a85b3'`, `rootBox/cardBox: 'w-full'` y `logoBox` oculto; ver §13.14). No se
    introducen colores nuevos para esas superficies fuera de la paleta sin spec; los acentos
    puntuales ya existentes no se generalizan.

## 8. Restricciones

- **Solo código de frontend.** No se modifica `backend/`, `database/`, la API, la matriz de
  permisos, las capacidades ni la autenticación; fuera de `frontend/` solo se actualiza la
  documentación de cierre indicada (`stack.md`, `AGENTS.md`, `MEMORY.md`, `roadmap.md`).
- **Sin cambios de layout general, rutas ni navegación.** Solo el encabezado del sidebar ajusta
  padding/ancho para que el contenedor del isotipo y el botón de alternancia quepan en `w-20`; el
  `<h1>` de la cabecera y los badges se conservan; no se reescriben los `title` de ruta.
- **Dos paquetes nuevos de la misma familia:** `@ng-icons/core@31.4.0` (MIT) y
  `@ng-icons/lucide@31.4.0` (ISC); no se instala `lucide-angular`, `@angular/material`, una fuente
  de iconos, un paquete de animaciones ni se mantiene la librería anterior en paralelo.
- **Sin registro global de iconos.** `provideIcons(ICONOS)` vive en los `providers` del wrapper;
  no se registra en el bootstrap, no hay un segundo mapa y no se aceptan `string` libres. No se
  reintroduce `provideLucideIcons`.
- **Sin rutas de assets en las features.** Las vistas no escriben `public/marca` ni nombres de
  archivo; solo `marca.ts` los conoce.
- **Sin emojis ni glifos de UI.** El reemplazo es completo en las superficies listadas, incluidos
  los `&times;`/`&larr;` usados como icono; no se dejan glifos «provisorios».
- **Paleta única y apariencia de Clerk.** Primario `#1a5296` y superficie `#f7faff`; no se
  introducen colores nuevos para las superficies listadas fuera de esa paleta ni variantes de
  `APARIENCIA_INICIO_SESION` sin spec. La apariencia se aplica a los dos logins.
- **El wordmark sigue siendo `<text>`.** No se convierte a curvas en esta entrega.
- **Los SVG originales no se editan.** Se copian las cuatro variantes usadas.
- **La campana de la 016 no se reabre.** Solo cambia el glifo; su contrato, servicio y panel quedan
  intactos.
- **La versión de Angular no cambia.** `@ng-icons` se fija en **31.4.0** porque la 36 exige
  Angular ≥22; la actualización de la librería queda para cuando se suba Angular.
- **El presupuesto inicial se respeta:** `ng build` por debajo de 400 kB.
- **La 029 no reabre la 016 ni altera el orden de la 015.** El roadmap se toca al cerrar, no en
  esta fase.
- **Sin secretos ni datos personales nuevos.** No se agregan tokens, correos ni configuración.

## 9. Riesgos y mitigación

| Riesgo | Probabilidad | Impacto | Mitigación |
|---|---|---|---|
| El wordmark SVG usa `<text>` y la fuente Inter no está instalada; el fallback cambia métricas y aspecto | Media | Medio | La cadena `'Inter', 'Segoe UI', 'Helvetica Neue', Arial, sans-serif` cubre Windows/macOS/Linux; verificar a `h-6` y `h-28`; si el resultado es inaceptable, convertir a curvas queda como deuda explícita, no como cambio silencioso |
| El favicon con esquinas transparentes pierde contraste en pestañas oscuras | Media | Medio | Se descarta la composición transparente: `rect` blanco `rx=14` + isotipo embebido; T2 restaura SVG/ICO y T13 verifica 16/32/48 en tema claro y oscuro |
| La apariencia de Clerk no se aplica o rompe el ancho de la tarjeta | Media | Bajo | `APARIENCIA_INICIO_SESION` con `colorPrimary: '#1a85b3'`, `logoBox` oculto y `rootBox/cardBox: 'w-full'` en los dos logins; T5 y el recorrido 4200/8080 lo verifican |
| Deriva post-T13 no registrada o build de referencia caducado | Media | Medio | La revalidación se hace sobre el árbol actual (`main-MHRH5WL5.js`, Initial ≈390,6 kB); T13 re-mide suite, `tsc` y build |
| El contenedor del isotipo no cabe en `w-20` y se recorta o pisa el botón de alternancia | Alta | Medio | Contenedor de tamaño fijo, wordmark oculto al colapsar y ajuste del padding del encabezado; prueba de `scrollWidth <= clientWidth` y revisión visual; el botón de alternancia nunca se oculta |
| Cambiar el `text-2xl` de los KPI por un icono de 28 px altera la altura o el alineado de las tarjetas | Media | Bajo | Mantener el contenedor `p-3` y una caja de icono fija; las cuatro tarjetas comparten grid y altura; revisión visual |
| El cambio de `AppComponent.titulo` a «CompuStock ERP» (único cambio de TS) rompe la prueba existente | Alta | Bajo | Actualizar `app.component.spec.ts` en la misma tarea que el cambio; AC-1 y AC-17 |
| Mover elementos de la cabecera rompe la prueba de la campana como último hijo | Media | Medio | Solo se retiran la píldora y el rol; la campana se deja como último hijo; AC-16 |
| Los dos paquetes nuevos agregan peso, licencias o transitivas inesperadas | Baja | Medio | Versiones exactas, MIT (`core`) e ISC (`lucide`), `npm ls`, lockfile y presupuesto de build (AC-18) |
| La API de `@ng-icons` 31.4.0 no coincide con Angular 18.2.14 | Baja | Alto | Peer `@angular/core >=18`; T1 compila y renderiza antes de extender; si falla, detener y consultar sin cambiar de librería |
| La versión 36 de `@ng-icons` exige Angular ≥22 y la 31.4.0 queda desactualizada | Media | Bajo | Fijar **31.4.0**, documentar la restricción en `stack.md` y revisar la librería al subir Angular; no se sube Angular en esta entrega |
| Reintroducir `@lucide/angular` o una versión incompatible repite `tmp_4_0` | Baja | Alto | La enmienda retira la librería; el lockfile y el grep de dependencias la impiden; T1 verifica el render con Angular 18.2.14 |
| Deriva futura: alguien vuelve a importar `@ng-icons` o pega un `<img>` | Media | Medio | Convención en `stack.md`/`AGENTS.md` §6, catálogo único y grep en los AC |
| Duplicar glifos para claves distintas confunde el mantenimiento | Media | Bajo | Las claves son semánticas y el mapa está documentado; se acepta que `lucidePackage`/`lucideCircleCheck` se repitan |
| Un icono queda sin `aria-hidden` y el lector anuncia ruido | Baja | Medio | La librería v31 lo pone por defecto, el wrapper lo refuerza y AC-10 lo verifica en el DOM |
| El bundle inicial supera los 400 kB | Media | Medio | Importar solo las definiciones usadas, evitar el barril del paquete y medir el build (AC-18) |

## 10. Supuestos y dependencias

- **Depende de:** la 006/007 (shell de identidad y roles), la 016 (campana y mapa de tipos) y la
  028 (hub, sin cambios). No depende de la 015.
- **Supone que** `@ng-icons/core@31.4.0` (MIT) y `@ng-icons/lucide@31.4.0` (ISC) existen en el
  registro, exportan `NgIcon`, `provideIcons`, el tipo de definición de icono y las definiciones
  `lucide*`, declaran peer `@angular/core >=18` y no agregan transitivas incompatibles.
- **Supone que** Angular se mantiene en **18.2.14**; la versión 36 de `@ng-icons` exige Angular
  ≥22 y no se adopta en esta entrega.
- **Supone que** el árbol actual ya contiene el pulido post-T13 (paleta `#1a5296`/`#f7faff`,
  `APARIENCIA_INICIO_SESION` en los logins y los ajustes de la campana), que la revalidación se
  hace sobre ese árbol y que `main-MHRH5WL5.js` (34.615 B; Initial ≈390,6 kB) es el build de
  referencia; los valores finales se registran en T13. `frontend/dist` es un artefacto y no una
  fuente de verdad.
- **Supone que** `frontend/public/` se copia a la raíz del build (comportamiento por defecto de
  Angular 18) y que las rutas `marca/...` y `favicon.*` se sirven desde ahí.
- **Supone que** los cuatro SVG de `docs/imagenes/` son la fuente de verdad de la marca y que el
  wordmark se mantiene como `<text>` (R-1).
- **Supone que** Edge está disponible para generar el `.ico` y que Pillow ya está instalado; no se
  agrega una dependencia al proyecto por el favicon.
- **Supone que** la suite de frontend se re-ejecuta sobre el árbol actual (la línea base histórica
  era 864 `SUCCESS`; el bloqueo de T1 la dejó en **867/874**) y que el bundle inicial se re-mide
  sobre `main-MHRH5WL5.js`; el valor final se registra en T13.
- **Supone que** el usuario acepta que los `title` de ruta existentes («… | CompuStock») no se
  reescriban en esta entrega; solo cambia el título base de `index.html`.
- **Aprobación requerida:** esta `spec.md` y su `plan.md` antes de tocar `frontend/` (`AGENTS.md`
  §7).

## 11. Preguntas abiertas

**Ninguna bloqueante.** Las decisiones que la aprobación debe confirmar ya están incorporadas:

1. **Librería:** `@ng-icons/core@31.4.0` + `@ng-icons/lucide@31.4.0`, no `lucide-angular` ni
   Material; `@lucide/angular` se descartó por el bloqueo `tmp_4_0` (D-1).
2. **Factorización:** catálogo semántico + wrapper tipado, con `provideIcons(ICONOS)` local y sin
   registro global (D-2/D-3).
3. **Marca:** catálogo de cuatro variantes + wrapper, assets en `public/marca/` y favicon con fondo
   blanco redondeado (`rect rx=14`), sin composición transparente (D-4/D-5).
4. **Sidebar:** isotipo directo sobre `slate-950` (sin contenedor blanco) + wordmark negativo;
   colapsado solo isotipo (D-6 y §13.15).
5. **Logins:** `logo-completo` con `h1` sr-only, `logo-completo-azul` con «Portal de control» y
   `APARIENCIA_INICIO_SESION` en Clerk (D-7).
6. **Shell:** sin píldora SaaS; rol como tercera línea del bloque de identidad del sidebar (D-8).
7. **Escala:** 16/20/28 y trazo 2 (D-9).
8. **Alcance:** solo frontend visual; sin backend, API, permisos ni cambios de layout general
   (D-11).
9. **Roadmap:** la 029 no reabre la 016 ni altera el orden de la 015 (nota inicial y AC-21).
10. **Enmienda:** el cambio a `@ng-icons` (30/Nov/2026) está aprobado; no altera el mapa semántico,
    la marca, el shell ni el alcance de la feature (D-1 y §6.5).
11. **Pulido de marca:** la paleta `#1a5296`/`#f7faff` y la apariencia de Clerk forman parte del
    sistema visual y del cierre (D-14, D-7). La revalidación se hace sobre el árbol actual.

## 12. Impacto en pruebas y documentación

### 12.1 Specs que cambian

| Archivo | Cambio |
|---|---|
| `app.component.spec.ts` | `titulo` → «CompuStock ERP» (literal de TS); nueva aserción de ausencia de la píldora, rol en `[data-testid="identidad-sidebar"]` y ausencia de «Rol:» en la cabecera; se conservan la cabecera, los badges y la campana como último hijo |
| `login.component.spec.ts` | El `h1` sr-only «CompuStock ERP» sigue satisfaciendo `toContain('CompuStock')`; **debe afirmar** `app-marca[data-variante="logo-completo"]`, el `h1` y la apariencia de Clerk (`colorPrimary: '#1a85b3'`, `rootBox/cardBox: 'w-full'` y `logoBox` oculto; ver §13.14) |
| `control-login.component.spec.ts` | **Debe afirmar** `app-marca[data-variante="logo-completo-azul"]`, el `h1` «Portal de control» y la apariencia de Clerk |
| `dashboard.component.spec.ts` | Las etiquetas KPI no cambian; **debe afirmar** al menos un `data-icono` de los KPI |
| `tickets.component.spec.ts` | Se sustituyen las 6 líneas de emoji (⏳×2, 📦×2, ✅, ⏱) por claves semánticas y `app-icono[data-icono]`; `iconoAccion` deja de ser un glifo |
| `campana-notificaciones.component.spec.ts` | Se sustituyen `🆕` y `🤝` por `data-icono="nuevo"` y `data-icono="confirmado"` |
| `ticket-detalle.component.spec.ts` | Sin cambios obligatorios; no afirma emojis; se puede añadir el `data-icono` de `exito`/`entregado` |
| `acceso-denegado.component.spec.ts` | **Debe afirmar** al menos el `data-icono` de `candado`; conserva el texto «Acceso denegado» |

La enmienda de librería **no cambia las aserciones de las vistas**: todas siguen afirmando
`data-icono`/`data-variante`; solo se reescriben el wrapper `app-icono` y su spec con
`NgIcon`/`provideIcons`. Los specs de las superficies no importan `@ng-icons`.

La enmienda de cierre se revalida sobre el árbol actual: la suite y `tsc` se re-ejecutan, el build
de referencia es `main-MHRH5WL5.js` (34.615 B; Initial ≈390,6 kB) y los valores finales se registran
en T13. El favicon con fondo blanco se verifica con los tamaños de referencia **3.686 B** (SVG) y
**5.077 B** (ICO) o un equivalente con la misma composición. El árbol tiene además churn no
semántico en specs y templates (`app`, `tickets`, `usuarios`, `errores-http`, control); no cambia
aserciones.

### 12.2 Specs nuevos

- `shared/components/icono/icono.component.spec.ts`: renderiza `<ng-icon>`; clave válida; `size`
  `'20px'` por defecto y `'28px'` explícito; `strokeWidth` 2 por defecto y explícito;
  `aria-hidden` en el host y en el icono; host `inline-flex shrink-0` y `data-icono`;
  `provideIcons(ICONOS)` local y comprobación negativa de tipo fuera del spec compilado.
- `shared/components/marca/marca.component.spec.ts`: variante válida, `src` desde el catálogo,
  `alt`, clases del `img`, host y `data-variante`.

### 12.3 Documentación

- `docs/spec/stack.md`: convención «iconos y marca solo vía catálogo + wrapper» y la paleta
  `#1a5296`/`#f7faff` con `APARIENCIA_INICIO_SESION` como parte del sistema visual.
- `AGENTS.md` §6: la misma convención, con la regla de no importar `@ng-icons` fuera de
  `iconos.ts` y no escribir rutas de marca fuera de `marca.ts`.
- `MEMORY.md` y `roadmap.md`: al cerrar, con la fila de la 029 y sin reabrir la 016.

### 12.4 Enmienda de estados de carga (02/Dic/2026)

| Archivo | Cambio |
|---|---|
| `shared/components/esqueleto/esqueleto.component.spec.ts` | **Nuevo.** Seis variantes, `filas`/`columnas`, hooks, región `role="status"`, etiqueta `sr-only`, formas `aria-hidden`, sin foco, `animate-pulse`/`motion-reduce` y sonda `@ts-expect-error`. |
| `dashboard.component.spec.ts` | Esqueleto por bloques: `tarjetas` (KPI), `tabla` (alertas) y `lista` (actividad, solo con `actividadDisponible()`); caso con `actividadDisponible()` falso que afirma la ausencia de `lista`. |
| `inventario.component.spec.ts` | Carga del catálogo con `tabla`; «Gestión» conserva su marcador y no recibe esqueleto. |
| `tickets.component.spec.ts` | Carga del tablero con `kanban`; el modal conserva «Cargando catálogos…»; refresco silencioso sin esqueleto. |
| `ticket-detalle.component.spec.ts` | Carga del detalle con `detalle`; refresco silencioso sin esqueleto. |
| `lista-ordenes.component.spec.ts` | Carga de la lista con `tabla` de ocho columnas; aviso de éxito con su propia región. |
| `frontend/src/testing/funcional/README.md` | 50 → **54** archivos: los tres specs de la 029 que faltaban (`icono.tipos.spec.ts` en Unitarios; `icono.component.spec.ts` y `marca.component.spec.ts` en Sistema/E2E) y `esqueleto.component.spec.ts` en Sistema/E2E. |
| `frontend/src/testing/README.md` | 42 → **54**. |

El detalle completo, las decisiones D-15…D-25 y los AC-22…AC-39 viven en §13. El conteo de casos
se re-mide al cerrar: la spec parte de **906** `SUCCESS` y el índice aún declara **864**.

## 13. Enmienda de estados de carga (02/Dic/2026)

> **Alcance de la enmienda.** Esta sección añade a la 029 los **esqueletos de carga** de cinco
> vistas y el componente compartido `app-esqueleto`; no reabre la marca, la iconografía, la paleta
> ni el shell. Añade **AC-22…AC-39** y **D-15…D-25**. La segunda pasada de once vistas queda
> declarada y fuera de esta entrega. No hay cambios de API, backend, modelo de datos, permisos ni
> dependencias.

### 13.1 Problema

#### 13.1.1 «Cargando…» es el único estado de carga de las vistas

Hoy la carga inicial de las cinco vistas principales se anuncia con una línea de texto centrada en
una tarjeta blanca. La tabla siguiente es el inventario literal del árbol:

| Vista (ruta) | Marcador actual | ARIA actual |
|---|---|---|
| Dashboard (`/dashboard`) | `Cargando dashboard...` | `role="status"` + `aria-live="polite"` |
| Inventario, pestaña catálogo (`/inventario`) | `Cargando catálogo...` | sin rol |
| Pedidos, tablero (`/tickets`) | `Cargando tablero…` | sin rol |
| Detalle de pedido (`/tickets/:id`) | `Cargando pedido…` | sin rol |
| Compras, lista (`/compras`) | `Cargando órdenes de compra...` | `role="status"` + `aria-live="polite"` |

El problema no es el texto en sí, sino lo que el texto **no** hace:

- **No informa de la forma del contenido.** Una línea no dice si va a llegar una tabla, un tablero de
  tres columnas o una ficha con cabecera e historial. El usuario no sabe qué está esperando.
- **No reserva espacio.** El marcador ocupa una línea; el contenido final ocupa una rejilla de KPI,
  una tabla de alertas y una lista de actividad (dashboard), una tabla de seis u ocho columnas
  (catálogo y compras), tres columnas de tarjetas (tablero) o una ficha completa (detalle). Al llegar
  la respuesta, la página da un salto vertical y el foco visual se mueve.
- **No es consistente entre vistas.** Dos de cinco anuncian con ARIA; tres no. El mismo estado del
  sistema se comunica de cinco maneras distintas.
- **No está factorizado.** Cada vista decide su padding, su borde y su tipografía. Mejorar el estado
  de carga obliga a tocar cinco plantillas y, en la segunda pasada, once más.

#### 13.1.2 Lo que ya existe y hace viable la solución

- Las cinco vistas ya tienen un indicador booleano de carga (`cargando`, `cargandoTablero`) que se
  enciende en la carga inicial, en el reintento manual y en las recargas bloqueantes de la propia
  vista. Ejemplo real: en **compras** un cambio de filtro vuelve a pedir la lista y enciende
  `cargando`; en **inventario** los filtros son locales y `cargando` solo se enciende en la carga y
  tras una transición del catálogo. El refresco silencioso de la 028 **no** lo enciende. La nueva
  pieza se engancha exactamente donde ya está el texto.
- `shared/components/` aloja los wrappers de la 029 (`app-icono`, `app-marca`), con el patrón
  standalone + `OnPush` + `input()` + hooks `data-*` que esta enmienda reutiliza.
- Tailwind 3.4 trae `animate-pulse` y la variante `motion-reduce` sin configuración adicional; no
  hace falta una librería de esqueletos ni CSS propio.
- La suite de frontend ya cubre las cinco vistas, el refresco silencioso de la 028 y el dashboard
  busca su indicador de carga por `[role="status"]`; el cambio puede conservar esos contratos.
- El proyecto ya usa `sr-only` y `aria-live="polite"` en varios puntos (shell, campana, avisos de
  éxito), así que la pauta de accesibilidad no es nueva.

#### 13.1.3 Lo que no se toca

Esta enmienda **no** es una reescritura de la carga: no hay cambios de contrato, de rutas ni de
lógica. Los estados vacíos, los errores, los reintentos, los filtros y los avisos de éxito se
conservan tal como están. Solo cambia **qué se pinta mientras el indicador de carga de una vista está
encendido**.

### 13.2 Objetivo

Que la carga inicial de las cinco vistas principales se perciba como la llegada del contenido y no
como una espera a ciegas, con una sola pieza compartida y accesible.

Al cierre:

1. **Las cinco vistas muestran un esqueleto** con la silueta del contenido que va a llegar (rejilla de
   tarjetas, tabla, tablero, ficha y lista; `formulario` queda para la segunda pasada), en el mismo
   lugar donde hoy está el texto. El dashboard se compone de **un bloque por sección**: KPI, alertas
   y actividad (esta última solo cuando la vista ya sabe que está disponible).
2. **Existe un componente compartido** `app-esqueleto` con seis variantes (`tarjetas`, `tabla`,
   `lista`, `detalle`, `formulario` y `kanban`), tipado y sin CSS propio; ninguna vista define su
   propio marcador para el bloque principal.
3. **Accesibilidad:** **cada instancia** expone **una** región `role="status"` con `aria-live="polite"`
   y la etiqueta `sr-only` del bloque; la unidad es el bloque, no la vista. Las cajas son decorativas
   y no se leen; el esqueleto no recibe foco y respeta `prefers-reduced-motion`. El anuncio efectivo
   al montar depende del lector: es un riesgo aceptado (R-EC-6) y la información queda disponible en
   el árbol de accesibilidad y en la navegación.
4. **Menos salto de layout:** el bloque de contenido deja de colapsar a una línea; la cabecera y los
   controles que ya están fuera del bloque de carga no se mueven.
5. **Sin efectos colaterales:** no cambia el contrato, no hay dependencias nuevas, la suite y el
   build quedan verdes y el 8080 reconstruido refleja la enmienda.
6. **La segunda pasada es aditiva:** las once vistas restantes podrán cubrirse reutilizando
   `app-esqueleto` y sus variantes, sin rehacer el componente.

### 13.3 Alcance

#### 13.3.1 Dentro de alcance

- **Componente compartido `app-esqueleto`** en `frontend/src/app/shared/components/esqueleto/`
  (`esqueleto.component.ts`, `esqueleto.component.html` y `esqueleto.component.spec.ts`): standalone,
  `ChangeDetectionStrategy.OnPush`, `input()`/`computed()`, solo Tailwind, sin `NgModule` y sin
  `styles`/`styleUrl`.
- **Contrato de entradas:** `variante` (unión cerrada de seis valores), `filas`, `columnas` y
  `etiqueta` (obligatoria); hooks `data-variante` y `data-esqueleto-pieza` (y
  `data-esqueleto-tarjeta` para las tarjetas internas del tablero) para las pruebas.
- **Reemplazo del marcador de carga** en las cinco vistas de la primera pasada:

  | Vista | Archivos |
  |---|---|
  | Dashboard | `frontend/src/app/features/dashboard/dashboard.component.{ts,html}` |
  | Inventario (pestaña catálogo) | `frontend/src/app/features/inventario/inventario.component.{ts,html}` |
  | Pedidos (tablero) | `frontend/src/app/features/tickets/tickets.component.{ts,html}` |
  | Detalle de pedido | `frontend/src/app/features/tickets/ticket-detalle.component.{ts,html}` |
  | Compras (lista de órdenes) | `frontend/src/app/features/compras/lista-ordenes/lista-ordenes.component.{ts,html}` |

- **Pruebas:** spec nuevo del componente y actualización de los cinco specs de vista; actualización
  de los índices de `frontend/src/testing/`.
- **Documentación de cierre:** `MEMORY.md` y la fila de la 029 en `roadmap.md`, al cerrar.

#### 13.3.2 Fuera de alcance de esta pasada

- **Las once vistas restantes**, que quedan para la segunda pasada (§13.12): sedes, departamentos,
  usuarios, dashboard SaaS, instituciones, capacidades, administradores del panel SaaS, necesidades
  de compra, nueva orden de compra, recepción de bodega y detalle de producto.
- **Los subpaneles pequeños**, que conservan su texto actual: «Cargando el listado de gestión...»
  (pestaña Gestión de inventario), «Cargando filtros...» y «Cargando historial...» (inventario),
  «Cargando catálogos…» (modal de alta del tablero), «Cargando notificaciones…» (campana) y
  «Cargando identidad» (shell).
- **El login** (institucional y de control): su estado de carga lo resuelve la UI prebuilt de Clerk;
  no hay marcador propio que sustituir.
- **Los estados vacíos, los errores, los reintentos y los avisos de éxito.** Conservan sus
  componentes y su semántica actuales; no se convierten en esqueletos.
- **Cambios de layout, navegación, rutas, guards o filtros.** La barra de filtros del tablero sigue
  renderizándose con el contenido cargado, como hoy.
- **Animaciones nuevas, barras de progreso globales, spinners de ruta o un sistema de theming.** Solo
  se usa `animate-pulse` de Tailwind.
- **Backend, base de datos, API, matriz de permisos, capacidades y autenticación.** No se toca código
  fuera de `frontend/`; solo la documentación de cierre indicada.
- **Dependencias nuevas.** El esqueleto se escribe con Tailwind; no se instala una librería de
  esqueletos, un paquete de animaciones ni iconos.
- **La segunda pasada.** No se planifica ni se ejecuta aquí.

### 13.4 Decisiones (D-15…D-25)

#### D-15 — Un componente compartido con seis variantes, no un marcador por vista

Se crea `app-esqueleto` en `shared/components/esqueleto/` con las variantes `tarjetas`, `tabla`,
`lista`, `detalle`, `formulario` y `kanban`. Las vistas consumen la variante que corresponde a su
contenido y ajustan `filas`/`columnas`; no escriben divs, paddings ni grises propios.

**Por qué:** el estado de carga es el mismo problema en todas las vistas y se resuelve una vez. La
segunda pasada agrega consumidores, no código nuevo. Un marcador por vista repetiría la misma
estructura con clases distintas y volvería a dispersar el rediseño de la carga.

**Alternativas descartadas:** un único esqueleto genérico de líneas para todas las vistas — no
representa la forma del contenido y el salto de layout persiste; un esqueleto por vista — duplicación
y cinco lugares que corregir.

#### D-16 — Contrato tipado: variante cerrada, contadores, etiqueta obligatoria y hooks estables

`app-esqueleto` expone:

- `variante`: unión cerrada `'tarjetas' | 'tabla' | 'lista' | 'detalle' | 'formulario' | 'kanban'`,
  obligatoria; un valor fuera de la unión no compila.
- `filas`: número de piezas repetidas (tarjetas, filas de tabla, filas de lista, bloques de detalle,
  pares del formulario, tarjetas por columna del tablero). Tiene valor por defecto por variante.
- `columnas`: número de columnas de la rejilla, de la tabla o del tablero; se ignora en las variantes
  que no la usan. Tiene valor por defecto por variante (incluida `lista`, que la ignora).
- `etiqueta`: texto obligatorio que describe **qué bloque se está cargando**.

El host publica `data-variante`; cada pieza repetida lleva `data-esqueleto-pieza` y el tablero usa
además `data-esqueleto-tarjeta` en las tarjetas internas. Los conteos esperados por variante se fijan
en §13.6.2, para que las pruebas no dependan de la geometría.

**Por qué:** la unión cerrada evita variantes inventadas y errores que solo aparecen en runtime. La
etiqueta obligatoria impide un esqueleto mudo para lectores de pantalla. Los contadores permiten
adaptar la silueta a la vista sin duplicar plantillas. Los hooks `data-*` repiten la decisión D-13 de
la 029: la prueba afirma el contrato, no el dibujo.

**Alternativas descartadas:** `variante: string` — cualquier texto compila y el error se descubre al
renderizar; un `config` libre por vista — más superficie y sin valores por defecto.

#### D-17 — Esqueleto propio con Tailwind; sin librería, sin CSS quemado y con mapa estático de clases

Las formas se construyen con `div`s y clases utilitarias de Tailwind (`animate-pulse`,
`motion-reduce:animate-none`, `rounded`, `bg-slate-200`/`bg-slate-300`). No se instala
`ngx-skeleton-loader` ni una librería de animaciones, y no se escribe un `@keyframes` nuevo. El
mapeo de `columnas` a clases de rejilla es un **mapa estático con las clases completas**
(`md:grid-cols-2`, `md:grid-cols-3`, `md:grid-cols-4`, …): nunca se construye por interpolación
(`md:grid-cols-${n}`), porque el JIT de Tailwind no ve las clases dinámicas y las purga del build.

**Por qué:** la pieza es pequeña, debe cumplir la accesibilidad del proyecto y no justifica una
dependencia; además el proyecto prohíbe CSS quemado en templates y `styles: []`. Tailwind ya trae el
pulso y la variante de movimiento reducido. El mapa estático garantiza que el build de producción
conserve las clases que la vista usa.

**Alternativas descartadas:** una librería de esqueletos — peso, API ajena y un `aria` que habría que
corregir igual; un shimmer con CSS propio — sale de Tailwind y añade una animación que el sistema no
tiene.

#### D-18 — Sustitución en el mismo bloque, sin overlay ni spinner, con una instancia por bloque

El esqueleto ocupa **el mismo lugar** y el mismo contenedor que el marcador de texto: dentro del
`@if` de carga de cada vista, con el ancho disponible y, cuando existe, la misma rejilla que el
contenido final. No se superpone al contenido, no se muestra encima de datos previos y no convive con
un spinner.

La unidad es el **bloque de contenido**, no la vista: una vista con varias secciones compone **una
instancia por bloque**. El dashboard usa tres: `tarjetas` para los 4 KPI, `tabla` para las alertas de
stock y `lista` para la actividad reciente (esta última solo si la vista ya conoce que la sección
está disponible). Inventario, tablero, detalle y compras usan una instancia cada uno.

**Por qué:** el objetivo es que cada bloque no colapse; un overlay complica el foco, el scroll y la
accesibilidad, y un spinner vuelve a ser una línea. Una sola instancia de `tarjetas` de seis piezas
no representa el dashboard real (KPI + tabla ancha + lista). La sustitución por bloque mantiene el
cambio acotado y reversible.

**Alternativas descartadas:** un overlay translúcido sobre el contenido anterior — no aplica a la
carga inicial (no hay contenido anterior) y ensucia el refresco; una instancia única para todo el
dashboard — no representa la tabla de alertas ni la lista de actividad.

#### D-19 — Solo con la carga que enciende el indicador; nunca con el refresco silencioso de la 028

El esqueleto se muestra mientras el indicador de la vista esté encendido (`cargando`,
`cargandoTablero`). El refresco silencioso que introdujo la 028 **no** enciende ese indicador, así
que no muestra esqueleto ni hace parpadear la vista.

**Por qué:** la 028 estableció que una invalidación silenciosa conserva datos, filtros, orden, scroll y
diálogos sin estado de carga. Un esqueleto en ese camino rompería la norma y produciría parpadeos en
cada evento SSE. No se cambia ningún signal ni el comportamiento de refresco; solo se cambia lo que
se pinta cuando el indicador ya está encendido.

**Alternativas descartadas:** mostrar el esqueleto durante cualquier relectura — parpadeo y pérdida
de contexto; un tiempo mínimo artificial — añade espera y no está pedido.

#### D-20 — Accesibilidad: una región de estado por instancia, etiqueta propia y cajas decorativas

**Cada instancia** de `app-esqueleto` es una **única** región `role="status"` con
`aria-live="polite"`. Su único contenido accesible es un texto `sr-only` igual a `etiqueta`. Todas
las formas viven dentro de un subárbol `aria-hidden="true"`. No hay descendientes enfocables: ni
enlaces, ni botones, ni campos, ni `tabindex`.

**No se usa `aria-busy` en la región viva.** Un `aria-busy="true"` en una región viva puede diferir
su anuncio hasta que pase a `false`; como el componente se destruye al terminar la carga, ese `false`
nunca llega y el anuncio podría no producirse. Si en el futuro hace falta `aria-busy`, irá en un
contenedor decorativo **no vivo**, nunca en la región que debe anunciar. **Cambio respecto de la
primera redacción:** se retira `aria-busy` de la región viva por esta razón.

Una vista puede tener **varias instancias** (una por bloque) y **otras regiones legítimas** (por
ejemplo, el aviso de éxito de compras); cada una anuncia lo suyo y no se fusionan.

**Por qué:** un esqueleto con cien cajas no debe generar cien anuncios. La etiqueta específica
(«Cargando alertas de stock») informa qué bloque llega; las cajas son decoración y se ocultan al
lector. Al no haber foco dentro, el orden de tabulación no cambia. La unidad de anuncio es el bloque
porque el dashboard tiene tres secciones con contenidos distintos.

**Alternativas descartadas:** un `aria-label` por pieza — ruido y atributos inventados; ocultar todo
el esqueleto a los lectores — se pierde el anuncio de carga.

#### D-21 — Movimiento reducido y paleta neutra

Las formas usan `animate-pulse` y `motion-reduce:animate-none`; con `prefers-reduced-motion: reduce`
no hay pulso. Los tonos son neutros (`bg-slate-200` para superficies y `bg-slate-300` para barras de
texto) sobre fondo blanco o `bg-slate-50`; no se introducen colores de marca nuevos.

**Por qué:** el pulso no es información imprescindible y debe poder apagarse. La paleta neutra evita
que el esqueleto compita con los colores de estado de la vista y garantiza que se distinga del fondo
sin depender del color para comunicar la carga (lo hace la etiqueta). El contraste de las formas no
es un requisito de WCAG 1.4.11 porque el esqueleto es decorativo y la información la porta la
etiqueta; aun así no se usan tonos más claros que `slate-200`, para que las formas se vean sobre el
fondo blanco y `slate-50`.

**Alternativas descartadas:** animar con `animate-bounce` o `animate-spin` — más movimiento y fuera
de la escala visual; grises más claros (`slate-100`) — se pierden sobre el fondo blanco.

#### D-22 — La etiqueta conserva la base del texto actual y añade el objeto del bloque

Las etiquetas nuevas son «Cargando indicadores», «Cargando alertas de stock», «Cargando actividad
reciente», «Cargando catálogo de insumos», «Cargando tablero de pedidos», «Cargando pedido» y
«Cargando órdenes de compra». **«Cargando dashboard...» es el marcador antiguo que desaparece
(§13.6.4), no una etiqueta nueva.** Conservan la base del texto que el usuario ya conoce; donde el
texto era genérico se añade el objeto («de insumos», «de pedidos») para que el anuncio sea
inequívoco. No se inventa vocabulario nuevo y se eliminan los puntos suspensivos, que en un lector de
pantalla se leen como pausas.

**Por qué:** no cambia el significado para quien usa el producto, el mensaje sigue siendo específico
y las aserciones existentes que buscan «Cargando tablero» o «Cargando pedido» para comprobar que el
refresco silencioso no muestra el marcador siguen siendo válidas.

**Alternativas descartadas:** textos nuevos («Preparando el tablero») — cambio de vocabulario no
pedido; una etiqueta genérica «Cargando» — no distingue qué bloque llega.

#### D-23 — Sin cambios de contrato ni de dependencias; la segunda pasada no rehace el componente

La enmienda es exclusivamente de `frontend/`. No toca `backend/`, `database/`, la API, la matriz de
permisos, las rutas, los guards ni `package.json`. Las seis variantes se entregan en esta pasada
aunque solo cinco se consuman ahora (el dashboard usa `tarjetas`, `tabla` y `lista`): `formulario`
queda cubierta por el spec del componente y es el contrato que la segunda pasada necesitará.

**Por qué:** es un incremento de accesibilidad y de presentación; mantenerlo acotado reduce el riesgo
antes del Hito 2 y evita reabrir contratos cerrados. Entregar las seis variantes evita reabrir el
componente en la segunda pasada y no agrega dependencias: son ramas de la misma plantilla. Las
variantes sin consumidor se prueban en el spec del wrapper, así que no quedan como código muerto sin
cobertura.

**Alternativas descartadas:** entregar solo las variantes usadas y añadir dos después — más cercano
al alcance mínimo, pero reabre el componente y su contrato en la segunda pasada; aprovechar para
rediseñar los estados vacíos o la navegación — alcance no pedido y superficie de regresión.

#### D-24 — La convención vive en la spec y en los índices; no se declara norma con la migración a medias

En esta pasada no se agrega la convención a `docs/spec/stack.md` ni a `AGENTS.md`. Queda documentada
en esta enmienda y en los índices de pruebas; al cerrar la segunda pasada, si la cobertura es
completa, se propone su promoción a `stack.md` §1.6 y `AGENTS.md` §6.

**Por qué:** declarar norma «toda carga inicial usa `app-esqueleto`» mientras once vistas siguen con
texto produciría una norma que el propio árbol incumple. La 029 pudo declarar su convención de marca
porque el reemplazo fue completo; aquí la migración es por pasadas.

**Alternativas descartadas:** declararla ahora — un agente o una skill la leería como obligación y
encontraría once excepciones no documentadas.

#### D-25 — Las pruebas afirman la variante y las piezas, no la geometría

Los specs verifican `data-variante`, la etiqueta, la región de estado y el número de
`data-esqueleto-pieza`; no afirman alturas, colores exactos ni el dibujo de cada caja.

**Por qué:** si mañana se ajusta el pulso o el tono, la prueba sigue midiendo el contrato. Afirmar
píxeles ata la suite a una implementación y la vuelve frágil.

**Alternativas descartadas:** snapshots de DOM o capturas — ruidosos y ajenos al comportamiento.

### 13.5 Criterios de aceptación (AC-22…AC-39)

> **Revisión `@reviewer` (02/Dic/2026):** **APROBADO** para AC-22…AC-36. **Enmienda EC cerrada**
> (02/Dic/2026) con AC-37 (recorrido 4200) y AC-38 (humo 8080) confirmados por el usuario; AC-39 se
> acredita con los índices y el cierre documental. **029 cerrada** con AC-1…AC-21 validados por el
> usuario y AC-22…AC-39 completos.

#### Bloque EC-A — Componente compartido

- [x] **AC-22 (EC-1)** DADO el frontend, ENTONCES existe `app-esqueleto` en
      `frontend/src/app/shared/components/esqueleto/` como componente standalone con
      `ChangeDetectionStrategy.OnPush`, `input()`/`computed()` y plantilla resuelta **solo con
      Tailwind**; no hay `NgModule`, no hay `styles`/`styleUrl`. Ninguna de las cinco vistas define su
      propio marcador para el **bloque principal** de §13.6.4; los subpaneles (Gestión, filtros,
      historial y catálogos del modal) conservan los suyos.
  - **Verificación prevista:** lectura de los tres archivos del componente; grep de `@NgModule`,
    `styles` y `styleUrl` en `shared/components/esqueleto/`; `git diff` de las cinco plantillas para
    confirmar que los subpaneles no cambian; `ng build`.
  - **Evidencia (02/Dic/2026):** `esqueleto.component.ts`, `esqueleto.component.html` y `esqueleto.ts`
    en `shared/components/esqueleto/`; standalone y `OnPush`, `input()`/`computed()`, plantilla solo
    con Tailwind; decorador sin `@NgModule`, `styles` ni `styleUrl`; `ng build` limpio y specs de
    las cinco vistas en verde (T14–T19).

- [x] **AC-23 (EC-2)** DADO `<app-esqueleto>`, ENTONCES acepta `variante` (seis valores, obligatoria),
      `filas` y `columnas` (numéricas, con valor por defecto por variante) y `etiqueta` (texto
      obligatorio); el host expone `data-variante`, las piezas repetidas `data-esqueleto-pieza` y el
      tablero `data-esqueleto-tarjeta`; una `variante` fuera de la unión **no compila**.
  - **Verificación prevista:** `esqueleto.component.spec.ts` con las seis variantes, valores por
    defecto y explícitos; sonda negativa con `// @ts-expect-error` sobre
    `const varianteInvalida: VarianteEsqueleto = 'desconocida';`; `npx tsc -p tsconfig.spec.json
    --noEmit` debe pasar y **falla** si la unión se relaja (la directiva queda sin usar).
  - **Evidencia (02/Dic/2026):** `esqueleto.component.spec.ts` cubre las seis variantes, valores por
    defecto y explícitos, los hooks y la sonda `@ts-expect-error`;
    `npx tsc -p tsconfig.spec.json --noEmit` en verde (T14).

- [x] **AC-24 (EC-3)** DADO **una instancia** de `app-esqueleto` renderizada, ENTONCES su host es
      **una** región `role="status"` con `aria-live="polite"` y **sin** `aria-busy`; su único
      contenido accesible es un texto `sr-only` exactamente igual a `etiqueta`; todas las formas
      están dentro de un subárbol `aria-hidden="true"`; no hay otra región `role="status"` anidada ni
      descendientes enfocables (`a`, `button`, `input`, `select`, `textarea`, `[tabindex]`), y no hay
      texto visible. La vista puede tener otras regiones legítimas (avisos de éxito) y varias
      instancias, una por bloque.
  - **Verificación prevista:** spec por instancia con `host.matches('[role="status"]')`,
    `host.hasAttribute('aria-busy') === false`, `querySelectorAll('[role="status"]')` dentro del host
    igual a 0 (no anidadas), comparación del texto `sr-only`, recorrido del subárbol `aria-hidden` y
    conteo de descendientes enfocables; recorrido de teclado en 4200.
  - **Evidencia (02/Dic/2026):** spec por instancia en verde: host `role="status"` sin `aria-busy`,
    `aria-live="polite"`, texto `sr-only` igual a `etiqueta`, subárbol `aria-hidden` y cero
    descendientes enfocables. El recorrido de teclado quedó confirmado en AC-37.

- [x] **AC-25 (EC-4)** DADO el esqueleto, ENTONCES las formas usan `animate-pulse` y
      `motion-reduce:animate-none`; no se agrega `@keyframes` ni una animación propia. Con
      `prefers-reduced-motion: reduce` emulado en DevTools, no hay pulso.
  - **Verificación prevista:** DOM de clases; DevTools → Rendering → «Emulate CSS media feature
    prefers-reduced-motion: reduce»; grep de `@keyframes` en `styles.scss` y en el componente.
  - **Evidencia (02/Dic/2026):** spec del componente afirma `animate-pulse` y
    `motion-reduce:animate-none`; sin `@keyframes` propio. La emulación de movimiento reducido quedó
    confirmada en AC-37.

- [x] **AC-26 (EC-5)** DADO cada variante de §13.6.2, ENTONCES reproduce la rejilla y el número de
      piezas del contenido que sustituye: `tarjetas` en rejilla; `tabla` con cabecera y filas del
      número de columnas declarado; `lista` con filas de línea principal y secundaria; `detalle` con
      cabecera, bloques y franja; `formulario` con pares etiqueta+campo; y `kanban` con columnas y
      tarjetas. Las formas son neutras (`bg-slate-200`/`bg-slate-300` sobre blanco o `slate-50`), sin
      tonos más claros ni colores nuevos, y a 320 px no hay desborde horizontal de la página.
  - **Verificación prevista:** spec de conteo de piezas por variante y por hook; inspección visual a
    320, 768 y 1366 px; inspector de estilos.
  - **Evidencia (02/Dic/2026):** spec de conteo por variante y hooks en verde; formas
    `bg-slate-200`/`bg-slate-300` y sin colores nuevos. La inspección a 320/768/1366 px quedó
    confirmada en AC-37.

#### Bloque EC-B — Vistas

- [x] **AC-27 (EC-6)** DADO `/dashboard` con `cargando()` verdadero, ENTONCES se ven
      `app-esqueleto[data-variante="tarjetas"]` con etiqueta «Cargando indicadores» y
      `app-esqueleto[data-variante="tabla"]` con etiqueta «Cargando alertas de stock». Si
      `actividadDisponible()` es verdadero (por ejemplo, en un reintento con datos previos), también
      `app-esqueleto[data-variante="lista"]` con «Cargando actividad reciente»; si es **falso**, **no**
      se renderiza el bloque `lista` y solo desaparecen los dos fijos. Al resolverse la lectura
      desaparecen los esqueletos que estén; el selector `[role="status"]` del caso «AC-15: durante la
      carga identifica el estado pendiente» de la Feature 009 sigue encontrando **al menos una región
      por bloque visible** durante la carga y ninguna después; el refresco silencioso de la 028 no
      los muestra.
  - **Verificación prevista:** `dashboard.component.spec.ts` (caso de la Feature 009 actualizado; caso
    nuevo de reintento con datos previos que afirma el bloque `lista`; caso de primera carga con
    `actividadDisponible()` falso que afirma la ausencia de
    `app-esqueleto[data-variante="lista"]`); recorrido en 4200.
  - **Evidencia (02/Dic/2026):** `dashboard.component.spec.ts` cubre los bloques `tarjetas`, `tabla`
    y `lista` condicional, la ausencia de `lista` con `actividadDisponible()` falso y la desaparición
    tras la carga; suite completa en verde (T15). El recorrido visual quedó confirmado en AC-37.

- [x] **AC-28 (EC-7)** DADO `/inventario` en la pestaña «Existencias» con `cargando()` verdadero,
      ENTONCES `app-esqueleto[data-variante="tabla"]` con seis columnas y etiqueta «Cargando catálogo
      de insumos» ocupa el lugar de la tabla; los filtros y la cabecera no cambian. La pestaña
      «Gestión» conserva «Cargando el listado de gestión...» y **no** recibe esqueleto; los filtros y
      el historial conservan sus marcadores.
  - **Verificación prevista:** `inventario.component.spec.ts` (caso nuevo de carga del catálogo y caso
    nuevo «Gestión conserva su marcador de texto y no recibe esqueleto»); recorrido en 4200.
  - **Evidencia (02/Dic/2026):** `inventario.component.spec.ts` cubre catálogo con `tabla` de seis
    columnas y «Gestión» sin esqueleto; suite en verde (T16). El recorrido visual quedó confirmado en
    AC-37.

- [x] **AC-29 (EC-8)** DADO `/tickets` con `cargandoTablero()` verdadero, ENTONCES se ve
      `app-esqueleto[data-variante="kanban"]` con tres columnas y etiqueta «Cargando tablero de
      pedidos»; el modal de alta conserva «Cargando catálogos…» y no recibe esqueleto; el refresco
      silencioso no lo muestra.
  - **Verificación prevista:** `tickets.component.spec.ts` (caso de carga inicial con `kanban`; caso
    o aserción de que el modal conserva «Cargando catálogos…» y no contiene `app-esqueleto`; caso de
    refresco silencioso existente en verde); recorrido en 4200 con el modal abierto.
  - **Evidencia (02/Dic/2026):** `tickets.component.spec.ts` cubre tablero `kanban`, modal sin
    esqueleto y refresco silencioso; suite en verde (T17). El recorrido visual quedó confirmado en
    AC-37.

- [x] **AC-30 (EC-9)** DADO `/tickets/:id` con `cargando()` verdadero, ENTONCES se ve
      `app-esqueleto[data-variante="detalle"]` con etiqueta «Cargando pedido»; el enlace «Volver al
      tablero» sigue visible; el refresco silencioso no lo muestra.
  - **Verificación prevista:** `ticket-detalle.component.spec.ts` (caso de carga inicial y caso de
    refresco existente en verde); recorrido en 4200.
  - **Evidencia (02/Dic/2026):** `ticket-detalle.component.spec.ts` cubre detalle con `detalle` y
    refresco silencioso; suite en verde (T18). El recorrido visual quedó confirmado en AC-37.

- [x] **AC-31 (EC-10)** DADO `/compras` con `cargando()` verdadero, ENTONCES se ve
      `app-esqueleto[data-variante="tabla"]` con ocho columnas y etiqueta «Cargando órdenes de
      compra»; la cabecera y los filtros conservan su comportamiento. El aviso de éxito de `?exito=`
      mantiene **su propia** región `role="status"` y puede convivir con el esqueleto sin fusionarse:
      cada uno anuncia lo suyo.
  - **Verificación prevista:** `lista-ordenes.component.spec.ts` (caso de carga inicial; caso con
    `?exito=creada` en vuelo que afirma dos regiones distintas —aviso y esqueleto— y sus textos);
    recorrido en 4200.
  - **Evidencia (02/Dic/2026):** `lista-ordenes.component.spec.ts` cubre tabla de ocho columnas y las
    dos regiones (`?exito=creada` + esqueleto); suite en verde (T19). El recorrido visual quedó
    confirmado en AC-37.

- [x] **AC-32 (EC-11)** DADO el árbol, ENTONCES los cinco **literales antiguos** de §13.6.4 ya no
      aparecen en las cinco plantillas; las **etiquetas nuevas** de §13.6.4 aparecen en la plantilla
      que corresponde; las once vistas restantes y los subpaneles conservan sus textos y **no**
      reciben esqueleto.
  - **Verificación prevista:** grep negativo de los cinco literales exactos **solo sobre las cinco
    plantillas** de §13.6.4 (no sobre todo el repo, porque la tabla de §13.6.4 contiene los
    literales): («Cargando dashboard...», «Cargando catálogo...», «Cargando tablero…», «Cargando
    pedido…», «Cargando órdenes de compra...»); grep positivo de las etiquetas nuevas («Cargando
    indicadores», «Cargando alertas de stock», «Cargando actividad reciente», «Cargando catálogo de
    insumos», «Cargando tablero de pedidos», «Cargando pedido», «Cargando órdenes de compra»); grep
    de «Cargando» contra la lista permitida de §13.13.3.
  - **Evidencia (02/Dic/2026):** grep negativo de los cinco literales **solo** sobre las cinco
    plantillas sin resultados; etiquetas nuevas presentes; las once vistas restantes y los
    subpaneles conservan sus textos (T20).

#### Bloque EC-C — Integridad y cierre

- [x] **AC-33 (EC-12)** DADO un frame de la 028, ENTONCES las vistas que se refrescan con el hub
      (dashboard, tablero y detalle) no encienden su indicador ni muestran el esqueleto; inventario y
      compras, que no tienen refresco silencioso, conservan su comportamiento actual. Las pruebas
      que afirman `cargando() === false` y `not.toContain('Cargando …')` siguen verdes sin cambios de
      comportamiento.
  - **Verificación prevista:** `ng test` de `dashboard.component.spec.ts`,
    `tickets.component.spec.ts` y `ticket-detalle.component.spec.ts`.
  - **Evidencia (02/Dic/2026):** `ng test` completo **934 SUCCESS / 0 failed**; los casos de refresco
    silencioso de dashboard, tablero y detalle siguen verdes sin cambios de comportamiento (T20).

- [x] **AC-34 (EC-13)** DADO el cambio, ENTONCES `backend/`, `database/`, `package.json`,
      `package-lock.json`, la matriz de permisos y `/openapi.json` no cambian; no hay dependencias
      nuevas.
  - **Verificación prevista:** `git diff --stat`, `git status` y `/openapi.json` con **79**
    operaciones.
  - **Evidencia (02/Dic/2026):** `git diff --stat` sin cambios en `backend/`, `database/`,
    `package.json` ni `package-lock.json`; `/openapi.json` con **79** operaciones (T20).

- [x] **AC-35 (EC-14)** `ng test --watch=false --browsers=ChromeHeadless` (con `CHROME_BIN` apuntando a
      Edge) termina en verde, con el spec nuevo del componente y las actualizaciones de las cinco
      vistas; sin fallos ni specs omitidos por error.
  - **Verificación prevista:** salida completa de `ng test`; conteo de `SUCCESS` y `FAILED`.
  - **Evidencia (02/Dic/2026):** `npx ng test --watch=false --browsers=ChromeHeadless` con
    `CHROME_BIN` a Edge: **934 SUCCESS / 0 failed** (54 specs), sin specs omitidos por error.

- [x] **AC-36 (EC-15)** `ng build` compila sin errores ni advertencias de presupuesto; la fila
      **`Initial Total`** de la tabla de bundles se mantiene por debajo de **400 kB** (línea base
      **391,34 kB** del build del 02/Dic/2026, cuyo chunk principal es `main-D5N37BYW.js`) y el hash
      resultante se registra. El umbral se mide sobre el total inicial, no sobre `main` aislado.
  - **Verificación prevista:** `ng build`; tabla de bundles (columna `Initial Total`); `git diff` de
    `package.json` y `package-lock.json`.
  - **Evidencia (02/Dic/2026):** `ng build` limpio; `main-CZNKOMAE.js` y `Initial Total`
    **391,83 kB** (< 400 kB); `package.json`/`package-lock.json` sin cambios (T20).

- [x] **AC-37 (EC-16)** El recorrido funcional en **4200** cubre la matriz de §13.9.4 —dashboard,
      inventario, tickets y detalle con Administrador, Bodeguero y Solicitante; `/compras` solo con
      Administrador; el Superadmin no recorre ninguna de las cinco— a 1366, 1024 y 320 px, con red
      limitada (Slow 3G) y movimiento reducido emulado. El esqueleto aparece en cada bloque, sin
      elementos enfocables dentro, sin errores en consola y sin un salto perceptible de la cabecera de
      la vista.
  - **Verificación prevista:** recorrido manual del usuario con la matriz de §13.9.4; confirmación y
    capturas o video; consola limpia.
  - **Evidencia (02/Dic/2026):** recorrido del usuario confirmado en **4200 y 8080** (sesión Admin
    `admin020.test+clerk_test@example.com` en 8080), con los roles de §13.9.4 (`/compras` solo con
    Administrador; el Superadmin no recorre las cinco) y viewports **320×800, 1024×768 y
    1366×768**. Sin overflow horizontal (`scrollWidth == clientWidth` en 320, 1024 y 1366), **0**
    elementos enfocables dentro del esqueleto y `animationName: none` con
    `prefers-reduced-motion: reduce`. Capturas e inspección con Slow 3G: dashboard `tarjetas`
    («Cargando indicadores») + `tabla` («Cargando alertas de stock»), sin `lista` en la primera
    carga; inventario «Cargando catálogo de insumos»; tickets «Cargando tablero de pedidos»; detalle
    «Cargando pedido» con «Volver al tablero» fuera; compras «Cargando órdenes de compra». Consola
    limpia.

- [x] **AC-38 (EC-17)** Tras `docker compose -f docker-compose.yml build frontend` y
      `up -d --force-recreate frontend`, el **8080** sirve el build nuevo (hash del bundle registrado)
      y el esqueleto aparece en las cinco vistas; humo autenticado básico.
  - **Verificación prevista:** ID de imagen, hash del bundle y confirmación del recorrido de humo.
  - **Evidencia (02/Dic/2026):** imagen **`144e591a3727`**, `index.html` 200, bundle
    **`main-CZNKOMAE.js`** servido (34.615 B, SHA-256
    `9a67db0b248bf91aeaaed42c0f0bc456a3672ae1fe89186f037e960dbab4cd1b`) y contenedor healthy. Humo
    autenticado en 8080 como Administrador: las cinco vistas muestran su esqueleto —dashboard con
    dos bloques (`tarjetas` + `tabla`, sin `lista`), inventario, tickets, detalle `/tickets/1` y
    compras— sobre el bundle nuevo, con 0 elementos enfocables y sin overflow horizontal a
    320/1024/1366.

- [x] **AC-39 (EC-18)** Hoy hay **53** specs bajo `frontend/src/app`; con
      `esqueleto.component.spec.ts` pasan a **54**. `frontend/src/testing/funcional/README.md` declara
      **50** (le faltan los tres specs de la 029: `icono.component.spec.ts`, `icono.tipos.spec.ts` y
      `marca.component.spec.ts`) y debe pasar a **54** con las cuatro filas nuevas:
      `icono.tipos.spec.ts` en **Unitarios**; `icono.component.spec.ts`,
      `marca.component.spec.ts` y `esqueleto.component.spec.ts` en **Sistema/E2E** (specs de
      componente con DOM). `frontend/src/testing/README.md` declara **42** y debe pasar a **54**. El
      conteo de casos se re-mide al cerrar: la spec parte de **906** `SUCCESS` y el índice aún declara
      **864**; se registra el valor final en ambos. Al cerrar se actualizan `MEMORY.md` y
      `roadmap.md`, y la §13.5 queda con la evidencia de cada AC. La segunda pasada (§13.12) queda
      declarada y no se ejecuta aquí.
  - **Verificación prevista:** conteo de `*.spec.ts` bajo `frontend/src/app` (53 → 54); diff de los
    dos índices; salida de `ng test` con el conteo final.
  - **Evidencia (02/Dic/2026):** **54** specs bajo `frontend/src/app` (conteo directo); **934**
    casos al cerrar EC, declarados en `funcional/README.md` y `src/testing/README.md`. La corrida
    actual suma **951** (17 casos de la Feature 031 en curso). `MEMORY.md` y `roadmap.md`
    actualizados en este cierre. La segunda pasada (§13.12) queda declarada.

### 13.6 Contratos de UI

#### 13.6.1 Componente `<app-esqueleto>`

| Entrada | Tipo | Obligatoria | Valor por defecto | Efecto |
|---|---|---|---|---|
| `variante` | `tarjetas` \| `tabla` \| `lista` \| `detalle` \| `formulario` \| `kanban` | Sí | — | Elige la silueta |
| `filas` | `number` | No | por variante | Piezas repetidas del bloque |
| `columnas` | `number` | No | por variante | Columnas de rejilla, tabla o tablero |
| `etiqueta` | `string` | Sí | — | Texto `sr-only` de la región de estado |

Reglas del contrato:

1. Componente standalone, `ChangeDetectionStrategy.OnPush`, `input()`/`computed()`.
2. Host `block`, `[attr.data-variante]="variante()"`, `role="status"` y `aria-live="polite"`;
   **sin `aria-busy`** (D-20).
3. Único contenido accesible: `<span class="sr-only">{{ etiqueta() }}</span>`.
4. Todas las formas dentro de un contenedor `aria-hidden="true"`.
5. Sin descendientes enfocables y sin texto visible.
6. Solo Tailwind: sin `styles`, `styleUrl` ni `@keyframes` nuevo; el mapa de `columnas` a clases es
   estático y usa clases completas (D-17).
7. Hooks de prueba: `data-variante` en el host, `data-esqueleto-pieza` en cada pieza repetida y
   `data-esqueleto-tarjeta` en las tarjetas internas del tablero.

#### 13.6.2 Variantes, conteos y hooks

| Variante | Silueta | Elemento que lleva `data-esqueleto-pieza` | Nº esperado | `filas` por defecto | `columnas` por defecto |
|---|---|---|---|---|---|
| `tarjetas` | Rejilla de tarjetas con barra de título, valor y caja | Cada tarjeta | `filas` | 4 | 4 |
| `tabla` | Cabecera y filas de celdas, con el ancho mínimo de la tabla real | Cada fila del cuerpo (la cabecera no cuenta) | `filas` | 6 | 4 |
| `lista` | Filas verticales con línea principal y secundaria | Cada fila | `filas` | 6 | 1 (ignorada) |
| `detalle` | Cabecera, bloques de contenido y franja de acciones | Cada bloque | `filas` | 3 | 2 |
| `formulario` | Pares de etiqueta y campo en rejilla | Cada par etiqueta+campo | `filas` | 4 | 2 |
| `kanban` | Columnas con cabecera y tarjetas | Cada columna; las tarjetas internas llevan `data-esqueleto-tarjeta` | `columnas` columnas y `filas` tarjetas por columna | 2 | 3 |

`formulario` no se consume en esta pasada: queda como contrato para la segunda (§13.12) y se cubre en
el spec del componente. `lista` **sí** se consume en el dashboard para la actividad (§13.6.3 y
AC-27). `columnas` en `lista` tiene valor por defecto **1**, la plantilla la ignora y el spec **no**
la afirma.

#### 13.6.3 Vista → bloques y variantes (primera pasada)

| Vista (ruta) | Bloque | Variante | `columnas` | `filas` | Etiqueta |
|---|---|---|---|---|---|
| Dashboard (`/dashboard`) | Indicadores (4 KPI) | `tarjetas` | 4 | 4 | «Cargando indicadores» |
| Dashboard (`/dashboard`) | Alertas de stock (tabla ancha) | `tabla` | 5 | 4 | «Cargando alertas de stock» |
| Dashboard (`/dashboard`) | Actividad reciente (solo si `actividadDisponible()`) | `lista` | 1 (ignorada) | 4 | «Cargando actividad reciente» |
| Inventario, catálogo (`/inventario`) | Catálogo | `tabla` | 6 | 6 | «Cargando catálogo de insumos» |
| Pedidos, tablero (`/tickets`) | Tablero | `kanban` | 3 | 2 | «Cargando tablero de pedidos» |
| Detalle de pedido (`/tickets/:id`) | Ficha | `detalle` | 2 | 3 | «Cargando pedido» |
| Compras, lista (`/compras`) | Lista | `tabla` | 8 | 5 | «Cargando órdenes de compra» |

Cada vista usa **una instancia por bloque de contenido**. El dashboard compone dos instancias fijas
(indicadores y alertas) y una tercera condicional (actividad, solo cuando la vista ya conoce que la
sección está disponible). No se anidan esqueletos ni se usa una instancia para dos bloques.

#### 13.6.4 Marcadores antiguos y etiquetas nuevas

| Vista | Marcador antiguo (debe desaparecer) | Etiqueta(s) nueva(s) (deben existir) |
|---|---|---|
| Dashboard | `Cargando dashboard...` | «Cargando indicadores» · «Cargando alertas de stock» · «Cargando actividad reciente» |
| Inventario, catálogo | `Cargando catálogo...` | «Cargando catálogo de insumos» |
| Pedidos, tablero | `Cargando tablero…` | «Cargando tablero de pedidos» |
| Detalle de pedido | `Cargando pedido…` | «Cargando pedido» |
| Compras, lista | `Cargando órdenes de compra...` | «Cargando órdenes de compra» |

### 13.7 Reglas de los estados de carga

1. **Sustitución, no adorno.** El esqueleto ocupa el lugar del marcador de texto dentro del mismo
   `@if`; no se superpone al contenido ni se muestra junto a datos previos.
2. **Una instancia por bloque.** Una vista con varios bloques (el dashboard) usa una instancia por
   bloque; no se anidan esqueletos ni se usa una instancia para dos secciones.
3. **Un anuncio por instancia.** Cada esqueleto es una región `role="status"` con su etiqueta; las
   cajas son `aria-hidden`. La vista puede tener otras regiones legítimas (por ejemplo, el aviso de
   éxito de compras) y varias instancias; no se fusionan ni se duplican.
4. **Sin foco.** El esqueleto no contiene elementos enfocables; el orden de tabulación no cambia.
5. **Solo carga con indicador.** Se muestra cuando el indicador de la vista está encendido; el
   refresco silencioso de la 028 no lo enciende y no muestra esqueleto.
6. **Sin retraso artificial.** No se añade un tiempo mínimo de exhibición: si la respuesta llega
   rápido, el esqueleto apenas se ve (R-EC-5).
7. **Estados vacíos y errores intactos.** El vacío, el error y el reintento conservan sus componentes
   y su semántica; el esqueleto no los reemplaza.
8. **La composición de la vista no cambia.** El esqueleto no mueve controles de sitio: los filtros
   que hoy se renderizan con el contenido cargado siguen igual (ver R-EC-4).
9. **Clases estáticas.** El número de columnas se resuelve con un mapa de clases Tailwind completas;
   nunca con interpolación, para que el JIT no las purgue (D-17).

### 13.8 Restricciones

- **Solo `frontend/`.** No se modifica `backend/`, `database/`, la API, la matriz de permisos, las
  capacidades ni la autenticación; fuera de `frontend/` solo se actualiza la documentación de cierre
  indicada (`MEMORY.md`, `roadmap.md`).
- **Sin dependencias nuevas.** No se instala una librería de esqueletos, de animaciones ni de iconos;
  `package.json` y `package-lock.json` no cambian.
- **Sin `NgModule`, sin CSS quemado y sin `styles`.** Solo Tailwind y la plantilla del componente.
- **Sin clases Tailwind dinámicas.** El mapa de `columnas` es estático y usa clases completas.
- **Sin `aria-busy` en la región viva.** Si se necesita, va en un contenedor decorativo no vivo
  (D-20).
- **Sin cambios de layout, navegación, rutas, guards ni filtros.**
- **Sin cambios en las once vistas restantes, en los subpaneles, en la campana ni en el login.**
- **Sin cambios en los estados vacíos, errores, reintentos ni avisos de éxito.**
- **Sin secretos ni datos personales nuevos.** No se agregan tokens, correos ni configuración.
- **El contrato no cambia:** `/openapi.json` sigue con **79** operaciones y la matriz con **77**.
- **La enmienda no reabre la marca ni el shell de la 029, ni altera el orden de la 015 ni el
  contrato de la 030.** El roadmap se toca al cerrar, no en esta fase.

### 13.9 Estrategia de pruebas y verificación

#### 13.9.1 Componente

- `frontend/src/app/shared/components/esqueleto/esqueleto.component.spec.ts` (nuevo):
  - las seis variantes renderizan `data-variante` y el número esperado de `data-esqueleto-pieza`
    según §13.6.2 (y `data-esqueleto-tarjeta` en `kanban`);
  - `filas`/`columnas` por defecto y explícitos; `columnas` de `lista` no se afirma;
  - `role="status"`, `aria-live="polite"`, ausencia de `aria-busy`, texto `sr-only` igual a
    `etiqueta`;
  - subárbol `aria-hidden` con las formas y cero descendientes enfocables;
  - clases `animate-pulse` y `motion-reduce:animate-none`;
  - host `data-variante` y ausencia de `styles`.
- Sonda negativa de tipos: `// @ts-expect-error` sobre
  `const varianteInvalida: VarianteEsqueleto = 'desconocida';`, con
  `npx tsc -p tsconfig.spec.json --noEmit` como comando de verificación.

#### 13.9.2 Vistas

| Spec | Cambio |
|---|---|
| `dashboard.component.spec.ts` | Se actualiza el caso «AC-15: durante la carga identifica el estado pendiente» (Feature 009) para afirmar `app-esqueleto[data-variante="tarjetas"]` con «Cargando indicadores» y `app-esqueleto[data-variante="tabla"]` con «Cargando alertas de stock»; caso nuevo de reintento con datos previos que afirma el bloque `lista` de «Cargando actividad reciente»; caso de primera carga con `actividadDisponible()` falso que afirma la ausencia de `app-esqueleto[data-variante="lista"]`; `placeholder()` (`[role="status"]`) sigue siendo nulo tras la carga y durante el refresco |
| `inventario.component.spec.ts` | Caso nuevo de carga del catálogo con `tabla`; caso nuevo «Gestión conserva Cargando el listado de gestión... y no recibe esqueleto» |
| `tickets.component.spec.ts` | Caso nuevo de carga del tablero con `kanban`; caso o aserción de que el modal conserva «Cargando catálogos…» y no contiene `app-esqueleto`; los casos de refresco silencioso que afirman `not.toContain('Cargando tablero')` siguen verdes |
| `ticket-detalle.component.spec.ts` | Caso nuevo de carga con `detalle`; el caso de refresco silencioso que afirma `not.toContain('Cargando pedido')` sigue verde |
| `lista-ordenes.component.spec.ts` | Caso nuevo de carga con `tabla` de ocho columnas; caso con `?exito=creada` en vuelo que afirma dos regiones (aviso de éxito y esqueleto) y sus textos |

#### 13.9.3 Build y contrato

- `npx ng test --watch=false --browsers=ChromeHeadless` con `CHROME_BIN` apuntando a Edge.
- `npx tsc -p tsconfig.spec.json --noEmit` para la sonda de tipos de AC-23.
- `ng build` con presupuesto **`Initial Total`** y hash del bundle.
- `git diff --stat` para confirmar que no hay cambios fuera de `frontend/` salvo la documentación de
  cierre.
- `/openapi.json` con 79 operaciones (sin cambios).

#### 13.9.4 Recorrido en 4200 y matriz rol → vista

| Vista | Roles que la recorren |
|---|---|
| Dashboard (`/dashboard`) | `ROLES_NEGOCIO`: Administrador, Bodeguero, Solicitante |
| Inventario (`/inventario`) | `ROLES_NEGOCIO`: Administrador, Bodeguero, Solicitante |
| Pedidos (`/tickets`) y detalle (`/tickets/:id`) | `ROLES_NEGOCIO`: Administrador, Bodeguero, Solicitante |
| Compras, lista (`/compras`) | `ROLES_COMPRAS_ADMIN`: Administrador |
| — | El Superadmin **no navega** ninguna de las cinco; su superficie es `/control/*` |

La matriz sale de `frontend/src/app/core/auth/roles.ts` y de las rutas; **no** se exige «los cuatro
roles en cada vista». El recorrido cubre:

- la matriz de la tabla, a 1366, 1024 y 320 px;
- red limitada (Slow 3G) para que el esqueleto sea observable;
- `prefers-reduced-motion: reduce` emulado: sin pulso;
- teclado: el foco no entra en el esqueleto;
- consola sin errores; sin peticiones fallidas propias del cambio.

#### 13.9.5 Recorrido en 8080

- `docker compose -f docker-compose.yml build frontend` y `up -d --force-recreate frontend`.
- Confirmar el hash del bundle servido y el ID de la imagen.
- Humo autenticado: las cinco vistas muestran el esqueleto en su carga y el flujo básico responde.
- Sin capturas obligatorias; se acepta confirmación del usuario con el hash y el ID.

#### 13.9.6 Lo que no se prueba

- No hay pruebas de backend: la enmienda no toca Python.
- No se prueba el esqueleto con un servicio real de latencia variable; se usa la emulación de red del
  navegador.
- No se agregan pruebas E2E nuevas: los recorridos 4200/8080 son la evidencia manual.

### 13.10 Riesgos y mitigación

| Riesgo | Probabilidad | Impacto | Mitigación |
|---|---|---|---|
| Un selector de prueba que consulta `[role="status"]` encuentra el esqueleto y cambia de resultado | Media | Medio | El esqueleto conserva `role="status"` y desaparece al cargar; se revisan `dashboard.component.spec.ts` (marcador de carga), `inventario.component.spec.ts` (avisos de éxito de Gestión) y `ticket-detalle.component.spec.ts` (avisos de éxito); `lista-ordenes.component.spec.ts` no usa ese selector |
| El lector de pantalla no anuncia la región al montarla | Media | Bajo | **R-EC-6:** riesgo aceptado; no se reintroduce `aria-busy`; la información queda disponible en el árbol de accesibilidad y en la navegación |
| Varias instancias producen varios anuncios en el dashboard | Media | Bajo | Es deliberado: un anuncio por bloque con su etiqueta (indicadores, alertas y actividad si está); no se anuncia una vez por caja |
| El esqueleto se muestra también en el refresco silencioso y hace parpadear | Baja | Alto | No se tocan los signals: el esqueleto se engancha al indicador que la 028 ya mantiene apagado; AC-33 |
| La barra de filtros del tablero aparece al terminar la carga y desplaza el tablero | Alta | Bajo | **R-EC-4:** se acepta en esta pasada; moverla cambia el layout y queda fuera de alcance; el esqueleto evita el colapso del contenido |
| La silueta no coincide con el contenido y el salto persiste | Media | Medio | La variante replica rejilla y número de columnas; se ajustan `filas`/`columnas` por bloque y se valida a 320/768/1366 |
| El pulso molesta a usuarios sensibles al movimiento | Media | Bajo | `motion-reduce:animate-none` y emulación en 4200 |
| El esqueleto parpadea en cargas muy rápidas | Alta | Bajo | **R-EC-5:** se acepta; no se añade un retraso artificial; se observa en el recorrido con Slow 3G y en local |
| El nuevo spec o las aserciones rompen el conteo del índice de pruebas | Alta | Bajo | Actualizar `src/testing/funcional/README.md` y `src/testing/README.md` en la misma tarea; AC-39 |
| El bundle supera el presupuesto | Baja | Bajo | La pieza es Tailwind y no agrega dependencias; se mide `Initial Total` (AC-36) |
| La segunda pasada reabre el componente por la variante `formulario` | Baja | Medio | Se entregan las seis variantes ahora y se cubren en el spec del wrapper (D-23) |

**R-EC-4 (R-4 de la spec de origen) — Filtros del tablero.** En el tablero de pedidos, la barra de
filtros se renderiza dentro del mismo `@else` que el contenido; al terminar la carga aparece y puede
desplazar el tablero unos píxeles. Moverla fuera del condicional cambiaría el layout y el
comportamiento actual, así que **no** se hace en esta pasada. El esqueleto elimina el colapso del
bloque de contenido, no el movimiento de controles que hoy dependen del estado cargado.

**R-EC-5 (R-5 de la spec de origen) — Parpadeo en cargas rápidas.** Una carga resuelta en pocos
milisegundos puede mostrar el esqueleto por un instante. No se añade un tiempo mínimo de exhibición:
retrasaría la información y no está pedido; se observa en el recorrido con Slow 3G y en local.

**R-EC-6 (R-6 de la spec de origen) — Anuncio no garantizado.** El anuncio de la región
`role="status"` al montarla no está garantizado en todos los lectores de pantalla: algunos no
anuncian el contenido de una región viva que aparece ya poblada. No se reintroduce `aria-busy`
(diferiría el anuncio y, al destruirse el componente al terminar la carga, nunca pasaría a `false`).
La información sigue disponible en el árbol de accesibilidad y en la navegación, y la estructura
verificable —una región con su etiqueta por instancia— es lo que acredita la suite.

### 13.11 Supuestos y dependencias

- **Depende de:** la 028 (el refresco silencioso no enciende el indicador) y de las convenciones de
  `shared/components/` de la 029. No depende de la 015 ni de la 030.
- **Supone que** las cinco vistas conservan sus indicadores booleanos (`cargando`, `cargandoTablero`)
  como fuente del estado de carga; no se agregan signals ni endpoints.
- **Supone que** Tailwind 3.4 incluye `animate-pulse` y la variante `motion-reduce` sin cambios de
  configuración.
- **Supone que** `sr-only` está disponible (ya se usa en el proyecto) y que la estructura accesible se
  puede verificar con el árbol de accesibilidad de DevTools; si el usuario dispone de lector de
  pantalla, se comprueba además el anuncio al entrar a la vista.
- **Supone que** hoy hay **53** specs bajo `frontend/src/app` (verificado), que el índice funcional
  declara **50** (le faltan los tres de la 029) y que `src/testing/README.md` declara **42**; con el
  spec nuevo serán **54** y ambos índices se corrigen (AC-39).
- **Supone que** la suite parte de la línea base registrada (`ng test` 906 `SUCCESS`) y el índice aún
  declara 864 casos; el conteo final se re-mide al cerrar. El build de referencia es
  `main-D5N37BYW.js`, `Initial Total` 391,34 kB (02/Dic/2026).
- **Supone que** el 8080 exige reconstruir la imagen del frontend (`AGENTS.md` §8.6); el backend no
  interviene.
- **Supone que** el usuario acepta que la segunda pasada se planifique por separado y que la
  convención no se declare norma en `stack.md`/`AGENTS.md` hasta completar la cobertura (D-24).
- **Aprobación requerida:** esta enmienda y su plan antes de tocar `frontend/` (`AGENTS.md` §7).

### 13.12 Segunda pasada

La **segunda pasada** de la enmienda cubrirá las **once vistas restantes** —sedes, departamentos,
usuarios, dashboard SaaS, instituciones, capacidades, administradores del panel SaaS, necesidades de
compra, nueva orden de compra, recepción de bodega y detalle de producto— reutilizando
`app-esqueleto` y sus seis variantes. **No se rehace el componente**: se agregan consumidores y, si
hace falta, se ajustan `filas`/`columnas`. Los subpaneles pequeños, la campana, el login y el
placeholder de identidad del shell no forman parte de la segunda pasada salvo que se pidan
explícitamente. Su planificación y ejecución quedan fuera de esta entrega.

### 13.13 Impacto en pruebas y documentación

#### 13.13.1 Archivos nuevos

- `frontend/src/app/shared/components/esqueleto/esqueleto.component.ts`
- `frontend/src/app/shared/components/esqueleto/esqueleto.component.html`
- `frontend/src/app/shared/components/esqueleto/esqueleto.component.spec.ts`

#### 13.13.2 Archivos que cambian

- Las diez piezas de las cinco vistas (`*.component.ts` para importar el componente y
  `*.component.html` para sustituir el marcador del bloque principal; los subpaneles no cambian).
- Los cinco specs de vista listados en §13.9.2.
- `frontend/src/testing/funcional/README.md` (50 → 54: los tres de la 029 que faltaban y el de la
  enmienda) y `frontend/src/testing/README.md` (42 → 54).
- Al cerrar: `MEMORY.md` y `roadmap.md`.

**Delta sobre la estimación acordada (~20 archivos).** La estimación contaba dos specs; la
verificación de AC-27…AC-31 exige una aserción nueva en **cada uno** de los cinco specs de vista (un
caso mínimo por vista), además del spec del componente; y el índice funcional incorpora tres filas de
la 029 que faltaban. El resto del impacto coincide: tres archivos del componente, diez de las cinco
vistas, los dos índices de pruebas, los tres documentos SDD y los dos de estado.

#### 13.13.3 Ocurrencias de «Cargando» fuera de alcance (se conservan)

El grep de cierre debe devolver, además de las etiquetas nuevas de §13.6.4, exactamente estas
ocurrencias en superficies que **no** se tocan:

- `app.component.ts` — «Cargando identidad».
- `administracion/sedes.component.html`, `departamentos.component.html` y `usuarios.component.html`.
- `control/dashboard-saas.component.html`, `instituciones.component.html`,
  `capacidades.component.html` y `administradores-control.component.html`.
- `compras/necesidades.component.html`, `nueva-orden.component.html` y
  `recepcion-bodega.component.html`.
- `inventario/producto-detalle.component.html`.
- `inventario/inventario.component.html` — «Cargando el listado de gestión...», «Cargando historial...»
  y «Cargando filtros...».
- `tickets/tickets.component.html` — «Cargando catálogos…».
- `shared/components/campana-notificaciones/campana-notificaciones.component.html` — «Cargando
  notificaciones…».

Cualquier otra aparición en las cinco vistas de la primera pasada que no sea una de las etiquetas
nuevas de §13.6.4 es un fallo de AC-32.

### 13.14 Nota de coherencia — apariencia del login (02/Dic/2026)

Por indicación del usuario del 02/Dic/2026, `APARIENCIA_INICIO_SESION`
(`frontend/src/app/core/services/auth.service.ts`) usa:

- `variables.colorPrimary = '#1a85b3'`, el azul intermedio del logo, para el botón primario de
  Clerk (texto blanco por defecto). No es un cambio de la paleta general: el primario del resto de
  la UI sigue siendo `#1a5296` y la superficie `#f7faff`.
- `elements.logoBox = { display: 'none' }`: se oculta el logo interno de la tarjeta de Clerk; la
  marca exterior (`app-marca`) se conserva en ambos logins.
- `elements.rootBox/cardBox = 'w-full'` se mantiene.

Esta nota reconcilia D-7, D-14 y AC-2 con el árbol; no cambia el alcance de la enmienda EC ni los
AC de marca. Los textos de Clerk siguen en inglés (se descartó `@clerk/localizations`).

### 13.15 Ajuste de marca del sidebar (02/Dic/2026)

**Ajuste de marca del sidebar (02/Dic/2026):** el isotipo va directo sobre el fondo `slate-950`,
sin contenedor blanco; se retiran `bg-white`, `shadow` y `p-1`, y AC-1/D-6/T3 se leen con este
ajuste. El usuario validó este estado. El contenedor de `h-9 w-9` se conserva únicamente para
alinear el isotipo con el wordmark y el botón de alternancia.

## Anexo A — Inventario de reemplazos por archivo

| Archivo | Hoy | Reemplazo |
|---|---|---|
| `app.component.html` | Emoji de marca en el encabezado del sidebar | `app-marca` `isotipo` + `logotipo-negativo` |
| `app.component.html` | `☰` del toggle | `app-icono nombre="menu"` (20) |
| `app.component.html` | `📊` Dashboard y Dashboard SaaS | `panel` (20) |
| `app.component.html` | `📦` Inventario | `inventario` (20) |
| `app.component.html` | `📋` Compras | `compras` (20) |
| `app.component.html` | `🧾` Órdenes de Compra | `ordenes` (20) |
| `app.component.html` | `📥` Recepción | `recepcion` (20) |
| `app.component.html` | `🎫` Pedidos | `pedidos` (20) |
| `app.component.html` | `⚙️` Administración | `administracion` (20) |
| `app.component.html` | `🛰️` Instituciones | `instituciones` (20) |
| `app.component.html` | `⎋` Cerrar sesión | `salir` (20) |
| `app.component.html` | Píldora «SaaS Multi-tenant Activo» | Se elimina |
| `app.component.html` | «Rol: …» en la cabecera | Tercera línea del bloque de identidad del sidebar |
| `features/auth/login.component.html` | `📦` + `h1` visible «CompuStock» | `logo-completo` + `h1.sr-only` «CompuStock ERP» |
| `features/control/control-login.component.html` | `📦` | `logo-completo-azul` |
| `features/dashboard/dashboard.component.html` | `📦` KPI | `inventario` (28) |
| `features/dashboard/dashboard.component.html` | `🎫` KPI | `pedidos` (28) |
| `features/dashboard/dashboard.component.html` | `🏢` KPI | `departamentos` (28) |
| `features/dashboard/dashboard.component.html` | `⚠️` KPI | `alerta` (28) |
| `features/dashboard/dashboard.component.html` | `📦`/`📤` actividad | `entrada`/`salida` (16) |
| `features/tickets/tickets.component.ts` | `⏳` aprobar | `espera` |
| `features/tickets/tickets.component.ts` | `📦` retirar | `retirar` |
| `features/tickets/tickets.component.ts` | `✅` confirmar | `confirmar` |
| `features/tickets/tickets.component.ts` | `⏱` esperar stock | `reloj` |
| `features/tickets/tickets.component.html` | `&times;` (líneas 45 y 220, cierre de modal) | `cerrar` (20) |
| `features/tickets/ticket-detalle.component.html` | `&larr;` (línea 6, «Volver al tablero») | `volver` (16) |
| `features/tickets/ticket-detalle.component.html` | `&times;` (líneas 514 y 606, cierre de modal) | `cerrar` (20) |
| `features/tickets/ticket-detalle.component.html` | `✅` stock disponible | `exito` (16) |
| `features/tickets/ticket-detalle.component.html` | `📦` entregado | `entregado` (16) |
| `features/inventario/producto-detalle.component.html` | `&larr;` (línea 8, «Volver al inventario») | `volver` (16) |
| `shared/components/campana-notificaciones/campana-notificaciones.component.html` | `🔔` | `campana` (20) |
| `shared/components/campana-notificaciones/campana-notificaciones.component.html` | `✕` | `cerrar` (16) |
| `shared/components/campana-notificaciones/campana-notificaciones.component.ts` | `🆕`…`📥` (9 tipos) + `🔔` fallback | `nuevo`…`desbloqueado` + `campana` |
| `features/acceso-denegado/acceso-denegado.component.html` | `🔒` | `candado` (28) |
| `features/acceso-denegado/acceso-denegado.component.html` | `↩` | `volver` (16) |
| `index.html` | `lang="en"`, `FrontendApp`, favicon Angular | `lang="es"`, `CompuStock ERP`, `favicon.svg`/`.ico`, `theme-color` |

El `&rarr;` de `ticket-detalle.component.html:289` («de → a») es texto, no icono: se queda. Las
flechas `→`/`←` dentro de textos y comentarios tampoco se migran.

## Anexo B — Registro de decisiones del encargo

| Punto | Decisión |
|---|---|
| Librería | `@ng-icons/core@31.4.0` (MIT) + `@ng-icons/lucide@31.4.0` (ISC), dos paquetes fijados |
| Enmienda | `@lucide/angular@1.84.0` descartado por `tmp_4_0` en Angular 18.2.14; se adopta `@ng-icons` el 30/Nov/2026 |
| Catálogo de iconos | `shared/config/iconos.ts`, único importador de `@ng-icons` |
| Wrapper de icono | `app-icono` tipado, `NgIcon` + `provideIcons(ICONOS)` local, sin registro global |
| Catálogo de marca | `shared/config/marca.ts`, cuatro variantes |
| Wrapper de marca | `app-marca` con `img` y tamaño por host |
| Assets | Cuatro copias a `public/marca/` + `favicon.svg`/`.ico` |
| Sidebar | Isotipo directo sobre `slate-950` (sin badge blanco) + `logotipo-negativo`; colapsado solo isotipo |
| Login institucional | `logo-completo` + `h1` sr-only |
| Login de control | `logo-completo-azul` + `h1` «Portal de control» |
| Apariencia de Clerk | `APARIENCIA_INICIO_SESION` (`colorPrimary #1a85b3`, `rootBox/cardBox w-full`, `logoBox` oculto; ver §13.14) |
| Paleta | Primario `#1a5296`; superficie `#f7faff` |
| Favicon | Fondo blanco redondeado (`rect rx=14`) + isotipo embebido |
| Shell | Sin píldora SaaS; rol en el bloque de identidad |
| Escala | 16/20/28, trazo 2 |
| Alcance | Solo frontend visual; sin backend/API/permisos ni layout general; solo el encabezado del sidebar ajusta padding/ancho para que quepa en `w-20` |
| Roadmap | La 029 no reabre la 016 ni altera el orden de la 015 |
