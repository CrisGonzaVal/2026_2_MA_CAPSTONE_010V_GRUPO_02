# Tareas — Feature 029: Marca e iconografía de CompuStock ERP

**Feature:** `029-marca-e-iconografia/`
**Spec:** [spec.md](spec.md) — aprobada (30/Nov/2026); enmiendas `@ng-icons` y de cierre (30/Nov/2026)
**Plan:** [plan.md](plan.md) — aprobado (30/Nov/2026); enmiendas `@ng-icons` y de cierre (30/Nov/2026)
**Hito:** 2 — 11/Dic/2026

> **Estado (02/Dic/2026):** **029 cerrada** (AC-1…AC-39, T1–T21). La validación del usuario cubrió
> la marca/iconografía original y la enmienda EC; esta última se cerró el mismo día y no se reabre.

> **`pytest` no aplica.** La 029 es una feature **solo de frontend**: no toca `backend/` ni
> `database/` y no hay cambios de API, permisos ni DDL. El implementador **no** debe ejecutar la
> suite de backend; la verificación es `ng test`, `npx tsc --noEmit -p tsconfig.spec.json`,
> `ng build` y el recorrido en 4200/8080.

> **Granularidad.** La spec tiene 21 AC y cinco bloques de superficie. Se divide en **13 tareas
> (T1–T13)** para que `@implementer` ejecute **una por llamada**. T1 y T2 son andamiaje
> independiente; T3 depende de ambos; T5–T10 son superficies independientes entre sí una vez
> cerrado T1 (T5 además necesita T2); T11–T13 son auditoría, documentación y cierre.

> **Estado del árbol (30/Nov/2026).** El pulido posterior a T13 ya está aplicado en el working
> tree (paleta `#1a5296`/`#f7faff`, `APARIENCIA_INICIO_SESION`, campana y specs). T2/T5 lo
> **verifican/ajustan**, no lo crean; T2 además **restaura** el favicon con fondo blanco. T11/T13
> re-miden suite, `tsc` y build sobre ese árbol. `frontend/dist` es un artefacto en `.gitignore`,
> no fuente de verdad; el build de referencia es `main-MHRH5WL5.js` (34.615 B; Initial ≈390,6 kB).

## Convenciones

- Cada tarea escribe **primero** la prueba que falla (TDD) y deja la suite completa en verde antes
  de marcarse.
- No se relaja una prueba existente para que pase. Si una expectativa cambia (por ejemplo, un
  emoji por `data-icono`), se justifica en la tarea y en la evidencia.
- Las dependencias nuevas son `@ng-icons/core@31.4.0` (MIT) y `@ng-icons/lucide@31.4.0` (ISC),
  exactas. No se instala `lucide-angular`, Material, una fuente de iconos ni un paquete de
  animaciones; la librería anterior se retira en T1.
- No se toca `backend/`, `database/`, la API, la matriz, los permisos, las rutas ni el layout
  general. El único ajuste de layout es el padding del encabezado del sidebar.
- No se escribe CSS: todo es Tailwind en clases del host o de la vista.
- Cada tarea termina con el spec concreto y la suite completa:
  ```powershell
  cd frontend
  $env:CHROME_BIN = "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
  npx ng test --watch=false --browsers=ChromeHeadless --include="**/<spec>.spec.ts"
  npx ng test --watch=false --browsers=ChromeHeadless
  ```
- Las casillas `[ ]` las marca el implementador al completar, no el planificador.

## Orden crítico

```text
T1 ─┬→ T3 ─→ T4
    │
T2 ─┘

T1 ─→ T5 (necesita T2), T6, T7, T8, T9, T10
T1…T10 → T11 → T12 → T13
```

---

## T1 — Dependencia `@ng-icons`, catálogo `iconos.ts` y wrapper `app-icono`

**ACs:** AC-6, AC-7, AC-8 (base), AC-9, AC-10 (wrapper), AC-12 (spec de icono).
**Depende de:** nada.
**Estimación:** 1,0 jornada.

**Objetivo:** retirar `@lucide/angular`, instalar `@ng-icons/core@31.4.0` +
`@ng-icons/lucide@31.4.0`, adaptar el catálogo semántico cerrado y el wrapper tipado, y dejar la
sonda de tipos que impide que `NombreIcono` se relaje a `string`.

**Punto de partida:** los artefactos de T1 existen y compilan con la librería anterior:
`iconos.ts`, `icono.component.ts`, `icono.component.spec.ts` (7 fallos de render),
`icono.tipos.spec.ts` (3 OK) y la fixture de tipos. `tsc` está verde y la suite en **867/874**.
Se **adaptan**, no se duplican.

**Archivos:**
- `frontend/package.json` y `frontend/package-lock.json`.
- `frontend/src/app/shared/config/iconos.ts` (adaptar).
- `frontend/src/app/shared/components/icono/icono.component.ts` (adaptar).
- `frontend/src/app/shared/components/icono/icono.component.spec.ts` (adaptar).
- `frontend/src/app/shared/components/icono/icono.tipos.spec.ts` (conservar).
- `frontend/src/testing/tipos/icono-nombre.negativo.ts` (conservar).

**Pasos:**

- [x] Retirar la librería anterior: `cd frontend && npm uninstall @lucide/angular`.
- [x] Instalar las dos versiones exactas:
      `npm install --save-exact @ng-icons/core@31.4.0 @ng-icons/lucide@31.4.0`.
      Confirmar `npm ls @ng-icons/core @ng-icons/lucide` y que `@lucide/angular` ya no está en
      `package.json` ni en el lockfile.
- [x] **Verificación temprana (spike):** leer los typings de `node_modules/@ng-icons` y confirmar
      (a) `NgIcon` standalone y `provideIcons`; (b) `<ng-icon [name] [size] [strokeWidth]>` con
      `size` **string** (`'20px'`) y `strokeWidth` `string | number`; (c) `aria-hidden` por defecto
      en la v31; (d) los exports `lucide*` de las 33 claves y el tipo de definición
      (`IconDefinition` o el alias real). Si falta un export o el render falla con Angular 18.2.14,
      **detenerse y consultar**; no cambiar de librería.
- [x] Ajustar primero `icono.component.spec.ts` (en rojo): `ng-icon`, host `data-icono`,
      `aria-hidden` en host e icono, `size` `'20px'`/`'28px'`, `strokeWidth` 2/1,5 y host
      `inline-flex shrink-0`; conservar `icono.tipos.spec.ts` y la fixture.
- [x] Adaptar `iconos.ts`: importar `NgIcon`, `provideIcons` y el tipo de definición de
      `@ng-icons/core`; los `lucide*` de `@ng-icons/lucide`; las **33 claves** del plan §3.1;
      `as const satisfies Record<string, IconDefinition>`; `NombreIcono`; y reexportar
      `NgIcon`/`provideIcons`.
- [x] Adaptar `icono.component.ts` con `input.required<NombreIcono>()`, `input(20)`, `input(2)`,
      `imports: [NgIcon]`, `providers: [provideIcons(ICONOS)]`,
      `<ng-icon [name]="nombre()" [size]="tamano() + 'px'" [strokeWidth]="grosor()"
      aria-hidden="true" />` y host `inline-flex shrink-0` + `[attr.data-icono]`.
- [x] Verificar que ningún otro archivo importa `@ng-icons`.

**Pruebas:**

- `npx ng test --watch=false --browsers=ChromeHeadless --include="**/icono.component.spec.ts"`
  en verde (los 7 fallos de render deben desaparecer).
- `npx tsc --noEmit -p tsconfig.spec.json` en verde; si se quita el `@ts-expect-error`, debe fallar
  con TS2578 (comprobación temporal que se revierte).
- `npx ng test --watch=false --browsers=ChromeHeadless` completa en verde: recuperar los 7 specs
  rojos y dejar **al menos 874 SUCCESS** sobre la base de 864; registrar el conteo.
- `pytest` **no se ejecuta**.

**Hecho cuando:** `ICONOS` es el único importador de `@ng-icons`, el wrapper registra
`provideIcons(ICONOS)` local y pinta `ng-icon` con `data-icono`/`aria-hidden`, `NombreIcono` es la
unión cerrada de las 33 claves, `@lucide/angular` ya no está instalado y la suite está en verde.

**Evidencia:** salida de `npm uninstall`/`npm install`, `npm ls @ng-icons/core @ng-icons/lucide`,
grep de `@ng-icons` (solo `iconos.ts`), grep de `provideLucideIcons` (sin resultados), salida de los
dos `ng test` y de `tsc`, y la prueba negativa del `@ts-expect-error`.

---

## T2 — Catálogo de marca, wrapper `app-marca`, assets, favicon e `index.html`

**ACs:** AC-4 (base), AC-5 (base), AC-12 (spec de marca).
**Depende de:** nada.
**Estimación:** 1,0 jornada.

**Objetivo:** copiar los cuatro SVG usados, **restaurar** `favicon.svg` y `favicon.ico` con fondo
blanco redondeado, crear el catálogo de rutas y el wrapper de marca, y actualizar la pestaña.

**Archivos:**
- `frontend/public/marca/isotipo.svg`, `logotipo-negativo.svg`, `logo-completo.svg`,
  `logo-completo-azul.svg` (nuevos).
- `frontend/public/favicon.svg` (nuevo) y `frontend/public/favicon.ico` (sobrescrito).
- `frontend/src/index.html`.
- `frontend/src/app/shared/config/marca.ts` (nuevo).
- `frontend/src/app/shared/components/marca/marca.component.ts` (nuevo).
- `frontend/src/app/shared/components/marca/marca.component.spec.ts` (nuevo).

**Pasos:**

- [x] Copiar los cuatro SVG con los comandos del plan §4.1; no editar los originales.
- [x] Generar `favicon.svg` con el fondo blanco redondeado y el isotipo embebido (plan §4.2).
- [x] Generar `favicon.ico` 16/32/48 con Edge headless + Pillow (plan §4.3); comprobar que el
      `.ico` abre y que el PNG intermedio tiene 512×512.
- [x] Escribir primero `marca.component.spec.ts` (variante, `src`, `alt` vacío/no vacío, clases
      del `img`, host, `data-variante`) en rojo.
- [x] Crear `marca.ts` con las cuatro rutas y `VarianteMarca`.
- [x] Crear `app-marca` con `variante`/`alt` obligatorios, host `inline-flex shrink-0` y `img`
      `h-full w-auto max-w-full object-contain`.
- [x] Actualizar `index.html`: `lang="es"`, `<title>CompuStock ERP</title>`,
      `<meta name="theme-color" content="#1a5296">`, `favicon.svg` y `favicon.ico`.
- [x] No tocar los `title` de las rutas de Angular.
- [x] **Restaurar el favicon con fondo blanco redondeado** (enmienda de cierre): re-ejecutar el
      pipeline del plan §4.2/§4.3 con `rect` 64×64 `rx=14` + isotipo embebido 56×56 y `.ico`
      16/32/48 con el mismo fondo. Verificar los tamaños de referencia **3.686 B** (SVG) y
      **5.077 B** (ICO), o un equivalente con el mismo fondo; comprobar que las esquinas son
      blancas opacas, no alfa 0.

**Pruebas:**

- `npx ng test --watch=false --browsers=ChromeHeadless --include="**/marca.component.spec.ts"` en
  verde.
- `npx ng test --watch=false --browsers=ChromeHeadless` completa en verde.
- Verificación manual: abrir `frontend/public/favicon.svg` en Edge y comprobar el fondo blanco
  redondeado (`rect rx=14`) y las esquinas opacas; la pestaña se valida en T13 sobre 4200/8080.
- `pytest` **no se ejecuta**.

**Hecho cuando:** los cuatro SVG y los dos favicons existen con el nombre estable y **fondo blanco
redondeado**, `index.html` declara el título/idioma/tema, `app-marca` resuelve `src` desde `MARCAS`
y su spec está en verde.

**Evidencia:** listado de `frontend/public/marca/` y `frontend/public/favicon.*` con tamaños
(3.686/5.077 B o equivalente blanco), salida de Pillow/Edge y salida de los `ng test`.

> **Estado del árbol (30/Nov/2026):** el favicon actual llegó a ser transparente; T2 lo restaura
> con fondo blanco. El sidebar sigue el ajuste del 02/Dic/2026: isotipo directo sobre `slate-950`,
> sin `bg-white`, `shadow` ni `p-1` (AC-1/D-6 y spec §13.15).

---

## T3 — Shell: marca del sidebar, navegación y ajuste del encabezado

**ACs:** AC-1, AC-5 (sidebar), AC-8, AC-10, AC-11 (navegación 20).
**Depende de:** T1, T2.
**Estimación:** 0,75 jornada.

**Objetivo:** poner la marca oficial en el sidebar (expandido y colapsado), migrar la navegación,
el toggle y el cierre de sesión a `app-icono`, y ajustar el padding del encabezado para que quepa
en `w-20`.

**Archivos:**
- `frontend/src/app/app.component.ts`.
- `frontend/src/app/app.component.html`.
- `frontend/src/app/app.component.spec.ts`.

**Pasos:**

- [x] Escribir primero las aserciones nuevas en `app.component.spec.ts`: `titulo` «CompuStock
      ERP»; `app-marca[data-variante="isotipo"]` en ambos estados; `logotipo-negativo` solo
      expandido; `alt` del isotipo vacío al expandir y «CompuStock ERP» al colapsar; wordmark con
      `alt` «CompuStock ERP»; `data-icono` de los ítems de navegación, toggle y `salir`.
- [x] Cambiar `titulo` a `'CompuStock ERP'` en `AppComponent`.
- [x] Importar `MarcaComponent` e `IconoComponent` en la shell.
- [x] Reemplazar el encabezado del sidebar: contenedor transparente `h-9 w-9` (sin `bg-white`,
      `shadow` ni `p-1`) con `isotipo`; wordmark
      `logotipo-negativo` `h-6` al expandir; `alt` por estado; `[class.px-3]` expandido /
      `[class.px-1]` colapsado; brand `min-w-0 overflow-hidden`; toggle `shrink-0`.
- [x] Sustituir los emojis de navegación por `<app-icono nombre="…" />` (20): `panel`,
      `inventario`, `compras`, `ordenes`, `recepcion`, `pedidos`, `administracion`,
      `instituciones`, `salir`; eliminar el `text-xl` del span que contenía el emoji y conservar
      `data-testid="icono-pedidos"` y el badge de la 016.
- [x] Sustituir `☰` del toggle y `⎋` de cerrar sesión por `menu` y `salir`; conservar
      `aria-label` y `aria-expanded`.
- [x] Verificar visualmente a 1366 y 1024 px que `aside.scrollWidth <= aside.clientWidth` en
      `w-64` y `w-20`, y que el toggle nunca se oculta. Si se automatiza, adjuntar el fixture a
      `document.body` y retirarlo al final: un componente desmontado devuelve 0 en esas métricas.

**Pruebas:**

- `npx ng test --watch=false --browsers=ChromeHeadless --include="**/app.component.spec.ts"` en
  verde.
- `npx ng test --watch=false --browsers=ChromeHeadless` completa en verde.
- Recorrido parcial en 4200 (sidebar expandido/colapsado) si el dev server está disponible.
- `pytest` **no se ejecuta**.

**Hecho cuando:** la marca oficial se ve en ambos estados con un solo nombre accesible, la
navegación no tiene emojis, el toggle sigue visible en `w-20` y la prueba del badge de «Pedidos»
de la 016 sigue pasando.

**Evidencia:** DOM de la marca y los `data-icono`, medición de `scrollWidth`/`clientWidth` a 1366 y
1024 px, y salida de los `ng test`.

> **Pulido post-T13 (30/Nov/2026):** fondo de vistas `#f7faff`, paleta primaria `#1a5296` y
> ajustes de shell ya aplicados; incorporados a D-14 y §7. El sidebar mantiene el ajuste del
> 02/Dic/2026: isotipo directo sobre `slate-950`, sin contenedor blanco (AC-1/D-6 y §13.15).

---

## T4 — Shell: cabecera sin píldora, rol en la identidad y campana intacta

**ACs:** AC-14, AC-15, AC-16; soporte de AC-1.
**Depende de:** T3.
**Estimación:** 0,5 jornada.

**Objetivo:** retirar la píldora «SaaS Multi-tenant Activo» y el «Rol: …» de la cabecera, mover el
rol a la tercera línea del bloque de identidad del sidebar y conservar badges y campana.

**Archivos:**
- `frontend/src/app/app.component.html`.
- `frontend/src/app/app.component.spec.ts`.

**Pasos:**

- [x] Escribir primero las aserciones: ausencia de «SaaS Multi-tenant Activo»; `header` sin
      «Rol:»; `[data-testid="identidad-sidebar"]` con nombre, correo y rol en ese orden; el bloque
      no se muestra colapsado; badges y campana como último hijo.
- [x] Eliminar el `<span>` de la píldora y el `<span>` «Rol: …» de la cabecera.
- [x] Añadir al bloque de identidad expandido la tercera línea
      `Rol: <strong>{{ rolLegible() ?? '—' }}</strong>` y el `data-testid`.
- [x] Conservar el `<h1>` de la cabecera, los badges «Institución:», «Sede:» y «Departamento:» y
      `app-campana-notificaciones` como último hijo de `header div.justify-end`.
- [x] No cambiar `rolLegible()` ni la lógica de identidad.

**Pruebas:**

- `npx ng test --watch=false --browsers=ChromeHeadless --include="**/app.component.spec.ts"` en
  verde.
- `npx ng test --watch=false --browsers=ChromeHeadless` completa en verde, incluida la prueba de
  la 016 de `lastElementChild === 'APP-CAMPANA-NOTIFICACIONES'`.
- Recorrido parcial en 4200 con los cuatro roles.
- `pytest` **no se ejecuta**.

**Hecho cuando:** el shell no muestra la píldora ni el rol en la cabecera, el rol es la tercera
línea de la identidad expandida y la campana sigue siendo el último hijo del header.

**Evidencia:** DOM del header y del bloque de identidad, prueba de orden y salida de los `ng test`.

> **Ajuste visual (30/Nov/2026):** se retiran los prefijos visibles «Rol:» e «Institución:»; se muestran solo los valores. El prefijo «Institución:» queda en un `.sr-only` (sin `aria-label` que lo sobrescriba): el lector anuncia «Institución: Los Alpes» y el texto visible es «Los Alpes»; el rol sigue el mismo patrón. Es un ajuste de presentación y no altera AC-15.

> **Ajuste visual (30/Nov/2026):** badge institucional a text-sm (14 px); ajuste menor ya aplicado.

> **Ajuste visual (30/Nov/2026):** Sede (Bodeguero) y Departamento (Solicitante) a text-sm, solo valor visible con sr-only; ajuste menor ya aplicado.

> **Ajuste visual (30/Nov/2026):** grupo de contexto + campana desplazado 3–4 rem hacia el centro; ajuste menor ya aplicado.

> **Ajuste visual (30/Nov/2026):** campana con -mr-8; badges en mr-12; ajuste menor ya aplicado.

> **Fondo de vistas (30/Nov/2026):** fondo de vistas `#f7faff` y marco `blue-50`; logins `#f7faff`; incorporado a D-14.

> **Ajuste visual (30/Nov/2026):** ítem activo del menú en `#0ec5c8` con texto `slate-900`; ajuste menor ya aplicado.

> **Ajuste visual (30/Nov/2026):** avatar del sidebar en `#0ec5c8` con texto `slate-900`; ajuste menor ya aplicado.

> **Ajuste visual (30/Nov/2026):** títulos a `slate-900` (`#0f172a`), como el sidebar; ajuste menor ya aplicado.

---

## T5 — Login institucional y login de control

**ACs:** AC-2, AC-3.
**Depende de:** T2.
**Estimación:** 0,5 jornada.

**Objetivo:** sustituir el cuadrado con emoji por el logo completo en los dos logins, conservar
Clerk, los subtítulos y la semántica del `h1`, y verificar la `APARIENCIA_INICIO_SESION` ya presente
en el árbol.

**Archivos:**
- `frontend/src/app/core/services/auth.service.ts` (`APARIENCIA_INICIO_SESION`).
- `frontend/src/app/features/auth/login.component.html` / `.ts` / `.spec.ts`.
- `frontend/src/app/features/control/control-login.component.html` / `.ts` / `.spec.ts`.

**Pasos:**

- [x] Escribir primero las aserciones: login institucional con
      `app-marca[data-variante="logo-completo"]`, `alt=""` y `h1.sr-only` «CompuStock ERP»; login
      de control con `logo-completo-azul`, `alt="CompuStock ERP"` y `h1` «Portal de control».
- [x] Sustituir el bloque del emoji por `<div class="mb-3 flex justify-center"><app-marca
      variante="logo-completo" alt="" class="h-28" /></div>` y el `h1` por
      `<h1 class="sr-only">CompuStock ERP</h1>`.
- [x] En control: `<app-marca variante="logo-completo-azul" alt="CompuStock ERP" class="h-28" />`
      centrado; conservar el `h1` visible.
- [x] Importar `MarcaComponent` en ambos componentes.
- [x] Conservar el contenedor de Clerk, los subtítulos y la navegación por rol.
- [x] **Verificar/ajustar la apariencia de Clerk** (enmienda de cierre + ajuste del 02/Dic/2026):
      `APARIENCIA_INICIO_SESION` exportada en `auth.service.ts` con
      `variables.colorPrimary = '#1a85b3'` (azul intermedio del logo), `elements.logoBox` oculto y
      `elements.rootBox/cardBox = 'w-full'`, pasada a `montarInicioSesion(nodo, { appearance })` en
      los dos logins. Confirmar que la tarjeta ocupa el ancho y que el primario es `#1a85b3`.

**Pruebas:**

- `npx ng test --watch=false --browsers=ChromeHeadless --include="**/login.component.spec.ts"` y
  `--include="**/control-login.component.spec.ts"` en verde; ambos deben afirmar la apariencia
  (`colorPrimary: '#1a85b3'`, `rootBox/cardBox: 'w-full'`, `logoBox` oculto).
- `npx ng test --watch=false --browsers=ChromeHeadless` completa en verde.
- Recorrido en 4200 de `/login` y `/control`: tarjeta al ancho, primario `#1a85b3`.
- `pytest` **no se ejecuta**.

**Hecho cuando:** los dos logins muestran el logo correcto sin emoji, el `h1` institucional sigue
satisfaciendo `toContain('CompuStock')`, el de control conserva «Portal de control», Clerk recibe
`APARIENCIA_INICIO_SESION` y la tarjeta ocupa el ancho.

**Evidencia:** DOM de ambos logins, apariencia de Clerk, captura o confirmación del recorrido y
salida de los `ng test`.

> **Pulido post-T13 (30/Nov/2026):** fondo `#f7faff`, la apariencia de Clerk con
> `colorPrimary #1a85b3` y `logoBox` oculto (ajuste del 02/Dic/2026) y tarjeta `w-full` ya están en
> el árbol; esta tarea los verifica y ajusta. Incorporados a D-7/D-14 y AC-2/AC-3.

---

## T6 — Dashboard y acceso denegado

**ACs:** AC-11, AC-10.
**Depende de:** T1.
**Estimación:** 0,5 jornada.

**Objetivo:** migrar los cuatro KPI y la actividad del dashboard y los dos iconos de acceso
denegado a `app-icono`, con la escala 28/16.

**Archivos:**
- `frontend/src/app/features/dashboard/dashboard.component.{ts,html,spec.ts}`.
- `frontend/src/app/features/acceso-denegado/acceso-denegado.component.{ts,html,spec.ts}`.

**Pasos:**

- [x] Escribir primero las aserciones: dashboard con al menos un `data-icono` de los KPI (los
      cuatro si el render lo permite) y `entrada`/`salida` en la actividad; acceso denegado con
      `data-icono="candado"` y `volver`.
- [x] Dashboard: sustituir el contenido de las cajas `text-2xl` por
      `<app-icono nombre="inventario|pedidos|departamentos|alerta" [tamano]="28" />`, conservando
      `p-3`, fondos y colores, y **retirando `text-2xl`** de la caja del icono.
- [x] Dashboard: sustituir el ternario de emoji de actividad por
      `<app-icono [nombre]="movimiento.tipo_movimiento === 'ENTRADA' ? 'entrada' : 'salida'"
      [tamano]="16" />` y quitar `text-base` de la caja.
- [x] Acceso denegado: `🔒` → `<app-icono nombre="candado" [tamano]="28" />` y `↩` → `volver` 16,
      conservando el texto y el enlace, y retirando `text-2xl` de la caja del icono.
- [x] Importar `IconoComponent` en ambos componentes.
- [x] Revisión visual de las cuatro tarjetas KPI y del glifo de acceso denegado.

**Pruebas:**

- `npx ng test --watch=false --browsers=ChromeHeadless --include="**/dashboard.component.spec.ts"`
  y `--include="**/acceso-denegado.component.spec.ts"` en verde.
- `npx ng test --watch=false --browsers=ChromeHeadless` completa en verde.
- `pytest` **no se ejecuta**.

**Hecho cuando:** dashboard y acceso denegado no tienen emojis, los KPI usan 28, la actividad 16 y
ambos specs afirman al menos un `data-icono`.

**Evidencia:** DOM con `data-icono`, revisión visual de las tarjetas y salida de los `ng test`.

> **Ajuste visual (30/Nov/2026):** primario `blue-*` → `#1a5296` en filtros, tabs, chips, enlaces, focos y tintes; incorporado a D-14.

> **Ajuste visual (30/Nov/2026):** iconos KPI en la misma fila que el número, etiqueta arriba; ajuste menor ya aplicado.

> **Ajuste visual (30/Nov/2026):** botones primarios a `#1a5296`/hover `#163f7a`; Clerk `colorPrimary`; incorporado a D-7/D-14.

> **Ajuste visual (30/Nov/2026):** títulos a `slate-900` (`#0f172a`), como el sidebar; ajuste menor ya aplicado.

---

## T7 — Tablero de pedidos y modales

**ACs:** AC-11, AC-13, AC-10.
**Depende de:** T1.
**Estimación:** 0,75 jornada.

**Objetivo:** tipar el mapa de acciones del tablero, migrar las insignias y los dos `&times;` de
modales/quitar ítem a `app-icono`.

**Archivos:**
- `frontend/src/app/features/tickets/tickets.component.ts`.
- `frontend/src/app/features/tickets/tickets.component.html`.
- `frontend/src/app/features/tickets/tickets.component.spec.ts`.

**Pasos:**

- [x] Escribir primero los cambios de aserción: `iconoAccion` deja de ser glifo y pasa a clave
      (`espera`, `retirar`, `confirmar`, `reloj`, o `null`); la franja afirma
      `app-icono[data-icono="retirar"]`; las otras cinco líneas de emoji se sustituyen por
      `data-icono`.
- [x] Cambiar `PresentacionAccion.icono` a `NombreIcono` y los valores del mapa a claves;
      `iconoAccion` a `NombreIcono | null` (vacío → `null`).
- [x] En la plantilla, sustituir los `<span aria-hidden>{{ tarjeta.iconoAccion }}</span>` por
      `<app-icono [nombre]="…" [tamano]="16" />` con `@if (tarjeta.iconoAccion; as iconoAccion)`.
- [x] Sustituir el `&times;` de la línea 45 (cerrar modal) y el de la línea 220 (quitar ítem) por
      `<app-icono nombre="cerrar" />` (20); conservar `aria-label="Cerrar"` y
      `aria-label="Quitar ítem"`, retirar `text-xl leading-none` y añadir
      `inline-flex items-center justify-center` al botón.
- [x] Importar `IconoComponent` en el componente.

**Pruebas:**

- `npx ng test --watch=false --browsers=ChromeHeadless --include="**/tickets.component.spec.ts"`
  en verde.
- `npx ng test --watch=false --browsers=ChromeHeadless` completa en verde.
- `rg -n -P '[\x{1F300}-\x{1FAFF}\x{2600}-\x{27BF}]|&times;' frontend/src/app/features/tickets/tickets.component.*`
  sin coincidencias.
- `pytest` **no se ejecuta**.

**Hecho cuando:** el tablero no tiene emojis ni `&times;`, las insignias y la franja se afirman
por `data-icono` y el modal sigue cerrando y quitando ítems con sus `aria-label`.

**Evidencia:** DOM de las insignias y de los dos botones, grep sin coincidencias y salida de los
`ng test`.

> **Ajuste visual (30/Nov/2026):** primario `blue-*` → `#1a5296` en filtros, tabs, chips, enlaces, focos y tintes; incorporado a D-14.

> **Ajuste visual (30/Nov/2026):** botones primarios a `#1a5296`/hover `#163f7a`; Clerk `colorPrimary`; incorporado a D-7/D-14.

> **Ajuste visual (30/Nov/2026):** títulos a `slate-900` (`#0f172a`), como el sidebar; ajuste menor ya aplicado.

---

## T8 — Detalle del pedido

**ACs:** AC-11, AC-10; AC-13 (opcional en su spec).
**Depende de:** T1.
**Estimación:** 0,5 jornada.

**Objetivo:** migrar los avisos de stock/entrega, el enlace «Volver al tablero» y los dos `&times;`
del detalle a `app-icono`.

**Archivos:**
- `frontend/src/app/features/tickets/ticket-detalle.component.ts`.
- `frontend/src/app/features/tickets/ticket-detalle.component.html`.
- `frontend/src/app/features/tickets/ticket-detalle.component.spec.ts`.

**Pasos:**

- [x] `✅` de stock disponible → `<app-icono nombre="exito" [tamano]="16" />`.
- [x] `📦` de entregado → `<app-icono nombre="entregado" [tamano]="16" />`.
- [x] `&larr;` de «Volver al tablero» → `<app-icono nombre="volver" [tamano]="16" />`; conservar
      el texto y el `routerLink`.
- [x] `&times;` de las líneas 514 (cerrar edición) y 606 (quitar ítem) → `cerrar` 20; conservar
      los `aria-label`, retirar `text-xl leading-none` y añadir
      `inline-flex items-center justify-center` al botón.
- [x] Importar `IconoComponent` en el componente.
- [x] Opcional: añadir aserciones `data-icono="exito"`/`"entregado"` al spec, que hoy no afirma
      emojis.

**Pruebas:**

- `npx ng test --watch=false --browsers=ChromeHeadless --include="**/ticket-detalle.component.spec.ts"`
  en verde (base 77 pruebas del archivo).
- `npx ng test --watch=false --browsers=ChromeHeadless` completa en verde.
- `rg -n '&times;|&larr;|✅|📦' frontend/src/app/features/tickets/ticket-detalle.component.html`
  sin coincidencias (el `&rarr;` de la línea 289 se conserva).
- `pytest` **no se ejecuta**.

**Hecho cuando:** el detalle no tiene emojis ni glifos usados como icono, el enlace «Volver al
tablero» conserva su texto y los dos botones siguen accesibles por su `aria-label`.

**Evidencia:** DOM de los avisos y del enlace, grep del archivo y salida de los `ng test`.

> **Ajuste visual (30/Nov/2026):** primario `blue-*` → `#1a5296` en filtros, tabs, chips, enlaces, focos y tintes; incorporado a D-14.

> **Ajuste visual (30/Nov/2026):** botones primarios a `#1a5296`/hover `#163f7a`; Clerk `colorPrimary`; incorporado a D-7/D-14.

> **Ajuste visual (30/Nov/2026):** títulos a `slate-900` (`#0f172a`), como el sidebar; ajuste menor ya aplicado.

---

## T9 — Detalle del producto

**ACs:** AC-11, AC-10.
**Depende de:** T1.
**Estimación:** 0,25 jornada.

**Objetivo:** migrar el `&larr;` de «Volver al inventario» a `app-icono` y confirmar que el spec
existente sigue pasando.

**Archivos:**
- `frontend/src/app/features/inventario/producto-detalle.component.ts`.
- `frontend/src/app/features/inventario/producto-detalle.component.html`.
- `frontend/src/app/features/inventario/producto-detalle.component.spec.ts` (revisión).

**Pasos:**

- [x] Sustituir `&larr;` por `<app-icono nombre="volver" [tamano]="16" />`; conservar el texto
      «Volver al inventario», el `routerLink` y los `queryParams`.
- [x] Importar `IconoComponent` en el componente.
- [x] Opcional: añadir `data-icono="volver"` al helper `enlaceVolver()` del spec, sin cambiar la
      búsqueda por texto.

**Pruebas:**

- `npx ng test --watch=false --browsers=ChromeHeadless --include="**/producto-detalle.component.spec.ts"`
  en verde; el helper `includes('Volver al inventario')` debe seguir encontrando el enlace.
- `npx ng test --watch=false --browsers=ChromeHeadless` completa en verde.
- `rg -n '&larr;' frontend/src/app/features/inventario/producto-detalle.component.html` sin
  coincidencias.
- `pytest` **no se ejecuta**.

**Hecho cuando:** el detalle del producto no tiene `&larr;`, el enlace conserva su texto y su
navegación, y el spec existente pasa sin cambios obligatorios.

**Evidencia:** DOM del enlace, salida del spec y grep del archivo.

> **Ajuste visual (30/Nov/2026):** primario `blue-*` → `#1a5296` en filtros, tabs, chips, enlaces, focos y tintes; incorporado a D-14.

> **Ajuste visual (30/Nov/2026):** botones primarios a `#1a5296`/hover `#163f7a`; Clerk `colorPrimary`; incorporado a D-7/D-14.

> **Ajuste visual (30/Nov/2026):** títulos a `slate-900` (`#0f172a`), como el sidebar; ajuste menor ya aplicado.

---

## T10 — Campana y panel de notificaciones

**ACs:** AC-11, AC-13, AC-10.
**Depende de:** T1.
**Estimación:** 0,5 jornada.

**Objetivo:** migrar el botón de la campana, el cierre del panel y los nueve iconos de tipo a
`app-icono`, conservando el contrato y el panel de la 016.

**Archivos:**
- `frontend/src/app/shared/components/campana-notificaciones/campana-notificaciones.component.ts`.
- `frontend/src/app/shared/components/campana-notificaciones/campana-notificaciones.component.html`.
- `frontend/src/app/shared/components/campana-notificaciones/campana-notificaciones.component.spec.ts`.

**Pasos:**

- [x] Escribir primero las dos aserciones: `data-icono="nuevo"` y `data-icono="confirmado"` en los
      items (en lugar de `🆕` y `🤝`).
- [x] Cambiar `ICONOS_POR_TIPO` a `Readonly<Record<string, NombreIcono>>` con los nueve tipos y
      `iconoTipo()` devolviendo `NombreIcono`, con fallback `campana`.
- [x] Sustituir el `🔔` del botón por `<app-icono nombre="campana" />` (20), conservando
      `aria-label`, `aria-expanded` y el badge de no leídas.
- [x] Sustituir el `✕` de cierre por `cerrar` 16 y el icono de cada item por
      `<app-icono [nombre]="iconoTipo(notificacion.tipo)" [tamano]="16" />`; añadir
      `inline-flex items-center justify-center` al botón de cierre.
- [x] Importar `IconoComponent` en el componente; no tocar el servicio, el `<dialog>` ni el hub.

**Pruebas:**

- `npx ng test --watch=false --browsers=ChromeHeadless --include="**/campana-notificaciones.component.spec.ts"`
  en verde.
- `npx ng test --watch=false --browsers=ChromeHeadless` completa en verde.
- `rg -n -P '[\x{1F300}-\x{1FAFF}\x{2600}-\x{27BF}]|✕' frontend/src/app/shared/components/campana-notificaciones`
  sin coincidencias.
- `pytest` **no se ejecuta**.

**Hecho cuando:** la campana y el panel no tienen emojis, los tipos se afirman por `data-icono` y
el panel conserva su apertura, cierre y foco.

**Evidencia:** DOM del botón y de dos items, salida del spec de la campana y grep del directorio.

> **Ajuste visual (30/Nov/2026):** primario `blue-*` → `#1a5296` en filtros, tabs, chips, enlaces, focos y tintes; incorporado a D-14.

> **Ajuste visual (30/Nov/2026):** botones primarios a `#1a5296`/hover `#163f7a`; Clerk `colorPrimary`; incorporado a D-7/D-14.

> **Ajuste visual (30/Nov/2026):** títulos a `slate-900` (`#0f172a`), como el sidebar; ajuste menor ya aplicado.

---

## T11 — Auditoría global y build de producción

**ACs:** AC-5, AC-8, AC-13, AC-18 (base).
**Depende de:** T1–T10.
**Estimación:** 0,5 jornada.

**Objetivo:** confirmar que no quedan emojis, glifos usados como icono, rutas de marca ni imports
de `@ng-icons` fuera de su catálogo, que el favicon tiene fondo blanco y que la paleta/Clerk están
en el árbol; medir el bundle actual.

**Archivos:**
- Revisión de `frontend/src/**` y `frontend/public/**`.
- Corrección de cualquier resto dentro de las superficies ya migradas, si aparece.

**Pasos:**

- [x] Ejecutar los greps del plan §7.4 y revisar cada coincidencia:
      - emojis por rangos Unicode en `*.html` y `*.ts`;
      - `&times;`/`&larr;` en `*.html` (el `&rarr;` de «de → a» se conserva);
      - `⎋`, `↩`, `☰` y `✕` residuales;
      - `@ng-icons/core` y `@ng-icons/lucide` solo en `iconos.ts`;
      - `public/marca`/`marca/…svg` solo en `marca.ts` e `index.html` (las claves de variante
        `logo-completo`/`logo-completo-azul` sí aparecen en los templates);
      - `<img>` en `features/` y en `app.component.html` (solo debe existir el de `app-marca`).
- [x] Confirmar que el wrapper usa `<ng-icon>` y que no hay un segundo mapa de iconos ni
      `provideLucideIcons`.
- [x] Ejecutar `npx ng build` y leer la tabla de bundles; registrar el hash y el Initial total;
      debe quedar **< 400 kB**. Si se excede, revisar imports antes de tocar el presupuesto.
- [x] Confirmar que `dist/frontend-app/browser/` contiene `marca/`, `favicon.svg` y `favicon.ico`.
- [x] **Re-medir sobre el árbol actual** (enmienda de cierre): suite **951 SUCCESS / 0 failed**
      (incluye 17 casos de la Feature 031 en curso), `tsc` verde y build de producción
      **`main-4UARFUHH.js`** con `Initial total` **391,87 kB**.
- [x] Verificar el favicon restaurado (`favicon.svg` 3.686 B / `favicon.ico` 6.279 B, fondo blanco),
      la `APARIENCIA_INICIO_SESION` (Clerk `#1a85b3`, `logoBox` oculto) y la paleta general
      `#1a5296`/`#f7faff` en el árbol.

**Pruebas:**

- `npx ng test --watch=false --browsers=ChromeHeadless` completa en verde sobre el árbol actual.
- `npx tsc --noEmit -p tsconfig.spec.json` en verde.
- `npx ng build` limpio, sin warnings de presupuesto; registrar `main-MHRH5WL5.js` (o el nuevo hash)
  y el Initial final (< 400 kB).
- `pytest` **no se ejecuta**.

**Hecho cuando:** los greps no encuentran restos, la suite y `tsc` pasan sobre el árbol actual, el
favicon tiene fondo blanco, la paleta/Clerk están verificadas y el bundle inicial queda por debajo
de 400 kB.

**Evidencia:** salida de cada grep, tabla de bundles con el Initial total y hash
(`main-MHRH5WL5.js` o final), listado de `dist/frontend-app/browser/` y tamaños de favicon
3.686/5.077 B o equivalente.

---

## T12 — Documentación de la convención

**ACs:** AC-21 (base); soporte de AC-8 y AC-13.
**Depende de:** T11.
**Estimación:** 0,5 jornada.

**Objetivo:** dejar la norma «iconos y marca solo vía catálogo + wrapper» en los documentos que se
leen al inicio de cada tarea.

**Archivos:**
- `docs/spec/stack.md` (nueva §1.5 después de §1.4).
- `AGENTS.md` §6 (convenciones de frontend).

**Pasos:**

- [x] Añadir `stack.md` §1.5 «Marca e iconografía (Feature 029)» con: `@ng-icons/core@31.4.0` +
      `@ng-icons/lucide@31.4.0` como dependencias fijadas (MIT/ISC; la 36 exige Angular ≥22);
      `iconos.ts` único importador; `NombreIcono` cerrado; `app-icono` con `NgIcon` y
      `provideIcons(ICONOS)` local (20/16/28, trazo 2, `aria-hidden`, `data-icono`); `marca.ts` y
      `app-marca`; assets en `public/marca/`; `alt` por estado del sidebar; `titulo` como nombre
      accesible; paleta general `#1a5296`/`#f7faff`, Clerk con `#1a85b3`/`logoBox` oculto; y la
      regla «un icono
      nuevo se agrega al catálogo, no a la vista».
- [x] Añadir en `AGENTS.md` §6 la misma convención, con la prohibición de importar `@ng-icons`
      fuera de `iconos.ts` y de escribir rutas de marca fuera de `marca.ts`.
- [x] **No** actualizar todavía `MEMORY.md` ni `roadmap.md` (es T13).
- [x] Verificar que `AGENTS.md` no queda con rutas o afirmaciones obsoletas por la 029.

**Pruebas:**

- `rg -n 'iconos y marca|iconos.ts|marca.ts|app-icono|app-marca' docs/spec/stack.md AGENTS.md`
  muestra la convención en ambos.
- `npx ng test --watch=false --browsers=ChromeHeadless` no cambia (sin código tocado); se ejecuta
  igual para confirmar que no hay deriva.
- `pytest` **no se ejecuta**.

**Hecho cuando:** `stack.md` y `AGENTS.md` §6 describen la convención y ningún documento afirma
que `@ng-icons` se importa en las features.

**Evidencia:** diff de ambos documentos y salida del grep de la convención.

---

## T13 — Cierre, 4200/8080 y memoria

**ACs:** AC-17, AC-18, AC-19, AC-20, AC-21 y cierre de AC-1…AC-16.
**Depende de:** T1–T12.
**Estimación:** 1,0 jornada.

**Objetivo:** verificar la feature completa, marcar las casillas, registrar la evidencia y cerrar
la documentación sin tocar el orden de 015/016.

**Archivos:**
- `docs/spec/features/029-marca-e-iconografia/tasks.md`.
- `docs/spec/features/029-marca-e-iconografia/spec.md` (marcas y evidencia, sin cambiar AC).
- `docs/spec/roadmap.md` (fila 029).
- `MEMORY.md`.

**Pasos:**

- [x] Marcar en `tasks.md` todas las casillas de T1–T13, incluidas las de este cierre.
- [x] Marcar en `spec.md` AC-1…AC-21 y anotar debajo de cada uno su evidencia (spec, comando o
      recorrido). **No cambiar la numeración ni el texto de los AC** salvo la reconciliación de
      AC-1/D-6 con el ajuste del sidebar del 02/Dic/2026.
- [x] Ejecutar la suite completa con `CHROME_BIN` apuntando a Edge; registrar el conteo final sobre
      el **árbol actual**: **951 SUCCESS / 0 failed** (54 specs; 17 casos extra de la Feature 031 en
      curso sobre los 934 del cierre EC).
- [x] Ejecutar `npx tsc --noEmit -p tsconfig.spec.json` (verde) y el build de producción
      (`docker compose -f docker-compose.yml build frontend`); registrar **`main-4UARFUHH.js`**
      (34.615 B) y `Initial total` **391,87 kB** (< 400 kB).
- [x] Recorrido funcional en **4200** con los cuatro roles: sidebar expandido/colapsado sin
      desborde, los dos logins con `APARIENCIA_INICIO_SESION`, favicon con fondo blanco y título,
      dashboard, tablero, detalle, detalle de producto, campana y acceso denegado; paleta
      `#1a5296`/`#f7faff`, sin emojis ni `&times;`/`&larr;` visibles; consola limpia.
      **Confirmado por el usuario (02/Dic/2026).**
- [x] Reconstruir y verificar **8080**:
      `docker compose -f docker-compose.yml build frontend` y
      `docker compose -f docker-compose.yml up -d --force-recreate frontend`; humo autenticado,
      bundle nuevo, `/favicon.svg` y `/favicon.ico` con 200, fondo blanco y sin caché vieja del
      `index.html`. **Evidencia:** imagen `ef048adb0a9a`, bundle `main-4UARFUHH.js`, chunk de login
      `chunk-SQQCQMY7.js` con `#1a85b3`/`logoBox` oculto, `/login`, `/control` y las rutas EC 200, y
      contenedor healthy.
- [x] Actualizar `MEMORY.md` (estado, decisión `@ng-icons` 31.4.0, paleta/Clerk, favicon blanco y
      valores finales de suite/build) y la fila de la 029 en `roadmap.md`; no cambiar el orden de
      015/016.
- [x] Hacer el grep de coherencia en `AGENTS.md`, `MEMORY.md` y `.agents/skills/`; corregir
      cualquier ruta o afirmación obsoleta.
- [x] Confirmar que `pytest` **no** se ejecutó: no hay cambios de backend.

**Pruebas:**

- `npx ng test --watch=false --browsers=ChromeHeadless` en verde sobre el árbol actual.
- `npx tsc --noEmit -p tsconfig.spec.json` en verde.
- `npx ng build` limpio; registrar `main-MHRH5WL5.js` o el hash final y el Initial (< 400 kB).
- Greps de cierre del plan §7.4 sin restos.
- Recorrido 4200 y humo 8080 (Clerk, paleta y favicon blanco).

**Hecho cuando:** todas las casillas de `tasks.md` están marcadas, los AC tienen evidencia, la suite
y `tsc` se re-ejecutaron sobre el árbol actual, el build final está por debajo de 400 kB, 4200 y
8080 reflejan la feature (incluidos Clerk, paleta y favicon blanco) y `MEMORY.md`/`roadmap.md`
quedan sincronizados.

**Evidencia:** conteo final de `ng test`, tabla del build con hash/Initial (`main-MHRH5WL5.js` o
final), resultados de 4200 y 8080 (Clerk, paleta, favicons 3.686/5.077 B, consola), diff de
`MEMORY.md`/`roadmap.md` y grep de coherencia.

---

## Dependencias resumidas

```text
T1 ─┬→ T3 → T4 ───────────────┐
    │                          │
T2 ─┘→ T5 ─────────────────────┤
T1 → T6, T7, T8, T9, T10 ──────┤
                               ▼
                        T11 → T12 → T13
```

- T1 y T2 no dependen entre sí; pueden ir en paralelo.
- T3 necesita T1 (iconos) y T2 (marca); T4 necesita T3.
- T5 necesita T2; T6–T10 solo necesitan T1.
- T11 no se adelanta: mide el conjunto.
- T12 no toca `MEMORY.md` ni `roadmap.md`; eso es T13.
- `pytest` no aplica en ninguna tarea.

---

## Enmienda EC — Esqueletos de carga (02/Dic/2026)

> **Estado:** **T14–T21 implementadas; enmienda EC cerrada (02/Dic/2026), con AC-22…AC-39
> acreditados y el recorrido 4200/humo 8080 confirmado por el usuario.** Añade AC-22…AC-39 y
> D-15…D-25 (spec §13) y el plan §14. La 029 completa quedó cerrada con AC-1…AC-39; no se reabre
> T1–T13 ni cambia el alcance de la 029.

**Convenciones de la enmienda:** TDD (primero la prueba en rojo), `CHROME_BIN` a Edge, sin `pytest`,
sin dependencias nuevas, sin tocar `backend/` ni `database/`, sin cambios en las once vistas de la
segunda pasada ni en los subpaneles.

### Orden crítico de la enmienda

```text
T14 ─→ T15, T16, T17, T18, T19 ─→ T20 ─→ T21
```

### T14 — `app-esqueleto`: spec en rojo, componente y contrato

**ACs:** AC-22, AC-23, AC-24, AC-25, AC-26.
**Depende de:** nada.
**Estimación:** 0,75 jornada.

**Objetivo:** crear el componente compartido de esqueletos con seis variantes, el contrato tipado y
los hooks de prueba, sin CSS propio ni dependencias.

**Archivos:**
- `frontend/src/app/shared/components/esqueleto/esqueleto.component.spec.ts` (nuevo).
- `frontend/src/app/shared/components/esqueleto/esqueleto.component.ts` (nuevo).
- `frontend/src/app/shared/components/esqueleto/esqueleto.component.html` (nuevo).

**Pasos:**

- [x] Escribir primero `esqueleto.component.spec.ts` en rojo: seis variantes, `data-variante`, número
      de `data-esqueleto-pieza` por variante (§13.6.2), `data-esqueleto-tarjeta` en `kanban`,
      `filas`/`columnas` por defecto y explícitos, `role="status"`, `aria-live="polite"`, **ausencia
      de `aria-busy`**, texto `sr-only` igual a `etiqueta`, subárbol `aria-hidden`, cero descendientes
      enfocables, `animate-pulse`/`motion-reduce:animate-none` y host `data-variante`.
- [x] Añadir la sonda de tipos con `// @ts-expect-error` sobre
      `const varianteInvalida: VarianteEsqueleto = 'desconocida';`.
- [x] Crear `esqueleto.ts` con `VarianteEsqueleto`, `FILAS_POR_VARIANTE`, `COLUMNAS_POR_VARIANTE` y
      `CLASES_COLUMNAS` estático (clases completas, sin interpolación).
- [x] Crear el componente standalone y `OnPush` con `input.required<VarianteEsqueleto>()`,
      `input<number | null>(null)` para `filas`/`columnas`, `input.required<string>()` para
      `etiqueta`, los `computed` de valores efectivos y el host `role="status"`/`aria-live`.
- [x] Crear la plantilla con el `span.sr-only`, el contenedor `aria-hidden="true"` y las seis ramas;
      cada pieza con `data-esqueleto-pieza`; el tablero con `data-esqueleto-tarjeta`.
- [x] Verificar que no hay `styles`, `styleUrl`, `@keyframes` ni `NgModule`.

**Pruebas:**

- `npx ng test --watch=false --browsers=ChromeHeadless --include="**/esqueleto.component.spec.ts"` en verde.
- `npx tsc -p tsconfig.spec.json --noEmit` en verde; si se relaja la unión, debe fallar (TS2578).
- `npx ng test --watch=false --browsers=ChromeHeadless` completa en verde.
- `pytest` **no se ejecuta**.

**Hecho cuando:** el componente existe, las seis variantes se renderizan con sus conteos, la
accesibilidad se cumple por instancia, no hay `aria-busy` ni CSS propio y el spec del componente está
en verde.

**Evidencia:** salida de los `ng test`, de `tsc`, DOM de las seis variantes y grep de `styles`/
`@keyframes` sin resultados.

---

### T15 — Dashboard por bloques

**ACs:** AC-27; AC-32 (parcial).
**Depende de:** T14.
**Estimación:** 0,5 jornada.

**Objetivo:** sustituir «Cargando dashboard...» por tres bloques de esqueleto (indicadores, alertas y
actividad condicional) y cubrir los dos caminos de `actividadDisponible()`.

**Archivos:**
- `frontend/src/app/features/dashboard/dashboard.component.ts`.
- `frontend/src/app/features/dashboard/dashboard.component.html`.
- `frontend/src/app/features/dashboard/dashboard.component.spec.ts`.

**Pasos:**

- [x] Escribir primero las aserciones en rojo: `app-esqueleto[data-variante="tarjetas"]` con «Cargando
      indicadores» y `app-esqueleto[data-variante="tabla"]` con «Cargando alertas de stock» durante
      `cargando()`; ausencia de `app-esqueleto[data-variante="lista"]` cuando
      `actividadDisponible()` es falso; presencia del bloque `lista` con «Cargando actividad
      reciente» en un reintento con datos previos; `[role="status"]` nulo tras la carga y durante el
      refresco silencioso.
- [x] Importar `EsqueletoComponent` en el componente.
- [x] Sustituir el `<p>` del bloque `@if (cargando())` por las tres instancias de §13.6.3; la de
      actividad dentro de `@if (actividadDisponible())`.
- [x] No tocar el encabezado, los estados de error/vacío ni el refresco de la 028.

**Pruebas:**

- `npx ng test --watch=false --browsers=ChromeHeadless --include="**/dashboard.component.spec.ts"` en verde.
- `npx ng test --watch=false --browsers=ChromeHeadless` completa en verde.
- `pytest` **no se ejecuta**.

**Hecho cuando:** el dashboard muestra los dos bloques fijos, el de actividad solo cuando está
disponible, y las pruebas de carga, reintento y refresco silencioso están en verde.

**Evidencia:** DOM de los tres bloques, caso falso de actividad y salida de los `ng test`.

---

### T16 — Inventario, catálogo

**ACs:** AC-28; AC-32 (parcial).
**Depende de:** T14.
**Estimación:** 0,25 jornada.

**Objetivo:** sustituir «Cargando catálogo...» por `tabla` de seis columnas sin tocar la pestaña
Gestión, los filtros ni el historial.

**Archivos:**
- `frontend/src/app/features/inventario/inventario.component.ts`.
- `frontend/src/app/features/inventario/inventario.component.html`.
- `frontend/src/app/features/inventario/inventario.component.spec.ts`.

**Pasos:**

- [x] Escribir primero las aserciones en rojo: carga del catálogo con
      `app-esqueleto[data-variante="tabla"]` y «Cargando catálogo de insumos»; «Gestión» conserva
      «Cargando el listado de gestión...» y **no** contiene `app-esqueleto`.
- [x] Importar `EsqueletoComponent`.
- [x] Sustituir **solo** el `<p>` de `@if (cargando())` del panel de existencias; no tocar
      `cargandoGestion`, `cargandoHistorial`, `cargandoAmbito` ni los filtros.
- [x] Comprobar que los subpaneles conservan sus textos.

**Pruebas:**

- `npx ng test --watch=false --browsers=ChromeHeadless --include="**/inventario.component.spec.ts"` en verde.
- `npx ng test --watch=false --browsers=ChromeHeadless` completa en verde.
- `pytest` **no se ejecuta**.

**Hecho cuando:** el catálogo muestra el esqueleto de seis columnas, Gestión conserva su marcador y
no recibe esqueleto, y los filtros/historial siguen igual.

**Evidencia:** DOM del catálogo y de Gestión, y salida de los `ng test`.

---

### T17 — Pedidos, tablero y modal

**ACs:** AC-29; AC-32 (parcial).
**Depende de:** T14.
**Estimación:** 0,5 jornada.

**Objetivo:** sustituir «Cargando tablero…» por `kanban` de tres columnas sin tocar el modal ni el
refresco silencioso.

**Archivos:**
- `frontend/src/app/features/tickets/tickets.component.ts`.
- `frontend/src/app/features/tickets/tickets.component.html`.
- `frontend/src/app/features/tickets/tickets.component.spec.ts`.

**Pasos:**

- [x] Escribir primero las aserciones en rojo: `app-esqueleto[data-variante="kanban"]` con tres
      columnas y «Cargando tablero de pedidos»; el modal conserva «Cargando catálogos…» y **no**
      contiene `app-esqueleto`; el refresco silencioso no muestra el esqueleto.
- [x] Importar `EsqueletoComponent`.
- [x] Sustituir **solo** el bloque de `cargandoTablero()`; no tocar `cargandoCatalogos`, los filtros
      ni el modal.
- [x] Mantener la barra de filtros donde está (R-EC-4).

**Pruebas:**

- `npx ng test --watch=false --browsers=ChromeHeadless --include="**/tickets.component.spec.ts"` en verde.
- `npx ng test --watch=false --browsers=ChromeHeadless` completa en verde.
- `pytest` **no se ejecuta**.

**Hecho cuando:** el tablero muestra el esqueleto de tres columnas, el modal conserva su texto y no
recibe esqueleto, y el refresco silencioso sigue sin placeholder.

**Evidencia:** DOM del tablero y del modal, caso de refresco y salida de los `ng test`.

---

### T18 — Detalle de pedido

**ACs:** AC-30; AC-32 (parcial).
**Depende de:** T14.
**Estimación:** 0,25 jornada.

**Objetivo:** sustituir «Cargando pedido…» por `detalle` conservando el enlace «Volver al tablero» y
el refresco silencioso.

**Archivos:**
- `frontend/src/app/features/tickets/ticket-detalle.component.ts`.
- `frontend/src/app/features/tickets/ticket-detalle.component.html`.
- `frontend/src/app/features/tickets/ticket-detalle.component.spec.ts`.

**Pasos:**

- [x] Escribir primero las aserciones en rojo: `app-esqueleto[data-variante="detalle"]` con «Cargando
      pedido»; el enlace «Volver al tablero» sigue visible; el refresco silencioso no muestra el
      esqueleto.
- [x] Importar `EsqueletoComponent`.
- [x] Sustituir **solo** el `<div>` de `@if (cargando())`; no tocar el enlace, los modales, el
      historial ni la confirmación de entrega.
- [x] Mantener el orden del contenido final (cabecera, bloques y acciones).

**Pruebas:**

- `npx ng test --watch=false --browsers=ChromeHeadless --include="**/ticket-detalle.component.spec.ts"` en verde.
- `npx ng test --watch=false --browsers=ChromeHeadless` completa en verde.
- `pytest` **no se ejecuta**.

**Hecho cuando:** el detalle muestra el esqueleto de ficha, el enlace sigue visible y las pruebas de
carga y refresco están en verde.

**Evidencia:** DOM del esqueleto y del enlace, caso de refresco y salida de los `ng test`.

---

### T19 — Compras, lista y aviso de éxito

**ACs:** AC-31; AC-32 (parcial).
**Depende de:** T14.
**Estimación:** 0,25 jornada.

**Objetivo:** sustituir «Cargando órdenes de compra...» por `tabla` de ocho columnas y demostrar que
el aviso de éxito conserva su propia región.

**Archivos:**
- `frontend/src/app/features/compras/lista-ordenes/lista-ordenes.component.ts`.
- `frontend/src/app/features/compras/lista-ordenes/lista-ordenes.component.html`.
- `frontend/src/app/features/compras/lista-ordenes/lista-ordenes.component.spec.ts`.

**Pasos:**

- [x] Escribir primero las aserciones en rojo: `app-esqueleto[data-variante="tabla"]` con ocho
      columnas y «Cargando órdenes de compra»; con `?exito=creada` en vuelo, dos regiones distintas
      (aviso de éxito y esqueleto) y sus textos.
- [x] Importar `EsqueletoComponent`.
- [x] Sustituir **solo** el `<p>` de `@if (cargando())`; no tocar la cabecera, los filtros, el aviso de
      éxito ni los modales.
- [x] Confirmar que el aviso de éxito conserva `role="status"` y `aria-live="polite"`.

**Pruebas:**

- `npx ng test --watch=false --browsers=ChromeHeadless --include="**/lista-ordenes.component.spec.ts"` en verde.
- `npx ng test --watch=false --browsers=ChromeHeadless` completa en verde.
- `pytest` **no se ejecuta**.

**Hecho cuando:** la lista muestra el esqueleto de ocho columnas, el aviso de éxito convive con su
propia región y las pruebas de carga y aviso están en verde.

**Evidencia:** DOM de la lista y del aviso, y salida de los `ng test`.

---

### T20 — Índices, suite, tipos, build y contrato intacto

**ACs:** AC-33, AC-34, AC-35, AC-36, AC-39 (índices).
**Depende de:** T15–T19.
**Estimación:** 0,5 jornada.

**Objetivo:** corregir los índices de pruebas, ejecutar la suite completa, `tsc` y el build, y
confirmar que no hay cambios fuera de `frontend/`.

**Archivos:**
- `frontend/src/testing/funcional/README.md`.
- `frontend/src/testing/README.md`.
- Revisión de `frontend/src/app/**/*.spec.ts`.

**Pasos:**

- [x] Contar los specs reales: **53 → 54** con `esqueleto.component.spec.ts`.
- [x] Actualizar `funcional/README.md` a **54** archivos y añadir las cuatro filas:
      `icono.tipos.spec.ts` en Unitarios; `icono.component.spec.ts`,
      `marca.component.spec.ts` y `esqueleto.component.spec.ts` en Sistema/E2E.
- [x] Actualizar `src/testing/README.md` de **42** a **54**.
- [x] Ejecutar `npx ng test --watch=false --browsers=ChromeHeadless` y registrar el conteo final
      (línea base 906; el índice aún declara 864).
- [x] Ejecutar `npx tsc -p tsconfig.spec.json --noEmit`.
- [x] Ejecutar `npx ng build`, leer `Initial Total` (< 400 kB) y registrar el hash.
- [x] `git diff --stat`: solo `frontend/` y documentos; `backend/`, `database/`, `package.json` y
      `package-lock.json` sin cambios.
- [x] Confirmar `/openapi.json` con **79** operaciones.

**Pruebas:**

- Suite completa en verde; `tsc` en verde; build limpio.
- Casos de refresco silencioso de dashboard, tickets y detalle en verde (AC-33).
- `pytest` **no se ejecuta**.

**Hecho cuando:** ambos índices dicen 54, la suite y `tsc` están en verde, el build queda por debajo
de 400 kB y no hay cambios de contrato.

**Evidencia:** conteo de specs, diff de los índices, salida de `ng test`/`tsc`/`ng build`, tabla de
bundles e `git diff --stat`.

---

### T21 — Cierre 4200/8080, memoria y roadmap

**ACs:** AC-37, AC-38, AC-39 (cierre).
**Depende de:** T20.
**Estimación:** 0,5 jornada.

**Objetivo:** recorrer la enmienda en los dos puertos, registrar la evidencia y cerrar la
documentación sin alterar el orden de 015/016/030.

**Archivos:**
- `docs/spec/features/029-marca-e-iconografia/spec.md` (marcas de AC-22…AC-39 y evidencia).
- `docs/spec/features/029-marca-e-iconografia/tasks.md`.
- `docs/spec/roadmap.md`.
- `MEMORY.md`.

**Pasos:**

- [x] Recorrido en **4200** con la matriz de §13.9.4: dashboard, inventario, tickets y detalle con
      Administrador, Bodeguero y Solicitante; `/compras` solo con Administrador; el Superadmin no
      recorre ninguna. A 1366, 1024 y 320 px, con Slow 3G y `prefers-reduced-motion: reduce`; sin
      foco dentro del esqueleto y consola limpia. **Confirmado por el usuario (02/Dic/2026):** cinco
      esqueletos capturados, 0 enfocables y `animationName: none` con movimiento reducido.
- [x] Reconstruir **8080**: `docker compose -f docker-compose.yml build frontend` y
      `up -d --force-recreate frontend`; confirmar el hash del bundle y el ID de la imagen; humo
      autenticado. **Confirmado (02/Dic/2026):** imagen `144e591a3727`, bundle
      `main-CZNKOMAE.js`; humo como Administrador con las cinco vistas mostrando su esqueleto
      (dashboard con dos bloques, inventario, tickets, detalle y compras).
- [x] Marcar en `spec.md` AC-22…AC-39 con su evidencia (spec, comando o recorrido); no cambiar el
      texto ni la numeración. AC-37/AC-38 cerrados con el recorrido del usuario.
- [x] Marcar en `tasks.md` las casillas de T14–T21. T14–T20 ya estaban marcadas; T21 se cierra con
      este recorrido.
- [x] Actualizar `MEMORY.md` (estado, conteo de suite, build y hallazgos) y la fila de la 029 en
      `roadmap.md`; no cambiar el orden de 015/016/030.
- [x] Hacer el grep de coherencia en `AGENTS.md`, `MEMORY.md` y `.agents/skills/`; no debe quedar
      ninguna referencia a una feature de esqueletos separada.
- [x] Confirmar que `pytest` **no** se ejecutó.

**Pruebas:**

- Recorrido 4200 y humo 8080.
- `npx ng test --watch=false --browsers=ChromeHeadless` en verde.
- `pytest` **no se ejecuta**.

**Hecho cuando:** la enmienda se ve en 4200 y 8080, los AC-22…AC-39 tienen evidencia, las casillas
T14–T21 están marcadas y `MEMORY.md`/`roadmap.md` quedan sincronizados.

**Evidencia:** conteo final de `ng test`, hash del build, ID de imagen del 8080, confirmación del
recorrido y diff de los documentos.

---

## Dependencias de la enmienda

```text
T14 ─→ T15, T16, T17, T18, T19 ─→ T20 ─→ T21
```

- T14 es la base; T15–T19 son independientes entre sí.
- T20 no se adelanta: mide el conjunto y corrige los índices.
- T21 cierra; no se ejecuta antes de T20.
- `pytest` no aplica en ninguna tarea.
