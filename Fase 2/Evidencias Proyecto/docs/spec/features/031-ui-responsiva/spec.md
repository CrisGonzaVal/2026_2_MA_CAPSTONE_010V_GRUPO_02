# Feature 031: UI responsiva del shell y las vistas

**Estado:** Cerrada (07/Dic/2026); `@reviewer` APROBADO (segunda ronda)
**ACs:** 22 — AC-1…AC-22
**Release:** 2.0 — Sprint 7 (incremento transversal de interfaz; no altera el orden de la 015)
**Tipo:** Adaptación de layout y accesibilidad del frontend a móvil, tablet y escritorio; sin cambios de API, modelo de datos, permisos ni dependencias
**Sucede a:** Feature 030 (despliegue de la demostración, aprobada el 01/Dic/2026); la 029 está cerrada y no se reabre
**Hito:** 2 — 11/Dic/2026

> **Cierre (07/Dic/2026):** **22/22 AC** y **96/96 tareas**; `@reviewer` **APROBADO** (segunda
> ronda); `ng test` **1051/0**; `pytest` **2635/145/0**; build **403,58 kB** con excepción
> aprobada; 4200 y 8080 verificados (`main-NZ57TJZ5.js`, imagen `4f3f97f15426`).

> **Relación con la 015, 029 y 030.** La 031 es un **incremento transversal de interfaz**: no
> reabre la 029 (marca e iconografía), no toca la 030 (despliegue) y no altera el orden de la 015
> (informes). La fila de la 031 en `roadmap.md` se agrega **al cerrar**, no en esta fase.
>
> **Relación con la deuda de compatibilidad.** La verificación de responsive que hoy falta está
> declarada como brecha en `frontend/src/testing/no_funcional/compatibilidad/README.md`. La 031
> cubre los **tramos de ancho** en el motor de la suite (Chromium/Edge) y el recorrido manual en
> 4200/8080; **no** incorpora Firefox, Safari ni navegadores móviles reales, que siguen siendo
> deuda de compatibilidad (DT-07).

## 1. Problema

### 1.1 El menú lateral reserva ancho fijo en cualquier pantalla

El shell autenticado es un contenedor de altura completa con dos hijos en fila: un panel lateral y
una columna de contenido. El panel lateral arranca **expandido** (unos 256 px) y solo alterna entre
expandido y colapsado (unos 80 px) por una señal que empieza en «abierto». No hay ninguna utilidad
de breakpoint en el shell, ningún fondo superpuesto y ningún cierre por teclado.

Consecuencias por ancho:

| Ancho de pantalla | Ancho que deja el panel expandido | Efecto |
|---|---|---|
| 320 px (teléfono pequeño) | ~64 px | El contenido queda prácticamente inutilizable; la cabecera se recorta. |
| 375 px (teléfono común) | ~119 px | El contenido se comprime; los badges y el título compiten por el poco espacio. |
| 768 px (tablet vertical) | ~512 px | El panel ocupa un tercio de la pantalla sin que el usuario lo haya pedido. |
| 1024 px (escritorio chico) | ~768 px | Es el primer ancho donde el panel expandido es cómodo. |

El problema no es solo de ancho: el panel **no es superpuesto**. Al ser un hermano en el flujo,
empuja y comprime el contenido en vez de cubrirlo, y el control para ocultarlo vive **dentro** del
propio panel. Si en móvil se ocultara el panel sin más, desaparecería también la única forma de
abrirlo.

La cabecera agranda el problema: tiene un título de una línea, tres badges de contexto, la campana
y márgenes laterales pensados para escritorio (`px-6`, `mr-12`, `-mr-8`). A 320–375 px el conjunto no
cabe, el shell lo recorta con `overflow-hidden` y el usuario pierde contenido sin poder desplazarse.
El contenido principal usa `p-6` en todos los tramos: aun sin panel lateral, a 320 px deja 272 px
útiles, y con el panel expandido el ancho real es todavía menor.

El usuario lo describió así: «al abrirlo desde el navegador de mi equipo el menú lateral estorba
con los demás componentes».

### 1.2 No existe una política de breakpoints ni una verificación móvil

- El shell no usa `sm:`, `md:` ni `lg:`. Las vistas de negocio ya usan algunas utilidades
  responsive para grillas (por ejemplo, una columna en móvil y tres en escritorio) y contenedores
  con scroll horizontal para tablas anchas, pero **no hay una regla común** que diga qué pasa con
  el armazón en cada tramo.
- La evidencia de la 029 verificó 320, 1024 y 1366 px **sin overflow** en cinco vistas con
  esqueletos de carga, pero eso fue con el layout actual: no se probó la interacción del menú, ni
  la navegación completa, ni la cabecera con badges y campana en móvil.
- `index.html` **ya declara** `<meta name="viewport" content="width=device-width, initial-scale=1">`.
  El problema no es la etiqueta de viewport: es el layout.
- No hay pruebas de responsive más allá de la ventana de escritorio que usan los recorridos. La
  suite de la shell corre en el viewport por defecto de Karma (800×600) y afirma el estado
  expandido inicial, así que cualquier cambio de comportamiento por ancho debe acompañarse de una
  decisión explícita sobre esa suite. **800×600 es solo el entorno de Karma, no una medida de
  producto**; la matriz de producto es 320/375/768/1024/1366 (§7.1).

### 1.3 La pregunta por una librería

El usuario preguntó si existe «alguna librería que ayude a mejorar la UI actual de forma
responsive». La respuesta corta es **no hace falta una librería para esta feature**:

- Tailwind CSS 3.4 ya está instalado y es **mobile-first**: cualquier utilidad acepta prefijos
  `sm` (640 px), `md` (768 px), `lg` (1024 px), `xl` (1280 px) y `2xl` (1536 px).
- El proyecto no tiene kit de UI (ni Material, ni PrimeNG, ni Bootstrap) y la convención vigente
  prohíbe CSS quemado y `styles: []`: todo se resuelve con clases de Tailwind.
- Lo que falta no es una librería sino **decisiones de breakpoint y estados**: qué se ve, qué se
  oculta, cómo se abre y cómo se cierra en cada tramo.
- Para el panel superpuesto, el navegador ya ofrece las piezas que se necesitan (un `<dialog>`
  modal nativo da fondo, foco atrapado, Escape y capa superior). El proyecto ya lo usa en la
  campana de notificaciones de la 016, precisamente porque el `contain:paint` de la shell recorta
  los paneles que no están en la capa superior.
- `@angular/cdk` **no está instalado**. Sería la única dependencia razonable si se quisiera un
  drawer «de fábrica» (`BreakpointObserver`, `Overlay`, `cdkTrapFocus` y estrategias de scroll),
  pero duplica lo que `matchMedia` + `<dialog>` resuelven y no aporta el layout: eso seguiría
  siendo Tailwind. Se deja como alternativa considerada, no como decisión.

### 1.4 Lo que ya existe y hace viable la solución

- Angular 18 standalone con Tailwind y `signal()`/`computed()`: el estado de apertura ya es una
  señal y no hay `NgModule` que desmontar.
- El shell es el **único componente persistente**: la navegación, la cabecera, la campana y el
  cierre de sesión viven ahí. Cambiarlo una vez alcanza a todas las rutas autenticadas.
- Los wrappers `app-icono` y `app-marca` de la 029 ya resuelven los iconos y la marca con una
  escala cerrada (16/20/28) y nombres accesibles controlados.
- Las vistas ya tienen grillas que colapsan a una columna y tablas dentro de contenedores con
  scroll horizontal; la auditoría de la Fase B parte de una base mejor de lo que parece.
- La suite de la shell ya cubre marca, iconos, identidad, badges, campana, roles y alternancia del
  panel. Es una red de seguridad amplia, pero ata el estado inicial al viewport de Karma.

## 2. Objetivo

Que CompuStock ERP sea **usable a 320 px de ancho** sin que el menú lateral robe espacio, y que la
misma aplicación siga comportándose como hoy en escritorio. Al cierre:

1. **En móvil (< 768 px) el panel lateral no ocupa ancho**: arranca cerrado, se abre como panel
   superpuesto con fondo, y se cierra por fondo, Escape, botón de cierre o navegación.
2. **En tablet (768–1023 px) el panel es compacto por defecto** (solo iconos) y se puede expandir
   en el flujo cuando el usuario lo pide.
3. **En escritorio (≥ 1024 px) el comportamiento actual se conserva**: expandido por defecto,
   colapsable a solo iconos, sin fondo ni superposición.
4. **No hay desborde horizontal de página** en 320, 375, 768, 1024 ni 1366 px; los contenidos
   anchos (tablas, kanban, formularios) se adaptan o scrollean dentro de su contenedor.
5. **La cabecera móvil conserva el título visible y truncado con elipsis** y muestra la campana solo
   a Administrador, Bodeguero y Solicitante fuera de `/control`; el Superadmin no la recibe.
6. **La accesibilidad no se degrada**: el panel móvil es un diálogo modal con foco gestionado,
   `aria-expanded`/`aria-controls` en el disparador (único control **del menú lateral** con
   `aria-expanded` en móvil; la campana de la 016 conserva el suyo), nombres accesibles únicos y
   cierre por Escape.
7. **No se agrega ninguna dependencia**: la solución usa Tailwind y capacidades nativas del
   navegador. La pregunta por la librería queda respondida en D-2.
8. **La Fase B queda incluida**: la auditoría de desborde de las vistas forma parte firme del
   alcance y tiene AC propios (AC-14…AC-16).
9. **La suite queda en verde** y el recorrido se verifica en 4200 y 8080.

## 3. Alcance

### 3.1 Dentro de alcance

**Fase A — Shell (obligatoria):**

- **Política de tramos**: móvil (< 768 px), tablet (768–1023 px) y escritorio (≥ 1024 px), sin
  breakpoints personalizados (se usan los de Tailwind).
- **Panel lateral en móvil**: cerrado por defecto, fuera del flujo, apertura superpuesta con fondo
  oscurecido, ancho acotado al viewport, scroll interno si el contenido excede el alto y cierre por
  fondo, Escape, botón de cierre y navegación.
- **Panel lateral en tablet**: en el flujo, compacto (solo iconos) por defecto, expansible a
  etiquetas cuando el usuario lo pide.
- **Panel lateral en escritorio**: expandido por defecto y alternable a solo iconos, como hoy.
- **Cabecera responsive**: en móvil, una fila con el disparador del menú, el **título visible y
  truncado con elipsis** y la campana **solo para Administrador, Bodeguero y Solicitante fuera de
  `/control`**; los badges de institución/sede/departamento viven en el panel. La **marca permanece
  en el sidebar/panel en todos los tramos** (no está en la cabecera). En tablet y escritorio, la
  cabecera conserva el título y los badges; la campana de A/B/S, cuando está presente, mantiene su
  posición de último hijo de la zona derecha. Sin recortes ni desborde.
- **Contenido principal**: padding adaptable (menor en móvil) y ancho completo; sin scroll
  horizontal de página.
- **Accesibilidad del panel móvil**: `role="dialog"`, `aria-modal`, nombre accesible, foco inicial,
  trampa de foco, cierre por Escape, retorno de foco al disparador, `aria-controls`; el **disparador
  es el único control del menú lateral con `aria-expanded` en móvil** y el toggle interno no se
  pinta; el botón de cierre no lleva `aria-expanded`; la **campana de la 016 conserva el suyo**
  para su propio diálogo; bloqueo del scroll de fondo; respeto de `prefers-reduced-motion`.
- **Altura visible en móvil**: el shell no debe exceder el área visible del navegador: `100dvh` con
  respaldo `100vh` (AC-22), para que la barra del navegador no tape contenido.
- **Una sola navegación**: el panel móvil reutiliza los mismos enlaces y la misma visibilidad por
  rol; no se crea un segundo menú ni se duplican los enlaces en el DOM.
- **Pruebas**: casos nuevos de móvil, tablet y escritorio para el shell; el tramo se controla con un
  **doble de `matchMedia`** (no con el viewport de Karma); suite completa en verde.
- **Documentación**: al cerrar, la regla responsive (tramos, estados y «sin dependencias») queda en
  `docs/spec/stack.md` y, si se considera norma permanente, en `AGENTS.md` §6; se actualizan
  `MEMORY.md` y `roadmap.md`.

**Fase B — Auditoría de vistas (incluida por decisión del usuario, 07/Dic/2026; acotada):**

La lista canónica de superficies se deriva de las rutas reales (`app.routes.ts` y los
`*.routes.ts` de cada feature). **Es la misma lista que usan AC-14 y la matriz de evidencia §7.1**;
cada fila se verifica por separado.

| ID | Superficie | Ruta | Roles de la evidencia |
|---|---|---|---|
| **F-01** | Login institucional | `/login` | sin sesión |
| **F-02** | Dashboard | `/dashboard` | A, B, S |
| **F-03** | Inventario · pestaña «Existencias» (predeterminada) | `/inventario` | A, B, S |
| **F-04** | Inventario · pestaña «Gestión del catálogo» | `/inventario` (pestaña «Gestión del catálogo») | A |
| **F-05** | Detalle de producto | `/inventario/:productoId` | A, B, S |
| **F-06** | Tablero de pedidos | `/tickets` | A, B, S |
| **F-07** | Detalle del pedido | `/tickets/:ticketId` | A, B, S (con un pedido visible para cada uno) |
| **F-08** | Administración · Sedes | `/administracion/sedes` | A |
| **F-09** | Administración · Departamentos | `/administracion/departamentos` | A |
| **F-10** | Administración · Usuarios | `/administracion/usuarios` | A |
| **F-11** | Órdenes de compra | `/compras` | A |
| **F-12** | Compras · Necesidades | `/compras/necesidades` | A |
| **F-13** | Alta/edición de orden de compra | `/compras/nueva` y `/compras/:id/editar` (misma vista) | A |
| **F-14** | Recepción de bodega | `/compras/recepcion` | B |
| **F-15** | Login del portal de control | `/control` | sin sesión |
| **F-16** | Alta de institución | `/control/alta` | Superadmin |
| **F-17** | Dashboard SaaS | `/control/dashboard` | Superadmin |
| **F-18** | Instituciones | `/control/instituciones` | Superadmin |
| **F-19** | Capacidades institucionales | `/control/instituciones/:institucionId/capacidades` | Superadmin |
| **F-20** | Administradores institucionales | `/control/instituciones/:institucionId/administradores` | Superadmin |
| **F-21** | Acceso denegado | `/acceso-denegado` | S (intento a `/administracion`) |

**A** = Administrador, **B** = Bodeguero, **S** = Solicitante. La matriz rol × vista completa está
en §7.1.

**Exclusiones declaradas:**

- `/` (`RutaInicialComponent`, plantilla vacía; `InicioGuard` resuelve la redirección) y `**`
  (redirección a `/dashboard`) **no son superficies con UI propia** y no se auditan como vistas.
- El layout de pestañas de `/administracion` (`app-administracion`) no es una superficie propia: su
  contenido son F-08, F-09 y F-10.
- `/compras/:id/editar` reutiliza el mismo componente de F-13; se audita como la misma superficie en
  modo edición.
- F-15 se audita **sin sesión** (login público). Las superficies autenticadas del portal son
  F-16…F-20 y se recorren con el shell de Superadmin.
- El **shell** (sidebar, cabecera y `main`) es la Fase A, no una superficie de la Fase B.

**Reglas de la Fase B:**

- Revisión y corrección de **desborde horizontal de página** y de contenido principal cortado a
  320/375 px en **cada F-01…F-21**.
- Correcciones limitadas a **contenedores, grillas, paddings, tamaños de texto, envoltura de
  botones y contenedores con scroll**. Las tablas anchas conservan su estructura y su scroll
  interno; no se convierten en tarjetas ni se reordenan columnas.
- Verificación de que los diálogos existentes (campana, alta/edición de pedido y los overlays
  `fixed inset-0 z-30` de `lista-ordenes` y `recepcion-bodega`) caben en 320/375 px con scroll
  interno y sin desbordar la página.
- Registro de las vistas que no puedan corregirse sin rediseño: se declaran y se difieren; no se
  ocultan contenidos para «hacerlas pasar».

**Transversal:**

- Suite de frontend, `ng build`, recorrido manual en 4200 con los cuatro roles y los dos logins sin
  sesión, y humo en 8080 tras reconstruir la imagen.
- Evidencia de cierre con la matriz §7.1: **Fase B a 320/375 px**; shell y navegación a 320, 375,
  768, 1024 y 1366 px, más las sondas de borde 767/768 y 1023/1024; el rol de cada F-xx.

### 3.2 Fuera de alcance

- **Backend, base de datos, API, matriz de permisos, capacidades y autenticación.** No se toca
  `backend/`, `database/`, la matriz (77) ni `/openapi.json` (79).
- **Dependencias nuevas.** No se instala `@angular/cdk`, Material, PrimeNG, Bootstrap, Flowbite ni
  ninguna otra librería. `package.json` y el lockfile no cambian.
- **Rediseño visual o de marca.** No cambian la paleta `#1a5296`/`#f7faff`, la tipografía, los
  iconos de la 029, los wrappers `app-icono`/`app-marca`, los textos visibles ni la jerarquía
  visual.
- **Reestructuración de rutas, del menú o de la visibilidad por rol.** Los ítems, sus rutas y los
  roles que los ven se conservan.
- **PWA, modo offline, gestos de deslizamiento, bloqueo de orientación, apps nativas, modo oscuro
  y theming.** El panel móvil se abre con un control visible y se cierra con las acciones
  declaradas; no se exige gesto.
- **Matriz de navegadores reales.** Firefox, Safari y navegadores móviles reales siguen siendo
  deuda de compatibilidad; la verificación de esta feature es en Chromium/Edge con viewport
  emulado y en el recorrido manual.
- **Conversión de tablas a tarjetas o rediseño de formularios.** Solo se corrige lo que desborda.
- **La 029, la 030 y la 015.** No se reabren ni se altera su orden.

### 3.3 Fases y criterio de corte

| Fase | Contenido | Condición |
|---|---|---|
| **A** | Shell completo (panel, cabecera, contenido, accesibilidad). | Obligatoria. Sin ella no hay feature. |
| **B** | Auditoría acotada de las superficies de negocio a 320/375 px. | Obligatoria (decisión del usuario, 07/Dic/2026). |

La Fase B forma parte firme del alcance. Si descubre que una vista necesita un rediseño (no un
ajuste de layout), esa vista se **declara fuera** y se propone como incremento posterior; la 031 no
se cierra afirmando que todas las vistas son responsivas si alguna quedó pendiente.

## 4. Decisiones

### D-1 — Una feature transversal, con el shell como núcleo y las vistas como fase acotada

La causa principal del problema es el shell, que es único y persistente. Las vistas ya tienen
grillas que colapsan y tablas con scroll interno, así que la segunda parte es una auditoría de
desborde, no un rediseño. Se separan en dos fases dentro de la misma feature para que el núcleo
quede verificable primero y para que la fase de vistas no arrastre al shell a un rediseño.

**Confirmada (07/Dic/2026):** el usuario decidió incluir la **Fase B completa** (auditoría acotada
de desborde en las superficies listadas) dentro de la 031; no se difiere a una feature aparte.

**Por qué:** el usuario pidió «el sistema» responsivo y, al mismo tiempo, el ejemplo concreto es el
menú. Resolver solo el menú deja vistas que a 320 px siguen desbordando; resolver todo a la vez
mezcla un cambio de armazón con decenas de retoques visuales y hace imposible atribuir una
regresión.

**Alternativa descartada:** una feature solo de shell y otra solo de vistas. Se descarta porque el
usuario percibe un solo problema («no se ve bien en el teléfono») y porque la verificación de cierre
debe cubrir el flujo completo, no una mitad.

### D-2 — Sin librería nueva: Tailwind 3.4 + capacidades nativas del navegador

La feature se resuelve con lo que ya está instalado:

- **Tailwind 3.4 mobile-first** para todos los tramos, con los breakpoints por defecto
  (`md` 768 px, `lg` 1024 px). No se agregan breakpoints personalizados.
- **Una señal** para el estado de la navegación y **`window.matchMedia`** para conocer el tramo
  vigente; no hace falta un `BreakpointObserver`.
- **Un panel superpuesto** que puede apoyarse en el `<dialog>` modal nativo, ya usado por la
  campana de la 016, o en un contenedor equivalente con fondo, foco atrapado y cierre por Escape.
  La conducta es el requisito; la etiqueta concreta se decide en el plan.

**Por qué:** la librería no es el problema. Tailwind ya está en el stack, no suma peso ni configuración
y cumple la convención de «solo clases de Tailwind». Un kit de componentes (Material, PrimeNG,
Bootstrap, Flowbite o similar) impondría otro sistema visual, otro theming y otra forma de hacer
accesibilidad, en conflicto con la paleta y los wrappers de la 029, y convertiría una corrección de
layout en un rediseño.

**Alternativa considerada: `@angular/cdk`.** Es la única dependencia razonable si se quisiera un
drawer «de fábrica»: aporta `BreakpointObserver` (observa media queries), `Overlay` (paneles
superpuestos con estrategias de scroll) y `cdkTrapFocus` (trampa de foco). No está instalado. Se
descarta porque duplica lo que `matchMedia` + `<dialog>` ya resuelven, agrega un paquete que hay que
alinear con Angular 18.2 y **no aporta el layout responsive**, que sigue siendo Tailwind. Si el
usuario prefiere una librería, la decisión cambia a instalar `@angular/cdk` en el plan, con su
análisis de dependencia; no se instala en esta fase.

**Alternativas descartadas:** `@angular/material` (peso, theming y un sistema de componentes que el
proyecto no usa); Bootstrap/Flowbite (otra hoja de estilos y otra estética); una librería de
«responsive» basada en JavaScript (no hace nada que Tailwind y `matchMedia` no hagan ya); CSS
quemado en `styles.scss` (prohibido por `AGENTS.md` §6).

### D-3 — Tres tramos con los breakpoints de Tailwind, sin breakpoints propios

| Tramo | Ancho | Prefijo de referencia |
|---|---|---|
| **Móvil** | < 768 px | sin prefijo (base mobile-first) |
| **Tablet** | 768–1023 px | `md:` |
| **Escritorio** | ≥ 1024 px | `lg:` |

**Confirmada (07/Dic/2026):** 768–1023 px queda como tablet con barra compacta y ≥1024 px como
escritorio; no se usa 1280 px como umbral.

**Por qué:** son los breakpoints que Tailwind ya trae y que las vistas ya usan; 768 px es el primer
ancho donde una barra compacta de 80 px deja contenido suficiente, y 1024 px es el primero donde una
barra expandida de 256 px deja 768 px de contenido, el mínimo cómodo para tableros y tablas. Un
breakpoint propio obligaría a mantener dos escalas y a explicar por qué el shell corta en un punto
distinto de las grillas.

**Alternativa descartada:** usar 1280 px como inicio de escritorio. Dejaría a los portátiles de
1024–1279 px con un panel compacto que no necesitan y rompería la continuidad con las grillas
actuales.

### D-4 — Un estado por tramo, sin persistencia y con transiciones explícitas

| Tramo | Estado al cargar | Al abrir/expandir | Al cerrar/colapsar |
|---|---|---|---|
| Móvil | Panel **cerrado**, fuera del flujo | Panel superpuesto con etiquetas | Vuelve a cerrado |
| Tablet | Panel **compacto** (solo iconos) | Se expande a etiquetas en el flujo | Vuelve a compacto |
| Escritorio | Panel **expandido** | Ya visible; el toggle lo colapsa | El toggle lo vuelve a expandir |

**Confirmada (07/Dic/2026):** en móvil el panel queda **totalmente fuera del flujo**, **sin riel
fijo de iconos**, y se abre como superposición; en tablet arranca compacto y en escritorio,
expandido.

- **Sin persistencia**: cada carga arranca en el estado de su tramo. No se guarda la preferencia en
  `localStorage` ni en la URL. El estado del panel no es un dato de negocio ni de sesión.
- **Al cruzar un tramo** (redimensionar o rotar), el estado se recalcula: si se entra a móvil, el
  panel queda cerrado y no queda fondo, scroll bloqueado ni foco atrapado; si se sale de móvil, se
  aplica el estado del tramo nuevo; si se entra a escritorio, se arranca expandido.
- **Dentro de un mismo tramo**, el toggle del usuario se respeta.

**Por qué:** persistir el estado agrega una fuente de verdad que se desincroniza al cambiar de
dispositivo y complica las pruebas; recalcular por tramo es predecible y evita que un panel abierto
en un teléfono quede cubriendo una tablet o un escritorio. El estado del panel es presentación, no
un permiso.

**Alternativa descartada:** recordar la última elección en `localStorage`. Un usuario que colapsa en
escritorio y luego abre en móvil esperaría el panel cerrado, no una preferencia heredada; además
introduce estado que hay que limpiar y probar.

### D-5 — El panel móvil es un diálogo modal, no un panel flotante sin foco

El panel móvil debe comportarse como un diálogo:

- Se abre por el **disparador de la cabecera**, que es el **único control del menú lateral con
  `aria-expanded`** en móvil; el toggle interno del sidebar (el de escritorio/tablet) no se pinta en
  móvil. La **campana de la 016 conserva su propio `aria-expanded`** para su diálogo.
- Cubre el contenido con un fondo oscurecido; el contenido de fondo queda inerte.
- El foco entra en el panel al abrir y no puede salir con Tab/Shift+Tab.
- Escape, el fondo, el **botón de cierre** (sin `aria-expanded`) y la navegación lo cierran.
- Al cerrar, el foco vuelve al control que lo abrió.
- El contenido de fondo no se desplaza mientras el panel está abierto.

**Por qué:** un panel que solo se oculta con CSS deja a los lectores de pantalla y al teclado
recorriendo enlaces invisibles; un panel que no atrapa el foco permite tabular fuera y perderse. La
campana de la 016 ya resolvió este patrón con `<dialog>` modal y top layer, y el `contain:paint` de
la shell ya obligó a usar esa capa para no recortar el panel. Un solo `aria-expanded` **del menú**
evita que dos controles del mismo menú anuncien el mismo estado.

**Alternativa descartada:** un `div` con `position: fixed` y `overflow: hidden` en el `body`. No da
foco atrapado, Escape ni capa superior de forma nativa y hay que reimplementar lo que el navegador
ya ofrece.

### D-6 — Cabecera de una fila en móvil: título visible truncado, campana según rol y disparador

En móvil la cabecera mantiene **una sola fila** con:

- **Disparador del menú**: nombre accesible y `aria-expanded`; es el **único control del menú
  lateral** con ese atributo en móvil. La **campana de la 016 conserva el suyo** para su propio
  diálogo.
- **Título de la aplicación visible y truncado con elipsis** en una línea. El texto completo
  permanece en el DOM y en el nombre accesible; **no se usa `sr-only` como sustituto** y el título
  no desaparece.
- **Campana de notificaciones** solo si el rol la recibe: Administrador, Bodeguero y Solicitante,
  fuera de `/control` (016). El **Superadmin no la muestra**; su contexto «Todas las instituciones»
  se consulta en el panel.

Los **badges de institución, sede y departamento** se trasladan al **panel** en móvil, junto al
bloque de identidad del usuario. La **marca no está en la cabecera ni se traslada desde ella**: vive
en el **sidebar/panel en todos los tramos** (hoy solo existe ahí). En tablet y escritorio, los badges
vuelven a la cabecera; la marca sigue en el sidebar.

**Confirmada (07/Dic/2026):** el usuario eligió esta composición: título **visible y truncado con
elipsis**, campana según rol y botón de menú; badges al panel; marca en el sidebar/panel. No se usa
una segunda fila de badges ni `sr-only` para el título.

**Por qué:** el disparador, el título truncado y la campana caben en 320–375 px sin robar altura ni
recortar; el contexto institucional sigue disponible cuando el usuario abre el panel, que es donde
ya vive su identidad. La campana se queda solo para quien tiene la superficie de pedidos (016); el
Superadmin no la recibe. La marca no se duplica en la cabecera porque el título ya nombra la
aplicación y la 029 fijó la marca en el sidebar.

**Alternativa descartada:** una segunda fila de badges con scroll horizontal. A 320 px añade altura
permanente y un scroll poco descubrible; el panel ya es el lugar natural del contexto y de la
identidad. También se descarta ocultar el título con `sr-only`: el usuario pidió verlo truncado.

**Restricción de compatibilidad:** en escritorio y tablet se conservan el `<h1>` «Sistema de Gestión
de Insumos», los tres badges con sus prefijos `sr-only` y la campana, **cuando el rol la recibe**,
como **último hijo** de la zona derecha de la cabecera (029, AC-16). La marca no se añade a la
cabecera. La 031 no reabre esa expectativa.

### D-7 — Una sola navegación, la misma visibilidad por rol y los mismos wrappers

El panel móvil **no es un segundo menú**: reutiliza los mismos enlaces, el mismo orden, los mismos
iconos y la misma evaluación de roles que el panel de escritorio. No se duplican los enlaces en el
DOM para «tener una versión móvil».

- Los iconos siguen saliendo de `app-icono` con la escala 16/20/28 y el trazo 2 (029).
- La marca sigue saliendo de `app-marca`; el isotipo y el wordmark conservan su nombre accesible
  único.
- **La 031 no necesita iconos nuevos**: `menu` y `cerrar` ya están en el catálogo de la 029. Si
  apareciera uno, se tramita como **enmienda de la 029**; la 031 no abre ni modifica el catálogo.

**Por qué:** duplicar la navegación duplica los nombres accesibles, los `routerLink`, la visibilidad
por rol y las pruebas; cualquier cambio futuro habría que hacerlo dos veces. La 031 es un cambio de
layout, no una segunda interfaz.

### D-8 — La Fase B corrige desborde, no rediseña

La auditoría de vistas se limita a:

- Desborde horizontal de **página** (`scrollWidth` del documento contra `clientWidth`).
- Contenido principal cortado o inalcanzable (acciones primarias, columnas, botones).
- Tablas anchas: se conserva la tabla y su encabezado, con scroll **dentro** de su contenedor.
- Formularios y kanban: apilan a una columna; los botones envuelven.
- KPI y tarjetas: pasan de varias columnas a una o dos, sin perder información.

**Confirmada (07/Dic/2026):** el usuario eligió la Fase B completa pero **acotada a desborde**; no
hay rediseño de las vistas.

No se cambia la jerarquía visual, ni los textos, ni los componentes, ni se convierten tablas en
tarjetas. Si una vista necesita más que esto, se declara y se difiere.

**Por qué:** el usuario pidió que «se vea responsivo», no un rediseño. Las vistas ya tienen grillas
que colapsan y tablas con scroll; el trabajo real es acotado y debe poder atribuirse a un desborde
concreto.

### D-9 — La suite controla el tramo con un doble de `matchMedia`, no con el viewport de Karma

Hoy **no existe `karma.conf.js`** ni una configuración de viewport en `angular.json`: la suite corre
en el viewport por defecto de ChromeHeadless (800×600) y afirma el panel expandido inicial. **800×600
es solo el entorno de Karma y no evidencia de producto**; la matriz de producto es 320/375/768/1024/
1366 (§7.1).

La feature:

- **No crea** configuración de Karma ni depende de `window.innerWidth`.
- **Sustituye `window.matchMedia` por un doble** en los specs que necesitan un tramo: un
  `jasmine.spy` que devuelve un `MediaQueryList` con `matches` programable, `media`,
  `addEventListener`/`removeEventListener` (y `addListener`/`removeListener` si el código los usa)
  no-op o registrados; se restaura en `afterEach` o con el `spyOn` que Jasmine revierte.
- **Fija el tramo de escritorio** con ese doble en los casos que afirman el estado expandido
  inicial, para que sigan midiendo lo mismo que antes.
- **Agrega casos nuevos** para móvil (panel cerrado, apertura, cierre, foco, ARIA), tablet (compacto
  y expansión) y escritorio (comportamiento actual).
- **No elimina ni omite** ningún caso de comportamiento para hacer pasar la suite; los nombres
  accesibles, la marca, los iconos, la identidad, los badges y la campana se siguen afirmando.

**Por qué:** el estado inicial depende del ancho; una prueba que no controla el tramo mide una cosa
distinta según el entorno de Karma y se vuelve frágil. El doble de `matchMedia` permite probar los
tres tramos y las transiciones sin depender del tamaño real de la ventana ni de una configuración
de Karma que el proyecto no tiene.

### D-10 — La regla responsive se documenta como norma, no solo como memoria

Al cerrar, `docs/spec/stack.md` incorpora la regla de tramos y estados del shell (móvil < 768 px,
tablet 768–1023 px, escritorio ≥ 1024 px; sin breakpoints propios; sin dependencias de responsive) y
`AGENTS.md` §6 la recoge si se considera permanente. `MEMORY.md` y `roadmap.md` se actualizan en el
cierre.

**Por qué:** el próximo cambio de UI necesita saber dónde corta el shell y por qué; si solo vive en
la memoria, se pierde al compactarla. `MEMORY.md` es estado, no norma.

## 5. Reglas del flujo responsive

### 5.1 Tramos y estados

| Ancho | Navegación | Estado inicial | Apertura | Cierre | Fondo |
|---|---|---|---|---|---|
| **< 768 px** | Panel superpuesto (drawer) | Cerrado, fuera del flujo | Control en la cabecera | Fondo, Escape, botón, navegación | Oscurecido; fondo inerte y sin scroll |
| **768–1023 px** | Barra en el flujo, compacta | Solo iconos (~80 px) | Toggle del encabezado del panel | Toggle | Sin fondo |
| **≥ 1024 px** | Barra en el flujo, expandida | Etiquetas + iconos (~256 px) | Ya visible; toggle colapsa/expande | Toggle | Sin fondo |

### 5.2 Flujo del panel móvil

1. **Cerrado al cargar**: no ocupa ancho, no está en el orden de tabulación y no se anuncia.
2. **Abrir**: el disparador expone `aria-expanded="true"`; el panel aparece superpuesto, con fondo;
   el foco entra en el panel (primer control enfocable o el contenedor si no hay ninguno).
3. **Durante**: Tab y Shift+Tab ciclan dentro; el fondo queda inerte; la rueda y el gesto no
   desplazan el contenido de fondo; el panel scrollea internamente si hace falta.
4. **Cerrar**: por fondo, Escape, botón de cierre o activación de un enlace. El foco vuelve al
   disparador; `aria-expanded="false"`; el fondo recupera su estado y su posición de scroll.
5. **Navegar**: el panel se cierra antes o al confirmar la navegación; la ruta destino se renderiza
   con el panel cerrado.

### 5.3 Teclado, foco y ARIA

- El disparador móvil tiene nombre accesible estable (por ejemplo, «Menú de navegación») y
  `aria-controls` apuntando al panel; es el **único control del menú lateral con `aria-expanded`** en
  móvil y su valor refleja el estado. La **campana de la 016 conserva el suyo** para su diálogo.
- El panel móvil expone `role="dialog"`, `aria-modal="true"` y un nombre accesible; no duplica el
  nombre de la navegación ni de la marca.
- El **botón de cierre** del panel tiene nombre accesible propio y **no** lleva `aria-expanded`.
- El **toggle interno del sidebar no se pinta en móvil**; en tablet/escritorio conserva su nombre
  accesible actual «Mostrar u ocultar el menu lateral», que la suite existente busca por ese texto.
- El foco es visible en todos los controles; el foco inicial y el retorno están definidos.
- El panel no se anuncia dos veces: la marca expone un solo nombre por unidad y la navegación
  conserva su `aria-label`.
- Se respeta `prefers-reduced-motion`: sin animación de apertura/cierre cuando el usuario la reduce.

### 5.4 Redimensionado y rotación

- **Entrar a móvil** con el panel abierto o la barra expandida: el panel queda cerrado; no queda
  fondo, foco atrapado ni scroll bloqueado; si el foco estaba dentro del panel, pasa al disparador.
- **Salir de móvil**: se aplica el estado del tramo nuevo (tablet compacto; escritorio expandido).
- **Dentro de un tramo**: se conserva la elección del usuario (colapsar/expandir en tablet o
  escritorio).
- **Sin estados residuales**: no quedan dos paneles, dos fondos ni dos `aria-expanded` **del menú**.

### 5.5 Cabecera y contenido

- **Móvil**: una fila con disparador, **título visible y truncado con elipsis** (texto completo en
  el DOM) y campana **solo para A/B/S fuera de `/control`**; la marca permanece en el sidebar/panel
  y los badges de contexto viven en el panel; sin recortes; padding lateral reducido.
- **Tablet**: cabecera como hoy, con el título y los badges; la marca sigue en el sidebar; el panel
  compacto deja más ancho.
- **Escritorio**: cabecera como hoy; `<h1>`, badges y la campana de A/B/S como último hijo de la
  zona derecha; el Superadmin no recibe campana; la marca sigue en el sidebar.
- **Contenido**: el `main` scrollea internamente como hoy; no se agrega scroll de página; el padding
  baja en móvil y se conserva en escritorio.
- **Altura**: el shell usa `height: 100dvh` con respaldo `100vh`; la verificación de AC-22 se hace
  contra `visualViewport`, para que la barra del navegador móvil no tape la parte inferior.

### 5.6 Reglas de las vistas (Fase B)

- **Sin overflow horizontal de página** en 320, 375, 768, 1024 y 1366 px.
- **Medición obligatoria**: en cada F-xx se mide `document.documentElement`, el `<main>` (o el
  contenedor raíz de la vista cuando no hay shell) y el elemento raíz de la vista (`app-*` o
  `#panel-existencias`/`#panel-gestion`): todos deben cumplir `scrollWidth <= clientWidth`.
- **Contenido cortado (definición operativa)**: un elemento cuyo `getBoundingClientRect()` excede el
  `clientWidth` de su ancestro con `overflow-x` distinto de `visible` sin que exista un ancestro con
  `overflow-x: auto|scroll` que lo contenga; o una acción primaria cuyo centro queda fuera del
  `visualViewport` y no se alcanza con el scroll de un contenedor permitido. «Se ve bien» no es
  criterio.
- **Tablas**: conservan su estructura y su encabezado; el scroll horizontal vive dentro del
  contenedor de la tabla, no en la página.
- **Grillas**: una columna en móvil; las columnas de escritorio se recuperan en `md`/`lg`/`xl` según
  la vista.
- **Formularios**: una columna en móvil; etiquetas e inputs a ancho completo; botones que envuelven.
- **Kanban**: columnas apiladas en móvil, sin tarjetas cortadas.
- **KPI**: una o dos columnas en móvil; cuatro en escritorio; sin cifras ni etiquetas recortadas.
- **Diálogos**: caben en 320/375 px, con scroll interno y sin quedar por debajo del panel móvil.
- **Login y acceso denegado**: caben a 320 px sin scroll horizontal.

### 5.7 Invariantes

- Ninguna ruta, ítem de menú, rol, capacidad o permiso cambia.
- Ningún texto visible cambia salvo el mínimo para el layout; los nombres accesibles existentes se
  conservan.
- Ningún endpoint, DTO, tabla, columna, semilla o versión de esquema cambia.
- La paleta, los iconos, la marca y los wrappers de la 029 se conservan.
- No se agrega ninguna dependencia.

## 6. Criterios de aceptación

Cada criterio se numera `AC-n` y se verifica con la evidencia que se indica. Los AC de la Fase B
(AC-14 a AC-16) forman parte firme del alcance (decisión del usuario, 07/Dic/2026).

### Bloque A — Escritorio y tablet

- [x] **AC-1** DADO un usuario autenticado en un viewport de **1024 px o más**, CUANDO carga la
      aplicación, ENTONCES el panel lateral está en el flujo, **expandido por defecto** (iconos y
      etiquetas), el botón de alternancia lo colapsa a **solo iconos** y lo vuelve a expandir **sin
      fondo ni superposición**; al colapsar, `main.clientWidth` aumenta en el ancho que cede el panel
      (256 − 80 = 176 px) y `main.scrollWidth <= main.clientWidth`; al expandir vuelve al ancho
      anterior; se conservan la **marca del sidebar**, el nombre accesible «CompuStock ERP», la
      identidad, el cierre de sesión, los badges de contexto y la campana **de los roles que la
      reciben (A/B/S, fuera de `/control`)** como último hijo de la zona derecha de la cabecera.
  - **Verificación prevista:** suite de la shell con el doble de `matchMedia` en escritorio;
    medición de `main.clientWidth`/`scrollWidth` a 1024 y 1366 px; comparación con el comportamiento
    actual.
  - **Evidencia (07/Dic/2026):** suite de la shell con `matchMedia` en escritorio (expandido, toggle
    256→80, `main` +176 px, `scrollWidth <= clientWidth`); manual en 4200 a 1024 y 1366 (barra
    256 px expandida, toggle, badges en cabecera y campana A/B/S), sin overflow; humo en 8080 a
    1366 con barra 256 y badge en cabecera.

- [x] **AC-2** DADO un viewport de **1024 px o más**, CUANDO el usuario colapsa el panel y recarga
      la página, ENTONCES el panel vuelve a aparecer **expandido** (el estado no se persiste) y el
      toggle conserva su nombre accesible y su `aria-expanded` correcto.
  - **Verificación prevista:** caso de suite de recarga/estado inicial; inspección de
    `aria-expanded`; recorrido en 4200.
  - **Evidencia:** suite de estado inicial (cada montaje arranca expandido, sin persistencia) e
    inspección de `aria-expanded`; montaje manual a 1024/1366: el panel aparece expandido.

- [x] **AC-3** DADO un viewport de **768 px (base de la matriz)** o **1023 px (sonda de borde
      declarada en §7.1)**, CUANDO carga la aplicación, ENTONCES el panel está en el flujo,
      **compacto por defecto** (solo iconos, ~80 px), el toggle lo expande a etiquetas (~256 px) **en
      el flujo y lo vuelve a compactar**, no hay fondo, ni trampa de foco, ni superposición, y
      `main.scrollWidth <= main.clientWidth`.
  - **Verificación prevista:** casos de suite con el doble de `matchMedia` a 768 y 1023 px (clases y
    estado); recorrido visual a 768 y 1023 px.
  - **Evidencia:** suite con `matchMedia` a 768 y 1023 (compacta, toggle 80→256→80, sin backdrop);
    manual a 768 (barra 80 px, toggle 80→256→80, sin backdrop); 1023 queda cubierto por la suite.

### Bloque B — Móvil

- [x] **AC-4** DADO un viewport de **320 o 375 px**, CUANDO se carga una ruta autenticada,
      ENTONCES el panel lateral **no ocupa ancho en el flujo** (no hay columna de 256 ni de 80 px),
      está **cerrado** y fuera del orden de tabulación, el contenido ocupa el ancho disponible, y
      `document.documentElement.scrollWidth <= clientWidth` y `main.scrollWidth <= clientWidth`.
  - **Verificación prevista:** caso de suite con el doble de `matchMedia` en móvil; medición de
    `scrollWidth`/`clientWidth` en 4200; recorrido a 320 y 375 px.
  - **Evidencia:** suite en `movil` (sin columna ni `aside` en flujo, cerrado, fuera de tabulación,
    `scrollWidth <= clientWidth`); manual a 320/375: `doc` y `main` = ancho del viewport, menú
    cerrado.

- [x] **AC-5** SI el usuario activa el control de menú en móvil, ENTONCES el panel se muestra
      **superpuesto** desde el borde izquierdo, con ancho **≤ 85 % del viewport y ≤ 18 rem**, por
      encima del contenido y con un **fondo oscurecido**; muestra las etiquetas completas de la
      navegación y, si su contenido excede el alto visible, scrollea internamente sin mover el
      fondo.
  - **Verificación prevista:** caso de suite de apertura (rol, `aria-expanded`, fondo, ancho
    máximo); recorrido a 320 y 375 px; inspección de `getBoundingClientRect`.
  - **Evidencia:** suite de apertura (`aria-expanded`, backdrop, ancho máximo); manual a 320
    (panel 272 px, 85 %) y 375 (288 px, 76,8 %), superpuesto con backdrop, scroll interno y fondo
    bloqueado; cumple ≤ 85 % y ≤ 18 rem.

- [x] **AC-6** DADO el panel móvil abierto, ENTONCES se cierra al pulsar el **fondo**, al pulsar
      **Escape**, al pulsar su **botón de cierre** y al activar **cualquier enlace de navegación**;
      en los cuatro casos el **disparador** queda con `aria-expanded="false"`, el foco vuelve al
      control que abrió el panel (o al control equivalente si la ruta cambió) y no queda ningún
      elemento enfocable del panel en el orden de tabulación.
  - **Verificación prevista:** casos de suite para cada mecanismo; recorrido de teclado; inspección
    del foco activo.
  - **Evidencia:** suite de los cuatro mecanismos; manual a 320/375: cierre por Escape, fondo, botón
    y enlace, `aria-expanded="false"` y foco devuelto al disparador en los cuatro casos.

- [x] **AC-7** DADO el panel móvil abierto, ENTONCES el contenedor expone `role="dialog"`,
      `aria-modal="true"` y un nombre accesible; el foco entra en el panel al abrir; **Tab y
      Shift+Tab ciclan dentro**; el contenido de fondo queda inerte; el **disparador es el único
      control del menú lateral con `aria-expanded`** (el toggle interno no se pinta y el botón de
      cierre no lleva el atributo) y expone `aria-controls`; la **campana de la 016 conserva su
      propio `aria-expanded`** para su diálogo; los nombres accesibles son únicos (la marca no se
      anuncia dos veces y el botón de cierre tiene nombre propio).
  - **Verificación prevista:** caso de suite de ARIA y foco; recorrido con teclado; revisión de
    nombres accesibles y de la ausencia de un segundo `aria-expanded` **del menú** en el DOM móvil
    (la campana se excluye del selector).
  - **Evidencia:** suite de ARIA y trampa de foco (Tab/Shift+Tab ciclan); manual: `role="dialog"`,
    `aria-modal="true"`, nombre accesible, foco inicial en «Cerrar menú de navegación»,
    `aria-controls` en el disparador y la campana conserva su propio `aria-expanded`.

- [x] **AC-8** DADO el panel móvil abierto, CUANDO se usa la rueda, el gesto táctil o PageDown,
      ENTONCES el contenido de fondo **no se desplaza**; CUANDO se cierra el panel, la posición de
      scroll del contenido es la misma que antes de abrirlo.
  - **Verificación prevista:** caso de suite (clase/estado de bloqueo y restauración); recorrido a
    320/375 px.
  - **Evidencia:** suite de bloqueo (`overflow-y-hidden`/`overflow-y-auto` al abrir y cerrar); la
    restauración de la posición de scroll se verificó en vivo en 4200/8080. La suite no mide
    `scrollTop`.

### Bloque C — Cabecera, navegación y transiciones

- [x] **AC-9** DADO un viewport de **320 o 375 px**, ENTONCES la cabecera no recorta contenido y su
      composición visible, **según el rol**, es:
      - **siempre**: el disparador del menú y el **título de la aplicación visible y truncado con
        elipsis en una línea** (el texto completo permanece en el DOM y en el nombre accesible; **no
        se usa `sr-only` como sustituto**);
      - **solo para Administrador, Bodeguero y Solicitante, fuera de `/control`**: la campana de
        notificaciones;
      - **Superadmin**: sin campana; su contexto «Todas las instituciones» se consulta en el panel.

      Además, `header.scrollWidth <= header.clientWidth`; la **marca no está en la cabecera**
      (permanece en el sidebar/panel en todos los tramos) y los **badges de institución, sede y
      departamento** se consultan en el panel.
  - **Verificación prevista:** caso de suite del DOM de la cabecera para A/B/S y Superadmin;
    medición de `scrollWidth`; recorrido a 320 y 375 px; inspección de la marca y los badges en el
    panel.
  - **Evidencia:** suite del DOM de cabecera para A/B/S y Superadmin; manual a 320/375: título
    visible truncado en una línea, campana solo A/B/S, Superadmin sin campana, badges y marca en el
    panel y cabecera sin overflow.

- [x] **AC-10** DADO un viewport de **768 px o más**, ENTONCES el `<h1>` «Sistema de Gestión de
      Insumos», los badges «Institución:», «Sede:» y «Departamento:» (con sus prefijos `sr-only`) y
      la campana, **cuando está presente**, como **último hijo** de la zona derecha de la cabecera
      se conservan como hoy; la campana solo se pinta para A/B/S fuera de `/control` y el Superadmin
      no la recibe; **la marca no se añade a la cabecera**; la 031 no reabre la expectativa de la
      029 AC-16.
  - **Verificación prevista:** suite de la shell; comparación del DOM de la cabecera a 768 y
    1366 px con A/B/S y Superadmin.
  - **Evidencia:** suite de la shell (orden de la zona derecha); manual a 768/1024/1366: `<h1>`,
    badges y campana presentes; la marca no está en la cabecera.

- [x] **AC-11** EN móvil, cada enlace que el rol tiene permitido aparece en el panel y **navega**;
      al activarlo el panel se cierra y la vista destino se renderiza; los enlaces no permitidos no
      aparecen; **no existe una segunda copia de la navegación** en el DOM y la visibilidad por rol
      es la misma que en escritorio.
  - **Verificación prevista:** casos de suite con los cuatro roles; recorrido de navegación
    completa a 320 px; conteo de enlaces y de `nav`.
  - **Evidencia:** suite en escritorio con los cuatro roles (visibilidad de enlaces y un solo `nav`);
    la navegación móvil se verificó manualmente a 320/375: al activar un enlace el panel se cierra y
    la vista destino se renderiza, sin segunda copia de la navegación.

- [x] **AC-12** EN móvil, el panel muestra el **contexto institucional** (institución, sede y
      departamento cuando correspondan) y el **bloque de identidad** (nombre, correo y rol) y el
      cierre de sesión; los valores son los mismos de `/auth/me`; cada dato tiene un solo nombre
      accesible y el cierre de sesión funciona.
  - **Verificación prevista:** caso de suite con identidad completa; recorrido con Bodeguero,
    Solicitante y Superadmin (contexto «Todas las instituciones»); inspección de nombres accesibles.
  - **Evidencia:** suite con identidad completa y cierre de sesión; manual con A/B/S y Superadmin:
    contexto institucional y bloque de identidad en el panel, «Todas las instituciones» para
    Superadmin.

- [x] **AC-13** CUANDO se cruza **767→768 px o 1023→1024 px** en cualquier dirección con el panel
      abierto o expandido, ENTONCES el estado se recalcula **sin fondo residual, sin bloqueo de
      scroll, sin foco atrapado y sin panel duplicado**; al entrar a móvil el panel queda cerrado; al
      entrar a escritorio se aplica el estado de escritorio (expandido).
  - **Verificación prevista:** casos de suite que simulan el cambio de `matchMedia` con el doble de
    D-9, restaurado en `afterEach`; recorrido de redimensionado en 4200; inspección de clases y
    `aria-expanded`.
  - **Evidencia:** suite con el doble de `matchMedia` en 767→768 y 1023→1024 (sin fondo residual,
    bloqueo, foco atrapado ni panel duplicado); los tramos se recorrieron manualmente a 320/375,
    768 y 1024/1366. La **transferencia de foco** tiene cuatro casos con `fakeAsync`/`tick()`:
    panel→toggle, aside→disparador, 1023→1024 y 1024→1023 con foco en el toggle, y foco externo
    (campana) que no se roba.

### Bloque D — Vistas (Fase B)

- [x] **AC-14** DADO un viewport de **320 o 375 px**, para **cada** superficie **F-01…F-21** de la
      tabla canónica §3.1, en el rol o condición que indica la matriz §7.1, ENTONCES:
      a) `document.documentElement.scrollWidth <= document.documentElement.clientWidth`;
      b) el `<main>` (o el contenedor raíz de la vista cuando no hay shell) cumple
         `scrollWidth <= clientWidth`;
      c) el **elemento raíz de la vista** indicado en §7.1 (`app-*` o `#panel-existencias`/
         `#panel-gestion`) cumple `scrollWidth <= clientWidth`;
      d) no hay **contenido cortado** según la definición operativa de §5.6 y la **acción primaria**
         de la vista (la que su spec de feature define como CTA) está dentro del `visualViewport` o
         se alcanza con el scroll interno permitido.

      **Cada F-xx es una verificación independiente** en la evidencia; no se agrupan inventario,
      administración, compras, control ni login en una sola casilla.
  - **Verificación prevista:** recorrido manual con medición de `scrollWidth`/`clientWidth` en las
    tres capas (documento, `main` y raíz) para cada F-xx; casos de suite de clases de layout donde
    sea posible; matriz §7.1; la evidencia se registra como tabla **F-01…F-21**, una fila por
    superficie con su resultado en 320 y 375; registro de excepciones.
  - **Evidencia (07/Dic/2026):** recorrido manual en 4200 a **375 px** por superficie y rol de
    §7.1, más suite a **320/288** de las raíces §7.1. F-11 y F-14 están **vacías en la semilla**
    (layout sin desborde; overlays acreditados por tests a 320/288). **Limitación declarada:** la
    medición manual fue a 375, no a 320; 320/288 quedan cubiertos por la suite.

    | F-id | Rol/condición | Manual 375 | Suite 320/288 |
    |---|---|---|---|
    | F-01 | sin sesión | OK | OK |
    | F-02 | A y B (S no manual) | OK | OK (raíz) |
    | F-03 | A/B/S | OK | OK |
    | F-04 | A | OK | OK |
    | F-05 | A (B/S no manual) | OK | OK (raíz) |
    | F-06 | A/B/S | OK | OK |
    | F-07 | A/S (B no manual) | OK | OK (raíz) |
    | F-08 | A | OK | OK |
    | F-09 | A | OK | OK |
    | F-10 | A | OK | OK |
    | F-11 | A | **vacía** | OK (overlays 320/288) |
    | F-12 | A | OK | OK |
    | F-13 | A | OK | OK |
    | F-14 | B | **vacía** | OK (overlay 320/288) |
    | F-15 | sin sesión | OK | OK |
    | F-16 | Superadmin | OK | OK |
    | F-17 | Superadmin | OK | OK |
    | F-18 | Superadmin | OK | OK |
    | F-19 | Superadmin | OK | OK |
    | F-20 | Superadmin | OK | OK |
    | F-21 | S | OK | OK |

    En todas las celdas medidas: `documentElement`, `main` (o raíz de la vista) y la raíz §7.1
    cumplen `scrollWidth <= clientWidth`; sin contenido cortado y CTA alcanzable según la auditoría
    de T8–T14. F-07 con Bodeguero no se pudo medir en el navegador (no había sesión de Bodeguero
    disponible); se mantiene la excepción aceptada.

- [x] **AC-15** EN móvil, las **tablas anchas** conservan su estructura y su encabezado y se
      desplazan horizontalmente **dentro de su contenedor**, sin producir scroll de página y sin
      convertirse en tarjetas; el **kanban** apila sus columnas; los **formularios** pasan a una
      columna con campos a ancho completo y botones que envuelven; los **KPI** no recortan cifras ni
      etiquetas.
  - **Verificación prevista:** recorrido visual de las vistas de la Fase B a 320/375 px; casos de
    suite de clases (`overflow-x-auto`, `grid-cols-1`) donde existan.
  - **Evidencia:** manual a 375 de las vistas de Fase B: tablas con `overflow-x-auto` sin scroll de
    página, kanban apilado, formularios a una columna y KPI sin recorte; suite de clases donde
    aplica. Sin conversión de tablas a tarjetas.

- [x] **AC-16** EN móvil, los diálogos existentes (campana de notificaciones, alta/edición de pedido)
      y los overlays de compras `fixed inset-0 z-30` de `lista-ordenes` (facturación y cancelación)
      y `recepcion-bodega` (confirmación de recepción) caben en 320/375 px, con scroll interno y sin
      desbordar la página. **Secuencia con el panel:** si un diálogo/overlay modal cubre el fondo, el
      disparador no se alcanza con el puntero y el panel no se abre por encima; si el panel está
      abierto, se cierra antes de abrir un diálogo/overlay; un diálogo abierto no queda por debajo
      del panel.
  - **Verificación prevista:** recorrido de la campana, de un modal de pedido y de los tres overlays
    de compras a 320/375 px; inspección de `scrollWidth` y de la capa superior; prueba de la
    secuencia panel→diálogo y diálogo→panel.
  - **Evidencia:** suite a 320/288 de los tres overlays (ancho y alto acotados con scroll interno) y
    del modal de alta/edición; manual a 375: campana y modal de pedido caben. Los overlays de compras
    no se pudieron abrir manualmente porque F-11/F-14 están vacías en la semilla; quedan acreditados
    por la suite. La secuencia panel→diálogo y diálogo→panel no deja capas cruzadas.

### Bloque E — Calidad, pruebas y cierre

- [x] **AC-17** La **suite de frontend queda en verde**: se conservan todas las aserciones de
      comportamiento de la shell (marca, iconos, toggle, identidad, badges, campana y roles) y se
      agregan casos de móvil, tablet y escritorio; los casos que dependen del ancho **controlan el
      tramo con el doble de `matchMedia` de D-9 y lo restauran** (no se usa el viewport de Karma);
      no se elimina ni se omite ningún caso para hacer pasar la suite.
  - **Verificación prevista:** `npx ng test --watch=false --browsers=ChromeHeadless` (con
    `CHROME_BIN` apuntando a Edge en esta máquina); revisión del diff de la suite; conteo de
    `SUCCESS`/`FAILED`.
  - **Evidencia (07/Dic/2026):** `npx ng test --watch=false --browsers=ChromeHeadless` →
    **1051 SUCCESS / 0 FAILED** (55 specs); ningún caso eliminado ni omitido; los casos de ancho
    usan el doble de `matchMedia` restaurado en `afterEach`.

- [x] **AC-18** `ng build` compila sin errores ni advertencias de presupuesto; el bundle inicial
      queda **≤ 400 kB**; `package.json` y el lockfile **no incorporan dependencias nuevas**;
      `tsc` y la suite quedan en verde.
  - **Verificación prevista:** `ng build`; lectura de la tabla de bundles; `git diff` de
    `package.json`/lockfile; `npm ls` de las dependencias vigiladas.
  - **Evidencia (07/Dic/2026):** `ng build` sin errores ni advertencias de presupuesto; `tsc` verde;
    `package.json`/lockfile sin cambios (`git diff` vacío). **Excepción aprobada:** Initial total
    **403,58 kB**, 3,58 kB sobre los ≤400 kB (aprobada por el usuario el 07/Dic/2026; la corrección
    de foco sumó 0,70 kB sobre 402,88 kB); el número no se maquilla.

- [x] **AC-19** Los controles nuevos (disparador del menú y botón de cierre) tienen un **área táctil
      mínima de 44×44 CSS px**, sin «o equivalente»; los ítems de navegación conservan una altura de
      al menos 44 px; el contraste cumple **AA**: texto visible del título y del panel ≥ 4.5:1, e
      icono del disparador/cierre ≥ 3:1 contra su fondo, y panel vs backdrop ≥ 3:1 o borde/sombra
      visible; todo el flujo del panel se completa **solo con teclado**, con foco visible; se
      respeta `prefers-reduced-motion` (sin animación de apertura/cierre cuando el usuario la
      reduce).
  - **Verificación prevista:** medición de cajas en el DOM; ratios de contraste con la herramienta
    del navegador o axe/Lighthouse, registrados en la evidencia; recorrido de teclado y de
    emulación de movimiento reducido; revisión de `focus-visible`.
  - **Evidencia (07/Dic/2026):** cajas de 44×44 en disparador y cierre a 320/375; ítems de
    navegación ≥44 px; contraste AA: disparador 10,35:1, título 17,85:1, cierre 7,87:1, enlace
    activo 8,36:1, panel/backdrop 3,69:1; flujo de teclado (Tab, Shift+Tab, Escape y foco devuelto)
    en la suite y el recorrido; `motion-reduce:transition-none` verificado en la suite.

- [x] **AC-20** El recorrido funcional en **4200** con los cuatro roles y los dos logins sin sesión,
      **según la matriz §7.1**, a **320, 375, 768, 1024 y 1366 px**, confirma: el panel se comporta
      según el tramo, no hay overflow horizontal, la navegación completa funciona, los badges se
      consultan en el panel en móvil, la **campana aparece solo para A/B/S fuera de `/control`** y
      el **Superadmin no la recibe** (su contexto se consulta en el panel), los diálogos/overlays
      caben y la consola no muestra errores.
  - **Verificación prevista:** recorrido manual del usuario (o del implementador con evidencia);
    capturas o confirmación textual por viewport y rol; consola limpia.
  - **Evidencia (07/Dic/2026):** recorrido en 4200 con A/B/S y Superadmin y los dos logins sin
    sesión, a **320/375/768/1024/1366**, según §7.1: panel por tramo, sin overflow, navegación
    completa, badges en el panel, campana solo A/B/S, Superadmin sin ella, diálogos dentro del
    viewport y consola sin errores (solo el aviso de desarrollo de Clerk). El 403 de
    `/api/v1/eventos/` del Superadmin se corrigió (hub acotado a A/B/S fuera de `/control`). El
    **8080** sirvió el mismo bundle (hash idéntico) y el humo de Superadmin a 375/1366 confirmó el
    menú y una vista de negocio.

- [x] **AC-21** El **8080** refleja la feature tras reconstruir la imagen
      (`docker compose -f docker-compose.yml build frontend` + `up -d --force-recreate frontend`):
      el build servido es el nuevo (hash distinto) y el humo a 320 y 1366 px confirma el menú y una
      vista de negocio. `docs/spec/stack.md` documenta la regla responsive y, al cierre, se
      actualizan `MEMORY.md` y `roadmap.md`. No hay cambios en `backend/`, `database/`, API, matriz
      (77) ni `/openapi.json` (79); `pytest` sigue en verde.
  - **Verificación prevista:** reconstrucción de la imagen con id y hash del bundle; humo
    autenticado en 8080; grep de la regla en `stack.md`; `git diff` de `backend/` y `database/`
    (vacío); `pytest` como regresión.
  - **Evidencia (07/Dic/2026):** imagen `4f3f97f15426` (sha256
    `4f3f97f154265320df6bf858c936dcd12e057fc5f8022b2bd985e46d455f4c2f`), contenedor
    `09569b83a5c2`, healthy; bundle servido `main-NZ57TJZ5.js` (43 472 bytes, SHA-256
    `12760FFA30727FE56B8AAD0733ABD1A88B55EA8EECDB356A25DF3EBC43C716D4`) idéntico al local; `/`,
    `/login` y `/control/dashboard` → 200; humo con Superadmin a 375 y 1366 sin overflow. El
    **reviewer verificó además 8080 a 320** con Superadmin: panel de 272 px, sin overflow y sin
    403. `stack.md` §1.6 documenta la regla; `MEMORY.md`/`roadmap.md` actualizados (pendientes de
    `@reviewer`); `backend/` y `database/` sin cambios; `pytest` **2635 passed / 145 skipped / 0
    failed**.

- [x] **AC-22** DADO un viewport móvil de **375×667** con barra de navegador simulada, ENTONCES el
      shell usa **`height: 100dvh` con respaldo `100vh`**; el borde inferior del `<main>` queda
      dentro del `visualViewport` y el último control de la vista es alcanzable sin quedar tapado.
      Si la medición no es posible en Karma, se acredita con la evidencia manual exacta de §7.2.
  - **Verificación prevista:** inspección de la altura computada del shell; medición de
    `main.getBoundingClientRect().bottom` contra `window.visualViewport.height` en 375×667 con la
    barra visible y oculta; recorrido del último control de una vista larga.
  - **Evidencia (07/Dic/2026, 4200):** a 375×667 el shell y `main` miden **667,2 px**; a 375×611
    (barra simulada) **611,2 px**; `main.bottom <= visualViewport.height`, sin scroll de página y
    último control alcanzable.

## 7. Restricciones y evidencia

1. **Solo frontend.** Nada de `backend/`, `database/`, API, DTO, matriz de permisos, autenticación
   ni Clerk.
2. **Solo Tailwind.** Nada de CSS quemado ni `styles: []`; nada de estilos inline salvo valores
   calculados que Tailwind no pueda expresar (y se justifican en el plan); sin `NgModule`; estado
   con `signal()`/`computed()`; `inject()`; componentes `standalone` y `OnPush` donde aplique.
3. **Iconos y marca solo vía catálogo + wrapper** (029): `app-icono` con la escala 16/20/28 y
   `app-marca` con sus variantes. **La 031 no necesita iconos nuevos**: `menu` y `cerrar` ya existen
   en el catálogo. Si apareciera uno, se tramita como enmienda de la 029; la 031 no modifica el
   catálogo.
4. **Sin dependencias nuevas.** `package.json` y el lockfile no cambian; no se instala
   `@angular/cdk` ni ningún kit de UI en esta feature.
5. **Sin cambios de rutas, ítems de menú, textos visibles ni visibilidad por rol.** El panel móvil
   reutiliza la navegación existente.
6. **Sin rediseño visual**: se conservan la paleta, la tipografía, la marca, los iconos y la
   jerarquía de las vistas.
7. **La suite no se debilita.** No se eliminan casos ni se cambian aserciones de comportamiento para
   hacer pasar la feature; el tramo se controla con el doble de `matchMedia` (D-9), no con el
   viewport de Karma, y los cambios de expectativa se documentan y se justifican.
8. **Cierre en los dos puertos.** 4200 es el recorrido funcional; 8080 exige reconstruir la imagen
   (el frontend no se actualiza solo). Sin capturas, se acepta confirmación textual con viewport y
   rol.
9. **Verificación por viewport.** La evidencia declara la matriz §7.1: anchos base 320, 375, 768,
   1024 y 1366, más las sondas de borde 767/768 y 1023/1024 para AC-13; el rol de cada F-xx; no se
   acepta «se ve bien» sin ancho ni sin medición.
10. **La 030 no se toca.** El despliegue de la demostración sigue siendo su spec; la 031 no cambia
    variables, runbook ni proveedores. La 015 conserva su orden.

### 7.1 Matriz de evidencia rol × vista

Es la misma lista F-01…F-21 de §3.1 y la que usa AC-14. La matriz de producto usa **320, 375, 768,
1024 y 1366 px**; la **Fase B** mide cada celda ● a **320 y 375** (AC-14), y el shell y la
navegación se recorren a los cinco anchos (AC-1, AC-3, AC-4 y AC-20). Las sondas de borde
**767/768** y **1023/1024** se usan en AC-13. Las celdas vacías no se recorren en esta matriz: las
superficies de un solo rol se prueban con ese rol y F-21 usa a S como caso representativo de
denegación.

| F-id | Superficie | Raíz de la vista | Sin sesión | A | B | S | Superadmin | Campana |
|---|---|---|---|---|---|---|---|---|
| **F-01** | Login institucional | `app-login` | ● | | | | | n/a |
| **F-02** | Dashboard | `app-dashboard` | | ● | ● | ● | | sí |
| **F-03** | Inventario · Existencias | `app-inventario` + `#panel-existencias` | | ● | ● | ● | | sí |
| **F-04** | Inventario · Gestión del catálogo | `app-inventario` + `#panel-gestion` | | ● | | | | sí |
| **F-05** | Detalle de producto | `app-producto-detalle` | | ● | ● | ● | | sí |
| **F-06** | Tablero de pedidos | `app-tickets` | | ● | ● | ● | | sí |
| **F-07** | Detalle del pedido | `app-ticket-detalle` | | ● | ● | ● | | sí |
| **F-08** | Administración · Sedes | `app-administracion-sedes` | | ● | | | | sí |
| **F-09** | Administración · Departamentos | `app-administracion-departamentos` | | ● | | | | sí |
| **F-10** | Administración · Usuarios | `app-administracion-usuarios` | | ● | | | | sí |
| **F-11** | Órdenes de compra | `app-compras-lista-ordenes` | | ● | | | | sí |
| **F-12** | Compras · Necesidades | `app-compras-necesidades` | | ● | | | | sí |
| **F-13** | Alta/edición de orden | `app-compras-nueva-orden` | | ● | | | | sí |
| **F-14** | Recepción de bodega | `app-compras-recepcion-bodega` | | | ● | | | sí |
| **F-15** | Login del portal de control | `app-control-login` | ● | | | | | n/a |
| **F-16** | Alta de institución | `app-alta-institucion` | | | | | ● | no |
| **F-17** | Dashboard SaaS | `app-control-dashboard-saas` | | | | | ● | no |
| **F-18** | Instituciones | `app-control-instituciones` | | | | | ● | no |
| **F-19** | Capacidades institucionales | `app-control-capacidades` | | | | | ● | no |
| **F-20** | Administradores institucionales | `app-control-administradores` | | | | | ● | no |
| **F-21** | Acceso denegado | `app-acceso-denegado` | | | | ● | | sí |

**A** = Administrador, **B** = Bodeguero, **S** = Solicitante. **Campana:** se rige por la 016
(`!portalControl && puedeVerTickets`): A/B/S la reciben en las superficies autenticadas fuera de
`/control`; el Superadmin no la recibe nunca; en los logins sin sesión no hay shell. El Superadmin
muestra su contexto «Todas las instituciones» en el panel, no en la cabecera móvil. F-21 es el
intento de S a `/administracion`, que el guard deriva a `/acceso-denegado`.

### 7.2 Evidencia manual de altura visible (AC-22)

La altura no se puede acreditar en Karma porque el viewport no simula la barra del navegador. La
evidencia manual exacta es:

1. Abrir **4200** en Edge/Chrome con DevTools en modo dispositivo, **375×667**, con la barra de URL
   visible.
2. En una vista larga (F-06 o F-10), registrar:
   - `window.visualViewport.height`;
   - `main.getBoundingClientRect().bottom`;
   - la altura computada del shell (`100dvh` con respaldo `100vh`).
3. Criterio: `main.getBoundingClientRect().bottom <= window.visualViewport.height`; el último
   control de la vista es visible y clickeable sin scroll de página; el shell no excede el área
   visible.
4. Repetir con la barra oculta y, si está disponible, a 320×568.
5. Registrar los valores y una captura o confirmación textual por caso. Si el navegador no soporta
   `dvh`, se declara y se usa el respaldo `100vh`; la limitación queda en la evidencia.

## 8. Riesgos e impacto

### 8.1 Riesgos

- **R-1 — El viewport de Karma (800×600) no es evidencia de producto.** La suite actual afirma el
  panel expandido inicial; con tablet compacto dejaría de ser cierta por el ancho, no por una
  regresión. **Mitigación:** controlar el tramo con el doble de `matchMedia` (D-9), **simular
  escritorio** en esos casos y usar la matriz §7.1 como evidencia de producto; no relajar las
  aserciones.
- **R-2 — Duplicar la navegación o los badges.** Una «versión móvil» del menú duplicaría enlaces,
  nombres accesibles y visibilidad por rol. **Mitigación:** una sola navegación; el contexto móvil
  se muestra en un bloque del panel, no en una segunda copia del menú; revisar que no haya dos
  nombres accesibles para el mismo dato.
- **R-3 — `contain:paint` y el panel superpuesto.** La shell recorta lo que no está en la capa
  superior; la campana ya necesitó `<dialog>` modal por eso. **Mitigación:** usar la capa superior
  (o mover el panel fuera del contenedor con `contain:paint`) y verificarlo en 4200/8080.
- **R-4 — Trampa de foco artesanal.** Implementar a mano el ciclo de Tab es propenso a errores.
  **Mitigación:** apoyarse en el `<dialog>` modal nativo o en una lógica probada; casos de teclado
  en la suite y recorrido manual.
- **R-5 — 320 px es un ancho extremo.** Alguna vista puede necesitar más que un ajuste de clases
  (por ejemplo, una tabla de muchas columnas o un formulario denso). **Mitigación:** permitir scroll
  interno de la tabla; si hace falta rediseño, declararlo y diferirlo; no ocultar información para
  «hacerlo pasar».
- **R-6 — Desborde de alcance.** «Que todo el sistema sea responsivo» puede crecer sin límite.
  **Mitigación:** Fase B acotada a F-01…F-21; lo que exceda, se declara.
- **R-7 — Viewport emulado no es un dispositivo real y `100vh` puede exceder la altura visible.**
  El emulador no reproduce la barra dinámica del navegador, el teclado en pantalla ni el tacto.
  **Mitigación:** `100dvh` con respaldo `100vh`, verificación contra `visualViewport` (AC-22 y
  §7.2), recorrido manual en un teléfono si está disponible y declaración de la limitación; la
  matriz de navegadores reales sigue siendo deuda (DT-07).
- **R-8 — 8080 con imagen congelada.** El frontend no se actualiza solo. **Mitigación:** reconstruir
  la imagen y comparar hash/id antes del humo (AGENTS.md §8.6).
- **R-9 — Choque con diálogos y overlays existentes.** La campana y los modales de pedido usan
  `<dialog>` y top layer; `lista-ordenes` tiene dos overlays `fixed inset-0 z-30` (facturación y
  cancelación) y `recepcion-bodega` uno (confirmación). Un panel móvil con z-index propio puede
  quedar por encima o por debajo. **Mitigación:** si un diálogo/overlay cubre el fondo, el
  disparador no se alcanza con el puntero y el panel no se abre por encima; si el panel está
  abierto, se cierra antes; verificar la secuencia y la capa en AC-16.

### 8.2 Impacto en la suite y en las vistas existentes

- **Suite de la shell (`app.component.spec.ts`):** es la más afectada. Contiene decenas de
  aserciones sobre el ancho (`w-64`/`w-20`), la ausencia del `aside` sin sesión, el nombre accesible
  del toggle, la marca, los iconos, la identidad, los badges y la campana. Se conservan; los casos
  que dependen del ancho se controlan con el **doble de `matchMedia`** (D-9), no con el viewport de
  Karma, y se agregan los de móvil/tablet. El caso «sin sesión no muestra el marco» sigue siendo
  válido. **800×600 es solo el entorno de Karma y no evidencia de producto.**
- **Specs de vistas:** los cambios de clases pueden afectar consultas por clase o estructura. Se
  revisan los specs de las superficies F-01…F-21 (dashboard, inventario, pedidos, compras,
  administración, control, logins y acceso denegado); no se espera cambio de comportamiento, solo de
  layout.
- **Campana y modales:** no cambian su contrato; se verifica que sigan cabiendo y que el panel móvil
  no los tape.
- **Backend:** sin impacto. `pytest` se corre como regresión, no se modifica ningún test.
- **Documentación de pruebas:** se actualizan `frontend/src/testing/no_funcional/compatibilidad/` y
  `usabilidad/` si la feature agrega cobertura que deba quedar indexada; el índice funcional no
  cambia salvo que se agregue un spec nuevo de shell/vistas.

### 8.3 Impacto en el build

Las utilidades responsive no agregan dependencias; el bundle debería moverse poco. El presupuesto de
cierre se mantiene en **≤ 400 kB** (la 029 cerró en 391,87 kB). Si el cambio de layout obliga a
incluir un componente nuevo, se justifica en el plan y se mide; no se acepta un aumento por una
librería, porque no se instala ninguna.

## 9. Decisiones cerradas (07/Dic/2026)

El usuario respondió las cuatro consultas que quedaban abiertas y fijó además el **título móvil
visible y truncado**. **No quedan preguntas abiertas** para aprobar la spec ni para generar
`plan.md`.

| Consulta | Decisión | Porqué |
|---|---|---|
| **Alcance** | **D-1 y D-8:** la **Fase B completa** entra en la 031: auditoría de desborde a 320/375 px sobre **F-01…F-21** (§3.1), solo desborde, sin rediseño. | El usuario pidió «el sistema», no solo el menú; las vistas ya tienen grillas y tablas con scroll, así que la fase es acotada y verificable. |
| **Móvil (< 768 px)** | **D-4 y D-5:** el panel queda **totalmente fuera del flujo**, **sin riel fijo de iconos**, y se abre como **panel superpuesto** con backdrop, cierre por Escape/backdrop/navegación/botón de cierre, scroll del fondo bloqueado y foco gestionado. | Es la lectura que elimina el ancho robado; un riel de 80 px seguiría comiendo una cuarta parte de un teléfono de 320 px. |
| **Contexto en móvil** | **D-6:** los badges de institución, sede y departamento **se trasladan al panel** junto a la identidad del usuario; la cabecera móvil queda con **título, campana (solo A/B/S fuera de `/control`) y botón de menú**; la **marca permanece en el sidebar/panel** en todos los tramos. | Tres elementos caben sin recortes; el contexto sigue disponible al abrir el panel, donde ya vive la identidad; la marca no se duplica en la cabecera. |
| **Título en móvil** | **D-6:** el título de la aplicación queda **visible y truncado con elipsis** (texto completo en el DOM); **no se usa `sr-only`**. | El usuario lo decidió expresamente; el título identifica la aplicación sin competir con el contexto que se movió al panel. |
| **Tablet / escritorio** | **D-3 y D-4:** **768–1023 px** con barra compacta de solo iconos (~80 px); **≥ 1024 px** con el comportamiento actual, colapsable y **expandido por defecto**. | 768 px es el primer ancho donde 80 px dejan contenido suficiente; 1024 px es el primero donde 256 px dejan 768 px de contenido. |

**Librería (sin cambio, D-2):** no se agrega ninguna dependencia; se usa Tailwind 3.4 +
`window.matchMedia` + `<dialog>` modal nativo. `@angular/cdk` queda como alternativa descartada
porque duplica esas capacidades, agrega un paquete que hay que alinear con Angular 18.2 y no aporta
el layout responsive.

## 10. Trazabilidad con la petición

| Petición del usuario | Dónde se resuelve |
|---|---|
| «que se logre ver responsivo a la pantalla» | AC-3, AC-4, AC-13, AC-14; D-3 |
| «el menú lateral estorba con los demás componentes» | AC-1…AC-8; D-4, D-5 |
| «dejarlo oculto con los puros logos por defecto en el móvil» | AC-4, AC-5, AC-9, AC-12; D-4, D-6 (panel oculto; la marca vive en el panel) |
| «si habrá alguna librería que ayude» | D-2; AC-18 (sin dependencias) |
| «el sistema» (no solo el shell) | Fase B, AC-14…AC-16; D-1, D-8 |
| «no romper lo que ya funciona» | AC-1, AC-10, AC-17, AC-21; D-9 |
