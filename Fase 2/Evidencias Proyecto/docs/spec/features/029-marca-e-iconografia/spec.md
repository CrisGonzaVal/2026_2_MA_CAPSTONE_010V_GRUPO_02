# Feature 029: Marca e iconografía de CompuStock ERP

**Estado:** aprobada (30/Nov/2026); enmienda de librería (30/Nov/2026); enmienda de cierre (30/Nov/2026)
**Release:** 2.0 — Sprint 7 (incremento visual transversal; no altera el orden de 015/016)
**Tipo:** Identidad de marca + biblioteca de iconos + limpieza del shell; sin cambios de API, modelo de datos ni permisos
**Sucede a:** Feature 028 (cerrada el 28/Nov/2026); la 016 está cerrada (30/Nov/2026) y no se reabre
**Hito:** 2 — 11/Dic/2026

> **Enmienda de cierre (30/Nov/2026).** Se incorpora a la spec el **pulido de marca posterior a
> T13** que ya está en el árbol (paleta `#1a5296`/`#f7faff`, apariencia de Clerk y ajustes de la
> campana) y se **restaura el favicon con fondo blanco redondeado** (`rect rx=14`), revirtiendo la
> composición transparente que llegó a estar en el árbol. No se añaden AC nuevos: se ajustan
> AC-2/AC-3/AC-4 y se revalida la suite, `tsc` y el build sobre el árbol actual.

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
- **Sidebar:** badge blanco redondeado con el isotipo a color; al expandir, wordmark negativo;
  colapsado, solo el badge. El encabezado del sidebar ajusta padding/ancho para que el badge y el
  botón de alternancia quepan en `w-20`.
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
  encabezado del sidebar ajusta padding/ancho para que el badge y el botón de alternancia quepan
  en `w-20`. No se agregan, quitan ni reordenan ítems del menú; no cambian los `title` de ruta de
  Angular (solo el `<title>` base de `index.html`).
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

### D-6 — Sidebar: badge blanco con el isotipo y wordmark negativo al expandir

- **Expandido (`w-64`):** badge blanco redondeado con el isotipo a color + `logotipo-negativo` a
  su lado. Una sola unidad expone el nombre accesible «CompuStock ERP»; el resto es decorativo.
- **Colapsado (`w-20`):** solo el badge; el isotipo conserva el nombre accesible.
- Tamaños: badge de `h-9` (36 px) con el isotipo dentro; wordmark de `h-6` (24 px).
- El encabezado del sidebar se ajusta para que badge y botón de alternancia quepan en `w-20` sin
  recorte, solapamiento ni scroll horizontal; el botón de alternancia nunca se oculta.

**Por qué:** el sidebar es `bg-slate-900`; el isotipo a color necesita un fondo claro para
conservar contraste y el wordmark negativo está diseñado para fondo oscuro. El lockup completo
(460×300) es vertical y no cabe en una barra de 64 px de alto; el wordmark horizontal negativo es
la pieza correcta. A `h-6`, el wordmark mide ~145 px y entra en el ancho útil de `w-64` junto al
badge y al botón.

**Alternativas descartadas:** isotipo a color directamente sobre el slate (contraste insuficiente);
logo completo en la barra (vertical y desproporcionado); texto «CompuStock» junto al isotipo (no es
la marca oficial y no resuelve el rediseño).

### D-7 — Logins: logo completo y un `h1` que conserva la semántica

- **Login institucional:** `logo-completo` a color, centrado, con host `h-28`; el `<h1>` visible se
  sustituye por `<h1 class="sr-only">CompuStock ERP</h1>`. El wordmark del logo queda como imagen
  decorativa (`alt=""`) porque el `h1` ya nombra el producto.
- **Login de control:** `logo-completo-azul`, centrado, con host `h-28`; el `<h1>` visible sigue
  siendo «Portal de control». Como ese `h1` nombra el portal y no el producto, el logo conserva
  `alt="CompuStock ERP"`.
- **Apariencia de Clerk:** ambos logins pasan `APARIENCIA_INICIO_SESION` (exportada por
  `core/services/auth.service.ts`) a `montarInicioSesion(nodo, { appearance })`, con
  `variables.colorPrimary = '#1a5296'` y `elements.rootBox/cardBox = 'w-full'`; la tarjeta ocupa el
  ancho y el primario coincide con la marca.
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
`logotipo-negativo` lleva `alt="CompuStock ERP"` (`[alt]="titulo"`) y el isotipo del badge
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
solo el encabezado del sidebar ajusta padding/ancho para que el badge y el botón de alternancia
quepan en `w-20`. No agrega, quita ni reordena ítems del menú; solo cambia el glifo que los
acompaña.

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
administración, control y shell. La apariencia de Clerk de D-7 usa el mismo primario
(`colorPrimary: '#1a5296'`).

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

- [ ] **AC-1 (A1)** DADO un usuario autenticado con el sidebar expandido (`w-64`), CUANDO se
      renderiza el encabezado del sidebar, ENTONCES se ve un badge blanco redondeado con el
      isotipo a color y, a su lado, el wordmark `logotipo-negativo`; CUANDO el sidebar se colapsa
      (`w-20`), ENTONCES se ve solo el badge, sin wordmark. En ambos estados el badge y el botón de
      alternancia caben dentro del ancho del aside sin recorte, solapamiento ni scroll horizontal
      (`scrollWidth <= clientWidth`), y la unidad de marca expone un único nombre accesible
      «CompuStock ERP», que es el valor de `AppComponent.titulo` (wordmark en expandido, isotipo
      en colapsado).
  - **Verificación prevista:** spec de `AppComponent` con los dos estados y con
    `expect(component.titulo).toEqual('CompuStock ERP')`; inspección de
    `scrollWidth`/`clientWidth` del `<aside>`; recorrido visual a 1366 y 1024 px.

- [ ] **AC-2 (A2)** DADO el login institucional, CUANDO se abre `/login`, ENTONCES se muestra
      `logo-completo` a color, centrado y con host `h-28`, sin el emoji; el `<h1>` es `sr-only` y
      su texto es exactamente «CompuStock ERP»; el logo es decorativo (`alt=""`) porque el `h1`
      ya nombra el producto; el contenedor de Clerk y el subtítulo «Inicia sesión para continuar»
      se conservan; Clerk recibe `APARIENCIA_INICIO_SESION` (`colorPrimary: '#1a5296'`,
      `rootBox/cardBox: 'w-full'`).
  - **Verificación prevista:** DOM del `LoginComponent`; `login.component.spec.ts` **debe afirmar**
    `app-marca[data-variante="logo-completo"]`, el `h1` sr-only «CompuStock ERP» y la apariencia de
    Clerk (`colorPrimary` y `rootBox/cardBox`); la prueba existente sigue pasando
    (`toContain('CompuStock')`); recorrido en 4200.

- [ ] **AC-3 (A3)** DADO el login de control, CUANDO se abre `/control`, ENTONCES se muestra
      `logo-completo-azul` centrado y con host `h-28`, sin el emoji; el `<h1>` visible sigue siendo
      «Portal de control»; el logo expone `alt="CompuStock ERP"` (el `h1` nombra el portal, no el
      producto); el contenedor de Clerk y el subtítulo se conservan; Clerk recibe la misma
      `APARIENCIA_INICIO_SESION`.
  - **Verificación prevista:** DOM del `ControlLoginComponent`; `control-login.component.spec.ts`
    **debe afirmar** `app-marca[data-variante="logo-completo-azul"]`, el `h1` «Portal de control» y
    la apariencia de Clerk; recorrido en 4200.

- [ ] **AC-4 (A4)** DADO el archivo `index.html` y una pestaña abierta en la aplicación, CUANDO se
      inspecciona el documento, ENTONCES `index.html` declara `lang="es"`, contiene
      `<title>CompuStock ERP</title>` y `<meta name="theme-color" content="#1a5296">`; la pestaña
      muestra el isotipo sobre **fondo blanco redondeado (`rect rx=14`)** en tema claro y oscuro (la
      composición transparente se descarta), no se produce un 404 al pedir `favicon.svg` ni
      `favicon.ico`, y las rutas conservan sus títulos actuales.
  - **Verificación prevista:** lectura de `index.html` (no de los `title` de ruta); pestaña en Edge
    con tema claro y oscuro; pestañas de red sin 404; `dist/` contiene ambos favicons; tamaños de
    referencia 3.686 B (SVG) y 5.077 B (ICO), o el equivalente con el mismo fondo blanco.

- [ ] **AC-5 (A5)** El sidebar y los dos logins pintan la marca con `<app-marca>`; las únicas
      rutas de marca de las vistas viven en `MARCAS` (`marca.ts`) y las únicas rutas literales de
      favicon viven en `index.html`. No hay `<img>` de marca en las plantillas de las vistas y
      features: el único `<img>` de marca es el interno de `app-marca`; en
      `frontend/public/marca/` solo están los cuatro assets usados.
  - **Verificación prevista:** grep de `<img>` de marca **fuera** del wrapper (`app-marca`), y de
    `public/marca`, `isotipo.svg`, `logo-completo` y `logotipo-negativo` fuera de `marca.ts` e
    `index.html`; listado del directorio.

### Bloque B — Iconografía

- [ ] **AC-6 (B1)** Existe un único catálogo semántico `ICONOS` con todas las claves que usa la
      aplicación; `NombreIcono` se deriva de sus claves y cada valor es una definición de icono de
      `@ng-icons/lucide` (`as const satisfies Record<string, IconDefinition>`, donde
      `IconDefinition` es el tipo de definición que exporte `@ng-icons/core`). No hay un segundo
      mapa de iconos ni un registro global (`provideLucideIcons`).
  - **Verificación prevista:** lectura de `iconos.ts`; grep de `@ng-icons/core` y
    `@ng-icons/lucide` (solo `iconos.ts`); grep de `provideLucideIcons` (sin resultados); spec del
    wrapper.

- [ ] **AC-7 (B2)** `<app-icono>` acepta `nombre` (`NombreIcono`), `tamano` (número, 20 por
      defecto) y `grosor` (número, 2 por defecto); renderiza un `<ng-icon>` con `name`, `size`
      (`'<n>px'`) y `strokeWidth`; declara `NgIcon` en `imports` y `provideIcons(ICONOS)` en
      `providers`; el host es `inline-flex shrink-0`, el color se hereda de `currentColor` y tanto
      el host como el icono quedan `aria-hidden="true"`. No importa `@ng-icons` fuera del catálogo.
  - **Verificación prevista:** `icono.component.spec.ts`: clave válida, tamaño por defecto y
    explícito, grosor, `aria-hidden`, host, `data-icono` y `ng-icon`.

- [ ] **AC-8 (B3)** Ninguna feature importa `@ng-icons/core` ni `@ng-icons/lucide`, ningún
      componente fuera de `shared/config/iconos.ts` importa definiciones sueltas y ninguna
      plantilla escribe rutas de `public/marca/`. Las features consumen `app-icono` y `app-marca`;
      no hay `provideLucideIcons` ni un registro global de iconos.
  - **Verificación prevista:** grep de `@ng-icons` (solo `iconos.ts`); grep de `provideLucideIcons`
    (sin resultados); grep de rutas de marca (solo `marca.ts` e `index.html`); revisión de imports
    en `features/`.

- [ ] **AC-9 (B4)** SI se usa un `nombre` que no pertenece a `NombreIcono`, ENTONCES la compilación
      falla; no se admite `string` ni un icono por defecto silencioso. La comprobación negativa
      queda acreditada sin dejar código inválido en la suite.
  - **Verificación prevista:** sonda de compilación negativa en el plan (fixture temporal o
    `// @ts-expect-error` que falla si el tipo se relaja); `ng build` y `ng test`.

- [ ] **AC-10 (B5)** Todos los iconos de la UI son decorativos: el host de `app-icono` y el
      `<ng-icon>` renderizado llevan `aria-hidden="true"` (la librería v31 lo pone por defecto y
      el wrapper lo refuerza) y el nombre accesible de cada control sigue en su texto visible o en
      su `aria-label`. Ningún icono introduce texto para el lector de pantalla.
  - **Verificación prevista:** DOM de las vistas tocadas; specs de wrapper y de los componentes;
    revisión de `aria-label` existentes.

- [ ] **AC-11 (B6)** La escala es coherente: 20 px en navegación, menú, campana, filas de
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

- [ ] **AC-12 (B7)** Existen specs nuevos de ambos wrappers: `icono.component.spec.ts` (`ng-icon`,
      clave válida, `size` `'20px'`/`'28px'`, `strokeWidth`, `aria-hidden`, host y `data-icono`) y
      `marca.component.spec.ts` (variante, ruta, `alt`, clases del `img`, host y `data-variante`).
  - **Verificación prevista:** `ng test` con ambos archivos; revisión de las aserciones.

- [ ] **AC-13 (B8)** Las aserciones de emoji se sustituyen por aserciones de clave semántica:
      `tickets.component.spec.ts` (4 casos de presentación —`aprobar`, `retirar`,
      `confirmar_entrega`, `esperar_stock`— con 6 líneas de aserción, incluida la de la franja) y
      `campana-notificaciones.component.spec.ts` (2 líneas: `🆕` y `🤝`). Ningún spec conserva un
      emoji de UI y ninguno depende del path interno del SVG. Tampoco queda ningún `&times;` ni
      `&larr;` usado como icono en las plantillas `*.html`.
  - **Verificación prevista:** `ng test`; grep de emojis por rangos Unicode
    (`[\x{1F300}-\x{1FAFF}\x{2600}-\x{27BF}]`, con PCRE2) y de `&times;`/`&larr;` en `*.html`; las
    flechas `→`/`←` de textos y comentarios no cuentan; DOM con `app-icono[data-icono="…"]`.

### Bloque C — Limpieza del shell

- [ ] **AC-14 (C1)** DADO el shell autenticado, ENTONCES el texto «SaaS Multi-tenant Activo» no
      existe en el DOM y no hay ningún elemento que lo reemplace como píldora estática.
  - **Verificación prevista:** aserción DOM en `app.component.spec.ts`; recorrido en 4200.

- [ ] **AC-15 (C2)** DADO el shell autenticado con el sidebar expandido, ENTONCES el bloque de
      identidad muestra, en este orden, nombre completo, correo local y rol («Rol: …») como tercera
      línea; el rol **no** aparece en la cabecera. Con el sidebar colapsado, el bloque completo no
      se muestra. `rolLegible()` no cambia y no se agrega lógica de identidad.
  - **Verificación prevista:** aserción DOM con `data-testid` del bloque; comparación de índices de
    nombre, correo y rol; `expect(header.textContent).not.toContain('Rol:')`; spec de
    `AppComponent`.

- [ ] **AC-16 (C3)** Los badges «Institución:», «Sede:» y «Departamento:» siguen renderizándose
      según el rol, el `<h1>` de la cabecera sigue siendo «Sistema de Gestión de Insumos» y la
      campana sigue siendo el **último hijo** de `header div.justify-end`; la prueba de la 016
      (`lastElementChild === 'APP-CAMPANA-NOTIFICACIONES'`) sigue pasando.
  - **Verificación prevista:** `app.component.spec.ts`; recorrido con los cuatro roles; revisión
    del DOM del header.

### Bloque D — Cierre

- [ ] **AC-17 (D1)** La suite completa de frontend termina en verde con los specs nuevos y las
      aserciones actualizadas: `ng test --watch=false --browsers=ChromeHeadless` (con
      `CHROME_BIN` apuntando a Edge en esta máquina), sin fallos ni specs omitidos por error.
  - **Verificación prevista:** salida completa de `ng test`; conteo de `SUCCESS` y `FAILED`.

- [ ] **AC-18 (D2)** `ng build` compila sin errores ni advertencias de presupuesto y el bundle
      inicial queda **por debajo de 400 kB** (línea base 372,32 kB). Las únicas dependencias nuevas
      son `@ng-icons/core@31.4.0` (MIT) y `@ng-icons/lucide@31.4.0` (ISC); no se instala
      `lucide-angular` ni otra librería de iconos.
  - **Verificación prevista:** `ng build`; lectura de la tabla de bundles; `git diff` de
    `package.json` y `package-lock.json`; `npm ls @ng-icons/core @ng-icons/lucide`.

- [ ] **AC-19 (D3)** El recorrido funcional en **4200** cubre: sidebar expandido y colapsado sin
      desborde, los dos logins, favicon y título, dashboard, tablero, detalle, campana y acceso
      denegado; no quedan emojis ni glifos usados como icono visibles y la consola no muestra
      errores.
  - **Verificación prevista:** recorrido manual del usuario con los cuatro roles; captura o
    confirmación; consola limpia.

- [ ] **AC-20 (D4)** El **8080** refleja la feature tras reconstruir la imagen
      (`docker compose -f docker-compose.yml build frontend` + `up -d --force-recreate frontend`):
      la marca, los iconos, el favicon y el título se sirven desde el build de producción y el
      flujo básico responde.
  - **Verificación prevista:** reconstrucción de la imagen; hash del bundle e id de la imagen en la
    evidencia; humo autenticado en 8080.

- [ ] **AC-21 (D5)** `docs/spec/stack.md` y `AGENTS.md` §6 documentan la convención «iconos y
      marca solo vía catálogo + wrapper» (`iconos.ts` único importador de `@ng-icons`, `marca.ts`
      única fuente de rutas, features solo con `app-icono`/`app-marca`). Al cerrar se actualizan
      `MEMORY.md` y `roadmap.md`; la 029 no reabre la 016 ni altera el orden de la 015.
  - **Verificación prevista:** grep de la convención en ambos documentos; revisión del diff de
    `MEMORY.md` y `roadmap.md` en el cierre.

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
- No define sombras, fondos ni bordes: eso pertenece a la vista que lo contiene (el badge blanco
  del sidebar es de la vista, no del wrapper).

### 6.4 Assets, favicon e `index.html`

| Asset público | Composición | Uso |
|---|---|---|
| `marca/isotipo.svg` | Copia de `compustock_erp_icono.svg` | Badge del sidebar y favicon |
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
| Marca del sidebar | `app.component.html` | `isotipo`, `logotipo-negativo` | Badge `h-9`; wordmark `h-6` |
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
- **Marca del sidebar:** `app-marca` con `isotipo` dentro del badge blanco y `app-marca` con
  `logotipo-negativo` al expandir. Expandido: `logotipo-negativo` con `alt="CompuStock ERP"`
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
    (`colorPrimary: '#1a5296'`, `rootBox/cardBox: 'w-full'`). No se introducen colores nuevos para
    esas superficies fuera de la paleta sin spec; los acentos puntuales ya existentes no se
    generalizan.

## 8. Restricciones

- **Solo código de frontend.** No se modifica `backend/`, `database/`, la API, la matriz de
  permisos, las capacidades ni la autenticación; fuera de `frontend/` solo se actualiza la
  documentación de cierre indicada (`stack.md`, `AGENTS.md`, `MEMORY.md`, `roadmap.md`).
- **Sin cambios de layout general, rutas ni navegación.** Solo el encabezado del sidebar ajusta
  padding/ancho para que el badge y el botón de alternancia quepan en `w-20`; el `<h1>` de la
  cabecera y los badges se conservan; no se reescriben los `title` de ruta.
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
| La apariencia de Clerk no se aplica o rompe el ancho de la tarjeta | Media | Bajo | `APARIENCIA_INICIO_SESION` con `colorPrimary: '#1a5296'` y `rootBox/cardBox: 'w-full'` en los dos logins; T5 y el recorrido 4200/8080 lo verifican |
| Deriva post-T13 no registrada o build de referencia caducado | Media | Medio | La revalidación se hace sobre el árbol actual (`main-MHRH5WL5.js`, Initial ≈390,6 kB); T13 re-mide suite, `tsc` y build |
| El badge del sidebar no cabe en `w-20` y se recorta o pisa el botón de alternancia | Alta | Medio | Badge de tamaño fijo, wordmark oculto al colapsar y ajuste del padding del encabezado; prueba de `scrollWidth <= clientWidth` y revisión visual; el botón de alternancia nunca se oculta |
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
4. **Sidebar:** badge blanco + wordmark negativo; colapsado solo badge (D-6).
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
| `login.component.spec.ts` | El `h1` sr-only «CompuStock ERP» sigue satisfaciendo `toContain('CompuStock')`; **debe afirmar** `app-marca[data-variante="logo-completo"]`, el `h1` y la apariencia de Clerk (`colorPrimary: '#1a5296'`, `rootBox/cardBox: 'w-full'`) |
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

## Anexo A — Inventario de reemplazos por archivo

| Archivo | Hoy | Reemplazo |
|---|---|---|
| `app.component.html` | Emoji de marca en el badge azul | `app-marca` `isotipo` + `logotipo-negativo` |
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
| Sidebar | Badge blanco + `logotipo-negativo`; colapsado solo badge |
| Login institucional | `logo-completo` + `h1` sr-only |
| Login de control | `logo-completo-azul` + `h1` «Portal de control» |
| Apariencia de Clerk | `APARIENCIA_INICIO_SESION` (`colorPrimary #1a5296`, `rootBox/cardBox w-full`) |
| Paleta | Primario `#1a5296`; superficie `#f7faff` |
| Favicon | Fondo blanco redondeado (`rect rx=14`) + isotipo embebido |
| Shell | Sin píldora SaaS; rol en el bloque de identidad |
| Escala | 16/20/28, trazo 2 |
| Alcance | Solo frontend visual; sin backend/API/permisos ni layout general; solo el encabezado del sidebar ajusta padding/ancho para que quepa en `w-20` |
| Roadmap | La 029 no reabre la 016 ni altera el orden de la 015 |
