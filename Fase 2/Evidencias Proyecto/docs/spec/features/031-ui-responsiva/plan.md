# Plan técnico — Feature 031: UI responsiva del shell y las vistas

**Feature:** `031-ui-responsiva/`
**Spec:** [spec.md](spec.md) — **aprobada (07/Dic/2026); 22 AC, D-1…D-10, F-01…F-21 y matriz §7.1**
**Plan:** aprobado; implementado y verificado (07/Dic/2026); pendiente de validación final de `@reviewer`
**Tareas:** [tasks.md](tasks.md) — 15 tareas (T1–T15)
**Hito:** 2 — 11/Dic/2026
**Regla:** este plan implementa la spec aprobada; no la reescribe. Cualquier cambio de alcance
vuelve a la spec y requiere aprobación. No se toca backend, base de datos, API, permisos,
`package.json`, el lockfile ni el contrato 77/79.

> **Decisión cerrada (07/Dic/2026) — AC-7 / §5.3.** «Un solo `aria-expanded` en móvil» se refiere a
> los controles del **menú lateral**: el disparador de la cabecera es el único con el atributo; el
> toggle interno del sidebar no se pinta en móvil y el botón de cierre no lo lleva. La **campana de
> la 016 conserva su propio `aria-expanded`** porque es otro control y otro diálogo. No es una
> excepción nueva: es la lectura correcta de AC-7 y evita contradecir la 016. El test se acota a
> `#menu-movil` y `#disparadorMenu`; no se inspecciona el `aria-expanded` de la campana.

> **Sin dependencias nuevas.** Tailwind 3.4, `window.matchMedia` y `<dialog>` nativo. No se instala
> `@angular/cdk` ni ningún kit de UI. `frontend/package.json` y el lockfile no cambian.

> **`pytest` no se ejecuta por tarea.** La 031 es solo frontend. Al cierre se corre como regresión
> para acreditar que `backend/` no cambió; no se modifica ningún test de backend.

## 0. Resumen ejecutivo

La shell deja de ser un layout de escritorio con un `aside` fijo y pasa a un **estado de tres
tramos** derivado de `matchMedia`: móvil (< 768 px) con panel superpuesto en `<dialog>` nativo,
tablet (768–1023 px) con barra compacta de 80 px y escritorio (≥ 1024 px) con el comportamiento
actual expandido/colapsable. La navegación, la marca, la identidad y el cierre de sesión se
renderizan **una sola vez** en el DOM mediante un `ng-template` compartido; el `<aside>` o el
`<dialog>` es el contenedor que cambia, no el menú.

La cabecera móvil se reduce a **disparador + título visible truncado + campana según rol**; los
badges de institución/sede/departamento se mueven al panel. La marca permanece en el sidebar/panel
en todos los tramos. La altura usa `100dvh` con respaldo `100vh`, y el `main` reduce su padding y
bloquea su scroll cuando el panel está abierto.

La suite controla el tramo con un **doble de `matchMedia`** instalado en `src/testing/`; no se crea
`karma.conf.js`, no se usa el viewport de Karma como evidencia y los casos existentes de
`app.component.spec.ts` se conservan bajo un tramo de escritorio simulado. La Fase B audita
F-01…F-21 a 320/375 con una tabla de tres capas (documento, `main`, raíz de la vista) y solo corrige
desborde, grillas, padding, wrap y scroll interno.

La feature se implementa en **15 tareas**: T1–T7 son el shell y su accesibilidad; T8–T14 son las
siete áreas de la Fase B; T15 es el cierre en 4200/8080, documentación y regresión.

## 1. Estado verificado y alcance técnico

### 1.1 Lo que existe hoy (leído en el repositorio)

| Hecho | Evidencia |
|---|---|
| El shell arranca con `sidebarAbierto = signal(true)` y alterna `w-64`/`w-20` | `frontend/src/app/app.component.ts:117,386-388`; `app.component.html:3-6` |
| El `aside` es un hermano en el flujo; no hay backdrop ni `<dialog>` | `app.component.html:2-207` |
| No hay utilidades responsive en el shell; sí en algunas grillas de vistas | `app.component.html`; `features/**/*.html` |
| La cabecera tiene `<h1>`, tres badges, la campana y `px-6`/`mr-12`/`-mr-8` | `app.component.html:210-243` |
| El `main` usa `p-6` y `overflow-x-hidden overflow-y-auto` | `app.component.html:245` |
| La marca vive solo en el sidebar | `app.component.html:13-25` |
| La campana usa `<dialog>` + `showModal()` y top layer por `contain:paint` | `campana-notificaciones.component.ts:154-198`; `.html:25-40` |
| La campana se oculta para Superadmin y en `/control` | `app.component.ts:267-280`; `core/auth/roles.ts:80-82` |
| No existe `karma.conf.js` ni viewport configurado en `angular.json` | `frontend/angular.json:81-100`; no hay `karma.conf.js` |
| `index.html` ya tiene el meta viewport | `frontend/src/index.html:7` |
| No está `@angular/cdk`; Tailwind es 3.4 | `frontend/package.json` |
| Las rutas reales de la Fase B son F-01…F-21 | `app.routes.ts`; `features/*/*.routes.ts`; spec §3.1/§7.1 |
| La suite de referencia es 951 SUCCESS / 0 failed y el build 391,87 kB | `MEMORY.md` (02/Dic/2026); se re-mide en T1/T15 |

### 1.2 Frontera

- **Dentro:** `frontend/src/app/app.component.{ts,html,spec.ts}`, un helper de pruebas en
  `frontend/src/testing/`, un helper de foco en `frontend/src/app/shared/utils/`, las plantillas de
  las superficies F-01…F-21 y la documentación de cierre.
- **Fuera:** `backend/`, `database/`, API, DTO, matriz de permisos, autenticación, Clerk,
  `package.json`, `package-lock.json`, `angular.json`, `tailwind.config.js`, `src/index.html`,
  `src/main.ts`, `app.routes.ts`, `core/auth/roles.ts`, `core/services/*`, los catálogos
  `iconos.ts`/`marca.ts`, la campana de la 016, la 029 y la 030. Las vistas solo cambian **clases de
  layout**; no se rediseñan.

### 1.3 Cortes verticales

1. **Tramo y estado:** T1/T2 prueban y crean el doble de `matchMedia` y el modelo de estado. Es el
   eslabón más riesgoso porque define la suite.
2. **Shell:** T3 (navegación única), T4 (`<dialog>`), T5 (cabecera), T6 (tablet/escritorio) y T7
   (altura, padding, accesibilidad). Al cerrar T7 el shell cumple AC-1…AC-13 y AC-19/AC-22.
3. **Fase B:** T8–T14 auditan y corrigen F-01…F-21 por área, con la tabla de evidencia de §7.1.
4. **Cierre:** T15 re-ejecuta suite, `tsc`, build, 4200/8080, `pytest` de regresión y documentación.

## 2. Diseño técnico del shell

### 2.1 Modelo de estado (`AppComponent`)

```ts
export type Tramo = 'movil' | 'tablet' | 'escritorio';

const CONSULTA_TABLET = '(min-width: 768px)';
const CONSULTA_ESCRITORIO = '(min-width: 1024px)';
```

- `tramo = signal<Tramo>('escritorio')`: valor inicial compatible con el layout actual; el
  constructor llama a `actualizarTramo()` una vez para corregirlo según el `matchMedia` real. Si el
  tramo real es escritorio, el estado no cambia y `sidebarAbierto` conserva `true`; si es tablet o
  móvil, `aplicarTramo()` ajusta el estado.
- `esMovil = computed(() => tramo() === 'movil')`, `esTablet`, `esEscritorio`.
- `sidebarAbierto = signal(true)`: estado de la barra en tablet/escritorio; no se usa para el panel
  móvil. `alternarSidebar()` conserva su nombre y su semántica.
- `panelMovilAbierto = signal(false)`: estado del `<dialog>` móvil. Es independiente de
  `sidebarAbierto` para que un cambio de tramo no mezcle ambos.
- `mostrarEtiquetas` se resuelve por contexto de plantilla: `true` en móvil; `sidebarAbierto()` en
  tablet/escritorio. La identidad, el wordmark, las etiquetas de navegación, el texto de cierre de
  sesión y el badge de «Pedidos» dependen de ese valor; el ancho del `aside` sigue dependiendo de
  `sidebarAbierto()`.
- `consultas`: dos `MediaQueryList` creadas en el constructor:
  - `(min-width: 768px)` → `matches` true en tablet y escritorio.
  - `(min-width: 1024px)` → `matches` true solo en escritorio.
  - `calcularTramo()`: si la de 1024 coincide → `escritorio`; si no y la de 768 coincide →
    `tablet`; si no → `movil`.
- `actualizarTramo()`:
  - calcula el tramo; si es igual al actual, no toca `sidebarAbierto` (se respeta el toggle dentro
    del mismo tramo);
  - si cambia, actualiza `tramo` y llama a `aplicarTramo(nuevo)`.
- `aplicarTramo(nuevo)` (D-4):
  - `movil`: cierra el panel móvil (`panelMovilAbierto = false`), deja `sidebarAbierto = false`
    para que el próximo tablet arranque compacto; si el foco estaba dentro del panel, lo mueve al
    disparador móvil.
  - `tablet`: cierra el panel, `sidebarAbierto = false` (compacto).
  - `escritorio`: cierra el panel, `sidebarAbierto = true` (expandido).
  - El cierre del panel en un cambio de tramo es **silencioso** (no intenta enfocar un control que
    se está desmontando); el foco se restaura al control del tramo nuevo con `setTimeout(0)` si
    `document.activeElement` estaba dentro del panel.
- `suscribirMedia`/`dessuscribirMedia`: `addEventListener('change', listener)` con respaldo
  `addListener` si el navegador no expone el primero; en `ngOnDestroy` se eliminan ambos listeners y
  se cierra el `<dialog>` si quedó abierto. `ngOnDestroy` conserva las paradas de
  `TiempoRealService`, `NotificacionService` y `AccionesPendientesService`.
- No se persiste el estado en `localStorage` ni en la URL (D-4).

**Por qué dos consultas y no una:** permiten distinguir tres tramos con dos listeners y un doble de
pruebas pequeño; una consulta por tramo (`max-width: 767px`, rango 768–1023 y `min-width: 1024px`)
triplica los objetos y los bordes que hay que simular. La lógica de `calcularTramo` es pura y se
puede probar con el doble.

### 2.2 Una sola navegación en el DOM

Se define **un** `<ng-template #navegacionShell>` con la marca, el `<nav>`, los badges (solo en
modo diálogo), el bloque de identidad y el cierre de sesión. La plantilla recibe contexto:

```ts
{ mostrarEtiquetas: boolean; modo: 'fijo' | 'dialogo' }
```

- **Tablet/escritorio:** `<aside>` (solo si `!esMovil()`) con
  `<ng-container *ngTemplateOutlet="navegacionShell; context: { mostrarEtiquetas: sidebarAbierto(), modo: 'fijo' }">`.
  El `aside` conserva `w-64`/`w-20` y el toggle actual.
- **Móvil:** `<dialog #dialogoMenu>` (siempre en el DOM, cerrado por defecto) con
  `@if (esMovil())` alrededor del contenido y
  `<ng-container *ngTemplateOutlet="navegacionShell; context: { mostrarEtiquetas: true, modo: 'dialogo' }">`.
  El `<aside>` no se renderiza.

Ventajas:

- El `<nav>` y sus enlaces existen **una vez** en el DOM; el `ng-template` es una definición, no una
  segunda copia. El `@if (esMovil())`/`@else` garantiza que solo un contenedor esté montado.
- La visibilidad por rol se evalúa dentro del único `<nav>`; no hay que duplicar los `@if` de
  `puedeVerDashboard`, `puedeVerInventario`, etc.
- La marca, la identidad y el cierre de sesión tampoco se duplican: el mismo template los pinta en
  el contenedor activo.
- El toggle de escritorio y el botón de cierre móvil se eligen por `modo`; no conviven dos
  `aria-expanded` del menú.

**Alternativa descartada:** dos copias del menú (una `md:hidden` y otra `hidden md:flex`). Duplica
enlaces, nombres accesibles, `routerLink`, visibilidad por rol y pruebas; cualquier cambio habría
que hacerlo dos veces. **Alternativa descartada:** mover el mismo `<aside>` con CSS `fixed` en
móvil; no da el diálogo modal nativo ni el top layer que exige R-3.

### 2.3 Panel móvil con `<dialog>` modal

El `<dialog id="menu-movil">` se mantiene en el DOM y se abre/cierra por señal, igual que la
campana de la 016:

- `effect` que observa `panelMovilAbierto()`:
  - si `true` y `!dialogo.open` → `dialogo.showModal()` y foco inicial en el botón de cierre
    (`#cerrarMenu`);
  - si `false` y `dialogo.open` → `dialogo.close()`.
- `(cancel)="alCancelarMenu($event)"`: `preventDefault()` y `cerrarPanelMovil()` para restaurar el
  foco por el mismo camino que el botón.
- `(close)="alCerrarMenuNativo()"`: sincroniza `panelMovilAbierto = false` si el navegador cerró por
  fuera.
- `(click)="alClicFondoMenu($event)"`: si `event.target === dialogo`, cierra. El clic en el
  `::backdrop` llega al propio `<dialog>`, como en la campana.
- Botón de cierre (`#cerrarMenu`, `app-icono nombre="cerrar"`, 20, 44×44, `aria-label="Cerrar menú
  de navegación"`, **sin** `aria-expanded`). Como el botón vive dentro del `ng-template`, se obtiene
  con `dialogoMenu()?.nativeElement.querySelector('[data-cerrar-menu]')`; no con `@ViewChild`, que
  no desciende a la vista embebida.
- Escape: lo cubre `cancel`; el `keydown` del diálogo solo gestiona Tab/Shift+Tab.
- Foco inicial: botón de cierre; si no existe, primer enfocable o el panel.
- Trampa de foco: helper `shared/utils/foco-dialogo.ts` con el selector de enfocables y la función
  `atraparTabulacion(evento, dialogo)`, usada por el menú. La campana conserva su implementación
  privada; no se refactoriza para no tocar su contrato.
- Retorno de foco: `cerrarPanelMovil()` enfoca `#disparadorMenu`; si el cierre viene de un cambio de
  tramo, el foco se envía al control del tramo nuevo con `setTimeout(0)` y solo si el foco estaba
  dentro del diálogo.
- Navegación: `(click)="alClicNavegacion($event)"` en el `<nav>`; si `esMovil()` y el target está
  dentro de un `<a>`, cierra el panel. El `routerLink` sigue su curso.
- Scroll del fondo: el `main` deja de ser `overflow-y-auto` y pasa a `overflow-y-hidden` mientras
  `panelMovilAbierto()`; al cerrar recupera el scroll y conserva `scrollTop`. No se toca el `body`
  (el shell es `h-screen`/`h-dvh` y no scrollea la página).
- `prefers-reduced-motion`: `motion-reduce:transition-none` en el `aside` y en el panel; no se agrega
  animación nueva.
- `contain:paint`: el `showModal()` saca el diálogo a la **top layer**, igual que la campana, así
  que no lo recorta el `overflow-hidden`/`contain:paint` del shell. No se usa un `div fixed` dentro
  del shell como mecanismo principal.
- ARIA: el `<dialog>` lleva `aria-modal="true"` y `aria-labelledby="titulo-menu-movil"`; el `h2`
  `sr-only` «Menú de navegación» da el nombre. El `<nav>` conserva
  `aria-label="Navegacion principal"`. El disparador lleva `aria-controls="menu-movil"`,
  `aria-expanded` y `aria-haspopup="dialog"`.

**Ancho y altura:** `w-[min(18rem,85vw)]` (≤ 18 rem y ≤ 85 %), `h-screen
supports-[height:100dvh]:h-dvh`, `max-h-none`, `m-0`, `left-0`, `border-0`, borde derecho y
`backdrop:bg-slate-900/60`. La estructura interna es `flex h-full flex-col overflow-hidden` con el
`nav` en `flex-1 overflow-y-auto` y el bloque de identidad/cierre fijo abajo.

### 2.4 Cabecera

- **Móvil:** una fila con:
  - `#disparadorMenu` (solo `esMovil()`): 44×44, icono `menu` 20, `aria-label="Menú de
    navegación"`, `aria-controls="menu-movil"`, `[attr.aria-expanded]="panelMovilAbierto()"`,
    `aria-haspopup="dialog"`.
  - `<h1>` **visible y truncado**: `min-w-0 flex-1 truncate text-base md:text-xl`, texto completo
    «Sistema de Gestión de Insumos». No se usa `sr-only` como sustituto.
  - `app-campana-notificaciones` si `mostrarCampana()`; sin cambios en su contrato.
  - Sin badges en la cabecera; sin marca.
- **Tablet/escritorio:** `<h1>` + `#badgesContexto` (institución/sede/departamento) + campana; sin
  disparador móvil. La marca sigue en el sidebar.
- El contenedor derecho conserva la clase `justify-end` y la campana como **último hijo** cuando
  está presente, para no romper la prueba de la 029 AC-16 (`header div.justify-end`).
- `mr-12` y `-mr-8` se aplican solo desde tablet/escritorio; en móvil se retiran para no generar
  desborde. El `h1` y el grupo izquierdo usan `min-w-0` para que el truncado funcione. El badge
  absoluto de la campana (`-right-1`) se reserva con `pr-1` o equivalente para que el
  `header.scrollWidth` no exceda el `clientWidth`.
- `#badgesContexto` es un `ng-template` compartido: se renderiza en la cabecera cuando
  `!esMovil()` y dentro del panel cuando `esMovil()`, **en el pie junto al bloque de identidad**
  (no en el encabezado del panel). Solo hay una copia visible a la vez; los `data-testid`
  (`contexto-institucional`, `contexto-sede`, `contexto-departamento`) se conservan.
- `mostrarCampana()` no cambia: `!portalControl && puedeVerTickets`, por lo que A/B/S la reciben
  fuera de `/control` y el Superadmin no. La cabecera móvil no la fuerza.
- Tamaños táctiles: disparador y cierre 44×44; nav con altura ≥44 (el `py-3` actual ya la cumple).
  Contraste: se conserva la paleta de la 029; si el disparador/cierre no alcanza 4.5:1/3:1 se ajusta
  el tono dentro de la misma paleta (sin rediseño).

### 2.5 Contenido, altura y padding

- Shell: `h-screen supports-[height:100dvh]:h-dvh` y `overflow-hidden [contain:paint]`;
  `h-screen` se conserva como clase para la prueba existente `.flex.h-screen` y como respaldo de
  navegadores sin `dvh`.
- `main`: `flex-1 overflow-x-hidden bg-[#f7faff] p-4 md:p-6` y
  `[class.overflow-y-auto]="!panelMovilAbierto()"` /
  `[class.overflow-y-hidden]="panelMovilAbierto()"`. No se deja `overflow-y-auto` estático para que
  la clase condicional no dependa del orden de Tailwind.
- El `main` sigue scrolleando internamente en tablet/escritorio; no se agrega scroll de página.
- El diálogo móvil también usa `h-screen supports-[height:100dvh]:h-dvh` para que su pie quede
  dentro del área visible.

### 2.6 Transiciones de tramo

| Cruce | Estado que se aplica | Foco |
|---|---|---|
| 767 → 768 (móvil → tablet) | Cierra el diálogo, quita backdrop/scroll lock, `sidebarAbierto = false` | Si el foco estaba en el panel, pasa al toggle del sidebar |
| 1023 → 1024 (tablet → escritorio) | Cierra el diálogo, `sidebarAbierto = true` | Si el foco estaba en el panel, pasa al toggle |
| 768 → 767 (tablet → móvil) | Cierra el diálogo, `sidebarAbierto = false`, sin riel | Si el foco estaba en el aside, pasa al disparador móvil |
| 1024 → 1023 (escritorio → tablet) | Cierra el diálogo, `sidebarAbierto = false` | Si el foco estaba en el aside, pasa al toggle |
| Dentro del mismo tramo | Se conserva la elección del usuario | Sin cambio |

- El cierre por tramo es silencioso (`cerrarPanelMovil(false)`) y no intenta enfocar un control que
  se desmonta.
- `setTimeout(0)` después de actualizar el tramo para enfocar el control del tramo nuevo si el foco
  estaba dentro del panel/aside. En pruebas se usa `fakeAsync`/`tick()`.
- No quedan dos paneles, dos backdrops, dos `aria-expanded` del menú ni scroll bloqueado.

## 3. Estrategia de pruebas

### 3.1 Doble de `matchMedia`

**Archivo nuevo:** `frontend/src/testing/match-media-falso.ts` (fuera del bundle: `src/testing/` no
se compila en `tsconfig.app.json`).

```ts
export type TramoPrueba = 'movil' | 'tablet' | 'escritorio';

export interface ControlMatchMediaFalso {
  cambiar(tramo: TramoPrueba): void;
  restaurar(): void;
}

export function instalarMatchMediaFalso(inicial: TramoPrueba): ControlMatchMediaFalso;
```

- Implementa `window.matchMedia` con `spyOn` y devuelve un `MediaQueryList` estructural por consulta.
  `matches` se calcula con una **getter** a partir del tramo mutable.
- `addEventListener('change', listener)` y `removeEventListener` se registran; `addListener`/
  `removeListener` funcionan como alias para el código que los use. `dispatchEvent` no es necesario.
- `cambiar(tramo)` actualiza el estado y dispara `change` a los listeners registrados de las dos
  consultas (`(min-width: 768px)` y `(min-width: 1024px)`), de modo que `AppComponent` reacciona
  como en un navegador real.
- `restaurar()` elimina los listeners y revierte el espía. Se llama en `afterEach`; el `spyOn` de
  Jasmine también revierte.
- **Spec del helper** (`frontend/src/testing/match-media-falso.spec.ts`): 320/375 → móvil;
  768/1023 → tablet; 1024/1366 → escritorio; `cambiar()` dispara; `removeEventListener` deja de
  disparar; `restaurar()` devuelve el `matchMedia` original.

**Por qué un doble y no `karma.conf.js`:** el proyecto no tiene configuración de viewport y crear
una solo para esto agrega una pieza de infraestructura que la spec no pide. El doble prueba los tres
tramos y las transiciones sin depender del tamaño real de la ventana ni del entorno de Karma (D-9).

### 3.2 `app.component.spec.ts`

- `beforeEach`: `controlMedia = instalarMatchMediaFalso('escritorio')` antes de crear cualquier
  componente; `afterEach`: `controlMedia.restaurar()`.
- Los **casos existentes se conservan**: `sidebarAbierto()` arranca `true`, `aside` `w-64`/`w-20`,
  toggle con nombre «Mostrar u ocultar el menu lateral», marca/isotipo/wordmark, identidad, badges,
  campana como último hijo de `header div.justify-end`, roles, «sin sesión no muestra el aside».
- **Casos nuevos:**
  1. `tramo`/`esMovil`/`esTablet`/`esEscritorio` en 320/375/768/1023/1024/1366 con el doble.
  2. Móvil: no hay `aside`; el `<dialog id="menu-movil">` está cerrado; el disparador existe con
     `aria-expanded="false"`; `nav` no está en el orden de tabulación.
  3. Abrir: `showModal`/`open`; `aria-expanded="true"`; foco en `#cerrarMenu`; `main` con
     `overflow-y-hidden`; clase de backdrop/ancho.
  4. Cerrar por botón, backdrop (`target === dialog`), Escape (`cancel`) y clic en un enlace;
     `open=false`, `aria-expanded=false`, foco en el disparador, `main` recupera scroll.
  5. Trampa de Tab/Shift+Tab; el cierre no deja enfocables del panel.
  6. Una sola `<nav>` por tramo y ausencia de duplicados de enlaces/`routerLink`; badges en el panel
     en móvil y en la cabecera en tablet/escritorio.
  7. Cabecera móvil: `h1` visible y truncado (no `sr-only`), disparador, campana A/B/S; Superadmin
     sin campana; `/control` sin campana (probar por rol y, si el router lo permite, por URL).
  8. Tablet: `sidebarAbierto=false`, `w-20`; toggle → `w-64`; toggle → `w-20`.
  9. Escritorio: `sidebarAbierto=true`, `w-64`; comportamiento actual.
  10. Transiciones 767/768 y 1023/1024: sin backdrop, sin scroll lock, sin foco atrapado, sin panel
      duplicado.
  11. `dvh`: clases `h-screen` + `supports-[height:100dvh]:h-dvh`; `main` `p-4 md:p-6`.
  12. `aria-expanded` del menú: el disparador es el único del **menú**; el toggle interno no se pinta
      y el cierre no lo lleva. El selector se acota a `#menu-movil` y `#disparadorMenu`; la campana
      conserva el suyo (016) y **no** entra en la aserción.
- **No se debilita ninguna aserción.** Los casos que dependen del ancho se controlan con el doble;
  no se eliminan ni se omiten. Cambios de expectativa se justifican en la tarea y la evidencia.

### 3.3 Accesibilidad, contraste y movimiento

- Teclado: Tab/Shift+Tab dentro del diálogo, Escape, retorno de foco, `#disparadorMenu` con
  `aria-controls` y `aria-expanded`, cierre con nombre.
- Contraste: se mide con DevTools/axe o Lighthouse sobre el disparador, el cierre, el título y el
  panel; se registran ratios (texto ≥ 4.5:1, icono ≥ 3:1, panel/backdrop ≥ 3:1 o borde/sombra
  visible). No se agrega dependencia.
- Movimiento: `prefers-reduced-motion: reduce` en DevTools; el `aside`/panel no animan.
- Tamaño táctil: `getBoundingClientRect()` del disparador/cierre (≥44×44) y altura de los ítems de
  navegación (≥44) en móvil.

### 3.4 AC-22 (`dvh`)

- En Karma se verifica que el shell tenga `h-screen` + `supports-[height:100dvh]:h-dvh` y que el
  `main` esté dentro del shell. La altura real con barra de navegador no se puede simular en Karma.
- Evidencia manual:
  1. Preferida: teléfono Android/iPhone real con Chrome/Safari y depuración remota; abrir 4200/8080
     a 375×667 con la barra visible; medir `window.visualViewport.height`,
     `main.getBoundingClientRect().bottom` y la altura computada del shell.
  2. Si no hay teléfono: DevTools responsive 375×667 y, para simular la barra, repetir con alto
     **611 px** (667 − 56 px de barra); el `main.bottom` debe quedar ≤ 611 y el último control debe
     ser alcanzable. Se registra el método usado.
  3. Repetir con la barra oculta y a 320×568 si está disponible.
- Criterio: `main.bottom <= visualViewport.height` (o el alto simulado), sin scroll de página y con
  el último control visible/clickeable.

### 3.5 Comandos

```powershell
cd frontend
$env:CHROME_BIN = "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
npx ng test --watch=false --browsers=ChromeHeadless
npx tsc --noEmit -p tsconfig.spec.json
npx ng build
```

- No se usa `npm test` (watch).
- La suite completa se corre en cada tarea; el conteo final se registra en T15.
- `ng build` debe quedar ≤ 400 kB (referencia 391,87 kB).

## 4. Fase B — auditoría de vistas

### 4.1 Método por superficie

Para cada F-xx de §3.1/§7.1, en 320 y 375 px, con el rol de la matriz:

1. Abrir la ruta y esperar a que la vista no esté en esqueleto.
2. Medir **tres capas**:
   - `document.documentElement.scrollWidth` vs `clientWidth`;
   - `main` (o raíz de la vista si no hay shell) `scrollWidth` vs `clientWidth`;
   - raíz de la vista (`app-*`, `#panel-existencias`, `#panel-gestion`) `scrollWidth` vs
     `clientWidth`.
3. Detectar **contenido cortado** con la definición de spec §5.6: elementos cuyo rect excede el
   `clientWidth` de un ancestro con `overflow-x` distinto de `visible` sin un ancestro
   `overflow-x: auto|scroll` que lo contenga; o una acción primaria fuera del `visualViewport` sin
   scroll permitido.
4. Registrar en la tabla de evidencia: F-xx, ruta, rol, 320/375, los tres pares de medidas,
   elementos cortados, acción primaria alcanzable, resultado y corrección aplicada (o «sin
   cambios»).
5. Si no hay desborde, se registra «OK» y no se toca la vista.

**Snippet de apoyo (DevTools):**

```js
(() => {
  const d = document.documentElement;
  const m = document.querySelector('main');
  const r = document.querySelector('app-dashboard'); // cambiar por F-xx
  return [d, m, r].filter(Boolean).map((e) => ({
    tag: e.tagName,
    sw: e.scrollWidth,
    cw: e.clientWidth,
    ok: e.scrollWidth <= e.clientWidth,
  }));
})();
```

### 4.2 Correcciones permitidas

- Contenedores: `w-full`, `max-w-full`, `min-w-0`, `overflow-x-auto` cuando la tabla lo justifique.
- Grillas: una columna por defecto; `md:`/`lg:`/`xl:` para recuperar columnas.
- Padding y tamaño de texto: `p-4 sm:p-6`, `text-sm`/`text-base`, sin perder jerarquía.
- Wrap: `flex-wrap`, `flex-col` en móvil, `sm:flex-row`, `items-start`.
- Botones: `w-full sm:w-auto`, `whitespace-normal` si el texto es largo.
- Diálogos/overlays: `max-h-[calc(100dvh-2rem)]`, `overflow-y-auto`, `w-full`, `max-w-...`; sin
  cambiar su contrato.
- **No permitido:** cambiar textos, quitar columnas, ocultar información, convertir tablas en
  tarjetas, introducir componentes nuevos, CSS quemado, dependencias o rediseño.
- Si una vista necesita más que esto, se **declara fuera** y se difiere; no se oculta contenido.

### 4.3 Reparto por tarea

| Tarea | F-xx | Superficie | Rol(es) |
|---|---|---|---|
| T8 | F-02 | Dashboard | A, B, S |
| T9 | F-03, F-04, F-05 | Inventario (existencias, gestión, detalle de producto) | A/B/S, A, A/B/S |
| T10 | F-06, F-07 | Pedidos (tablero y detalle) | A, B, S |
| T11 | F-08, F-09, F-10 | Administración (sedes, departamentos, usuarios) | A |
| T12 | F-11, F-12, F-13, F-14 | Compras (órdenes, necesidades, alta/edición, recepción) | A, A, A, B |
| T13 | F-15, F-16, F-17, F-18, F-19, F-20 | Control (login, alta, dashboard SaaS, instituciones, capacidades, administradores) | sin sesión, Superadmin |
| T14 | F-01, F-21 | Login institucional y acceso denegado | sin sesión, S |

### 4.4 Puntos de inspección conocidos (no sustituyen la medición)

- **F-02:** KPI `md:grid-cols-4`, tablas con `overflow-x-auto`, tarjetas `p-6`; verificar 768/1024
  y que las cifras no se recorten.
- **F-03/F-04/F-05:** tabla de catálogo `min-w-[760px]` dentro de `overflow-x-auto`; pestañas y
  rail de categorías con scroll horizontal; `min-w-[12rem]` del filtro; `dl` y tabla de detalle.
- **F-06/F-07:** cabecera `flex justify-between` con «+ Crear pedido»; filtros `sm:min-w`; kanban
  `md:grid-cols-3`; `<dialog>` de alta sin `max-h`/scroll; tablas del detalle.
- **F-08–F-10:** formularios `md:grid-cols-2`, pestañas, bloques de edición y botones.
- **F-11–F-14:** tablas con `overflow-x-auto`; formularios `md:grid-cols-12`; overlays
  `fixed inset-0 z-30` sin `max-h`/scroll; recepción.
- **F-15–F-20:** login de control, formularios `md:grid-cols-2`, dashboard SaaS con
  `overflow-x-auto`, tablas y botones.
- **F-01/F-21:** login `max-w-md`/`px-4` y Clerk; acceso denegado `max-w-lg`/`p-8`.

### 4.5 Diálogos y overlays

- La campana (`<dialog>`), el alta/edición de pedido (`<dialog>`) y los tres overlays
  `fixed inset-0 z-30` de `lista-ordenes` (facturación y cancelación) y `recepcion-bodega`
  (confirmación) deben caber en 320/375 con scroll interno.
- Secuencia con el menú: si un diálogo/overlay cubre el fondo, el disparador no se alcanza con el
  puntero y el panel no se abre por encima; si el panel está abierto, se cierra antes; un diálogo
  abierto no queda por debajo del panel.
- No se cambia el contrato de ninguno; solo se ajustan `max-h`/`overflow` si desbordan.

## 5. Archivos a tocar

### 5.1 Nuevos

| Archivo | Responsabilidad | Tarea |
|---|---|---|
| `frontend/src/testing/match-media-falso.ts` | Doble de `matchMedia`, cambios y restauración | T1 |
| `frontend/src/testing/match-media-falso.spec.ts` | Contrato del doble | T1 |
| `frontend/src/app/shared/utils/foco-dialogo.ts` | Selector de enfocables y `atraparTabulacion` para el menú | T4 |
| `frontend/src/app/shared/utils/foco-dialogo.spec.ts` | Prueba del helper de foco | T4 |

### 5.2 Modificados

| Archivo | Cambio | Tarea |
|---|---|---|
| `frontend/src/app/app.component.ts` | Tramo, `matchMedia`, estado del panel, `ngOnDestroy`, `NgTemplateOutlet` | T2–T6 |
| `frontend/src/app/app.component.html` | Shell responsive, plantilla única de navegación, `<dialog>`, cabecera, `main`, `dvh` | T3–T7 |
| `frontend/src/app/app.component.spec.ts` | Doble de `matchMedia`, casos nuevos, suites existentes | T1–T7 |
| `frontend/src/testing/README.md` | Índice del nuevo doble | T1 |
| `frontend/src/testing/funcional/README.md` | Conteo/índice al cerrar si cambia | T15 |
| `frontend/src/testing/no_funcional/compatibilidad/README.md` | Nota de la cobertura de tramos de la 031 | T15 |
| `frontend/src/testing/no_funcional/usabilidad/README.md` | Nota de contraste/teclado de la 031 | T15 |
| `frontend/src/app/features/dashboard/dashboard.component.html` | Solo desborde F-02 | T8 |
| `frontend/src/app/features/inventario/inventario.component.html` | Solo desborde F-03/F-04 | T9 |
| `frontend/src/app/features/inventario/producto-detalle.component.html` | Solo desborde F-05 | T9 |
| `frontend/src/app/features/tickets/tickets.component.html` | Solo desborde F-06 | T10 |
| `frontend/src/app/features/tickets/ticket-detalle.component.html` | Solo desborde F-07 | T10 |
| `frontend/src/app/features/administracion/administracion.component.html` y `administracion-nav.component.html` | Tabs/layout F-08–F-10 | T11 |
| `frontend/src/app/features/administracion/{sedes,departamentos,usuarios}.component.html` | Solo desborde F-08–F-10 | T11 |
| `frontend/src/app/features/compras/lista-ordenes/lista-ordenes.component.html` | Tabla y overlays F-11 | T12 |
| `frontend/src/app/features/compras/necesidades/necesidades.component.html` | Solo desborde F-12 | T12 |
| `frontend/src/app/features/compras/nueva-orden/nueva-orden.component.html` | Solo desborde F-13 | T12 |
| `frontend/src/app/features/compras/recepcion-bodega/recepcion-bodega.component.html` | Tabla/overlay F-14 | T12 |
| `frontend/src/app/features/control/control-login.component.html` | Solo desborde F-15 | T13 |
| `frontend/src/app/features/control/alta-institucion.component.html` | Solo desborde F-16 | T13 |
| `frontend/src/app/features/control/dashboard-saas.component.html` | Solo desborde F-17 | T13 |
| `frontend/src/app/features/control/instituciones.component.html` | Solo desborde F-18 | T13 |
| `frontend/src/app/features/control/capacidades.component.html` | Solo desborde F-19 | T13 |
| `frontend/src/app/features/control/administradores-control.component.html` | Solo desborde F-20 | T13 |
| `frontend/src/app/features/auth/login.component.html` | Solo desborde F-01 | T14 |
| `frontend/src/app/features/acceso-denegado/acceso-denegado.component.html` | Solo desborde F-21 | T14 |
| `docs/spec/stack.md` | Regla responsive (tramos, estados, sin dependencias) | T15 |
| `AGENTS.md` §6 | Norma permanente si se aprueba | T15 |
| `MEMORY.md` / `docs/spec/roadmap.md` | Estado y fila 031 al cerrar | T15 |
| `docs/spec/features/031-ui-responsiva/tasks.md` | Casillas y evidencia | T15 |
| `docs/spec/features/031-ui-responsiva/spec.md` | Marcas de AC y evidencia, sin cambiar texto/numeración | T15 |

### 5.3 No se tocan

- `backend/**`, `database/**`, API, DTO, matriz, autenticación, Clerk.
- `frontend/package.json`, `frontend/package-lock.json` (sin dependencias).
- `frontend/angular.json`, `frontend/tailwind.config.js`, `frontend/src/index.html`,
  `frontend/src/main.ts`, `frontend/src/styles.scss`.
- `frontend/src/app/app.routes.ts`, `core/auth/roles.ts`, `core/services/**`.
- `shared/components/campana-notificaciones/**` (su contrato y su `aria-expanded` no cambian).
- `shared/config/iconos.ts` y `shared/config/marca.ts` (no hay iconos ni assets nuevos).
- Las specs de 016, 029 y 030; no se reabren.
- Las vistas solo reciben clases de layout; no se cambian textos, contratos, formularios ni lógica.

## 6. Riesgos y mitigaciones

| Riesgo | Mitigación |
|---|---|
| **R-1 — El viewport de Karma (800×600) no es evidencia de producto.** | Doble de `matchMedia` (T1) y matriz §7.1; los casos existentes se ejecutan como escritorio simulado. |
| **R-2 — Duplicar navegación/badges.** | `ng-template` único + `@if` por contenedor; un solo `<nav>`; `#badgesContexto` se renderiza en cabecera **o** panel, nunca ambos. |
| **R-3 — `contain:paint` recorta el panel.** | `<dialog>` + `showModal()` (top layer), igual que la campana; verificación en 4200/8080. |
| **R-4 — Trampa de foco artesanal.** | Helper probado `foco-dialogo.ts`; `cancel`/`close`; pruebas de Tab/Shift+Tab y foco inicial/retorno. |
| **R-5 — 320 px es extremo.** | Scroll interno de tablas; si una vista necesita rediseño, se declara y difiere. |
| **R-6 — Desborde de alcance.** | Fase B acotada a F-01…F-21 y a las correcciones permitidas. |
| **R-7 — `100vh`/barra del navegador.** | `h-screen` + `supports-[height:100dvh]:h-dvh`; AC-22 manual con `visualViewport`/alto simulado. |
| **R-8 — 8080 con imagen congelada.** | Rebuild y `--force-recreate`; hash/id en la evidencia. |
| **R-9 — Choque con diálogos/overlays.** | Cerrar el panel antes; el overlay cubre el fondo; verificación AC-16. |
| **R-10 — El test de la shell se rompe por el nuevo template.** | Conservar `aside`, `w-64`/`w-20`, `header div.justify-end`, último hijo campana, nombre del toggle e identidad; correr la suite en cada tarea. |
| **R-11 — `matchMedia` no existe o no dispara en el doble.** | Helper con getter `matches` y listeners; spec propia; `restaurar()` en `afterEach`. |
| **R-12 — `showModal()` no disponible en un navegador.** | Chromium/Edge lo soportan; si fallara, fallback D-5 (overlay `role=dialog` con trampa de foco y scroll lock), sin cambiar la spec. |

### 6.1 Plan de reversión si el `<dialog>` no se comporta en 8080

1. **Fallback permitido por D-5:** sustituir el `<dialog>` por un contenedor `div role="dialog"`
   `aria-modal="true"` con backdrop `fixed inset-0 z-50`, el mismo helper de foco, cierre por
   Escape/backdrop/navegación y el mismo `panelMovilAbierto`; no cambia ningún AC ni la API.
2. Si el fallback tampoco cumple foco/scroll, **revertir los commits de T2–T7** (shell) y dejar la
   Fase B sin aplicar; la feature no se cierra. No hay migración, DDL ni datos que revertir.
3. Si el problema es solo de caché de 8080, reconstruir la imagen y comparar hash antes de revertir.

## 7. Cierre

### 7.1 Comandos

```powershell
cd frontend
$env:CHROME_BIN = "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
npx ng test --watch=false --browsers=ChromeHeadless
npx tsc --noEmit -p tsconfig.spec.json
npx ng build
```

```powershell
cd ..
docker compose -f docker-compose.yml build frontend
docker compose -f docker-compose.yml up -d --force-recreate frontend
```

```powershell
cd backend
pytest
```

### 7.2 Verificación funcional

- **4200** con los cuatro roles y los dos logins sin sesión, según la matriz §7.1, a **320, 375,
  768, 1024 y 1366**:
  - móvil: panel cerrado, apertura/cierre por botón/backdrop/Escape/navegación, foco, scroll lock,
    título visible truncado, campana A/B/S y no Superadmin, badges en el panel;
  - tablet: compacto, expandir y volver a compacto; sin backdrop;
  - escritorio: expandido/colapsable como hoy; campana como último hijo;
  - Fase B: F-01…F-21 con la tabla de tres capas y sin contenido cortado;
  - AC-22: 375×667 con barra visible/oculta (o alto simulado 611) y último control alcanzable;
  - consola limpia.
- **8080:** reconstruir la imagen; confirmar bundle/hash nuevo y humo a 320 y 1366 con el menú y una
  vista de negocio. No se acepta verificar 8080 sin rebuild.
- **Contrato:** sin cambios en `backend/`/`database/`; matriz **77** y `/openapi.json` **79**
  intactos; `pytest` de regresión verde.

### 7.3 Documentación

- `docs/spec/stack.md`: sección de UI responsive con tramos, estados, `dvh`, `matchMedia` y «sin
  dependencias».
- `AGENTS.md` §6: si la regla se considera permanente.
- `MEMORY.md` y `roadmap.md`: estado de la 031 y fila de cierre; sin reabrir 029/030/016.
- `frontend/src/testing/README.md` y `funcional/README.md`: nuevo doble y conteo de specs.
- `frontend/src/testing/no_funcional/compatibilidad/README.md` y `usabilidad/README.md`: cobertura
  de tramos/contraste de la 031.
- `spec.md`: marcar AC-1…AC-22 con evidencia; no cambiar texto ni numeración.
- `tasks.md`: todas las casillas de T1–T15.

## 8. Trazabilidad AC → tarea

| AC | Tarea(s) |
|---|---|
| AC-1, AC-2 | T2, T5, T6 |
| AC-3 | T2, T6 |
| AC-4 | T2, T3, T4 |
| AC-5, AC-6, AC-7, AC-8 | T3, T4, T7 |
| AC-9, AC-10, AC-11, AC-12 | T2, T3, T4, T5 |
| AC-13 | T2, T3, T4, T6 |
| AC-14, AC-15, AC-16 | T8–T14 (y T3/T4/T12 para diálogos) |
| AC-17 | T1–T7, T15 |
| AC-18 | T15 |
| AC-19 | T7 |
| AC-20 | T15 |
| AC-21 | T15 |
| AC-22 | T7, T15 |

## 9. Decisiones de aprobación (cerradas)

1. **AC-7 / `aria-expanded` (cerrada 07/Dic/2026).** «Un solo `aria-expanded` en móvil» se refiere a
   los controles del **menú lateral** (disparador de la cabecera; sin toggle interno ni cierre con el
   atributo). La **campana de la 016 conserva el suyo** para su propio diálogo. No es una excepción:
   es la lectura correcta y evita contradecir la 016.
2. **Orden de T7 (cerrada 07/Dic/2026).** Se mantienen **15 tareas**; **T7 no se divide**. T7 agrupa
   altura/padding y accesibilidad/contraste (AC-19/AC-22) tal como está en `tasks.md`. No se autoriza
   la división en T7.1/T7.2 en esta feature.
