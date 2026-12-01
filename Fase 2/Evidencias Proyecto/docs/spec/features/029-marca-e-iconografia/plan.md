# Plan técnico — Feature 029: Marca e iconografía de CompuStock ERP

**Feature:** `029-marca-e-iconografia/`
**Spec:** [spec.md](spec.md) — **aprobada (30/Nov/2026); enmiendas `@ng-icons` y de cierre (30/Nov/2026)**
**Plan:** aprobado (30/Nov/2026); enmienda de cierre (30/Nov/2026)
**Tareas:** [tasks.md](tasks.md)
**Hito:** 2 — 11/Dic/2026
**Regla:** este plan implementa la spec aprobada; no la reescribe. Cualquier cambio de alcance
vuelve a la spec y requiere aprobación. No se toca backend, base de datos, API ni permisos.

> **`pytest` no aplica.** La 029 es una feature **solo de frontend**. No hay cambios en
> `backend/` ni en `database/`; la verificación es `ng test`, `npx tsc` para la sonda de tipos,
> `ng build` y el recorrido en 4200/8080. El implementador **no** debe ejecutar la suite de
> backend.

> **Enmienda de librería (30/Nov/2026).** La elección inicial `@lucide/angular@1.84.0` quedó
> bloqueada por el bug `tmp_4_0` del compilador de Angular 18.2.14 (`??` dentro de `track`). El
> usuario aprobó `@ng-icons/core@31.4.0` + `@ng-icons/lucide@31.4.0`; T1 se reabre y sus
> artefactos se adaptan. Solo se conserva como historial: ninguna tarea instala la librería
> anterior.

> **Enmienda de cierre (30/Nov/2026).** El árbol actual ya incluye el pulido posterior a T13
> (paleta `#1a5296`/`#f7faff`, `APARIENCIA_INICIO_SESION` en los logins y ajustes de la campana) y
> se **restaura el favicon con fondo blanco redondeado** (`rect rx=14`). La revalidación se hace
> sobre ese árbol; `main-MHRH5WL5.js` (34.615 B; Initial ≈390,6 kB) es el build de referencia y
> `frontend/dist` no es fuente de verdad.

## 0. Resumen ejecutivo

La 029 sustituye los emojis y glifos tipográficos usados como icono por **`@ng-icons`**, y lleva la
marca oficial a la pestaña, los dos logins y el sidebar. El diseño se apoya en **dos catálogos**
(`iconos.ts` y `marca.ts`) y **dos wrappers** (`app-icono` y `app-marca`), de modo que las vistas
solo consuman claves semánticas y variantes tipadas. El shell pierde la píldora «SaaS Multi-tenant
Activo», gana el rol como tercera línea del bloque de identidad y `AppComponent.titulo` pasa a
«CompuStock ERP» (único cambio de TypeScript fuera de las vistas de iconos).

No hay DDL, API, permisos ni dependencias de backend. Las dependencias nuevas son
**`@ng-icons/core@31.4.0`** (MIT) y **`@ng-icons/lucide@31.4.0`** (ISC), fijadas porque la versión
36 exige Angular ≥22. La feature se implementa en **13 tareas** (T1–T13) con dos cortes verticales
tempranos: `app-icono` + shell y `app-marca` + sidebar; T1 retira la librería anterior y adapta los
artefactos existentes. El pulido post-T13 (paleta `#1a5296`/`#f7faff`, apariencia de Clerk y
campana) ya está en el árbol: T2/T5 lo verifican/ajustan y T13 re-mide suite, `tsc` y build.

## 1. Estado verificado y alcance técnico

### 1.1 Lo que existe hoy (leído en el repositorio)

| Hecho | Evidencia |
|---|---|
| El shell pinta emojis en marca, navegación, toggle y salir | `app.component.html` líneas 8-31, 37-167, 187-197 |
| La cabecera muestra la píldora SaaS y «Rol: …» | `app.component.html` líneas 205-212 |
| El bloque de identidad solo tiene nombre y correo | `app.component.html` líneas 178-185 |
| `AppComponent.titulo` vale `'CompuStock'` y la prueba lo afirma | `app.component.ts:110`; `app.component.spec.ts:187-190` |
| Los logins usan un cuadrado azul con `📦` y un `h1` visible | `login.component.html:3-11`; `control-login.component.html:3-13` |
| `index.html` declara `lang="en"`, `FrontendApp` y un favicon por defecto | `src/index.html` |
| El favicon actual vive en `public/favicon.ico` y se copia por `assets`; el SVG del árbol llegó a ser transparente y T2 lo restaura con fondo blanco | `angular.json:28-33`; `frontend/public/favicon.*`; contexto de cierre |
| El tablero tiene los emojis en `PRESENTACION_ACCION` y en la plantilla | `tickets.component.ts:143-168`; `tickets.component.html:375,404` |
| La campana tiene un mapa de 9 glifos y un fallback | `campana-notificaciones.component.ts:18-28,311-313` |
| La suite de frontend parte de **864 SUCCESS**; el bundle, de **372,32 kB** | `MEMORY.md` (30/Nov/2026) |
| T1 quedó bloqueada por el bug `tmp_4_0` de la librería anterior: **7 specs de render rojos** y suite **867/874**; catálogo, wrapper y sonda existen y `tsc` está verde | contexto de la enmienda (30/Nov/2026) |
| El árbol actual incluye el pulido post-T13 (paleta, Clerk, campana) y el build `main-MHRH5WL5.js` (34.615 B; Initial ≈390,6 kB) | contexto de la enmienda de cierre (30/Nov/2026) |
| El presupuesto de Angular avisa a 500 kB y falla a 1 MB | `angular.json:41-51`; el umbral de 400 kB es de la spec (AC-18) |
| `producto-detalle.component.spec.ts` busca el enlace por texto | `producto-detalle.component.spec.ts:157-163` |
| `login.component.spec.ts` afirma que el `h1` contiene «CompuStock» | `login.component.spec.ts:102-109` |
| `ticket-detalle.component.spec.ts` no afirma `&times;` ni `&larr;` | revisión del spec completo |
| `tickets.component.spec.ts` tiene 6 líneas de emoji | líneas 2755, 2764, 2774, 2788, 2830 y 2883 |
| `campana-notificaciones.component.spec.ts` afirma `🆕` y `🤝` | líneas 326 y 331 |

> **Matiz de líneas 220 y 606.** El `&times;` de `tickets.component.html:220` y el de
> `ticket-detalle.component.html:606` pertenecen a botones «Quitar ítem»
> (`aria-label="Quitar ítem"`), no al cierre de un modal. La spec los incluye en la migración y el
> mapa cerrado no tiene una clave «quitar»: se pintan con `cerrar` (20) y **conservan su
> `aria-label`**. El `&times;` de las líneas 45 y 514 sí cierra el modal (`aria-label="Cerrar"`).

### 1.2 Frontera

- **Dentro:** `frontend/package.json`, `frontend/package-lock.json`, `frontend/src/**`,
  `frontend/public/**` y la documentación de cierre (`docs/spec/stack.md`, `AGENTS.md` §6,
  `MEMORY.md`, `roadmap.md`).
- **Fuera:** `backend/`, `database/`, API, matriz, permisos, autenticación, rutas, guards,
  navegación, `title` de ruta y layout general. El único ajuste de layout es el **padding del
  encabezado del sidebar** para que badge y botón quepan en `w-20` (spec §3.1/§3.2/§8).

### 1.3 Cortes verticales

1. **Icono + shell:** T1 crea/adapta el catálogo y el wrapper; T3 los usa en la marca y la navegación
   del sidebar. Con eso se valida el eslabón más riesgoso (paquetes, tree-shaking, `NgIcon`/
   `provideIcons`, `aria-hidden`, `data-icono`) antes de tocar las vistas.
2. **Marca + assets:** T2 crea `app-marca`, copia los SVG y genera los favicons; el sidebar (T3) y
   los logins (T5) la consumen.
3. **Resto de superficies:** T6–T10 migran dashboard, acceso denegado, tablero, detalle, producto y
   campana. T11 audita el conjunto y mide el bundle. T12 documenta y T13 cierra.

## 2. Arquitectura de la solución

### 2.1 Componentes y responsabilidades

```text
frontend/src/app/shared/config/iconos.ts          (único importador de @ng-icons)
  ├─ importa NgIcon + provideIcons + type IconDefinition de @ng-icons/core
  ├─ importa lucide* de @ng-icons/lucide
  ├─ ICONOS: 33 claves semánticas → definición de icono
  ├─ NombreIcono = keyof typeof ICONOS
  └─ reexporta NgIcon y provideIcons

frontend/src/app/shared/components/icono/icono.component.ts
  └─ <app-icono [nombre] [tamano] [grosor]>
       ├─ imports: [NgIcon]
       ├─ providers: [provideIcons(ICONOS)]
       └─ <ng-icon [name]="nombre()" [size]="tamano() + 'px'" [strokeWidth]="grosor()" aria-hidden="true">

frontend/src/app/shared/config/marca.ts           (única fuente de rutas de marca)
  ├─ MARCAS: isotipo | logotipo-negativo | logo-completo | logo-completo-azul
  └─ VarianteMarca = keyof typeof MARCAS

frontend/src/app/shared/components/marca/marca.component.ts
  └─ <app-marca [variante] [alt]> → <img [src]="MARCAS[variante()]" [alt]="alt()">

Consumidores
  ├─ AppComponent          marca del sidebar, navegación, toggle, salir, cabecera/rol
  ├─ LoginComponent        logo-completo + h1 sr-only
  ├─ ControlLoginComponent logo-completo-azul + h1 «Portal de control»
  ├─ DashboardComponent    KPI 28 y actividad 16
  ├─ TicketsComponent      acciones de tarjeta 16, cerrar 20
  ├─ TicketDetalleComponent exito/entregado 16, volver 16, cerrar 20
  ├─ ProductoDetalleComponent volver 16
  ├─ AccesoDenegadoComponent candado 28, volver 16
  └─ CampanaNotificacionesComponent campana 20, cerrar 16, tipos 16
```

### 2.2 Decisiones técnicas

| ID | Decisión | Por qué / alternativa descartada |
|---|---|---|
| **TD-1** | Instalar **`@ng-icons/core@31.4.0`** (MIT) y **`@ng-icons/lucide@31.4.0`** (ISC) exactas (`--save-exact`), retirando la librería anterior; sin `lucide-angular` ni Material. | `NgIcon` es standalone desde 18.0.0, el peer es Angular ≥18, el tree-shaking es por definición y la v31 pone `aria-hidden` por defecto. La versión 36 exige Angular ≥22, así que se fija 31.4.0. Alternativa descartada: `lucide-angular` v0, parchear la librería anterior, subir Angular o copiar SVG a mano. Si la API real difiere de la spec, se detiene y se consulta. |
| **TD-2** | **Un solo catálogo** `iconos.ts` con mapa `clave semántica → definición de icono`, `as const satisfies Record<string, IconDefinition>`, `NombreIcono` derivado y reexportación de `NgIcon`/`provideIcons`. | El compilador verifica las claves y `@ng-icons` queda detrás de una única frontera. Alternativa descartada: registro global con strings en el bootstrap, que descubre el error en runtime; el registro de la feature (`provideIcons(ICONOS)`) vive en los `providers` del wrapper. |
| **TD-3** | **`app-icono` tipado**: `nombre: NombreIcono` obligatorio, `tamano` 20, `grosor` 2, host `inline-flex shrink-0`, `data-icono`, `NgIcon` en `imports`, `provideIcons(ICONOS)` local y `aria-hidden` en host e icono. | Las vistas no conocen `@ng-icons`, no eligen tamaños por vista y no repiten accesibilidad. El `data-icono` permite afirmar la clave sin atar la suite al dibujo del SVG. Alternativa descartada: `<ng-icon>` directo en cada plantilla, con `name` string y tamaños dispersos. |
| **TD-4** | **`app-marca` con `variante: VarianteMarca` y `alt: string` obligatorios**, `img` con `h-full w-auto max-w-full object-contain`, host `data-variante` y tamaño por clases del host. | Centraliza rutas y tratamiento del `img`; el host como caja permite badge, wordmark y login sin variantes de código. Alternativa descartada: `<img src="...">` por vista. |
| **TD-5** | **Assets en `public/marca/`** con nombres estables y favicons en `public/` (raíz servida). `favicon.ico` actual se sobrescribe. | `public/` se copia a la raíz del build; las rutas `marca/...`, `favicon.svg` y `favicon.ico` son estables y cacheables. Alternativa descartada: importar SVG por el bundler (hash y favicon incómodo). |
| **TD-6** | **Sidebar:** badge blanco `h-9 w-9` con `isotipo`; wordmark `logotipo-negativo` `h-6` al expandir; encabezado `px-3` expandido / `px-1` colapsado, `gap-2`, brand `min-w-0 overflow-hidden` y toggle `shrink-0`. | A `w-20` (80 px), con `px-1` quedan 72 px: badge 36 + gap 8 + botón 24 = 68, con 4 px de holgura. A `w-64`, con `px-3` quedan 232 px: 36 + 8 + wordmark ~145 + 8 + 24 = 221, con 11 px. Alternativa descartada: ocultar el toggle o reducir el badge (incumple AC-1). |
| **TD-7** | **Un solo nombre accesible de marca:** expandido, wordmark `[alt]="titulo"` e isotipo `alt=""`; colapsado, isotipo `[alt]="titulo"`. | Evita anunciar dos veces «CompuStock ERP» y mantiene el nombre en el estado colapsado. Alternativa descartada: `alt` en ambas imágenes. |
| **TD-8** | **Shell limpio:** se eliminan los `<span>` de la píldora y del rol; el rol pasa a tercera línea del bloque `[data-testid="identidad-sidebar"]`; badges y campana conservan su orden. | La píldora es un texto estático y el rol pertenece a la identidad personal. Alternativa descartada: rol como badge (compite con institución/sede/departamento). |
| **TD-9** | **`AppComponent.titulo = 'CompuStock ERP'`** y se usa como `alt` de la marca; es el único cambio de TS del shell. | El nombre accesible sale de una sola fuente y la prueba existente se actualiza en la misma tarea. Alternativa descartada: literales `'CompuStock ERP'` repetidos en plantillas. |
| **TD-10** | **Mapas de presentación tipados:** `PRESENTACION_ACCION.icono: NombreIcono` en el tablero y `ICONOS_POR_TIPO: Record<string, NombreIcono>` en la campana; el template pinta `<app-icono>` y ya no interpola el glifo. | Mantiene una sola fuente de claves y conserva las pruebas de presentación. Alternativa descartada: seguir usando `string` y convertir en la plantilla (pierde el tipo cerrado). |
| **TD-11** | **Glifos `&times;`/`&larr;` como iconos:** `cerrar` (20) y `volver` (16); se elimina el `text-xl` del botón. Los `aria-label` existentes no cambian y el `&rarr;` de «de → a» se queda como texto. | Cierra el último resto de iconografía tipográfica sin tocar la semántica de los controles. Alternativa descartada: dejar `&times;` en botones secundarios (rompe AC-13). |
| **TD-12** | **Pruebas por clave:** se afirma `data-icono`/`data-variante`, `aria-hidden`, clases del host y alt; nunca el path interno del SVG. | Si cambia la librería o el glifo, la prueba sigue midiendo el contrato. Alternativa descartada: snapshots de SVG. |
| **TD-13** | **La convención se documenta** en `stack.md` (nueva §1.5) y `AGENTS.md` §6; `MEMORY.md` y `roadmap.md` solo al cierre. | Una skill o un agente que no la conozca volverá a importar `@ng-icons` o a pegar un `<img>`. Alternativa descartada: dejarlo solo en la spec. |

## 3. Contratos

### 3.1 `frontend/src/app/shared/config/iconos.ts`

El mapa es **cerrado** y cubre exactamente las 33 claves de la spec §6.5. `@ng-icons/lucide`
exporta las definiciones como `lucide<Name>`; los nombres exactos y el alias real de
`IconDefinition` se confirman en T1 contra el paquete instalado.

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

Reglas:

1. Es el **único archivo** que importa `@ng-icons/core` y `@ng-icons/lucide`.
2. Dos claves pueden compartir definición (`retirar`/`retirado` → `lucidePackage`;
   `confirmar`/`exito`/`aprobado` → `lucideCircleCheck`), pero no se colapsan si el significado
   difiere.
3. No se importa el barril completo ni definiciones sueltas en las features.
4. Si un export no existe con ese nombre en 31.4.0, se detiene la implementación y se consulta; no
   se cambia de librería ni se inventan alias.

### 3.2 `frontend/src/app/shared/components/icono/icono.component.ts`

```ts
import {
  ChangeDetectionStrategy,
  Component,
  input,
} from '@angular/core';

import {
  ICONOS,
  NgIcon,
  NombreIcono,
  provideIcons,
} from '../../config/iconos';

@Component({
  selector: 'app-icono',
  standalone: true,
  imports: [NgIcon],
  providers: [provideIcons(ICONOS)],
  template: `<ng-icon
    [name]="nombre()"
    [size]="tamano() + 'px'"
    [strokeWidth]="grosor()"
    aria-hidden="true"
  />`,
  changeDetection: ChangeDetectionStrategy.OnPush,
  host: {
    class: 'inline-flex shrink-0',
    '[attr.data-icono]': 'nombre()',
    'aria-hidden': 'true',
  },
})
export class IconoComponent {
  readonly nombre = input.required<NombreIcono>();
  readonly tamano = input(20);
  readonly grosor = input(2);
}
```

- `NgIcon` es standalone desde Angular 18.0.0 y se declara en `imports`; `provideIcons(ICONOS)`
  vive en los `providers` del wrapper (registro local, no global).
- `<ng-icon>` recibe `name` (`IconType`), `size` (string, `'20px'`/`'28px'`) y `strokeWidth`
  (string | number). El wrapper convierte `tamano` a `'<n>px'` y fija los defaults 20/2.
- `aria-hidden="true"` va en el host y en el `<ng-icon>`: el icono es decorativo (spec D-10); la
  librería v31 ya lo pone por defecto.
- No conoce marca, rutas de assets ni `HttpClient`.

**Sonda de tipos (AC-9).** Se crea `frontend/src/testing/tipos/icono-nombre.negativo.ts` con una
asignación inválida protegida por `// @ts-expect-error`, y `icono.tipos.spec.ts` la importa para
forzar su compilación. Si `NombreIcono` se relaja a `string`, el `@ts-expect-error` queda sin usar
y `ng test`/`tsc` falla con TS2578. No queda código inválido en la suite.

### 3.3 `frontend/src/app/shared/config/marca.ts`

```ts
export const MARCAS = {
  isotipo: 'marca/isotipo.svg',
  'logotipo-negativo': 'marca/logotipo-negativo.svg',
  'logo-completo': 'marca/logo-completo.svg',
  'logo-completo-azul': 'marca/logo-completo-azul.svg',
} as const;

export type VarianteMarca = keyof typeof MARCAS;
```

Las rutas son relativas a la raíz servida (`marca/...`), nunca a `public/`.

### 3.4 `frontend/src/app/shared/components/marca/marca.component.ts`

```ts
import { ChangeDetectionStrategy, Component, input } from '@angular/core';

import { MARCAS, VarianteMarca } from '../../config/marca';

@Component({
  selector: 'app-marca',
  standalone: true,
  template: `<img
    class="h-full w-auto max-w-full object-contain"
    [src]="marcas[variante()]"
    [alt]="alt()"
  />`,
  changeDetection: ChangeDetectionStrategy.OnPush,
  host: {
    class: 'inline-flex shrink-0',
    '[attr.data-variante]': 'variante()',
  },
})
export class MarcaComponent {
  readonly variante = input.required<VarianteMarca>();
  readonly alt = input.required<string>();
  readonly marcas = MARCAS;
}
```

- El host no define fondos, bordes ni sombras; el badge blanco es de la vista.
- `alt=""` es válido y obligatorio cuando la marca es decorativa.
- El tamaño se controla con `class="h-9"`, `class="h-6"` o `class="h-28"` en el host.

### 3.5 Reglas de consumo

1. Las features importan `IconoComponent`/`MarcaComponent` y usan `<app-icono>`/`<app-marca>`.
2. Ninguna feature importa `@ng-icons`, escribe `public/marca` ni usa `<img>` de marca.
3. Un icono nuevo se agrega primero a `ICONOS` (y a la tabla de la spec) y después se consume.
4. Los iconos son decorativos: el nombre accesible vive en el texto o en el `aria-label` del control.

## 4. Assets y favicon (pipeline reproducible)

### 4.1 Copia de los cuatro SVG

```powershell
New-Item -ItemType Directory -Force frontend/public/marca | Out-Null

Copy-Item 'docs/imagenes/logos variantes normal/compustock_erp_icono.svg' `
  'frontend/public/marca/isotipo.svg'
Copy-Item 'docs/imagenes/logos variantes negativo/compustock_erp_nombre_negativo.svg' `
  'frontend/public/marca/logotipo-negativo.svg'
Copy-Item 'docs/imagenes/logos variantes normal/compustock_erp_logo_completo_svg.svg' `
  'frontend/public/marca/logo-completo.svg'
Copy-Item 'docs/imagenes/logos variantes azul/compustock_erp_logo_completo_azul.svg' `
  'frontend/public/marca/logo-completo-azul.svg'
```

Los originales de `docs/imagenes/` no se editan. No se copian las variantes blanca ni negra del
logo completo.

### 4.2 `frontend/public/favicon.svg`

Isotipo embebido como `data:` URI sobre **fondo blanco redondeado** (`rect` de 64×64 con `rx=14`;
isotipo 56×56, margen 4 px), restaurado en la enmienda de cierre, y sin referencias externas:

```powershell
$bytes = [IO.File]::ReadAllBytes('frontend/public/marca/isotipo.svg')
$b64 = [Convert]::ToBase64String($bytes)
$favicon = @"
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" role="img" aria-label="CompuStock ERP">
  <rect width="64" height="64" rx="14" fill="#ffffff"/>
  <image x="4" y="4" width="56" height="56" href="data:image/svg+xml;base64,$b64"/>
</svg>
"@
[IO.File]::WriteAllText(
  (Join-Path (Get-Location) 'frontend/public/favicon.svg'),
  $favicon,
  [Text.UTF8Encoding]::new($false)
)
```

### 4.3 `frontend/public/favicon.ico` (16/32/48)

Se rasteriza el SVG con Edge headless y se empaqueta con Pillow (ya asumido por la spec §10; no se
instala nada). El PNG se captura con fondo blanco, igual que el SVG:

```powershell
$tmp = Join-Path $env:TEMP 'compustock-favicon-029'
New-Item -ItemType Directory -Force $tmp | Out-Null

$html = Join-Path $tmp 'favicon.html'
$svgUrl = 'file:///' + ((Resolve-Path 'frontend/public/favicon.svg').Path -replace '\\','/')
@"
<!doctype html><html><body style="margin:0;background:#ffffff">
  <img src="$svgUrl" width="512" height="512" style="display:block">
</body></html>
"@ | Set-Content -Path $html -Encoding UTF8

$edge = 'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe'
$png = Join-Path $tmp 'favicon-512.png'
& $edge --headless=new --disable-gpu --hide-scrollbars --allow-file-access-from-files `
  --virtual-time-budget=2000 --window-size=512,512 `
  --screenshot="$png" ('file:///' + ($html -replace '\\','/'))

python -c "from PIL import Image; from pathlib import Path; src=Path(r'$png'); out=Path(r'frontend/public/favicon.ico'); Image.open(src).convert('RGBA').save(out, format='ICO', sizes=[(16,16),(32,32),(48,48)])"
```

Verificación: tamaño con
`python -c "from PIL import Image; print(Image.open('frontend/public/favicon.ico').size)"` y, en las
tres tramas, esquinas con fondo blanco opaco (no alfa 0); apertura de la pestaña en Edge con tema
claro y oscuro. Si Pillow no está disponible, se detiene y se consulta; no se agrega una
dependencia al proyecto.

> **Favicon restaurado (30/Nov/2026):** el árbol llegó a tener un favicon transparente; la
> enmienda de cierre restaura el fondo blanco redondeado de AC-4/D-5. Tamaños de referencia:
> `favicon.svg` **3.686 B** y `favicon.ico` **5.077 B** (o equivalente con el mismo fondo).

### 4.4 `frontend/src/index.html`

```html
<!doctype html>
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

No se tocan los `title` de las rutas de Angular.

## 5. Cambios por archivo

> **Pulido post-T13 ya en el árbol (30/Nov/2026).** La paleta `#1a5296`/`#f7faff`, la apariencia de
> Clerk y los ajustes de la campana ya están aplicados en el working tree. Esta feature los
> **verifica y ajusta**, no los crea desde cero; el favicon se **restaura** con fondo blanco. T2,
> T5, T11 y T13 son las tareas que los revalidan.

### 5.1 Bloque A — Marca

| Archivo | Acción | Responsabilidad |
|---|---|---|
| `frontend/public/marca/isotipo.svg` | **Crear** | Copia del isotipo a color (badge y favicon). |
| `frontend/public/marca/logotipo-negativo.svg` | **Crear** | Wordmark para fondo oscuro del sidebar. |
| `frontend/public/marca/logo-completo.svg` | **Crear** | Lockup del login institucional. |
| `frontend/public/marca/logo-completo-azul.svg` | **Crear** | Lockup del login de control. |
| `frontend/public/favicon.svg` | **Crear/restaurar** | Isotipo embebido sobre fondo blanco redondeado (`rect rx=14`), 56×56 con margen 4 px. |
| `frontend/public/favicon.ico` | **Editar/restaurar** | 16/32/48 generado desde el SVG con el mismo fondo blanco; reemplaza el favicon por defecto. |
| `frontend/src/index.html` | Editar | `lang="es"`, título, `theme-color` y los dos favicons. |
| `frontend/src/app/shared/config/marca.ts` | **Crear** | `MARCAS` y `VarianteMarca`. |
| `frontend/src/app/shared/components/marca/marca.component.ts` | **Crear** | Wrapper `app-marca`. |
| `frontend/src/app/shared/components/marca/marca.component.spec.ts` | **Crear** | Variante, `src`, `alt`, clases, host y `data-variante`. |
| `frontend/src/app/app.component.ts` | Editar | `titulo = 'CompuStock ERP'`; importa los dos wrappers. |
| `frontend/src/app/app.component.html` | Editar | Badge + wordmark del sidebar (resto del shell en el bloque C). |
| `frontend/src/app/features/auth/login.component.html` / `.ts` | Editar/verificar | `logo-completo` `h-28` centrado, `h1` sr-only, import de `app-marca` y `APARIENCIA_INICIO_SESION`. |
| `frontend/src/app/features/control/control-login.component.html` / `.ts` | Editar/verificar | `logo-completo-azul` `h-28`, `h1` «Portal de control», import de `app-marca` y `APARIENCIA_INICIO_SESION`. |
| `frontend/src/app/core/services/auth.service.ts` | **Ya modificado** | Exporta `APARIENCIA_INICIO_SESION` (`colorPrimary: '#1a5296'`, `rootBox/cardBox: 'w-full'`). |
| `frontend/src/app/app.component.spec.ts` | Editar | `titulo`, marca del sidebar, `alt` por estado. |
| `frontend/src/app/features/auth/login.component.spec.ts` | Editar | Afirma `app-marca[data-variante="logo-completo"]`, el `h1` y la apariencia de Clerk. |
| `frontend/src/app/features/control/control-login.component.spec.ts` | Editar | Afirma `logo-completo-azul`, el `h1` y la apariencia de Clerk. |

### 5.2 Bloque B — Iconografía

| Archivo | Acción | Responsabilidad |
|---|---|---|
| `frontend/package.json`, `frontend/package-lock.json` | Editar | `"@ng-icons/core": "31.4.0"` y `"@ng-icons/lucide": "31.4.0"` exactas; retirar la librería anterior. |
| `frontend/src/app/shared/config/iconos.ts` | **Crear/adaptar** | `ICONOS`, `NombreIcono`, `NgIcon`/`provideIcons`/`IconDefinition` y reexport de `NgIcon`/`provideIcons`. |
| `frontend/src/app/shared/components/icono/icono.component.ts` | **Crear/adaptar** | Wrapper `app-icono` con `NgIcon`/`provideIcons`. |
| `frontend/src/app/shared/components/icono/icono.component.spec.ts` | **Crear/adaptar** | `ng-icon`, clave, `size`/`strokeWidth`, `aria-hidden`, host y `data-icono`. |
| `frontend/src/app/shared/components/icono/icono.tipos.spec.ts` | **Conservar** | Sonda de compilación de `NombreIcono`. |
| `frontend/src/testing/tipos/icono-nombre.negativo.ts` | **Conservar** | Fixture con `// @ts-expect-error`. |
| `frontend/src/app/features/dashboard/dashboard.component.{ts,html}` | Editar | KPI 28 y actividad 16. |
| `frontend/src/app/features/dashboard/dashboard.component.spec.ts` | Editar | Afirma al menos un `data-icono`. |
| `frontend/src/app/features/acceso-denegado/acceso-denegado.component.{ts,html}` | Editar | `candado` 28 y `volver` 16. |
| `frontend/src/app/features/acceso-denegado/acceso-denegado.component.spec.ts` | Editar | Afirma `data-icono="candado"`. |
| `frontend/src/app/features/tickets/tickets.component.{ts,html}` | Editar | Mapa de acción tipado, insignias 16 y `cerrar` 20. |
| `frontend/src/app/features/tickets/tickets.component.spec.ts` | Editar | 6 aserciones de emoji → `data-icono`. |
| `frontend/src/app/features/tickets/ticket-detalle.component.{ts,html}` | Editar | `exito`, `entregado`, `volver`, `cerrar`. |
| `frontend/src/app/features/tickets/ticket-detalle.component.spec.ts` | Editar | Opcional: `data-icono` de `exito`/`entregado`. |
| `frontend/src/app/features/inventario/producto-detalle.component.{ts,html}` | Editar | `volver` 16. |
| `frontend/src/app/features/inventario/producto-detalle.component.spec.ts` | Revisar | El enlace se busca por texto; opcional `data-icono="volver"`. |
| `frontend/src/app/shared/components/campana-notificaciones/campana-notificaciones.component.{ts,html}` | Editar/verificar | Mapa de tipos a `NombreIcono`, campana 20, cerrar 16, tipos 16; `NgClass` y tokens de marca en pestañas (pulido post-T13). |
| `frontend/src/app/shared/components/campana-notificaciones/campana-notificaciones.component.spec.ts` | Editar | `🆕`/`🤝` → `data-icono="nuevo"`/`"confirmado"`. |
| `frontend/src/app/app.component.html` | Editar | Navegación 20, toggle, salir. |
| `frontend/src/app/app.component.spec.ts` | Editar | Afirma `data-icono` de navegación y toggle. |

### 5.3 Bloque C — Shell

| Archivo | Acción | Responsabilidad |
|---|---|---|
| `frontend/src/app/app.component.html` | Editar | Encabezado del sidebar (`px-3`/`px-1`, gap, badge, wordmark, toggle), navegación 20, identidad con rol, cabecera sin píldora ni rol; paleta `#1a5296`/`#f7faff` en el shell. |
| `frontend/src/app/app.component.spec.ts` | Editar | Marca, `alt` por estado, ausencia de píldora, rol en el sidebar y no en la cabecera, orden del bloque, campana último hijo. |
| `frontend/src/app/features/{dashboard,inventario,tickets,compras,administracion,control}/**/*.html` | **Ya modificado** | Paleta `#1a5296` (primario) y `#f7faff` (superficie) en botones, pestañas, focus rings y tintes; sin cambios de estructura ni navegación. |

### 5.4 Documentación

| Archivo | Acción |
|---|---|
| `docs/spec/stack.md` | **Crear §1.5** «Marca e iconografía (Feature 029)» con catálogos, wrappers, assets, alt, escala, paleta `#1a5296`/`#f7faff`, `APARIENCIA_INICIO_SESION` y regla de consumo. |
| `AGENTS.md` §6 | Añadir la convención «iconos y marca solo vía catálogo + wrapper». |
| `docs/spec/features/029-marca-e-iconografia/spec.md` | Al cierre: marcar AC-1…AC-21 y anotar su evidencia. |
| `docs/spec/roadmap.md` | Al cierre: fila de la 029 (no antes). |
| `MEMORY.md` | Al cierre: estado, decisiones y comandos. |

## 6. Cambios por superficie

| Superficie | Archivo | Cambio | Tarea |
|---|---|---|---|
| Marca del sidebar | `app.component.html` | Badge blanco `h-9` con `isotipo`; wordmark `logotipo-negativo` `h-6` al expandir; `alt` por estado. | T3 |
| Navegación | `app.component.html` | `menu`, `panel`, `inventario`, `compras`, `ordenes`, `recepcion`, `pedidos`, `administracion`, `instituciones`, `salir` a 20. | T3 |
| Toggle | `app.component.html` | `☰` → `app-icono nombre="menu"`; se conserva el `aria-label`. | T3 |
| Cabecera | `app.component.html` | Se eliminan píldora y «Rol: …»; badges y campana intactos. | T4 |
| Identidad | `app.component.html` | Rol como tercera línea, `data-testid="identidad-sidebar"`. | T4 |
| Login institucional | `login.component.html` | `logo-completo` `h-28` centrado; `h1` sr-only; `alt=""`; Clerk con `APARIENCIA_INICIO_SESION`. | T5 |
| Login de control | `control-login.component.html` | `logo-completo-azul` `h-28`; `alt="CompuStock ERP"`; `h1` visible; Clerk con `APARIENCIA_INICIO_SESION`. | T5 |
| Dashboard | `dashboard.component.html` | 4 KPI a `inventario`/`pedidos`/`departamentos`/`alerta` 28; actividad `entrada`/`salida` 16. | T6 |
| Acceso denegado | `acceso-denegado.component.html` | `candado` 28 y `volver` 16. | T6 |
| Tablero | `tickets.component.{ts,html}` | `PRESENTACION_ACCION` a claves; insignias 16; `&times;` 45/220 → `cerrar` 20. | T7 |
| Detalle del pedido | `ticket-detalle.component.html` | `✅`→`exito` 16; `📦`→`entregado` 16; `&larr;`→`volver` 16; `&times;` 514/606 → `cerrar` 20. | T8 |
| Detalle del producto | `producto-detalle.component.html` | `&larr;` → `volver` 16; texto «Volver al inventario» intacto. | T9 |
| Campana y panel | `campana-notificaciones.component.{ts,html}` | `🔔` 20; `✕` 16; 9 tipos a claves 16; fallback `campana`. | T10 |
| Pestaña | `index.html` + `public/` | Título, `lang`, `theme-color`, `favicon.svg`/`.ico` con fondo blanco redondeado. | T2 |
| Paleta y Clerk | Shell + dashboard, inventario, tickets, compras, administración y control | Primario `#1a5296`, superficie `#f7faff`, focus rings y tintes; `APARIENCIA_INICIO_SESION` en ambos logins. | T5, T6–T10 |

### 6.1 Shell: estructura propuesta

Encabezado del sidebar (T3). El botón conserva `aria-label="Mostrar u ocultar el menu lateral"` y
`[attr.aria-expanded]`:

```html
<div
  class="flex h-16 items-center justify-between gap-2 bg-slate-950"
  [class.px-3]="sidebarAbierto()"
  [class.px-1]="!sidebarAbierto()"
>
  <div class="flex min-w-0 items-center gap-2 overflow-hidden">
    <span class="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-white p-1 shadow">
      <app-marca
        variante="isotipo"
        class="h-full"
        [alt]="sidebarAbierto() ? '' : titulo"
      />
    </span>
    @if (sidebarAbierto()) {
      <app-marca variante="logotipo-negativo" class="h-6" [alt]="titulo" />
    }
  </div>
  <button
    type="button"
    (click)="alternarSidebar()"
    class="shrink-0 rounded p-0.5 text-slate-400 hover:text-white focus:outline-none"
    aria-label="Mostrar u ocultar el menu lateral"
    [attr.aria-expanded]="sidebarAbierto()"
  >
    <app-icono nombre="menu" />
  </button>
</div>
```

Bloque de identidad (T4), solo expandido:

```html
@if (sidebarAbierto()) {
  <div class="overflow-hidden" data-testid="identidad-sidebar">
    <p class="text-sm font-semibold text-white truncate">
      {{ nombreCompleto() ?? etiquetaIdentidad() }}
    </p>
    <p class="text-xs text-slate-400 truncate">{{ correoLocal() ?? '—' }}</p>
    <p class="text-xs text-slate-400 truncate">
      <span class="sr-only">Rol: </span><strong class="font-semibold">{{ rolLegible() ?? '—' }}</strong>
    </p>
  </div>
}
```

La cabecera conserva `header div.justify-end` con los tres badges y
`app-campana-notificaciones` como último hijo; solo se eliminan los dos `<span>` de la píldora y
del rol. El badge institucional usa `<span class="sr-only">Institución: </span>{{ contexto }}` sin
`aria-label` (el `aria-label` sobrescribiría el contenido): el lector anuncia «Institución: Los
Alpes» y el texto visible es solo el valor.

## 7. Estrategia de pruebas

La revalidación se hace sobre el **árbol actual** (working tree sin commit), no sobre
`frontend/dist`: se re-ejecutan suite, `tsc` y `ng build`, y los valores finales sustituyen a los
históricos (`main-HN7YJSNI.js`, 390,40 kB, 3.686/5.077 B).

### 7.1 Specs nuevos o adaptados

| Archivo | Casos |
|---|---|
| `shared/components/icono/icono.component.spec.ts` | Renderiza `<ng-icon>` para la clave `inventario`; host `data-icono`; `aria-hidden` en host e icono; `size` `'20px'` por defecto y `'28px'` explícito; `strokeWidth` 2 por defecto y 1,5 explícito; host `inline-flex shrink-0`; `provideIcons(ICONOS)` local. |
| `shared/components/icono/icono.tipos.spec.ts` | Importa la fixture negativa; comprueba que `NombreIcono` sigue cerrado (el `@ts-expect-error` falla si se relaja). |
| `shared/components/marca/marca.component.spec.ts` | Variante `logo-completo` → `getAttribute('src') === 'marca/logo-completo.svg'` (no la propiedad absoluta `img.src`); `data-variante`; `alt` vacío y no vacío; clases `h-full w-auto max-w-full object-contain`; host `inline-flex shrink-0`. |

### 7.2 Specs actualizados

| Archivo | Cambio |
|---|---|
| `app.component.spec.ts` | `titulo` → «CompuStock ERP»; `app-marca[data-variante="isotipo"]` visible en ambos estados; `logotipo-negativo` solo expandido; `alt` del isotipo vacío al expandir y «CompuStock ERP» al colapsar; wordmark con `alt` «CompuStock ERP»; `app-icono[data-icono="menu"]`; navegación con `data-icono`; ausencia de «SaaS Multi-tenant Activo»; rol en `[data-testid="identidad-sidebar"]` como tercera línea; `header` sin «Rol:»; campana último hijo (la prueba de la 016 sigue). |
| `login.component.spec.ts` | Sigue pasando `toContain('CompuStock')`; **debe afirmar** `app-marca[data-variante="logo-completo"]`, `alt=""`, `h1.sr-only` «CompuStock ERP» y la apariencia de Clerk (`colorPrimary: '#1a5296'`, `rootBox/cardBox: 'w-full'`). |
| `control-login.component.spec.ts` | **Debe afirmar** `app-marca[data-variante="logo-completo-azul"]`, `alt="CompuStock ERP"`, el `h1` «Portal de control» y la apariencia de Clerk. |
| `dashboard.component.spec.ts` | **Debe afirmar** al menos un `data-icono` de los KPI 28 (los cuatro si el render lo permite); actividad `entrada`/`salida` 16. |
| `tickets.component.spec.ts` | 6 líneas de emoji → `data-icono="espera"`, `"retirar"`, `"confirmar"`, `"reloj"`; `iconoAccion` pasa de glifo a clave (o `null`); la franja afirma `app-icono[data-icono="retirar"]`. |
| `campana-notificaciones.component.spec.ts` | 2 líneas: `data-icono="nuevo"` y `data-icono="confirmado"` en los items. |
| `acceso-denegado.component.spec.ts` | **Debe afirmar** `app-icono[data-icono="candado"]` (y `volver`). |
| `producto-detalle.component.spec.ts` | Sin cambios obligatorios: el enlace se busca por `textContent` e incluye «Volver al inventario». Opcional: `data-icono="volver"`. |
| `ticket-detalle.component.spec.ts` | Sin cambios obligatorios; no afirma emojis ni glifos. Opcional: `data-icono="exito"`/`"entregado"`. |

### 7.3 Comandos

```powershell
cd frontend

# La suite completa (base 864 SUCCESS)
$env:CHROME_BIN = "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
npx ng test --watch=false --browsers=ChromeHeadless

# Un spec concreto durante el desarrollo
npx ng test --watch=false --browsers=ChromeHeadless --include="**/icono.component.spec.ts"

# Sonda de tipos de la unión cerrada
npx tsc --noEmit -p tsconfig.spec.json

# Build de producción y presupuesto
npx ng build
```

`pytest` **no** se ejecuta: no hay cambios de backend.

### 7.4 Auditorías de emojis, glifos e imports

```powershell
# Emojis de UI en templates (rangos de la spec)
rg -n -P '[\x{1F300}-\x{1FAFF}\x{2600}-\x{27BF}]' frontend/src --glob '*.html'

# Emojis en mapas y specs
rg -n -P '[\x{1F300}-\x{1FAFF}\x{2600}-\x{27BF}]' frontend/src --glob '*.ts'

# Glifos tipográficos usados como icono (el &rarr; de «de → a» es texto y se queda)
rg -n '&times;|&larr;' frontend/src --glob '*.html'

# Caracteres del mapa que quedan fuera del rango Unicode
rg -n '⎋|↩|☰|✕' frontend/src --glob '*.html' --glob '*.ts'

# Una sola puerta a @ng-icons y ninguna ruta de marca en features
rg -n '@ng-icons/core|@ng-icons/lucide' frontend/src
rg -n 'provideLucideIcons' frontend/src
rg -n 'public/marca|marca/isotipo|marca/logotipo-negativo|marca/logo-completo' frontend/src `
  --glob '!**/marca.ts' --glob '!**/index.html'
rg -n 'isotipo\.svg|logotipo-negativo\.svg|logo-completo\.svg|logo-completo-azul\.svg' frontend/src `
  --glob '!**/marca.ts'
rg -n '<img' frontend/src/app/features frontend/src/app/app.component.html

# Las únicas coincidencias esperadas de @ng-icons son shared/config/iconos.ts
# (y el package.json/lock del proyecto). `provideLucideIcons` no debe aparecer.
```

Criterios:

- Los greps de emojis y de `&times;`/`&larr;` no devuelven coincidencias en `frontend/src`.
- `⎋`, `↩`, `☰` y `✕` tampoco aparecen.
- `@ng-icons/core` y `@ng-icons/lucide` solo aparecen en `iconos.ts`.
- `provideLucideIcons` no aparece en `frontend/src`.
- No hay `<img>` en `features/` ni en `app.component.html`; el único `<img>` de marca es el de
  `marca.component.ts`.
- No hay rutas de marca (`public/marca`, `marca/isotipo`, `marca/logo-completo`, …) ni nombres de
  archivo `.svg` fuera de `marca.ts`. Las **claves de variante** (`logo-completo`,
  `logo-completo-azul`) sí aparecen en los templates y son correctas.

### 7.5 Presupuesto de build

- Línea base original: **372,32 kB** (`main-XN5BDYWJ.js`).
- Cierre T13 previo (referencia histórica): `main-HN7YJSNI.js`, **390,40 kB**, con favicons de
  **3.686 B**/**5.077 B**.
- Árbol actual: `main-MHRH5WL5.js` (34.615 B; Initial ≈**390,6 kB**). T13 re-mide y sustituye estos
  valores por los finales.
- Umbral de la spec: **< 400 kB** de bundle inicial, más estricto que el warning de 500 kB de
  `angular.json`.
- Si el build supera 400 kB, se revisa que no se haya importado el barril de `@ng-icons` ni
  definiciones fuera de `iconos.ts`; no se sube el presupuesto.

## 8. Trazabilidad AC → componente → tarea

| AC | Componente / cambio | Tareas |
|---|---|---|
| AC-1 | Marca del sidebar, `titulo` y ajuste del encabezado | T3, T4 |
| AC-2 | Login institucional | T5 |
| AC-3 | Login de control | T5 |
| AC-4 | `index.html`, favicons y `theme-color` | T2, T13 |
| AC-5 | `app-marca`, assets y ausencia de `<img>` | T2, T3, T5, T11 |
| AC-6 | Catálogo `ICONOS` con definiciones `@ng-icons/lucide` | T1 |
| AC-7 | Wrapper `app-icono` con `NgIcon`/`provideIcons` | T1 |
| AC-8 | Frontera de `@ng-icons` y de rutas de marca | T1, T11 |
| AC-9 | Sonda negativa de `NombreIcono` | T1 |
| AC-10 | `aria-hidden` (host + v31) y nombres accesibles | T1, T6–T10 |
| AC-11 | Escala 16/20/28 y revisiones visuales | T3, T6–T10 |
| AC-12 | Specs de ambos wrappers (`ng-icon`, `size`, `strokeWidth`) | T1, T2 |
| AC-13 | Aserciones de clave y greps | T7, T10, T11 |
| AC-14 | Retiro de la píldora SaaS | T4 |
| AC-15 | Rol en el bloque de identidad | T4 |
| AC-16 | Badges y campana último hijo | T4 |
| AC-17 | Suite completa en verde | T13 |
| AC-18 | Build y presupuesto | T11, T13 |
| AC-19 | Recorrido 4200 | T13 |
| AC-20 | 8080 reconstruido | T13 |
| AC-21 | Convención y documentación de cierre | T12, T13 |

## 9. Orden de implementación y dependencias

```text
T1 ─┬→ T3 ─→ T4
    │
T2 ─┘

T1 ─→ T5, T6, T7, T8, T9, T10
T1..T10 ─→ T11 ─→ T12 ─→ T13
```

| Tarea | Contenido | Depende de | Estimación |
|---|---|---|---|
| T1 | Retirar la librería anterior, instalar `@ng-icons`, catálogo, `app-icono` y sonda | — | 1,0 j |
| T2 | Marca + assets + favicon + `index.html` | — | 1,0 j |
| T3 | Shell: marca, navegación y `titulo` | T1, T2 | 0,75 j |
| T4 | Shell: cabecera y rol | T3 | 0,5 j |
| T5 | Logins | T2 | 0,5 j |
| T6 | Dashboard y acceso denegado | T1 | 0,5 j |
| T7 | Tablero y modales | T1 | 0,75 j |
| T8 | Detalle del pedido | T1 | 0,5 j |
| T9 | Detalle del producto | T1 | 0,25 j |
| T10 | Campana | T1 | 0,5 j |
| T11 | Auditoría global y build | T1–T10 | 0,5 j |
| T12 | Documentación de la convención | T11 | 0,5 j |
| T13 | Cierre, 4200/8080 y memoria | T1–T12 | 1,0 j |
| **Total** | | | **~8,25 jornadas** |

T3 y T4 pueden ejecutarse seguidos en el mismo día; T5–T10 son independientes entre sí una vez
cerrado T1/T2, pero cada una debe dejar la suite completa en verde.

## 10. Riesgos de la spec y mitigación en el plan

| Riesgo (spec §9) | Mitigación en este plan |
|---|---|
| R-1: el wordmark SVG usa `<text>` y el fallback de Inter cambia métricas | T2 verifica el wordmark a `h-6` y `h-28`; T3 mide el ancho útil del sidebar; si el resultado es inaceptable, se registra como deuda, no se convierte a curvas sin spec. |
| R-2: el favicon transparente del árbol pierde contraste en pestañas oscuras | Se descarta la composición transparente; `favicon.svg` y `.ico` llevan `rect` blanco `rx=14` a 16/32/48. T2 restaura y T13 verifica en Edge claro/oscuro. |
| R-15: la apariencia de Clerk no se aplica o rompe el ancho de la tarjeta | T5 verifica `APARIENCIA_INICIO_SESION` (`colorPrimary: '#1a5296'`, `rootBox/cardBox: 'w-full'`) en los dos logins y el recorrido 4200/8080. |
| R-16: deriva post-T13 no registrada o build de referencia caducado | La revalidación se hace sobre el árbol actual (`main-MHRH5WL5.js`, Initial ≈390,6 kB); T13 re-mide suite, `tsc` y build y sustituye los valores históricos. |
| R-3: el badge no cabe en `w-20` o pisa el toggle | TD-6 fija `px-1` colapsado, badge `h-9 w-9 shrink-0`, brand `min-w-0` y toggle `shrink-0`; T3 mide `scrollWidth <= clientWidth` y revisa a 1024/1366. |
| R-4: sustituir `text-2xl` por un icono de 28 px altera la altura de los KPI | T6 conserva `p-3`, cambia solo el contenido de la caja por `app-icono [tamano]="28"` y revisa las cuatro tarjetas. |
| R-5: el cambio de `AppComponent.titulo` rompe la prueba | T3 actualiza `app.component.spec.ts` en la misma tarea; AC-17 lo confirma. |
| R-6: mover elementos de la cabecera rompe la campana como último hijo | T4 solo retira píldora y rol; la prueba de la 016 (`lastElementChild`) se conserva. |
| R-7: los dos paquetes agregan peso, licencias o transitivas | T1 instala las versiones exactas y verifica `npm ls`/lockfile; T11 mide el build contra 400 kB. |
| R-8: `@ng-icons` 31.4.0 no coincide con Angular 18.2.14 | Peer `@angular/core >=18`; T1 verifica `NgIcon`/`provideIcons`, `size` string, `IconDefinition` y el render antes de extender; si falla, se detiene y se consulta. |
| R-9: la versión 36 de `@ng-icons` exige Angular ≥22 y la 31.4.0 queda desactualizada | Fijar 31.4.0, documentar la restricción en `stack.md` y revisarla al subir Angular; no se sube Angular en esta entrega. |
| R-10: deriva futura (importar `@ng-icons` o pegar un `<img>`) | T12 documenta la convención; T11 y T13 dejan greps de control. |
| R-11: duplicar glifos confunde el mantenimiento | El mapa documenta que `retirar`/`retirado` comparten `lucidePackage` y `confirmar`/`exito`/`aprobado` comparten `lucideCircleCheck`. |
| R-12: un icono queda sin `aria-hidden` | La v31 lo pone por defecto y el wrapper lo fija en host e icono; AC-10 se verifica en `icono.component.spec.ts` y en las vistas tocadas. |
| R-13: reintroducir la librería anterior o una versión incompatible repite el bug `tmp_4_0` | Decisión histórica: la enmienda retira la librería; el lockfile no la contiene y T1 verifica el render con Angular 18.2.14. |
| R-14: el bundle supera 400 kB | Solo se importan las 28 definiciones usadas en un único archivo; T11/T13 miden y, si se excede, se revisa el barril antes de subir el umbral. |

> **Pulido post-T13 ya en el árbol (30/Nov/2026).** Se incorporan a la spec la paleta
> `#1a5296`/`#f7faff` (D-14), la `APARIENCIA_INICIO_SESION` de Clerk (D-7/AC-2/AC-3) y el favicon
> con fondo blanco redondeado restaurado (D-5/AC-4). Los ajustes menores de shell y campana
> (badges, posición, avatar y títulos) ya están aplicados y no alteran el alcance.

## 11. Cierre

1. `tasks.md` con todas las casillas `[x]`, incluidas las de cierre.
2. `spec.md` con AC-1…AC-21 marcados y su evidencia (spec, comando o recorrido).
3. `ng test` completo en verde con `CHROME_BIN` apuntando a Edge; se re-ejecuta sobre el árbol
   actual y se registra el conteo final (el **874** previo es línea base, no resultado).
4. `npx tsc --noEmit -p tsconfig.spec.json` en verde y `ng build` limpio; el build de referencia
   es `main-MHRH5WL5.js` (34.615 B; Initial ≈390,6 kB); registrar hash y bundle final (< 400 kB).
5. Recorrido en **4200** con los cuatro roles: sidebar expandido/colapsado, los dos logins con la
   apariencia de Clerk, favicon y título, dashboard, tablero, detalle, detalle de producto, campana
   y acceso denegado; paleta `#1a5296`/`#f7faff`, sin emojis ni `&times;`/`&larr;` visibles y consola
   limpia.
6. **8080** reconstruido (`docker compose -f docker-compose.yml build frontend` +
   `up -d --force-recreate frontend`): marca, iconos, favicon con fondo blanco, apariencia de Clerk
   y título del build de producción; `/favicon.svg` y `/favicon.ico` responden 200; humo autenticado.
7. `stack.md` §1.5 y `AGENTS.md` §6 con la convención; `MEMORY.md` con estado, decisión
   `@ng-icons`, paleta/Clerk, favicon blanco y valores finales; fila de la 029 en `roadmap.md`;
   grep de coherencia en `AGENTS.md`, `MEMORY.md` y `.agents/skills/`.
8. `pytest` no se ejecuta: la feature no toca backend.

## 12. Fuera de alcance

- Backend, base de datos, API, matriz, permisos o autenticación.
- Nuevas vistas, modales, animaciones, modo oscuro, theming o rediseño general.
- Cambios en los `title` de ruta, en el `<h1>` de la cabecera o en los badges institucionales.
- La campana de la 016: solo cambia el glifo; no se toca su contrato, servicio ni panel.
- Conversión del wordmark a curvas o diseño de un logo nuevo.
- Los doce SVG de `docs/imagenes/`: solo se copian los cuatro usados y los dos favicons.
- Cualquier dependencia distinta de `@ng-icons/core@31.4.0` + `@ng-icons/lucide@31.4.0`.

## 13. Verificaciones tempranas (no son preguntas de alcance)

1. **API real de `@ng-icons`.** En T1 se confirma contra `node_modules` que `@ng-icons/core` exporta
   `NgIcon` y `provideIcons`, que `size` es string (`'20px'`), que `strokeWidth` acepta
   string|number, que el tipo de definición (`IconDefinition` o su alias real) existe y que `<ng-icon>`
   sale con `aria-hidden` en la v31. También se confirman los nombres `lucide*` de
   `@ng-icons/lucide` para las 33 claves. Si falta un export o el render falla con Angular 18.2.14,
   se detiene T1 y se consulta; no se cambia de librería.
2. **Rasterizado del favicon.** En T2 se confirma que Edge headless produce un PNG de 512×512 con
   fondo blanco y que Pillow guarda un `.ico` de 16/32/48 con el mismo fondo (sin alfa 0). Tamaños
   de referencia: 3.686 B/5.077 B o equivalente. Si Pillow no está disponible, se detiene y se
   consulta; no se instala nada.
3. **Holgura del sidebar a 1024 px.** En T3 se mide `scrollWidth <= clientWidth` en `w-64` y
   `w-20`; si no hay holgura, se ajusta el padding del encabezado dentro del alcance de la spec,
   sin ocultar el botón de alternancia.
4. **Apariencia de Clerk y paleta.** En T5 y en el recorrido 4200/8080 se confirma
   `APARIENCIA_INICIO_SESION` (`colorPrimary: '#1a5296'`, `rootBox/cardBox: 'w-full'`) en ambos
   logins y la paleta `#1a5296`/`#f7faff` en las superficies listadas.

> **Pulido post-T13:** la paleta y la apariencia de Clerk están incorporadas a D-14/D-7; la
> revalidación se hace sobre el árbol actual, no sobre `frontend/dist`.

Si alguna de las cuatro obliga a cambiar el contrato o el alcance, se reabre la spec; no se parchea
en silencio.
