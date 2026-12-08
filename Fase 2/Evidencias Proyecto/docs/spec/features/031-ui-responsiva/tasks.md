# Tareas — Feature 031: UI responsiva del shell y las vistas

**Feature:** `031-ui-responsiva/`
**Spec:** [spec.md](spec.md) — **aprobada (07/Dic/2026); 22 AC**
**Plan:** [plan.md](plan.md) — aprobado; implementado y verificado; **cerrada (07/Dic/2026); `@reviewer` APROBADO**
**Hito:** 2 — 11/Dic/2026
**Tareas:** 15 (T1–T15)

> **Granularidad.** Una tarea = una llamada de `@implementer`. T1–T7 construyen el shell; T8–T14
> auditan la Fase B por área; T15 cierra. T1–T7 son secuenciales. T8–T14 dependen de T7 y pueden
> ejecutarse en cualquier orden, pero **una por llamada**. T15 va al final.

> **Orden crítico.** `T1 → T2 → T3 → T4 → T5 → T6 → T7 → (T8…T14) → T15`.

> **Decisión cerrada (07/Dic/2026) — AC-7.** «Un solo `aria-expanded` en móvil» se refiere a los
> controles del **menú lateral**: el disparador de la cabecera es el único con el atributo; el
> toggle interno no se pinta en móvil y el cierre no lo lleva. La campana de la 016 conserva su
> propio `aria-expanded` porque es otro diálogo. Los tests de AC-7 se acotan a `#menu-movil` y
> `#disparadorMenu`; no se inspecciona el de la campana. No hay pregunta abierta.

> **Sin dependencias.** No se instala `@angular/cdk` ni ningún kit. No se toca `package.json` ni
> `package-lock.json`. No se crea `karma.conf.js`.

## Convenciones

- **TDD:** cada tarea escribe **primero** la prueba (o la medición que falla) y deja la suite en
  verde antes de marcarse. En las tareas de Fase B, la «prueba en rojo» es la **medición de
  desborde/corte** de la tabla F-xx; si la vista ya está bien, se registra `OK` y no se toca.
- No se relaja ni se elimina una prueba existente para que pase. Si una expectativa cambia por el
  tramo, se justifica en la tarea y en la evidencia.
- Las casillas `[ ]` las marca el implementador, no el planificador.
- **Frontend:**
  ```powershell
  cd frontend
  $env:CHROME_BIN = "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
  npx ng test --watch=false --browsers=ChromeHeadless
  ```
  **Nunca** `npm test` a secas.
- **Tipos y build:** `npx tsc --noEmit -p tsconfig.spec.json` y `npx ng build`.
- **Backend:** no se toca por tarea. Al cierre, `cd backend; pytest` como regresión.
- **4200/8080:** 4200 es el recorrido funcional; 8080 exige rebuild de la imagen (AGENTS.md §8.6).
- **Contrato:** matriz 77 y `/openapi.json` 79 intactos; sin cambios de API, DDL, permisos ni
  dependencias.
- **Evidencia:** cada AC se marca en `spec.md` con su evidencia al cerrar; no se cambia el texto ni
  la numeración de los AC.

---

## T1 — Doble de `matchMedia` y su spec

**ACs:** AC-3, AC-4, AC-13, AC-17 (soporte).
**Toca:** `frontend/src/testing/` y su README.
**Depende de:** nada.
**Objetivo:** tener un doble determinista de `matchMedia` que permita probar los tres tramos y sus
transiciones sin `karma.conf.js` ni el viewport de Karma.

**Archivos:**
- `frontend/src/testing/match-media-falso.ts` (nuevo).
- `frontend/src/testing/match-media-falso.spec.ts` (nuevo).
- `frontend/src/testing/README.md` (índice).

**Prueba primero (rojo):** `match-media-falso.spec.ts` con los casos de abajo; falla porque el
módulo no existe.

**Pasos:**

- [x] Definir `TramoPrueba = 'movil' | 'tablet' | 'escritorio'`,
      `ControlMatchMediaFalso { cambiar(tramo); restaurar(); }` y
      `instalarMatchMediaFalso(inicial)`.
- [x] Implementar `window.matchMedia` con `spyOn`; devolver un `MediaQueryList` estructural por
      consulta con `media`, `matches` por getter, `addEventListener`/`removeEventListener` y
      `addListener`/`removeListener` como alias.
- [x] `cambiar(tramo)` actualiza el estado y dispara `change` a los listeners de
      `(min-width: 768px)` y `(min-width: 1024px)`.
- [x] `restaurar()` elimina listeners y revierte el espía; se usa en `afterEach`.
- [x] Casos: 320/375 → móvil; 768/1023 → tablet; 1024/1366 → escritorio; `cambiar()` dispara y
      actualiza `matches`; `removeEventListener` deja de disparar; `restaurar()` devuelve el
      `matchMedia` original.
- [x] Registrar el helper en `frontend/src/testing/README.md` (no entra al bundle: `tsconfig.app`
      solo compila `src/main.ts`).

**Verificación:**

```powershell
cd frontend
$env:CHROME_BIN = "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
npx ng test --watch=false --browsers=ChromeHeadless
```

**Hecho cuando:** el helper y su spec pasan; cubre los tres tramos, los bordes 767/768 y
1023/1024, el cambio de tramo y la restauración; no se agregó ninguna dependencia.

---

## T2 — Modelo de estado del shell y transiciones de tramo

**ACs:** AC-1, AC-2, AC-3, AC-4, AC-13 (modelo); AC-17 (suite).
**Toca:** `app.component.ts` y `app.component.spec.ts`.
**Depende de:** T1.
**Objetivo:** que `AppComponent` conozca el tramo y aplique el estado por tramo sin cambiar todavía
el DOM.

**Archivos:**
- `frontend/src/app/app.component.ts`.
- `frontend/src/app/app.component.spec.ts`.

**Prueba primero (rojo):** en `app.component.spec.ts`, instalar el doble en `beforeEach` con
`'escritorio'`, restaurarlo en `afterEach`, y agregar casos que fallen porque no existe `tramo()`:
tablet → `sidebarAbierto=false`; móvil → `panelMovilAbierto=false`; escritorio →
`sidebarAbierto=true`; cambio 767→768/1023→1024 sin residuos. Los casos existentes deben seguir
en escritorio simulado.

**Pasos:**

- [x] Agregar `Tramo`, `CONSULTA_TABLET`, `CONSULTA_ESCRITORIO`, `tramo = signal<Tramo>('escritorio')`,
      `esMovil`, `esTablet`, `esEscritorio` y `panelMovilAbierto = signal(false)`.
- [x] Crear las dos `MediaQueryList` en el constructor; `calcularTramo()` y `actualizarTramo()`.
- [x] `aplicarTramo(nuevo)`: móvil/tablet → `sidebarAbierto=false` y panel cerrado; escritorio →
      `sidebarAbierto=true`; no resetear dentro del mismo tramo.
- [x] Suscribir `change` con `addEventListener` y respaldo `addListener`; remover en
      `ngOnDestroy`; cerrar el diálogo si quedó abierto.
- [x] Conservar `alternarSidebar()` y las paradas de servicios existentes.
- [x] En la prueba, `controlMedia.cambiar(...)`, `fixture.detectChanges()` y `TestBed.flushEffects()`
      cuando corresponda.

**Verificación:**

```powershell
cd frontend
$env:CHROME_BIN = "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
npx ng test --watch=false --browsers=ChromeHeadless
```

**Hecho cuando:** los tres tramos y los cuatro cruces se prueban; los casos existentes siguen en
verde bajo escritorio simulado; no queda ningún listener al destruir; el DOM aún no cambió.

---

## T3 — Navegación y marca compartidas, sin duplicar el DOM

**ACs:** AC-10, AC-11, AC-12; AC-17.
**Toca:** `app.component.html`, `app.component.ts` (import de `NgTemplateOutlet`) y
`app.component.spec.ts`.
**Depende de:** T2.
**Objetivo:** extraer marca, navegación, identidad y cierre de sesión a un único `ng-template` y
elegir `<aside>` o `<dialog>` según el tramo, con **un solo** `<nav>` en el DOM.

**Archivos:**
- `frontend/src/app/app.component.html`.
- `frontend/src/app/app.component.ts`.
- `frontend/src/app/app.component.spec.ts`.

**Prueba primero (rojo):** casos que fallen porque aún no existe la plantilla compartida:
- escritorio/tablet: un `aside` con un `nav`;
- móvil: no hay `aside`; hay un `<dialog id="menu-movil">` cerrado con un `nav`;
- `querySelectorAll('nav').length === 1` en cada tramo;
- los enlaces por rol y la marca/identidad aparecen una sola vez;
- no hay dos copias de `routerLink` ni de `data-testid` de identidad.

**Pasos:**

- [x] Definir `<ng-template #navegacionShell let-mostrarEtiquetas="mostrarEtiquetas"
      let-modo="modo">` con: encabezado de marca (isotipo/wordmark), `<nav>`, bloque de identidad y
      cierre de sesión.
- [x] Pasar `modo: 'fijo' | 'dialogo'`; en `dialogo` pintar el botón de cierre; en `fijo` el toggle
      actual con `aria-label="Mostrar u ocultar el menu lateral"` y `aria-expanded`.
- [x] Renderizar el template en `<aside>` si `!esMovil()` y en `<dialog id="menu-movil">` (siempre en
      el DOM, cerrado) con el contenido `@if (esMovil())`; la apertura es T4. En escritorio el
      `<dialog>` queda vacío y cerrado, sin navegación duplicada.
- [x] Definir `#badgesContexto` y renderizarlo en la cabecera cuando `!esMovil()` y dentro del pie
      del panel, **junto al bloque de identidad**, cuando `esMovil()`; conservar `data-testid` y
      prefijos `sr-only`.
- [x] Importar `NgTemplateOutlet` desde `@angular/common`; conservar `aside`, `w-64`/`w-20`,
      `data-testid="identidad-sidebar"`, iconos, marca y textos.
- [x] Sustituir en el template las condiciones de **marca (wordmark/alt), etiquetas, identidad,
      textos del cierre de sesión y badge de «Pedidos»** que hoy usan `sidebarAbierto()` por
      `mostrarEtiquetas`; el ancho del `aside` sigue usando `sidebarAbierto()`. En móvil
      `mostrarEtiquetas=true`, así que el badge va después del texto y no anclado al icono.
- [x] No duplicar los `@if` de rol: viven dentro del único `<nav>`.
- [x] Dejar el `<dialog>` sin `showModal()` ni backdrop todavía; no debe abrirse en T3.

**Verificación:**

```powershell
cd frontend
$env:CHROME_BIN = "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
npx ng test --watch=false --browsers=ChromeHeadless
```

**Hecho cuando:** existe un único `<nav>` por tramo; el `aside` conserva sus clases y la prueba de
la 029; el móvil tiene el diálogo cerrado con la misma navegación; no hay enlaces ni nombres
accesibles duplicados.

> **Corrección post-smoke (07/Dic/2026).** Con la barra compacta, los enlaces del `<nav>` quedaban
> solo con el icono `aria-hidden` y sin nombre accesible. Se añadió
> `[attr.aria-label]="mostrarEtiquetas ? null : '…'"` a Dashboard, Inventario, Compras, Órdenes de
> Compra, Recepción de Compras, Administración, Dashboard SaaS e Instituciones; **Pedidos** conserva
> su `aria-label` dinámico de la 016. Prueba en `app.component.spec.ts`: en tablet (768) compacta
> todos los `nav a` tienen nombre por rol, y en escritorio expandido el `aria-label` es `null` para
> los enlaces etiquetados (el nombre vuelve a venir del texto visible). Verificado también en T6.

---

## T4 — Panel móvil `<dialog>`: apertura, cierre, foco y scroll

**ACs:** AC-4, AC-5, AC-6, AC-7, AC-8, AC-13, AC-16 (secuencia).
**Toca:** `app.component.ts`, `app.component.html`, `app.component.spec.ts` y el helper de foco.
**Depende de:** T3.
**Objetivo:** que el panel móvil sea un diálogo modal real con backdrop, foco atrapado, cierre por
Escape/backdrop/botón/navegación, scroll del fondo bloqueado y retorno de foco.

**Archivos:**
- `frontend/src/app/app.component.ts`.
- `frontend/src/app/app.component.html`.
- `frontend/src/app/app.component.spec.ts`.
- `frontend/src/app/shared/utils/foco-dialogo.ts` (nuevo).
- `frontend/src/app/shared/utils/foco-dialogo.spec.ts` (nuevo).

**Prueba primero (rojo):** `foco-dialogo.spec.ts` y los casos del panel:
- abrir → `dialog.open=true`, `aria-expanded=true`, foco en `#cerrarMenu`, `main` con
  `overflow-y-hidden`; el selector de AC-7 se acota a `#menu-movil` y `#disparadorMenu` y **excluye
  la campana** (016);
- cerrar por botón, backdrop (`target === dialog`), Escape (`cancel`) y clic en enlace →
  `open=false`, `aria-expanded=false`, foco en `#disparadorMenu`, `main` recupera scroll;
- Tab/Shift+Tab ciclan dentro; no quedan enfocables del panel al cerrar.

**Pasos:**

- [x] Crear `foco-dialogo.ts` con el selector de enfocables y `atraparTabulacion(evento, dialogo)`.
      No cambiar la campana.
- [x] Agregar `panelMovilAbierto`, `viewChild` del diálogo y del disparador, `abrirPanelMovil()`,
      `cerrarPanelMovil(restaurarFoco = true)` y `alCancelarMenu`, `alCerrarMenuNativo`,
      `alClicFondoMenu`, `alClicNavegacion`, `alPresionarTeclaMenu`. El botón de cierre se consulta
      con `dialogoMenu()?.nativeElement.querySelector('[data-cerrar-menu]')`, porque vive dentro del
      `ng-template`; no usar `@ViewChild` para él.
- [x] Incluir en la cabecera el **disparador mínimo** `#disparadorMenu` (icono `menu`, 20, 44×44,
      `aria-label="Menú de navegación"`, `aria-controls="menu-movil"`, `aria-expanded`,
      `aria-haspopup="dialog"`) para poder abrir y probar el retorno de foco; T5 completa la
      composición del resto de la cabecera.
- [x] `effect` que sincroniza `showModal()`/`close()` y enfoca el cierre al abrir.
- [x] `(cancel)` con `preventDefault()`; `(close)` sincroniza; `(click)` comprueba el target;
      `(keydown)` llama al helper.
- [x] Cerrar al navegar desde un `<a>`; el foco vuelve al disparador.
- [x] `[class.overflow-y-hidden]`/`[class.overflow-y-auto]` en `main` según el panel.
- [x] Clases del diálogo: `fixed inset-y-0 left-0 m-0 h-screen
      supports-[height:100dvh]:h-dvh max-h-none w-[min(18rem,85vw)] max-w-none border-0
      bg-slate-900 p-0 text-white backdrop:bg-slate-900/60`; `aria-modal="true"`,
      `aria-labelledby="titulo-menu-movil"` y `h2` oculto.
- [x] `motion-reduce:transition-none`; no agregar animación nueva.

**Verificación:**

```powershell
cd frontend
$env:CHROME_BIN = "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
npx ng test --watch=false --browsers=ChromeHeadless
```

**Hecho cuando:** el panel abre/cierra por los cuatro caminos; el foco entra, cicla y vuelve; el
fondo no scrollea; el diálogo no queda recortado por `contain:paint`; la campana no se modificó.

---

## T5 — Cabecera móvil: disparador, título truncado, campana y badges

**ACs:** AC-9, AC-10, AC-12, AC-19 (cabecera), AC-17.
**Toca:** `app.component.html`, `app.component.ts` (si hace falta un computed) y
`app.component.spec.ts`.
**Depende de:** T4.
**Objetivo:** que en móvil la cabecera quede con disparador + título visible truncado + campana
según rol; badges al panel; marca solo en sidebar/panel.

**Archivos:**
- `frontend/src/app/app.component.html`.
- `frontend/src/app/app.component.ts`.
- `frontend/src/app/app.component.spec.ts`.

**Prueba primero (rojo):** casos que fallen porque la cabecera aún es la de escritorio:
- móvil: `#disparadorMenu` existe, `aria-controls="menu-movil"`, `aria-expanded=false`,
  `aria-haspopup="dialog"`; `h1` visible y con `truncate` (no `sr-only`); campana para A/B/S;
  sin campana para Superadmin; badges **solo** en el diálogo; no hay marca en la cabecera;
- tablet/escritorio: no hay disparador móvil; badges en la cabecera; campana de A/B/S; Superadmin
  sin campana; la campana sigue siendo el último hijo de `header div.justify-end`. El
  `aria-expanded` de la campana (016) no se cuenta para AC-7; el selector de AC-7 se acota a
  `#menu-movil` y `#disparadorMenu`.

**Pasos:**

- [x] Completar el grupo izquierdo con el disparador creado en T4 (`#disparadorMenu`, 44×44, icono
      `menu` 20, `aria-label="Menú de navegación"`) y el `h1` `min-w-0 flex-1 truncate text-base
      md:text-xl`; si T4 lo dejó mínimo, se conserva su contrato.
- [x] Renderizar `app-campana-notificaciones` con `@if (mostrarCampana())`; no cambiar su
      `aria-expanded` (016).
- [x] Renderizar `#badgesContexto` en la cabecera solo si `!esMovil()` y dentro del pie del panel,
      junto a la identidad, si `esMovil()`; no duplicar.
- [x] Aplicar `mr-12`/`-mr-8` solo en tablet/escritorio; en móvil `mr-0`/sin negativo. Reservar
      el espacio del badge absoluto de la campana (`pr-1` o equivalente) para que
      `header.scrollWidth <= header.clientWidth`; no recortar el badge.
- [x] Conservar `header div.justify-end` y la campana como último hijo cuando exista.
- [x] Mantener el título completo en el DOM; el truncado es visual (elipsis), no `sr-only`.
- [x] No añadir marca a la cabecera; la marca sigue en la plantilla del sidebar/panel.

**Verificación:**

```powershell
cd frontend
$env:CHROME_BIN = "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
npx ng test --watch=false --browsers=ChromeHeadless
```

**Hecho cuando:** la cabecera móvil cumple la composición por rol; el título se ve truncado y
completo en el DOM; la campana respeta la 016; los badges y la marca no se duplican; las pruebas
de 029 AC-16 siguen verdes.

---

## T6 — Tablet compacta y escritorio expandido

**ACs:** AC-1, AC-2, AC-3, AC-10, AC-13, AC-17.
**Toca:** `app.component.html`, `app.component.ts` y `app.component.spec.ts`.
**Depende de:** T5.
**Objetivo:** que tablet arranque compacta y vuelva a compacta, y que escritorio conserve el
comportamiento actual expandido/colapsable.

**Archivos:**
- `frontend/src/app/app.component.html`.
- `frontend/src/app/app.component.ts`.
- `frontend/src/app/app.component.spec.ts`.

**Prueba primero (rojo):** casos de tablet/escritorio que fallen antes del ajuste:
- tablet 768/1023: `aside` `w-20`, sin backdrop; toggle → `w-64`; toggle → `w-20`;
- escritorio 1024/1366: `aside` `w-64`; toggle → `w-20`; toggle → `w-64`;
- los casos existentes de la shell se ejecutan con el doble en escritorio y no cambian sus
  aserciones.

**Pasos:**

- [x] Resolver `aside` `w-64`/`w-20` desde `sidebarAbierto()`; no usar `esMovil()` para el ancho del
      `aside` (en móvil no se renderiza).
- [x] `alternarSidebar()` mantiene su semántica; inicializar el estado por tramo en T2.
- [x] Asegurar que el toggle de tablet/escritorio conserva el nombre accesible actual y
      `aria-expanded`.
- [x] Verificar que el `main` se reacomoda (delta 176 px) y no hay scroll horizontal.
- [x] Conservar `aside`, `w-64`/`w-20`, identidad y marca de la 029.

**Verificación:**

```powershell
cd frontend
$env:CHROME_BIN = "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
npx ng test --watch=false --browsers=ChromeHeadless
```

**Hecho cuando:** tablet y escritorio se comportan como D-4; las aserciones existentes se conservan;
el reacomodo del `main` se mide sin overflow.

---

## T7 — Altura `dvh`, padding, contraste, teclado y movimiento reducido

**ACs:** AC-19, AC-22; partes de AC-1/AC-3/AC-4/AC-7.
**Toca:** `app.component.html`, `app.component.spec.ts` y la evidencia manual.
**Depende de:** T6.
**Objetivo:** que el shell no exceda el área visible, que el `main` tenga padding de móvil y que el
panel cumpla 44×44, contraste AA, teclado y `prefers-reduced-motion`.

**Archivos:**
- `frontend/src/app/app.component.html`.
- `frontend/src/app/app.component.spec.ts`.
- `docs/spec/features/031-ui-responsiva/spec.md` (solo evidencia al cerrar; no cambiar AC).

**Prueba primero (rojo):** casos que fallen por clases/medidas:
- shell con `h-screen` y `supports-[height:100dvh]:h-dvh`;
- `main` con `p-4 md:p-6`;
- `main` con `overflow-y-auto` cerrado y `overflow-y-hidden` abierto;
- disparador/cierre con caja ≥44×44 y foco visible;
- `motion-reduce:transition-none` en `aside`/panel;
- evidencia manual de contraste y de 375×667.

**Pasos:**

- [x] Aplicar `h-screen supports-[height:100dvh]:h-dvh` al shell y al diálogo; conservar
      `overflow-hidden [contain:paint]`.
- [x] Aplicar `p-4 md:p-6` al `main`; conservar `overflow-x-hidden`; condicionar `overflow-y-*`.
- [x] Añadir `motion-reduce:transition-none` al `aside` y al panel.
- [x] Medir 44×44 del disparador/cierre y altura ≥44 de los ítems de navegación; ajustar padding o
      tamaño del icono sin salir de la escala 16/20/28.
- [x] Medir contraste con DevTools/axe/Lighthouse y registrar ratios (texto 4.5:1, icono 3:1,
      panel/backdrop 3:1 o borde/sombra).
      > **Acreditado (07/Dic/2026, 4200):** disparador 10.35:1; título 17.85:1; cierre 7.87:1;
      > enlace activo 8.36:1; panel/backdrop 3.69:1. Todos cumplen AA.
- [x] Evidencia AC-22: 375×667 con barra visible/oculta (o alto simulado 611) y último control
      alcanzable; registrar método y valores.
      > **Acreditado (07/Dic/2026, 4200):** shell y `main` 667.2 px a 375×667; 611.2 px con barra
      > simulada (375×611); `main.bottom <= visualViewport.height`, sin scroll de página y último
      > control alcanzable.
- [x] No tocar `styles.scss` ni agregar CSS quemado.

**Verificación:**

```powershell
cd frontend
$env:CHROME_BIN = "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
npx ng test --watch=false --browsers=ChromeHeadless
npx ng build
```

**Hecho cuando:** las clases/medidas se prueban; la suite y el build pasan; contraste, 44×44,
teclado y movimiento reducido quedan registrados; AC-22 tiene evidencia manual con `visualViewport`.

---

## T8 — Fase B: dashboard (F-02)

**ACs:** AC-14, AC-15 (KPI/tablas), AC-16 (si aplica).
**Toca:** `features/dashboard/dashboard.component.html` (solo si la medición lo exige).
**Depende de:** T7.
**Objetivo:** que F-02 no desborde ni corte contenido a 320/375 y que sus KPI/tablas se lean.

**Prueba primero (rojo/medición):** abrir `/dashboard` como A/B/S a 320 y 375; registrar en la
tabla F-02 las tres capas (`documentElement`, `main`, `app-dashboard`) y los elementos cortados.
Si no hay desborde, registrar `OK`.

**Pasos:**

- [x] Medir y registrar F-02 para A, B y S.
      > **Acreditado (07/Dic/2026):** manual a 375 px para A y B (`doc/main 375/375`, raíz 343/343);
      > S no se recorrió manualmente (variante de la misma plantilla). Automatizado a 320/288 con
      > `app-dashboard`: `scrollWidth <= clientWidth`. La medición manual fue a 375, no a 320; 320
      > queda cubierto por la suite.
- [x] Verificar KPI (grilla `md:grid-cols-4`), alertas y actividad; tablas con `overflow-x-auto`.
- [x] Si hay corte: ajustar solo contenedores/grillas/padding/wrap/scroll interno.
      > **No aplica:** la auditoría estática y la medición a 320/288 y 375 no encontraron desborde;
      > no hubo corte que corregir.
- [x] Si no hay corte: no tocar el archivo y dejar `sin cambios` en la evidencia.
- [x] Confirmar que la acción primaria (si existe) es alcanzable.
      > **No aplica:** F-02 no define una CTA primaria; el «Reintentar» del estado de error ya está
      > cubierto por la suite existente y el banner usa `flex-wrap`.

> **Evidencia T8 (auditoría estática + automatizada).** F-02 **no necesitó cambios de template**:
> los KPI ya apilan (`grid-cols-1 gap-6 md:grid-cols-4`), la tabla de alertas vive en
> `overflow-x-auto`, la actividad envuelve texto y los esqueletos usan una columna base con
> `min-w-0`. La raíz `app-dashboard` se midió con datos representativos en **320 px** y en
> **288 px** (320 de viewport menos el `p-4` del `main`): `scrollWidth <= clientWidth` en ambos.
> La medición manual de F-02 se hizo a **375 px** (A/B; S no recorrido manualmente); **320/288**
> quedan cubiertos por la suite, no por el recorrido manual.

**Verificación:**

```powershell
cd frontend
$env:CHROME_BIN = "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
npx ng test --watch=false --browsers=ChromeHeadless
```

**Hecho cuando:** F-02 queda medida en 320/375 para sus roles; no hay desborde ni contenido
cortado (o la corrección permitida quedó aplicada y registrada); la suite sigue verde.

---

## T9 — Fase B: inventario (F-03, F-04, F-05)

**ACs:** AC-14, AC-15 (tablas/grillas), AC-16 (si aplica).
**Toca:** `features/inventario/inventario.component.html` y `producto-detalle.component.html`
(solo si la medición lo exige).
**Depende de:** T7.
**Objetivo:** que existencias, gestión del catálogo y detalle de producto no desborden a 320/375.

**Prueba primero (rojo/medición):** abrir F-03 (`/inventario`), F-04 (pestaña «Gestión del
catálogo») y F-05 (`/inventario/:productoId`) a 320/375; medir `documentElement`, `main` y raíz
(`app-inventario` + `#panel-existencias`/`#panel-gestion`; `app-producto-detalle`). Registrar
elementos con ancho fijo que desbordan su contenedor.

**Pasos:**

- [x] Medir F-03 con A/B/S, F-04 con A y F-05 con A/B/S.
      > **Acreditado (07/Dic/2026):** manual a 375 px para F-03 (A/B/S), F-04 (A) y F-05 (A);
      > B/S de F-05 no se recorrieron manualmente (misma plantilla). Automatizado a 320/288 de
      > `app-inventario` + `#panel-existencias`/`#panel-gestion` y `app-producto-detalle`.
      > La medición manual fue a 375, no a 320; 320 queda cubierto por la suite.
- [x] Revisar la tabla `min-w-[760px]` dentro de `overflow-x-auto`, el rail de categorías y los
      filtros `min-w-[12rem]`.
- [x] Revisar las grillas `sm:grid-cols-*` y `xl:grid-cols-[220px_1fr]` del detalle.
- [x] Corregir solo `min-w-0`, `w-full`, `overflow-x-auto`, `grid-cols-1`, padding o wrap.
- [x] No convertir la tabla en tarjetas ni ocultar columnas.

> **Evidencia T9 (auditoría estática + medición automatizada).**
> - **F-03 (Existencias):** se corrigió el `section` contenedor con `min-w-0` para que la tabla
>   `min-w-[760px]` scrollee dentro de su `overflow-x-auto` sin expandir el grid
>   `xl:grid-cols-[220px_1fr]`; el `dl` de cabecera recibió `flex-wrap` porque sus métricas fijaban
>   342 px. El rail de categorías ya tenía `overflow-x-auto` y los filtros `min-w-[12rem]` viven en
>   un contenedor con `flex-wrap`.
> - **F-04 (Gestión):** el panel ya apilaba (`xl:grid-cols-2`), las listas usan `flex-wrap` y los
>   botones caben; **sin cambios**.
> - **F-05 (Detalle):** grids `sm:grid-cols-3`/`sm:grid-cols-2 lg:grid-cols-4`, tabla dentro de
>   `overflow-x-auto` y `max-w-5xl`; **sin cambios**.
> - Medición: `app-inventario` (F-03 y F-04), `#panel-existencias`/`#panel-gestion` y
>   `app-producto-detalle` en **320 px** y **288 px**: `scrollWidth <= clientWidth`.
> - Recorrido manual a **375 px**: F-03 (A/B/S), F-04 (A) y F-05 (A) sin overflow. La medición
>   manual no se hizo a 320; 320/288 quedan cubiertos por la suite.

**Verificación:**

```powershell
cd frontend
$env:CHROME_BIN = "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
npx ng test --watch=false --browsers=ChromeHeadless
```

**Hecho cuando:** F-03/F-04/F-05 quedan medidas con sus roles; las tablas scrollean dentro de su
contenedor; no hay corte de la acción primaria; la suite sigue verde.

---

## T10 — Fase B: pedidos (F-06, F-07)

**ACs:** AC-14, AC-15 (kanban/filtros/tablas), AC-16 (modal y overlays).
**Toca:** `features/tickets/tickets.component.html` y `ticket-detalle.component.html` (solo si la
medición lo exige).
**Depende de:** T7.
**Objetivo:** que el tablero, sus filtros, el modal de alta y el detalle no desborden a 320/375.

**Prueba primero (rojo/medición):** abrir F-06 (`/tickets`) y F-07 (`/tickets/:ticketId`) a
320/375; medir `documentElement`, `main`, `app-tickets`/`app-ticket-detalle`; abrir el modal de alta
y verificar que cabe con scroll interno. Registrar el header `flex justify-between` con «+ Crear
pedido» y los filtros.

**Pasos:**

- [x] Medir F-06 con A/B/S y F-07 con A/B/S (un pedido visible por rol).
      > **Acreditado (07/Dic/2026):** manual a 375 px para F-06 (A/B/S) y F-07 (A/S); B no se
      > recorrió manualmente en F-07 (misma plantilla). Automatizado a 320/288 de `app-tickets`,
      > `app-ticket-detalle` y los modales de alta/edición. La medición manual fue a 375, no a 320;
      > 320 queda cubierto por la suite.
- [x] Revisar el header título + «+ Crear pedido»: pasar a `flex-col`/`flex-wrap` si desborda.
- [x] Revisar filtros (`sm:min-w`), kanban (`md:grid-cols-3`) y tarjetas.
- [x] Revisar el `<dialog>` de alta: `max-h-[calc(100dvh-2rem)]` y `overflow-y-auto` si hace falta.
- [x] Revisar tablas del detalle con `overflow-x-auto`; no ocultar columnas.
- [x] Corregir solo las clases permitidas.

> **Evidencia T10 (auditoría estática + medición automatizada).**
> - **F-06 (tablero):** la raíz no desborda a 320/288 px; header, filtros (`flex-col` + `sm:flex-row`
>   con `sm:min-w`), kanban de una columna y tarjetas quedan **sin cambios**. El modal de alta sí
>   desbordaba horizontalmente (393 px de `scrollWidth` sobre 305 de `clientWidth`) y no tenía límite
>   de alto: se le añadió `max-h-[calc(100dvh-2rem)]`, `overflow-y-auto` y `min-w-0` al contenedor
>   flexible del selector de producto.
> - **F-07 (detalle):** la raíz medía **512 px** por las tres tablas (ítems, cobertura y OC); se
>   envolvieron en `overflow-x-auto` sin ocultar columnas. El modal de edición recibió
>   `max-h-[calc(100dvh-2rem)]`, `overflow-y-auto` y `min-w-0` en el selector de producto. El modal
>   de confirmación (más pequeño) no necesitó cambios.
> - Medición: `app-tickets` y `app-ticket-detalle` en **320 px** y **288 px** con
>   `scrollWidth <= clientWidth`; los modales se midieron a 320 px con alto acotado y scroll interno.
> - Recorrido manual a **375 px**: F-06 (A/B/S) y F-07 (A/S) sin overflow; B no se recorrió en F-07.
>   La medición manual no se hizo a 320; 320/288 quedan cubiertos por la suite.

**Verificación:**

```powershell
cd frontend
$env:CHROME_BIN = "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
npx ng test --watch=false --browsers=ChromeHeadless
```

**Hecho cuando:** F-06/F-07 quedan medidas; el kanban apila; filtros y header no desbordan; el
modal cabe con scroll; la suite sigue verde.

---

## T11 — Fase B: administración (F-08, F-09, F-10)

**ACs:** AC-14, AC-15 (formularios/grillas), AC-16 (si aplica).
**Toca:** `features/administracion/administracion.component.html`,
`administracion-nav.component.html`, `sedes.component.html`,
`departamentos.component.html` y `usuarios.component.html` (solo si la medición lo exige).
**Depende de:** T7.
**Objetivo:** que sedes, departamentos y usuarios no desborden a 320/375 y que las pestañas y
formularios se apilen.

**Prueba primero (rojo/medición):** abrir F-08/F-09/F-10 como Administrador a 320/375; medir
`documentElement`, `main` y `app-administracion-sedes`/`-departamentos`/`-usuarios`; registrar
tabs, formularios `md:grid-cols-2` y botones.

**Pasos:**

- [x] Medir las tres superficies con A.
      > **Acreditado (07/Dic/2026):** manual a 375 px con Administrador para F-08, F-09 y F-10
      > (`doc/main 375/375`, raíz 343/343). Automatizado a 320/288 con formulario de alta y edición
      > abiertos. La medición manual fue a 375, no a 320; 320 queda cubierto por la suite.
- [x] Revisar `administracion-nav` (`flex-wrap`) y los formularios `md:grid-cols-2`.
- [x] Revisar los bloques de edición `md:grid-cols-2` y los botones.
- [x] Corregir solo `flex-wrap`, `grid-cols-1`, `w-full`, padding o wrap.
      > **No aplica:** la auditoría estática y la medición automatizada no encontraron desborde;
      > no se requirió ninguna corrección.
- [x] No cambiar campos, validaciones ni textos.

> **Evidencia T11 (auditoría estática + medición automatizada).** F-08/F-09/F-10 **sin cambios**:
> `administracion-nav` ya usa `flex-wrap`; los formularios y bloques de edición apilan con
> `grid-cols-1 md:grid-cols-2`; las listas, badges y botones usan `flex-wrap`; los `select`
> interactivos son `w-full` y los mensajes de error/éxito ocupan el ancho del bloque.
> Medición: `app-administracion-sedes`, `app-administracion-departamentos` y
> `app-administracion-usuarios` en **320 px** y **288 px**, con formulario de alta y edición
> abiertos, con `scrollWidth <= clientWidth`. Recorrido manual con Administrador a **375 px**
> (F-08/F-09/F-10 sin overflow); 320/288 quedan cubiertos por la suite.

**Verificación:**

```powershell
cd frontend
$env:CHROME_BIN = "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
npx ng test --watch=false --browsers=ChromeHeadless
```

**Hecho cuando:** F-08/F-09/F-10 quedan medidas; tabs y formularios se apilan; no hay corte; la
suite sigue verde.

---

## T12 — Fase B: compras (F-11, F-12, F-13, F-14)

**ACs:** AC-14, AC-15 (tablas/formularios), AC-16 (factura/cancelación/recepción).
**Toca:** `features/compras/lista-ordenes/lista-ordenes.component.html`,
`necesidades/necesidades.component.html`, `nueva-orden/nueva-orden.component.html` y
`recepcion-bodega/recepcion-bodega.component.html` (solo si la medición lo exige).
**Depende de:** T7.
**Objetivo:** que órdenes, necesidades, alta/edición y recepción no desborden a 320/375, incluidos
los tres overlays de confirmación.

**Prueba primero (rojo/medición):** abrir F-11 a F-14 como A/A/A/B a 320/375; medir
`documentElement`, `main` y las raíces `app-compras-*`; abrir facturación, cancelación y
confirmación de recepción y verificar `max-h`/scroll. Registrar tablas y formularios
`md:grid-cols-12`.

**Pasos:**

- [x] Medir F-11 (A), F-12 (A), F-13 (A) y F-14 (B).
      > **Acreditado (07/Dic/2026):** manual a 375 px para F-11/F-12/F-13 (A) y F-14 (B), sin
      > overflow. **F-11 y F-14 están vacías en la semilla**: se acreditó su layout sin desborde y
      > los overlays de factura/cancelación/recepción quedan acreditados por tests a 320/288.
      > Automatizado a 320/288 con datos representativos. La medición manual fue a 375, no a 320.
- [x] Revisar tablas con `overflow-x-auto` y formularios `md:grid-cols-12`.
- [x] Añadir a los overlays `fixed inset-0 z-30` un contenedor con
      `max-h-[calc(100dvh-2rem)] overflow-y-auto` si desbordan; no cambiar su contrato.
- [x] Revisar el header de acciones y los botones de las órdenes.
- [x] Corregir solo las clases permitidas.

> **Evidencia T12 (auditoría estática + medición automatizada).**
> - **F-11 (Órdenes):** la raíz no desborda a 320/288; tablas y plan ya están en `overflow-x-auto`,
>   los filtros y el header de acciones usan `flex-wrap`. Los overlays de factura y cancelación
>   cabían a lo ancho pero su alto (478 px y 424 px) excedía el alto disponible en Karma (408 px):
>   se les añadió `min-w-0`, `max-h-[calc(100dvh-2rem)]` y `overflow-y-auto` para que quepan con
>   scroll interno en cualquier alto. Sin cambios en su contrato.
> - **F-12 (Necesidades):** tabla principal y de demanda en `overflow-x-auto`; filtro `min-w-56`
>   dentro de `flex-wrap`; raíz sin desborde a 320/288. **Sin cambios.**
> - **F-13 (Alta/edición):** formularios apilan (`grid-cols-1 md:grid-cols-2`/`md:grid-cols-12`);
>   el bloque de ítems y el alta de proveedor caben; alta y edición medidas a 320/288. **Sin cambios.**
> - **F-14 (Recepción):** lista `flex-wrap`, `dl` 2/4 columnas y tabla en `overflow-x-auto`; raíz sin
>   desborde. El overlay de confirmación cabe a 288 px de ancho y dentro del alto disponible sin
>   cambios.
> - Medición: `app-compras-lista-ordenes`, `app-compras-necesidades`, `app-compras-nueva-orden` y
>   `app-compras-recepcion-bodega` en **320 px** y **288 px** con `scrollWidth <= clientWidth`; los
>   overlays a 288 px de ancho, con alto acotado y scroll interno.
> - Recorrido manual a **375 px** con A/A/A/B (F-11/F-12/F-13 y F-14 sin overflow; F-11 y F-14
>   vacías en la semilla); 320/288 y los overlays quedan cubiertos por la suite.

> **Corrección post-smoke (07/Dic/2026).** El enlace «Crear OC» de F-12 medía 41×52 px a 375 px
> porque la etiqueta se partía en dos líneas. Se añadió
> `inline-flex items-center justify-center whitespace-nowrap` al enlace. La auditoría de acciones
> cortas añadió `whitespace-nowrap` a la columna de acciones de F-11 («Ver pedidos», «Editar»,
> «Emitir», «Editar factura/Facturar», «Cancelar») y a «+ Crear pedido» de F-06; la cabecera de F-06
> pasó a `flex-wrap` para que el botón baje de línea sin desbordar. Pruebas:
> `necesidades.component.spec.ts` (altura ≤40 px a 320/288),
> `lista-ordenes.component.spec.ts` (clases de las acciones) y `tickets.component.spec.ts`
> («+ Crear pedido»). No se tocaron textos, rutas ni lógica.

**Verificación:**

```powershell
cd frontend
$env:CHROME_BIN = "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
npx ng test --watch=false --browsers=ChromeHeadless
```

**Hecho cuando:** F-11…F-14 quedan medidas; las tablas scrollean; los tres overlays caben con
scroll; no hay corte; la suite sigue verde.

---

## T13 — Fase B: control (F-15…F-20)

**ACs:** AC-14, AC-15 (tablas/grillas), AC-20 (Superadmin).
**Toca:** `features/control/control-login.component.html`,
`alta-institucion.component.html`, `dashboard-saas.component.html`,
`instituciones.component.html`, `capacidades.component.html` y
`administradores-control.component.html` (solo si la medición lo exige).
**Depende de:** T7.
**Objetivo:** que el login de control y las cinco vistas del Superadmin no desborden a 320/375.

**Prueba primero (rojo/medición):** abrir F-15 sin sesión y F-16…F-20 como Superadmin a 320/375;
medir `documentElement`, `main` y las raíces `app-control-*`/`app-alta-institucion`; registrar el
dashboard SaaS con `overflow-x-auto` y los formularios `md:grid-cols-2`.

**Pasos:**

- [x] Medir F-15 sin sesión y F-16…F-20 con Superadmin.
      > **Acreditado (07/Dic/2026):** F-15 manual a 375 sin sesión y F-16…F-20 manual a 375 con
      > Superadmin y `INST-001` (sin overflow, sin campana). Automatizado a 320/288 de las seis
      > raíces con datos representativos. La medición manual fue a 375, no a 320; 320 queda cubierto
      > por la suite.
- [x] Revisar dashboard SaaS (tarjetas `sm:grid-cols-2 lg:grid-cols-3`, tabla con scroll).
- [x] Revisar formularios de alta/instituciones/capacidades/administradores.
- [x] Verificar que el Superadmin no recibe campana y que su contexto se consulta en el panel.
- [x] Corregir solo las clases permitidas.

> **Evidencia T13 (auditoría estática + medición automatizada).**
> - **F-15 (login de control):** `px-4`, `max-w-md` y contenedor de Clerk `w-full`; raíz sin
>   desborde a 320/288. **Sin cambios.**
> - **F-16 (alta de institución):** formulario `grid-cols-1 md:grid-cols-2`, botones `flex-wrap`;
>   raíz sin desborde. **Sin cambios.**
> - **F-17 (dashboard SaaS):** tarjetas `grid-cols-1 sm:grid-cols-2 lg:grid-cols-3`, tabla en
>   `overflow-x-auto`, roles `flex-wrap`; raíz sin desborde. **Sin cambios.**
> - **F-18 (instituciones):** header, lista y acciones `flex-wrap`, edición `grid-cols-1 md:grid-cols-2`;
>   raíz sin desborde. **Sin cambios.**
> - **F-19 (capacidades):** la raíz medía **337 px** en 320/288 porque cada fila era un `flex` sin
>   envoltura (etiqueta + badge + botón). Se añadió **`flex-wrap`** al `li`; los controles pasan a una
>   segunda línea cuando no caben. Sin cambios de textos ni lógica.
> - **F-20 (administradores):** alta y edición `grid-cols-1 md:grid-cols-2`, lista/acciones
>   `flex-wrap`, `app-motivo-selector` apila; raíz sin desborde con alta y edición abiertas.
>   **Sin cambios.**
> - **Superadmin (AC-20):** prueba en la shell móvil: no recibe campana, la cabecera no muestra
>   contexto y «Todas las instituciones» se consulta en el panel (una sola copia).
> - Medición: `app-control-login`, `app-alta-institucion`, `app-control-dashboard-saas`,
>   `app-control-instituciones`, `app-control-capacidades` y `app-control-administradores` en
>   **320 px** y **288 px** con `scrollWidth <= clientWidth`.
> - Recorrido manual a **375 px** (F-15 sin sesión y F-16…F-20 con Superadmin, sin overflow);
>   320/288 quedan cubiertos por la suite.

**Verificación:**

```powershell
cd frontend
$env:CHROME_BIN = "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
npx ng test --watch=false --browsers=ChromeHeadless
```

**Hecho cuando:** F-15…F-20 quedan medidas; no hay desborde; el Superadmin no ve campana; la suite
sigue verde.

---

## T14 — Fase B: login institucional y acceso denegado (F-01, F-21)

**ACs:** AC-14, AC-15, AC-16 (si aplica).
**Toca:** `features/auth/login.component.html` y
`features/acceso-denegado/acceso-denegado.component.html` (solo si la medición lo exige).
**Depende de:** T7.
**Objetivo:** que el login institucional (Clerk) y el estado de acceso denegado quepan a 320/375.

**Prueba primero (rojo/medición):** abrir F-01 sin sesión y F-21 como S (intento a
`/administracion`) a 320/375; medir `documentElement`, la raíz `app-login`/`app-acceso-denegado`
y, cuando haya shell, `main`. Registrar el contenedor de Clerk, el logo y el botón de volver.

**Pasos:**

- [x] Medir F-01 sin sesión y F-21 con S.
      > **Acreditado (07/Dic/2026):** F-01 manual a 375 sin sesión y F-21 manual a 375 con S, sin
      > overflow (`doc/main 375/375`). Automatizado a 320/288 con el doble de Clerk y datos
      > representativos. La medición manual fue a 375, no a 320; 320 queda cubierto por la suite.
- [x] Revisar `max-w-md`/`px-4` y el contenedor de Clerk; no tocar la apariencia de Clerk.
- [x] Revisar `max-w-lg`/`p-8` y el botón «Volver al dashboard» del acceso denegado.
- [x] Corregir solo `w-full`, padding, wrap o `max-w` si desborda.
      > **No aplica:** ninguna de las dos raíces desbordó en 320/288 ni a 375; no se requirió
      > corrección.
- [x] No cambiar textos, rutas ni el `h1`.

> **Evidencia T14 (auditoría estática + medición automatizada).** F-01 y F-21 **sin cambios**:
> el login usa `px-4` y `max-w-md`, el logo `h-28` con `max-w-full` del wrapper de marca y el
> contenedor de Clerk `w-full`; el acceso denegado usa `max-w-lg`/`p-8`, texto centrado y botón
> `inline-flex` dentro del ancho. Medición: `app-login` (con el doble de Clerk) y
> `app-acceso-denegado` en **320 px** y **288 px** con `scrollWidth <= clientWidth`. Recorrido
> manual a **375 px** sin sesión (F-01) y como Solicitante (F-21), sin overflow; 320/288 quedan
> cubiertos por la suite.

**Verificación:**

```powershell
cd frontend
$env:CHROME_BIN = "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
npx ng test --watch=false --browsers=ChromeHeadless
```

**Hecho cuando:** F-01/F-21 quedan medidas; no hay scroll horizontal; Clerk y el botón de volver
están dentro del viewport; la suite sigue verde.

---

## T15 — Cierre: suite, build, 4200/8080, documentación y regresión

**ACs:** AC-17, AC-18, AC-20, AC-21 y cierre de AC-1…AC-16, AC-19, AC-22.
**Toca:** `spec.md` (marcas/evidencia), `tasks.md`, `stack.md`, `AGENTS.md` §6 si aplica,
`MEMORY.md`, `roadmap.md` y los índices de pruebas.
**Depende de:** T1–T14.
**Objetivo:** verificar la feature completa, registrar la evidencia, cerrar la documentación y
confirmar que no se tocó backend ni se agregaron dependencias.

**Pasos:**

- [x] Marcar todas las casillas de T1–T14 y las de este cierre.
- [x] Marcar en `spec.md` AC-1…AC-22 con su evidencia (spec, comando o recorrido). No cambiar el
      texto ni la numeración de los AC.
- [x] Ejecutar la suite completa y registrar el conteo final; confirmar que ningún caso existente
      se eliminó ni se omitió.
      > **Acreditado (07/Dic/2026):** `ng test` **1051 SUCCESS / 0 FAILED** (55 specs); ningún caso
      > eliminado ni omitido.
- [x] Ejecutar `npx tsc --noEmit -p tsconfig.spec.json` y `npx ng build`; registrar el bundle y el
      `Initial total` (≤ 400 kB).
      > **Ejecutado con excepción aprobada:** `tsc` verde; build `main-NZ57TJZ5.js` con **Initial
      > total 403,58 kB** (3,58 kB sobre el objetivo ≤400 kB). El usuario aprobó la excepción el
      > 07/Dic/2026. Ver «Excepción de bundle» al final.
- [x] Confirmar `git diff --exit-code -- frontend/package.json frontend/package-lock.json
      backend database` (sin cambios; el contrato 77/79 intacto).
- [x] Recorrido **4200** con los cuatro roles y los dos logins sin sesión, según la matriz §7.1, a
      320, 375, 768, 1024 y 1366: panel por tramo, cabecera, campana por rol, badges, F-01…F-21,
      diálogos/overlays, AC-22 y consola limpia.
      > **Acreditado (07/Dic/2026, smoke guiado con Chrome DevTools).** Shell a 320/375, 768, 1024 y
      > 1366; login institucional y de control a 375; A/B/S y Superadmin (`INST-001`) a 375 y
      > escritorio 1024/1366; F-01…F-21 sin overflow (F-11 y F-14 vacías en la semilla); consola sin
      > errores (solo el aviso de Clerk). **Limitación declarada:** la medición por superficie de
      > T8–T14 se hizo a 375, no a 320, porque el usuario eligió smoke guiado + tests; 320/288 quedan
      > cubiertos por la suite.
- [x] Reconstruir **8080**:
      `docker compose -f docker-compose.yml build frontend` y
      `docker compose -f docker-compose.yml up -d --force-recreate frontend`; confirmar hash/id
      nuevo y humo a 320 y 1366 con el menú y una vista de negocio.
      > **Acreditado (07/Dic/2026):** imagen `4f3f97f15426` (sha256
      > `4f3f97f154265320df6bf858c936dcd12e057fc5f8022b2bd985e46d455f4c2f`), contenedor
      > `09569b83a5c2`, healthy. Bundle servido `main-NZ57TJZ5.js` (43 472 bytes, SHA-256
      > `12760FFA30727FE56B8AAD0733ABD1A88B55EA8EECDB356A25DF3EBC43C716D4`) idéntico al local.
      > `/`, `/login` y `/control/dashboard` → 200. Humo con Superadmin a **375** (menú 288, sin
      > campana, sin overflow) y **1366** (barra 256, badge en cabecera, sin overflow); el
      > **reviewer verificó además 320** con Superadmin (panel 272 px, sin overflow, sin 403).
- [x] Ejecutar `cd backend; pytest` como regresión; registrar el conteo (no se modifica ningún
      test).
      > **Acreditado (07/Dic/2026):** **2635 passed / 145 skipped / 0 failed**; ningún test
      > modificado.
- [x] Actualizar `docs/spec/stack.md` con la regla responsive (tramos, estados, `dvh`,
      `matchMedia`, «sin dependencias») y `AGENTS.md` §6 si se considera norma permanente.
- [x] Actualizar `MEMORY.md` y `roadmap.md` (fila 031 y estado real: pendiente de `@reviewer`); no
      reabrir 029/030/016 ni alterar el orden de la 015.
- [x] Actualizar `frontend/src/testing/README.md`, `funcional/README.md`,
      `no_funcional/compatibilidad/README.md` y `usabilidad/README.md` si cambia el índice o la
      cobertura.
- [x] Hacer el grep de coherencia en `AGENTS.md`, `MEMORY.md` y `.agents/skills/` para detectar
      rutas o afirmaciones obsoletas.

> **Recorrido verificado (07/Dic/2026).** 4200 con los cuatro roles y los dos logins sin sesión a
> 320/375/768/1024/1366: panel por tramo, cabecera, campana por rol, badges, F-01…F-21,
> diálogos/overlays, consola limpia, AC-22 con `visualViewport` y contraste AA. Humo autenticado en
> 8080 tras reconstruir la imagen. **Limitación declarada:** la medición por superficie de T8–T14 se
> hizo manualmente a 375; 320/288 quedan cubiertos por los specs. F-11 y F-14 están vacías en la
> semilla (su layout no desborda y los overlays están acreditados por tests).

> **Observación de escritorio (declarada, no oculta).** A 1024 px el título de la cabecera se trunca
> (230 px disponibles frente a 292 del texto); a 1366 px se ve completo (572/572). No es un defecto
> de responsive: el título usa truncado deliberado y conserva su nombre accesible.

> **Excepción de bundle.** Initial total **403,58 kB** frente al objetivo ≤400 kB del plan
> (3,58 kB de exceso). El presupuesto de `angular.json` (500 kB) pasa y no hay una reducción limpia
> sin quitar código de la feature. La corrección de foco del bloqueante de `@reviewer` sumó
> **0,70 kB** sobre los 402,88 kB anteriores. **Aprobada por el usuario el 07/Dic/2026**; el número
> no se maquilla.

> **Corrección del bloqueante de `@reviewer` (07/Dic/2026):** al cruzar de tramo con el foco dentro
> del panel móvil o del `aside`, `document.activeElement` quedaba en `BODY`. `actualizarTramo()`
> ahora captura si el foco estaba en `#menu-movil` o en `aside` antes de cambiar las señales y, con
> `setTimeout(0)` (limpiado en `ngOnDestroy`), enfoca el `#disparadorMenu` al entrar a móvil o el
> toggle del sidebar al entrar a tablet/escritorio. No enfoca si el foco estaba fuera. Cuatro casos
> nuevos con `fakeAsync`/`tick()` en `app.component.spec.ts`: panel→toggle (diálogo cerrado, `main`
> con `overflow-y-auto`, un solo `nav`), aside→disparador (sin `aside`, sin `dialog[open]`),
> 1023→1024 y 1024→1023, y foco en la campana que no se roba.

> **Corrección post-smoke (07/Dic/2026):** el hub SSE se abría incondicionalmente y el Superadmin
> recibía 403 en `GET /api/v1/eventos/` en cada carga de `/control`. Se sustituyó por un `effect`
> con `debeIniciarTiempoReal = computed(() => !portalControl() && puedeVerTickets())`: arranca solo
> con sesión, identidad disponible y A/B/S fuera de `/control`, y llama a `detener()` al perder la
> sesión o pasar a Superadmin. La campana y el contador no cambian. Prueba añadida en
> `app.component.spec.ts`: Superadmin sin `iniciar()` (y `detener()` si estaba activo), A/B/S con un
> único arranque y cierre de sesión con `detener()`. No se toca `spec.md` ni se marcan AC nuevos.

**Verificación:**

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

```powershell
git diff --exit-code -- frontend/package.json frontend/package-lock.json backend database
```

**Hecho cuando:** todas las casillas están marcadas; los 22 AC tienen evidencia; la suite, `tsc` y
el build están en verde; el build es ≤400 kB (excepción aprobada: 403,58 kB); 4200 y 8080 reflejan
la feature (incluido el rebuild); `pytest` de regresión está verde;
`stack.md`/`AGENTS.md`/`MEMORY.md`/`roadmap.md` sincronizados; no hay dependencias nuevas ni cambios
en backend/database; la matriz 77 y `/openapi.json` 79 siguen intactos.

---

## Dependencias resumidas

```text
T1 ─→ T2 ─→ T3 ─→ T4 ─→ T5 ─→ T6 ─→ T7 ─┬→ T8
                                          ├→ T9
                                          ├→ T10
                                          ├→ T11
                                          ├→ T12
                                          ├→ T13
                                          └→ T14 ─→ T15
```

- T1–T7 son estrictamente secuenciales: el tramo, la navegación, el diálogo y la cabecera se
  construyen en ese orden.
- T8–T14 dependen de T7 (shell estable) y pueden ir en cualquier orden, **una por llamada**.
- T15 no empieza hasta que T1–T14 estén en verde y con la evidencia F-xx registrada.
- T7 agrupa altura/padding y accesibilidad/contraste (AC-19/AC-22) en **15 tareas**; **no se divide**
  en T7.1/T7.2 (decisión del usuario, 07/Dic/2026).
