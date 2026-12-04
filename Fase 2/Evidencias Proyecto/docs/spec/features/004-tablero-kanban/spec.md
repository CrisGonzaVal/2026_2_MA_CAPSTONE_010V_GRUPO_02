# Feature 004: Tablero Kanban operativo con columnas por estados

**Estado:** aprobada · **enmienda post-cierre (27/Nov/2026): filtro de periodo y orden del tablero, verificada y cerrada (28/Nov/2026)** — evidencia en [evidencia/README.md](evidencia/README.md) · **enmienda post-cierre (02/Dic/2026): alcance del tablero por sede del Bodeguero** — **aprobada (02/Dic/2026) y verificada y cerrada (03/Dic/2026) con `@reviewer` APROBADO** (AC-31…AC-39 acreditados; AC-40 parcial aceptada) (§9)
**Release:** 1.0 — Sprint 2
**Tipo:** Valor de negocio (operación diaria del bodeguero)

## 1. Problema

El actor **Bodeguero** necesita supervisar el flujo de tickets y moverlos por sus etapas
(`constitucion.md:12`), pero hoy el tablero es una vitrina falsa y el cambio de estado es
inutilizable desde la interfaz. Cinco huecos verificados:

- **El tablero no muestra tickets reales.** Las cuatro columnas y sus tarjetas están
  escritas a mano, y sus nombres de estado (`INGRESADO`, `EN PREPARACIÓN`, `DESPACHADO`,
  `ENTREGADO`) no coinciden con los del catálogo real (`Pendiente`, `EnRevision`,
  `EnCurso`, `Cerrado`). La vista promete una capacidad que no tiene.
- **Nada de la interfaz cambia estados.** La operación de cambio de estado existe en el
  backend, pero ningún control la invoca: un ticket nacido en `Pendiente` se queda ahí
  para siempre salvo que alguien consuma la API a mano.
- **El cambio de estado no valida nada.** Acepta cualquier número como estado — incluso
  uno que no existe — y también saltos del flujo (de `Pendiente` directo a `Cerrado`).
  Silenciosamente, no por error.
- **El cierre depende de un id fijo (4).** Decidir si un ticket se cierra se resuelve
  comparando contra la constante `ESTADO_CERRADO_ID = 4`, que no tiene garantía de que el
  catálogo la respete: si el orden de los estados cambia, los tickets se cierran sin sellar
  fecha. Deuda documentada desde la Feature 001 y heredada por la 003.
- **Tres vocabularios de estados conviven en el proyecto** (catálogo real, datos de prueba
  y tablero de muestra), así que ni los usuarios ni el código se ponen de acuerdo en cómo
  se llama cada etapa.

## 2. Objetivo

Que el tablero muestre **tickets reales, agrupados por los estados reales del catálogo**, y
que el bodeguero pueda moverlos por su flujo con botones que solo ofrecen transiciones
válidas — con errores honestos y sin depender de ids numéricos fijos.

## 3. Alcance

### Dentro

- **Columnas reales**: una columna por cada estado del catálogo, en el orden del flujo,
  visibles siempre aunque no tengan tickets, con su contador.
- **Tarjetas reales**: tickets agrupados por su estado, con asunto, prioridad, solicitante,
  fecha de creación y, si la tienen, fecha de cierre.
- **Transiciones con botones**: avanzar / retroceder un paso por tarjeta, ofreciendo solo
  las transiciones válidas según el flujo.
- **Reglas de transición en el backend**: validar que el estado y el ticket existen y que
  la transición respeta el flujo lineal; rechazar lo demás con errores identificables
  (recurso inexistente / conflicto).
- **Cierre por nombre canónico**: sellar la fecha de cierre cuando el ticket entra al
  estado llamado `"Cerrado"` (sin distinguir mayúsculas), no al comparar un id fijo; todo
  ticket cerrado queda con fecha.
- **Filtros del tablero**: por prioridad y búsqueda de texto en el asunto, aplicados a
  todas las columnas y contadores.
- **Sincronización de la vista**: al aceptarse una transición la tarjeta cambia de columna;
  al crearse un ticket desde el modal aparece en el tablero; ante un rechazo el tablero se
  reconsulta para reflejar el estado real.
- **`listar_tickets`**: orden explícito por `fecha_creacion` descendente y carga de
  `detalles` sin consulta por fila (N+1), tal como lo delegó la 003
  (`003-modal-ticket/spec.md:75-77`); el tablero es su primer consumidor (AC-27).
- **Documentación**: cierre de la fila 004 en el roadmap y corrección de la lista cerrada
  de textos que convierten el id 4 en requisito: comentarios de
  `database/02_datos_semilla.sql`, la nota de `backend/tests/conftest.py`, el comentario de
  `frontend/src/app/features/tickets/tickets.component.ts` y `MEMORY.md` (donde además se
  afirma que la semilla no asigna ids, siendo falso: `02_datos_semilla.sql:223-227` los
  inserta explícitos). Las specs históricas 001 y 003 quedan intactas: son registro, no
  norma (AC-25).

### Fuera

- **Drag & drop**: mover tarjetas arrastrando. Esta versión usa solo botones.
- **Refresco automático**: sin consultas periódicas ni en tiempo real; el tablero se
  actualiza al cargar, al transicionar, al crear y al filtrar.
- **Vista de detalle del ticket**: hacer clic para ver ítems o descripción completa.
- **Permisos por rol**: hasta la Feature 007 todos pueden transicionar (la autenticación es
  decorativa).
  *Nota posterior al cierre: la autenticación decorativa fue superada por la Feature 006
  (Clerk) y la autorización por roles se implementó en la Feature 007.*
- **CRUD de estados**: el catálogo de estados es de solo lectura; no se agregan ni editan
  etapas desde la interfaz.
- **Reabrir tickets cerrados**: el estado terminal no admite retroceso (en el catálogo
  canónico, `Cerrado`).
- **Filtro por solicitante, departamento o sede**: se ve todo el sistema.
- **Despacho con rebaja de stock y auditoría**: es la Feature 005.
- **Modificaciones al formulario de alta**: el formulario de la Feature 003 sigue
  funcionando igual (mismos campos y validaciones). Lo único que cambia relacionado con el
  alta está en el backend: un ticket que nace en `Cerrado` sella su fecha de cierre
  (AC-17), y el ticket recién creado se refleja en el tablero.
- **Concurrencia multiusuario**: sin control de versión; si dos usuarios transicionan el
  mismo ticket casi a la vez, gana la última escritura (límite declarado en §7).
- **Paginación y volúmenes grandes**: el tablero carga el conjunto completo de tickets
  (límite declarado en §7).

## 4. Decisiones

### D-1 — Las columnas salen del catálogo, nunca de nombres escritos a mano

El vocabulario del tablero es el del catálogo de estados y su orden es el orden del flujo.
Ese orden —`estado_id` ascendente— es el mismo que `stack.md` §2 (líneas 128-130) declara
contrato para las listas del catálogo; esta feature lo adopta explícitamente como orden de
columnas y como regla de transición. Si mañana el catálogo cambia
de nombre o agrega una etapa, el tablero la refleja sin reescritura. Esto elimina la
divergencia entre las tres fuentes de vocabulario actuales.

### D-2 — Flujo lineal de un paso, con el último estado como terminal

Las transiciones solo van entre estados contiguos del flujo, en cualquier dirección de un
paso, y el **último estado del orden del catálogo es terminal**: su tarjeta no ofrece
ningún control — ni avanzar (no hay siguiente) ni retroceder (los tickets cerrados no se
reabren). En el catálogo canónico eso es exactamente `Pendiente ↔ EnRevision ↔ EnCurso →
Cerrado`. Saltar estados, retroceder desde el terminal o pedir el estado que el ticket ya
tiene se rechazan: el tablero jamás ofrece esas opciones, y rechazarlas evita sellar fechas
dos veces o cerrar por error. La regla la impone el backend para **toda** llamada, no solo
la que llega del tablero.

### D-3 — El estado final se reconoce por su nombre, no por su id

El sistema determina "¿este estado es el cierre?" buscándolo por su nombre canónico
`"Cerrado"` en el catálogo, **sin distinguir mayúsculas de minúsculas** (`Cerrado`,
`CERRADO` y `cerrado` equivalen; así los datos de prueba existentes siguen siendo válidos
mientras se los alinea al nombre canónico). Así se elimina la dependencia del id 4:
reordenar o recrear el catálogo no rompe el sellado de fechas. Si el ticket vuelve a entrar
en `Cerrado` —solo alcanzable con catálogo degenerado—, la fecha ya sellada se conserva:
nunca se sobrescribe. Corrige la deuda H-2 y sus comentarios obsoletos.

### D-4 — Todo ticket en `Cerrado` tiene fecha de cierre, por el camino que sea

No solo la transición sella fecha: un ticket **nacido** en `Cerrado` (el alta de la Feature
003 permite elegir estado inicial) también debe quedar con fecha. Si no, la trazabilidad
del ciclo de vida del propio ticket queda rota en un caso que la propia interfaz permite
producir.

### D-5 — La tarjeta muestra lo necesario para decidir sin abrir nada

Asunto, prioridad, solicitante, fecha de creación y — si el ticket tiene fecha de cierre —
esa fecha. Es lo mínimo para que el bodeguero juzgue si toca avanzar o retroceder. Los ítems
detallados son de una futura vista de detalle (fuera de alcance). Si un ticket trae fecha
de cierre en una columna que no es la de cierre —dato inconsistente tras reordenar el
catálogo—, la tarjeta la muestra igual: el tablero refleja, no corrige.

### D-6 — Filtros de prioridad y búsqueda por asunto

El bodeguero con muchas solicitudes necesita aislar lo urgente (`Alta`) o localizar un
ticket por fragmento de asunto. La búsqueda **no distingue mayúsculas ni acentos**
(`revision` encuentra `Revisión`), `%` y `_` se buscan como texto literal (no como
comodines), y un texto vacío o de solo espacios cuenta como "sin búsqueda". Los dos filtros se combinan en **intersección**: con ambos activos solo se
muestran los tickets que cumplen los dos. Los filtros son sobre el conjunto ya cargado,
afectan a **todas** las columnas y a sus contadores, y tienen valor por defecto que muestra
todo.

### D-7 — Mover solo si el backend acepta; si no, alerta y reconsulta

La tarjeta se mueve únicamente cuando la operación tiene éxito: la interfaz no adelanta
movimientos que puedan revertirse. Si el backend **no acepta la operación por cualquier
motivo** — 404 (ticket o estado inexistente), 409 (transición fuera del flujo), 500 o
ausencia de respuesta (red caída, timeout) —, la tarjeta permanece, se muestra un mensaje
accesible y el tablero se vuelve a consultar para reflejar la verdad del servidor —
incluido el caso en que otro usuario ya movió ese ticket.

### D-8 — Orden de validación: ticket, estado y recién el flujo

Ante una petición de cambio de estado, el sistema valida en este orden: (1) que el ticket
exista (404), (2) que el estado pedido exista en el catálogo (404), (3) que la transición
respete el flujo (409). Con ese orden, un 404 siempre significa "lo que pediste no está" y
un 409 siempre "está, pero no corresponde", sin ambigüedad cuando concurren varios
problemas en la misma petición. Referenciada en AC-13, AC-14 y AC-15.

## 5. Reglas del flujo

La regla general es **ordinal** y sale del catálogo: avanzar es pasar al estado siguiente
del orden y retroceder al anterior; el primero no tiene retroceso y el último (terminal) no
tiene ningún control. La tabla siguiente muestra esa regla aplicada al catálogo canónico de
la semilla — es un ejemplo, no una lista cerrada de estados:

| Desde | Avanzar a | Retroceder a |
|---|---|---|
| Pendiente | EnRevision | — (es el primero) |
| EnRevision | EnCurso | Pendiente |
| EnCurso | Cerrado | EnRevision |
| Cerrado | — (terminal) | — (terminal) |

Cualquier otra combinación (saltos, retroceso desde el terminal, estado actual repetido,
estado inexistente) se rechaza sin modificar el ticket (D-2, D-8).

## 6. Criterios de aceptación

### Columnas, tarjetas y filtros

- [x] **AC-1** El sistema DEBE mostrar una columna por cada estado del catálogo, en el orden
      del flujo, incluidas las que no tienen tickets.
- [x] **AC-2** DADO QUE existen tickets, EL SISTEMA DEBE agrupar cada uno en la columna de su
      estado actual, ordenados dentro de la columna por fecha de creación (más reciente
      primero; en empate, el de mayor `ticket_id`).
- [x] **AC-3** Cada columna DEBE mostrar el conteo de tarjetas que contiene después de
      aplicar los filtros.
- [x] **AC-4** Cada tarjeta DEBE mostrar asunto, prioridad, solicitante y fecha de creación;
      SI el ticket tiene fecha de cierre, ENTONCES DEBE mostrarla también.
- [x] **AC-5** SI una columna queda sin tickets — esté vacía o tras filtrar —, ENTONCES DEBE
      mostrar un mensaje de vacío diferenciable del estado de error.
- [x] **AC-6** MIENTRAS el filtro de prioridad esté activo, EL SISTEMA DEBE mostrar en todas
      las columnas solo los tickets de esa prioridad; el valor por defecto DEBE ser "todas".
- [x] **AC-7** MIENTRAS haya texto en la búsqueda —sin contar vacío o solo espacios—, EL
      SISTEMA DEBE filtrar por asunto sin distinguir mayúsculas ni acentos ni tratar `%` y
      `_` como comodines, DEBE surtir efecto en columnas y contadores, y SI también hay
      filtro de prioridad, ENTONCES solo se muestran los que cumplen ambos (intersección,
      D-6).
- [x] **AC-8** DADO QUE el usuario crea un ticket desde el modal, ENTONCES el tablero DEBE
      reflejarlo sin recargar la página; SI hay filtros activos que no lo admiten, ENTONCES
      no se muestra (los filtros rigen siempre, D-6).
- [x] **AC-27** `GET /tickets/` DEBE responder con orden explícito por `fecha_creacion`
      descendente y sin una consulta por fila al cargar `detalles` (carga de colección en
      una sola consulta); pruebas de backend fijan ambas cosas.

### Transiciones

- [x] **AC-9** DADO QUE el usuario pulsa "avanzar" en una tarjeta, ENTONCES el ticket DEBE
      pasar al estado siguiente del flujo y la tarjeta DEBE aparecer en esa columna.
      **Derogada parcialmente por la Feature 005:** la transición `EnCurso→Cerrado` queda
      reservada al despacho transaccional; ver `005-despacho-transaccional/spec.md`.
- [x] **AC-10** DADO QUE el usuario pulsa "retroceder" en una tarjeta, ENTONCES el ticket
      DEBE pasar al estado anterior del flujo y la tarjeta DEBE aparecer en esa columna.
- [x] **AC-11** SI un ticket está en el estado terminal —el último del orden del catálogo;
      en el canónico, `Cerrado`—, ENTONCES su tarjeta NO DEBE ofrecer ningún control de
      transición (D-2).
- [x] **AC-12** El tablero NO DEBE ofrecer transiciones inválidas: sin "avanzar" en el
      último estado, sin "retroceder" en el primero y sin saltos de más de un paso.
- [x] **AC-13** SI la transición solicitada sale del flujo lineal, retrocede desde el
      estado terminal o pide el estado que el ticket ya tiene, ENTONCES el sistema DEBE
      rechazarla con conflicto (409), NO DEBE modificar el ticket ni su fecha.
- [x] **AC-14** SI el `estado` pedido no existe en el catálogo, ENTONCES el sistema DEBE
      responder recurso inexistente (404) nombrando la referencia, sin modificar el ticket.
- [x] **AC-15** SI el ticket no existe, ENTONCES el sistema DEBE responder 404. La
      validación del ticket precede a la del estado y a la del flujo (D-8).
- [x] **AC-16** DADO QUE una transición válida lleva el ticket a `Cerrado`, ENTONCES el
      sistema DEBE sellar su fecha de cierre en esa misma operación, conservando la fecha
      si ya existía: nunca se sobrescribe (D-3).
- [x] **AC-17** DADO QUE un ticket queda en `Cerrado` por cualquier camino (alta directa o
      transición), ENTONCES DEBE tener fecha de cierre (D-4).
- [x] **AC-18** El sistema DEBE determinar el estado final por su nombre canónico `"Cerrado"`
      —sin distinguir mayúsculas—, de modo que cambiar el orden o los ids del catálogo NO
      DEBA romper el sellado de fechas (D-3).

### Feedback de la interfaz

- [x] **AC-19** DADO QUE el backend acepta la transición, ENTONCES la tarjeta DEBE moverse y
      los contadores actualizarse sin recargar la página, con el control deshabilitado
      mientras la operación está en curso (sin doble envío).
- [x] **AC-20** SI el backend no acepta la operación — 404, 409 u otro fallo, incluida la
      ausencia de respuesta —, ENTONCES la tarjeta NO DEBE moverse, DEBE mostrarse un
      mensaje accesible (`role="alert"`) y el tablero DEBE reconsultarse para reflejar el
      estado real del servidor.

### Verificación

- [x] **AC-21** La suite de pruebas del backend y la del frontend quedan en verde, incluidos
      los casos nuevos de transiciones válidas, rechazadas y sellado de fecha.
- [x] **AC-22** El proyecto compila para producción.
- [x] **AC-23** El tablero se recorre en el navegador contra el backend real: agrupa tickets
      existentes, se avanza y retrocede un ticket con escritura real, y un rechazo (409) se
      provoca con dos pestañas sobre un ticket en `EnRevision`: la primera pulsa "avanzar"
      (estado real: `EnCurso`) y la segunda, sin recargar, pulsa "retroceder" (envía
      `Pendiente` contra el estado real `EnCurso` → salto → 409), mostrando la alerta sin
      mover la tarjeta. Sin esto la feature no está cerrada (`AGENTS.md` §8.5).
- [x] **AC-24** La recorrida se hace en los dos puertos del frontend, tras reconstruir la
      imagen, para que 8080 refleje la feature (`AGENTS.md` §8.6).
- [x] **AC-25** Coherencia documental: fila de la 004 cerrada en `roadmap.md`, `MEMORY.md`
      actualizado, y `grep -rn "ESTADO_CERRADO_ID" backend frontend database MEMORY.md` → 0
      coincidencias: la constante, sus comentarios en backend/semilla/frontend y su mención
      en `MEMORY.md` desaparecen (`AGENTS.md` §8.7). `docs/spec/` queda fuera del grep: las
      specs 001 y 003 son registro histórico.
- [x] **AC-26** `git diff` sin cambios estructurales en el modelo de datos ni en los datos
      de los scripts de base (`01_esquema.sql` y los INSERT de `02_datos_semilla.sql`
      intactos): la feature no cambia el esquema (`AGENTS.md` §7) ni agrega dependencias
      nuevas. Reescribir comentarios de la semilla sí está permitido (AC-25): no es
      estructura.

### Evidencia de verificación (2026-10-13)

- AC-1: test `debe mostrar una columna por estado del catalogo, en orden, incluidas las vacias` (`tickets.component.spec.ts:616`); en navegador 4200 y 8080 aparecen las 4 columnas: Pendiente, EnRevision, EnCurso, Cerrado.
- AC-2: tests `...agrupar cada ticket...` y `...ordenar por fecha de creacion DESC y, en empate, por ticket_id DESC` (`tickets.component.spec.ts:632,645`); la API real devuelve el orden `[10,2,1,3,4,5,6,7,8,9]`.
- AC-3: test `...contar las tarjetas despues de filtrar...` (`tickets.component.spec.ts:718`); en 8080, filtrando `folders`, los conteos quedan 0/1/0/0.
- AC-4: test `...asunto, prioridad, solicitante y fechas...` (`tickets.component.spec.ts:659`); snapshot con prioridad, `#id`, asunto, `solicitante · departamento`, `Creado:` y `Cerrado:`.
- AC-5: test `debe diferenciar el vacio por filtros del vacio normal (AC-5)` (`tickets.component.spec.ts:804`): `Sin tickets en esta columna` vs `Ningún ticket coincide con los filtros`.
- AC-6: test `debe arrancar en "todas" y filtrar por prioridad (AC-6)` (`tickets.component.spec.ts:699`).
- AC-7: tests de búsqueda sin distinguir mayúsculas ni acentos, `%` y `_` literales, texto vacío o de solo espacios, e intersección (`tickets.component.spec.ts:736,761,775,787`).
- AC-8: tests `AC-8: el ticket creado aparece en el tablero sin recargar` y `...no aparece si los filtros no lo admiten` (`tickets.component.spec.ts:1013,1030`).
- AC-9: `test_avanzar_un_paso_pasa_al_siguiente_estado` (`test_tablero_kanban.py:156`); en el navegador, #10 pasó de `estado_id 2` a `3`, verificado con `SELECT` sobre la base.
- AC-10: `test_retroceder_un_paso_vuelve_al_estado_anterior` (`test_tablero_kanban.py:171`); #10 volvió de `3` a `2`, verificado con `SELECT` sobre la base.
- AC-11: test `AC-11: en el estado terminal no se ofrece ningun control` (`tickets.component.spec.ts:846`); tarjetas #7/#8/#9 en Cerrado sin controles.
- AC-12: tests `AC-12: en el primer estado no hay retroceso` y `...ids contiguos, sin saltos` (`tickets.component.spec.ts:837,915`).
- AC-13: `test_salto_de_estado_se_rechaza_con_409`, `...estado repetido...`, `...retroceso desde el terminal...` (`test_tablero_kanban.py:188,204,220`); API real: PATCH #6 Cerrado → 1 respondió 409.
- AC-14: `test_estado_inexistente_responde_404_sin_modificar` (`test_tablero_kanban.py:239`), con `estado` en el detalle.
- AC-15: `test_ticket_inexistente_responde_404` y `test_el_ticket_se_valida_antes_que_el_estado` (`test_tablero_kanban.py:263,273`, orden D-8).
- AC-16: `test_avanzar_a_cerrado_esta_reservado_al_despacho` verifica la política de cierre reservado introducida por la 005 (el cierre manual `EnCurso→Cerrado` responde 409); `test_reentrar_en_cerrado_conserva_la_fecha_original` conserva la fecha de cierre (`test_tablero_kanban.py`). La transición manual de la 004 fue derogada parcialmente por la Feature 005; el cierre operativo se verifica mediante despacho.
- AC-17: `test_crear_ticket_en_cerrado_sella_fecha_cierre` (`test_tablero_kanban.py:369`); en la semilla los tickets 7/8/9 están en Cerrado con `fecha_cierre` no nula.
- AC-18: `test_el_cierre_reservado_no_depende_del_id_del_estado` verifica que la reserva del cierre se resuelve por nombre, no por id fijo; `test_el_sellado_no_distingue_mayusculas` (`CERRADO`) conserva la comprobación de mayúsculas/minúsculas (`test_tablero_kanban.py`).
- AC-19: tests `AC-9/AC-19: moverSiguiente emite un PATCH y mueve la tarjeta sin recargar` (con `expectNone(RUTA_TICKETS)`) y `...control deshabilitado y no hay doble envio` (`tickets.component.spec.ts:860,899`).
- AC-20: tests de 409, 404 y sin respuesta (`tickets.component.spec.ts:944,978,996`); en navegador, dos pestañas sobre #10: primera avanzó (`2→3`), segunda sin recargar pidió retroceder y recibió 409; `role="alert"` mostró `Transicion invalida: el ticket esta en el estado 3 y se pidio 1...`, la base quedó en 3, la tarjeta no se movió y el tablero se reconsultó.
- AC-21: `pytest` → 95 passed, 1 warning preexistente de `starlette.testclient`; `ng test` → TOTAL: 63 SUCCESS.
- AC-22: `ng build` de producción compiló (inicial 312.80 kB, chunk lazy 65.38 kB) y 8080 sirvió `main-DJROJJG5.js` y chunks con hash de la imagen reconstruida.
- AC-23: recorrido completo en 4200 contra backend real: columnas/conteos, #10 avanzó (`2→3`) y retrocedió (`3→2`) comprobado con `SELECT`; 409 entre dos pestañas con alerta accesible, tarjeta inmóvil y reconsulta. Consola sin errores salvo el 409 intencional.
- AC-24: 8080 tras reconstruir y recrear imagen: las cuatro columnas renderizan (conteos 2/2/3/3), `try_files` de nginx responde en `/tickets` y el filtro de humo responde; consola limpia.
- AC-25: `grep -rn "ESTADO_CERRADO_ID"` en backend, frontend, database y MEMORY.md → 0; `MEMORY.md` actualizado y fila 004 cerrada en roadmap.
- AC-26: `git diff 6421d97..HEAD` vacío sobre `database/01_esquema.sql`, `backend/requirements.txt`, `frontend/package.json` y `package-lock.json`; `02_datos_semilla.sql` solo cambió líneas de comentario, ni un INSERT ni TRUNCATE tocado.
- AC-27: tests de `GET /tickets/` con orden `fecha_creacion DESC`, desempate `ticket_id DESC` y carga de detalles sin consultas por fila (T4); `pytest` completo: 95 passed.

**Observación de entorno:** el recorrido real modificó la semilla de la base de desarrollo: ticket #10 quedó en `estado_id 3` y ticket #6 en Cerrado con `fecha_cierre` sellada. No afecta la suite, que usa SQLite en memoria.

**Estado de cierre:** cerrada tras validación aprobada y evidencias AC-1…AC-27.

## 7. Restricciones

- `constitucion.md:17` (Trazabilidad): esta feature **no** cambia stock ni escribe en
  movimientos de inventario; el despacho es la Feature 005.
- `constitucion.md:18` (Consistencia Transaccional) exige atomicidad entre la rebaja de
  existencias y el cambio de estado en el despacho (Feature 005); esta feature aplica el
  mismo principio a su pareo: el cambio de estado y el sellado de la fecha de cierre DEBEN
  ocurrir en una sola operación atómica — o ambas cosas, o ninguna.
- `AGENTS.md` §7: sin dependencias nuevas (por eso drag & drop queda fuera) y sin cambios
  al modelo de 12 entidades.
- `AGENTS.md` §6: identificadores en español.
- Autenticación decorativa hasta la Feature 006/007: no se filtra por rol ni sede.
  *Nota posterior al cierre: la autenticación decorativa fue superada por la Feature 006
  (Clerk) y la autorización por roles se implementó en la Feature 007.*
- **Catálogo de estados degenerado**: si está vacío, el tablero muestra un estado de error
  visible (nunca columnas en blanco silencioso); si trae un número distinto de estados, el
  flujo ordinal se adapta sin casos especiales; y si falta el estado llamado `"Cerrado"`,
  el tablero sigue operando pero no se sellan fechas de cierre — configuración degradada
  que esta feature no corrige (el CRUD de estados está fuera de alcance); y si el nombre
  `"Cerrado"` aparece repetido, gana el de menor `estado_id` para sellar.
- **Concurrencia**: último-gana sin control de versión; agregarlo exigiría cambiar el modelo
  de datos (`AGENTS.md` §7) y AC-20 ya mitiga la vista obsoleta reconsultando.
- **Volumen**: sin paginación; el tablero asume el conjunto completo cargable de una vez
  (la semilla tiene 10 tickets). Si el volumen real lo exige, la paginación es una feature
  nueva.
- Con backend caído el tablero muestra un estado de error visible con reconsulta al
  recuperar, nunca una pantalla en blanco silenciosa.

> **Nota de enmienda (26/Nov/2026, Feature 013 §10).** El tablero pasa de una columna por estado
> a **tres**: `EnRevision` («En Revisión»), `EnCurso` («En Curso») y «Terminados», que agrupa
> `Cerrado` y `Anulado`; no hay columna `Pendiente` ni `Anulado` separada. El alta nace en
> `EnRevision` por nombre canónico y el retiro (`Cerrado`) lo registra el Bodeguero de la sede.
> `Cerrado` deja de ser terminal absoluto: la anulación administrativa del retiro lo lleva a
> `Anulado` con devolución de stock, solo para el Administrador y bloqueada por la confirmación
> de entrega. Las columnas y AC históricos de esta spec quedan **superados** por AC-62 de la 013;
> la regla de un paso del backend y la terminalidad por nombre se conservan. Detalle en
> `../013-ciclo-vida-ticket/spec.md` §10 (D-35/D-37, AC-62).

## 8. Enmienda post-cierre (27/Nov/2026): filtro de periodo y orden del tablero

> **Qué enmienda.** No crea una feature nueva ni reescribe la historia ni el cierre de la 004:
> añade dos controles de presentación al tablero ya cerrado —un **filtro de periodo calendario**
> sobre `fecha_creacion` y un **selector de orden** de las tarjetas dentro de cada columna—, con
> decisiones D-9…D-12 y criterios AC-28…AC-30. **No cambia la API, el DDL, el modelo de datos, la
> matriz de autorización, las capacidades ni `stack.md`**: `GET /tickets/` sigue devolviendo el
> conjunto completo del ámbito y tanto el filtro como el orden se resuelven en el cliente sobre lo
> ya cargado. El tablero conserva las **tres columnas** de la enmienda del 26/Nov/2026 de la 013
> (`EnRevision`, `EnCurso` y «Terminados»). Las tareas de esta enmienda fueron **T11** y **T12**
> de `tasks.md`, implementadas y verificadas el 28/Nov/2026.

### 8.1 Problema

El tablero ya se acota por prioridad (AC-6) y por asunto (AC-7), pero no por **cuándo llegó el
pedido**. Quien opera el tablero no puede separar lo que entró hoy, esta semana, este mes o este
año del resto del histórico: con el volumen de la institución, las tarjetas viejas se mezclan con
las recién ingresadas y la lectura «qué hay que atender ahora» se pierde. La fecha de creación ya
está en la tarjeta (AC-4), pero no se puede usar como criterio.

Al mismo tiempo, el orden está fijado en `fecha_creacion` descendente (AC-2) sin alternativa. Ese
orden responde a «lo más reciente primero», que es un valor por defecto razonable, pero no cubre la
lectura inversa: revisar la cola por **antigüedad** para atender primero lo que lleva más tiempo
esperando. Sin un control, el usuario no puede cambiar esa lectura sin mirar la fecha tarjeta por
tarjeta.

Ninguno de los dos huecos necesita backend nuevo: `GET /tickets/` ya entrega todos los tickets del
ámbito con su `fecha_creacion`, y el tablero ya filtra y agrupa en cliente.

### 8.2 Objetivo

Añadir en la barra de filtros del tablero un **selector de periodo** —«Todo el tiempo», «Hoy»,
«Esta semana», «Este mes» y «Este año»— que recorte el conjunto cargado por el inicio del periodo
calendario local de `fecha_creacion`, y un **selector de orden** —«Más recientes» (por defecto) y
«Más antiguos»— que ordene las tarjetas dentro de cada columna, incluida «Terminados». Ambos se
combinan en intersección con la prioridad y la búsqueda, respetan los contadores y el vacío
vigentes, y no tocan contrato, permisos ni esquema.

### 8.3 Alcance de la enmienda

#### Dentro

- Selector de periodo con cinco opciones y «Todo el tiempo» por defecto, sobre `fecha_creacion` y
  con bordes de calendario **local** (medianoche de hoy, lunes de la semana actual, día 1 del mes
  actual, 1 de enero del año actual). No recorta por `fecha_cierre`.
- Selector de orden con «Más recientes» por defecto (el orden vigente de AC-2) y «Más antiguos»;
  desempate por `ticket_id` descendente y ascendente, respectivamente.
- Aplicación del orden **dentro de cada columna** del tablero de tres columnas, incluida
  «Terminados», después de agrupar y antes de pintar.
- Intersección de periodo, prioridad y búsqueda antes de agrupar; contadores por columna y vacío
  sobre el conjunto filtrado.
- Alta reflejada: un pedido recién creado entra en cualquier periodo calendario vigente y se
  ordena según el selector, sin recargar y sin consultas adicionales.
- Accesibilidad y presentación: dos `<select>` nativos con `<label>` visible, clases Tailwind y
  valores estables; sin CSS embebido.
- Pruebas de componente en `tickets.component.spec.ts`, `ng build`, recorrido en 4200 y humo en
  8080 reconstruido.

#### Fuera

- Endpoint, parámetro de consulta, DTO, response model, permiso, capacidad o entrada de matriz
  nuevos; ni el filtro ni el orden viajan al servidor.
- Cambios de contrato en `GET /tickets/`: sigue devolviendo el conjunto completo con el orden
  explícito de AC-27; el tablero reordena en cliente.
- DDL, modelo, semilla, token de esquema, migraciones o `stack.md`.
- Persistencia del periodo o del orden en la URL, `localStorage`, preferencias de usuario, entre
  pestañas o entre recargas.
- Rangos de fecha personalizados («desde/hasta»), periodos relativos distintos de los cinco
  ofrecidos («ayer», «últimos 7 días», «último trimestre»), selección de zona horaria o periodos
  sobre `fecha_cierre`.
- Filtros por solicitante, departamento o sede, que siguen fuera de alcance desde el cierre de la
  004.
- Ordenar las columnas entre sí, ordenar por prioridad o por asunto, o cambiar el agrupamiento de
  las tres columnas vigentes.
- Paginación o volúmenes grandes: el tablero sigue asumiendo el conjunto completo cargable.
- Refresco automático o temporizador de medianoche: el borde del periodo se evalúa en cada
  recomputación del tablero, no por reloj.

### 8.4 Decisiones

#### D-9 — El periodo es un filtro calendario local sobre `fecha_creacion`, con «Todo el tiempo» por defecto

El periodo recorta el conjunto cargado por el **inicio** del calendario elegido en la zona horaria
local del navegador: «Hoy» desde la medianoche local de hoy, «Esta semana» desde el lunes local de
la semana actual (semana lunes–domingo), «Este mes» desde el día 1 del mes local y «Este año»
desde el 1 de enero local. «Todo el tiempo» no recorta. La comparación es
`fecha_creacion >= inicio`, con el borde **inclusivo** (`00:00:00.000` entra; el milisegundo
anterior queda fuera) y **sin cota superior**: no se aplica `<= ahora`. `fecha_cierre` no
interviene en ningún caso.

**Por qué:** la pregunta del tablero es «qué pedidos llegaron en este periodo», no «cuáles se
cerraron»; usar `fecha_cierre` mezclaría dos ciclos de vida distintos y dejaría fuera pedidos
abiertos creados dentro del periodo. El calendario es local porque la fecha de la tarjeta se
presenta en la hora local del usuario y el periodo debe coincidir con lo que la tarjeta muestra
como «hoy», «esta semana», etc.; una zona fija del servidor haría que el borde no coincida con la
fecha visible. No se aplica cota superior porque `fecha_creacion` la estampa el servidor al crear
el pedido y no puede ser futura por el uso normal de la aplicación: un `<= ahora` solo podría
**ocultar** un pedido recién creado si el reloj del navegador va por detrás del servidor o si la
marca de zona de la fecha se interpreta distinto, en contradicción con AC-30. Una fila con fecha
futura inyectada por manipulación de datos se verá desde el inicio de cualquier periodo, porque el
tablero refleja y no corrige (mismo criterio de D-5). «Todo el tiempo» por defecto conserva
exactamente el comportamiento cerrado de la 004.

**Descartada:** filtrar el periodo en el backend con parámetros de fecha —la spec no pide contrato
nuevo, obligaría a fijar zona horaria en SQL y rompería AC-27—; un rango «desde/hasta» —es un
control más pesado que las cinco lecturas pedidas—; una cota superior `<= ahora` —ver arriba.

#### D-10 — El orden es presentación, no filtro: se aplica dentro de cada columna

El selector ordena las tarjetas **ya filtradas y agrupadas** dentro de cada columna, incluida
«Terminados». «Más recientes» (valor por defecto) ordena por `fecha_creacion` descendente y, en
empate, por `ticket_id` descendente —exactamente el orden vigente de AC-2—; «Más antiguos» ordena
por `fecha_creacion` ascendente y, en empate, por `ticket_id` ascendente. El orden es total y
determinista: dos tarjetas nunca quedan en un orden arbitrario. No cambia la pertenencia al
conjunto, los contadores, el mensaje de vacío ni `hayFiltros`.

**Por qué:** ordenar no oculta nada; tratarlo como filtro haría que los contadores y el vacío
dependieran de una decisión de lectura y rompería AC-3/AC-5 sin ganancia. Mantener «Más recientes»
como defecto preserva el comportamiento cerrado de AC-2 y no obliga a reescribir su evidencia. El
desempate por `ticket_id` ya existe en AC-2 y en `GET /tickets/` (AC-27), así que el orden del
cliente queda alineado con el del servidor y el resultado no cambia al recargar. «Más antiguos»
responde a la lectura de cola por antigüedad sin inventar una prioridad de negocio.

**Descartada:** ordenar por prioridad o por asunto —no es lo pedido y convertiría el selector en un
criterio de negocio nuevo—; ordenar las columnas —el orden de columnas lo fija el catálogo (D-1) y
el tablero de tres columnas de la 013—.

#### D-11 — Periodo, prioridad y búsqueda se intersectan antes de agrupar; el orden va después

Los tres predicados se aplican en **intersección** sobre el conjunto ya cargado, antes de agrupar:
un ticket se ve solo si cumple el periodo **y** la prioridad seleccionada (o «todas») **y** la
búsqueda (o vacía). El orden se aplica después, dentro de cada grupo. Los contadores de columna
siguen siendo `tarjetas.length` del conjunto filtrado (AC-3) y `hayFiltros` pasa a ser verdadero si
el periodo no es «Todo el tiempo», la prioridad no es «todas» o la búsqueda no está vacía. El
mensaje de «sin coincidencias» aparece con cualquiera de los tres activo; el vacío real, solo sin
ninguno.

**Por qué:** un único `computed` que filtra y luego agrupa conserva el contrato de AC-3 y AC-5 sin
señales de contador paralelas ni dos caminos de filtrado que puedan divergir. El periodo es un
filtro porque **recorta** el conjunto; el orden no lo es porque solo lo reordena. Un pedido recién
creado tiene `fecha_creacion` igual al instante actual, que es mayor o igual que el inicio de
cualquier periodo calendario vigente, así que siempre cae dentro del periodo activo (AC-30); si su
prioridad o su asunto no pasan los otros dos predicados, no se muestra, como ya manda AC-8.

**Descartada:** un `computed` aparte para el periodo aplicado después de agrupar —duplicaría el
recorrido y haría más fácil que los contadores y el vacío se desincronicen—.

#### D-12 — Dos `<select>` nativos con etiqueta visible y valores estables, sin persistencia

Los dos controles son `<select>` nativos en la barra de filtros existente, junto a «Prioridad» y
«Buscar por asunto», cada uno con su `<label>` visible («Periodo» y «Orden») y clases Tailwind, sin
CSS embebido ni `styles` en el componente. Cada opción tiene un valor estable e independiente del
texto visible (`todo`, `hoy`, `semana`, `mes`, `anio` para el periodo; `recientes` y `antiguos` para
el orden), de modo que la copia visible pueda cambiar sin romper las pruebas. El estado vive solo
en memoria: al montar o recargar la vista, periodo = «Todo el tiempo» y orden = «Más recientes».

**Por qué:** el `<select>` nativo da teclado, foco y anuncio de lector de pantalla sin reimplementar
ARIA; la etiqueta visible evita depender del placeholder y deja el nombre accesible en el DOM; los
valores estables permiten pruebas de contrato que no se atan al texto. No se persiste porque un
periodo guardado ocultaría pedidos sin señal visible en la siguiente sesión —el mismo riesgo que la
018 descartó para «Solo con stock» (D-13)— y porque el valor por defecto ya es la lectura completa
y segura.

**Descartada:** botones segmentados o un grupo de radios —más marcado y más trabajo de accesibilidad
para dos listas cortas—; persistir en la URL —un enlace compartido abriría el tablero con un
recorte que el receptor no eligió—.

### 8.5 Reglas del flujo

1. El tablero se carga como hoy: `GET /tickets/catalogos` y `GET /tickets/`, sin peticiones nuevas
   por esta enmienda. Los dos controles arrancan en su valor por defecto en cada montaje.
2. El periodo recorta por `fecha_creacion` con borde inferior **inclusivo** y sin borde superior,
   en la zona horaria local del navegador:

   | Opción | Valor estable | Inicio (inclusive) | Fin |
   |---|---|---|---|
   | Todo el tiempo | `todo` | — (sin recorte) | — |
   | Hoy | `hoy` | `00:00:00.000` local de hoy | sin cota |
   | Esta semana | `semana` | lunes `00:00:00.000` local de la semana actual (lunes–domingo) | sin cota |
   | Este mes | `mes` | día 1 `00:00:00.000` local del mes actual | sin cota |
   | Este año | `anio` | 1 de enero `00:00:00.000` local del año actual | sin cota |

3. Bordes exactos: un ticket con `fecha_creacion` igual al inicio entra en el periodo; uno con
   `23:59:59.999` del día anterior (o del domingo anterior, del último día del mes anterior o del
   31 de diciembre anterior) queda fuera. El domingo pertenece a la semana que empezó el lunes
   anterior. El inicio se calcula por campos de calendario locales, no restando una duración fija,
   para que un cambio de horario no mueva el borde.
4. `fecha_cierre` no interviene: un ticket creado antes del periodo y cerrado dentro de él no se
   muestra; uno creado dentro y cerrado fuera, sí.
5. El borde se evalúa en cada recomputación del tablero (cambio de filtro, llegada de datos,
   navegación o recarga). No hay temporizador de medianoche: una vista abierta toda la noche no
   cambia de día hasta la siguiente recomputación o recarga.
6. El periodo se intersecta con la prioridad y la búsqueda antes de agrupar; «todas» y la búsqueda
   vacía son inactivas. El periodo **es** un filtro: cuenta en `hayFiltros` y en el mensaje de
   vacío.
7. Agrupadas las tres columnas vigentes —`EnRevision`, `EnCurso` y «Terminados» (`Cerrado` +
   `Anulado`)—, cada columna ordena sus tarjetas con el selector: «Más recientes» =
   `fecha_creacion` DESC y desempate `ticket_id` DESC; «Más antiguos» = `fecha_creacion` ASC y
   desempate `ticket_id` ASC. El orden se aplica también en «Terminados».
8. El orden **no** es un filtro: no altera la pertenencia, los contadores ni `hayFiltros`, y
   cambiar solo el orden no emite peticiones HTTP.
9. Los contadores siguen siendo `tarjetas.length` del conjunto filtrado (AC-3). El vacío de una
   columna muestra «Ningún pedido coincide con los filtros» si hay periodo, prioridad o búsqueda
   activos, y «Sin pedidos en esta columna» si no hay ninguno (AC-5).
10. Alta: la respuesta del `POST` se inserta en el conjunto sin recargar (AC-8); su
    `fecha_creacion` actual lo deja dentro de cualquier periodo calendario vigente y el selector lo
    ordena en su columna. Si la prioridad o la búsqueda no lo admiten, no se muestra.
11. Sin persistencia: al volver a montar la vista, periodo = «Todo el tiempo» y orden = «Más
    recientes».
12. Carga, error y reintento del tablero conservan su comportamiento actual; el periodo no
    convierte un error en un vacío.

### 8.6 Contrato de la interfaz

| Elemento | Contrato |
|---|---|
| Periodo | `<select>` nativo con `<label>` visible «Periodo», valor inicial `todo`, opciones con valores estables `todo`, `hoy`, `semana`, `mes` y `anio`, y textos «Todo el tiempo», «Hoy», «Esta semana», «Este mes» y «Este año». |
| Orden | `<select>` nativo con `<label>` visible «Orden», valor inicial `recientes`, opciones `recientes` («Más recientes») y `antiguos` («Más antiguos»). |
| Ubicación | Barra de filtros del tablero, junto a «Prioridad» y «Buscar por asunto»; visible en el mismo estado que el tablero cargado (no en carga ni en error). |
| Predicado del periodo | `fecha_creacion >= inicio` del calendario local; borde inclusivo; sin cota superior; `fecha_cierre` fuera. |
| Orden de aplicación | Periodo ∧ prioridad ∧ búsqueda sobre el conjunto cargado → agrupar en tres columnas → ordenar dentro de cada columna → pintar. |
| Contadores y vacío | `tarjetas.length` filtrado; vacío por filtros si periodo ≠ `todo` o prioridad ≠ todas o búsqueda no vacía; vacío real en caso contrario. |
| Contrato del backend | Sin cambios: `GET /tickets/` conserva su respuesta y su orden (AC-27); no hay parámetros nuevos. |
| Autorización | Sin entradas nuevas en la matriz; los controles son presentación. |
| Persistencia | Ninguna: valores por defecto en cada montaje. |
| Estilos y accesibilidad | Clases Tailwind, sin CSS embebido ni `styles`; nombre accesible por `<label>` visible; operable con teclado. |

### 8.7 Criterios de aceptación (AC-28…AC-30)

- [x] **AC-28 — Filtro de periodo calendario.** DADO el tablero cargado con pedidos de fechas
  distintas, CUANDO se elige una opción del selector de periodo, ENTONCES el sistema DEBE mostrar
  solo los pedidos con `fecha_creacion` mayor o igual al inicio local del periodo, con borde
  **inclusivo** y **sin cota superior**. El valor por defecto DEBE ser «Todo el tiempo» (sin
  recorte); «Hoy» DEBE empezar en la medianoche local de hoy; «Esta semana», en el lunes local de
  la semana actual (lunes–domingo); «Este mes», en el día 1 local del mes actual; y «Este año», en
  el 1 de enero local del año actual. Un pedido con fecha `23:59:59.999` del día anterior al borde
  NO DEBE aparecer; uno exactamente en el borde SÍ. La `fecha_cierre` NO DEBE intervenir: un pedido
  creado antes del periodo y cerrado dentro de él no aparece. El selector DEBE tener `<label>`
  visible «Periodo», valor inicial `todo`, valores estables (`todo`, `hoy`, `semana`, `mes`,
  `anio`) y solo clases Tailwind, sin CSS embebido.
  - **Evidencia prevista (T11, `tickets.component.spec.ts`):** *«debe arrancar en «Todo el tiempo»
    y no recortar el conjunto (AC-28)»*, *«debe recortar por el inicio local de hoy, semana, mes y
    año (AC-28)»*, *«debe incluir el borde exacto y excluir el milisegundo anterior (AC-28)»*,
    *«no debe aplicar cota superior al periodo (AC-28)»*, *«no debe recortar por fecha_cierre
    (AC-28)»* y *«el selector de periodo declara label, valores estables y estilos Tailwind
    (AC-28)»*. Las fechas de prueba se construyen relativas al reloj local, no con literales
    fijos.
  - **Evidencia (28/Nov/2026):** `tickets.component.spec.ts` — `inicioDePeriodo devuelve la
    medianoche local...`, `debe arrancar en «Todo el tiempo»...`, `debe recortar por el inicio
    local...`, `debe incluir el borde exacto...`, `no debe aplicar cota superior...`, `no debe
    recortar por fecha_cierre...` y `el selector de periodo declara label...`; 4200
    (Administrador, **antes del alta de #12**): Todo 4/3/4, Hoy 0/0/0 con «Ningún pedido
    coincide...», Semana 4/1/2, Mes/Año 4/3/4; **después del alta**: Todo 5/3/4, Hoy 1/0/0,
    Semana 5/1/2; 8080 (Solicitante): Todo 1/1/2 y Hoy 1/0/0; capturas
    `evidencia/t12-01-4200-periodo-semana-antiguos.png`, `t12-02-4200-alta-hoy.png` y
    `t12-03-8080-periodo-orden.png`; `evidencia/README.md` §3–§5.

- [x] **AC-29 — Selector de orden dentro de cada columna.** DADO el tablero cargado, CUANDO no se toca
  el selector, ENTONCES cada columna DEBE ordenar sus tarjetas por `fecha_creacion` descendente y,
  en empate, por `ticket_id` descendente («Más recientes», valor por defecto, AC-2). CUANDO se
  elige «Más antiguos», ENTONCES cada columna DEBE ordenar por `fecha_creacion` ascendente y, en
  empate, por `ticket_id` ascendente. El orden DEBE aplicarse dentro de cada una de las tres
  columnas, incluida «Terminados», y NO DEBE alterar la pertenencia de las tarjetas, los
  contadores, el vacío ni `hayFiltros`; cambiar solo el orden NO DEBE emitir peticiones HTTP. El
  selector DEBE tener `<label>` visible «Orden», valor inicial `recientes`, valores estables
  (`recientes`, `antiguos`) y solo clases Tailwind.
  - **Evidencia prevista (T11, `tickets.component.spec.ts`):** *«debe ordenar «Más recientes» por
    defecto con desempate por ticket_id DESC (AC-29)»*, *«debe ordenar «Más antiguos» con
    desempate por ticket_id ASC dentro de cada columna (AC-29)»*, *«el orden se aplica también en
    Terminados y no altera contadores ni vacío (AC-29)»* y *«cambiar el orden no emite peticiones
    HTTP (AC-29)»*.
  - **Evidencia (28/Nov/2026):** `tickets.component.spec.ts` — `debe ordenar «Más recientes»
    por defecto...`, `debe ordenar «Más antiguos» con desempate por ticket_id ASC...`, `el
    orden también aplica en Terminados...` (incluye `httpMock.expectNone`) y `el selector de
    orden declara label...`. 4200 (Administrador): «Más recientes» → En Revisión
    `[2,1,3,4]`, En Curso `[11,5,6]`, Terminados `[10,9,7,8]`; «Más antiguos» →
    `[4,3,1,2]`, `[6,5,11]`, `[8,7,9,10]`. 8080 (Solicitante): selector presente y aplicable
    sobre `[12]` / `[11]` / `[10,9]`. Capturas `t12-01` y `t12-03`.

- [x] **AC-30 — Combinación, contadores, vacío y alta.** DADO un periodo activo y, opcionalmente,
  prioridad y/o búsqueda, CUANDO se aplican, ENTONCES el tablero DEBE mostrar solo los pedidos que
  cumplen los tres predicados (intersección, antes de agrupar) en las tres columnas, con el orden
  elegido aplicado después. Los contadores de cada columna DEBEN ser la cantidad de tarjetas
  filtradas. SI el periodo no es «Todo el tiempo», o la prioridad no es «todas», o la búsqueda no
  está vacía, ENTONCES una columna sin tarjetas DEBE mostrar «Ningún pedido coincide con los
  filtros»; si no hay ningún filtro activo, DEBE mostrar «Sin pedidos en esta columna». CUANDO se
  crea un pedido desde el modal, ENTONCES su `fecha_creacion` actual lo deja dentro de cualquier
  periodo vigente y DEBE aparecer sin recargar, sujeto a la prioridad y a la búsqueda y ordenado
  por el selector; SI la prioridad o la búsqueda lo excluyen, ENTONCES NO DEBE aparecer. Al volver
  a montar la vista, periodo y orden DEBEN volver a `todo` y `recientes` (sin persistencia).
  - **Evidencia prevista (T11, `tickets.component.spec.ts`):** *«debe combinar periodo, prioridad y
    búsqueda en intersección antes de agrupar (AC-30)»*, *«los contadores y el vacío reflejan el
    conjunto filtrado con periodo activo (AC-30)»*, *«el pedido recién creado cae en cualquier
    periodo vigente y respeta prioridad, búsqueda y orden (AC-30)»* y *«sin persistencia: al
    remontar vuelven «Todo el tiempo» y «Más recientes» (AC-30)»*.
  - **Evidencia (28/Nov/2026):** `tickets.component.spec.ts` — `debe combinar periodo, prioridad
    y búsqueda...`, `los contadores y el vacío...`, `el pedido recién creado...` y `sin
    persistencia...`. 4200 (Administrador): Semana + Alta + «Toner» → En Revisión `[2]`, resto
    0; (Solicitante) alta #12 «Cierre T12 periodo y orden» creada el 28/Nov a las 03:38, visible
    en Hoy (1/0/0) y Semana/Mes/Año/Todo (1/1/2); «Más antiguos» invierte Terminados `[10,9]` →
    `[9,10]`; en la vista institucional, Todo/Recientes En Revisión `[12,2,1,3,4]` y Antiguos
    `[4,3,1,2,12]`. 8080: Todo/Recientes 1/1/2 y Hoy/Antiguos 1/0/0 con vacío. Sin persistencia:
    remontar vuelve a `todo`/`recientes`. Capturas `t12-01`, `t12-02` y `t12-03`;
    `evidencia/README.md` §4–§6.

### 8.8 Superación, evidencia y cierre

- **La 004 no reescribe su cierre.** El estado histórico (`aprobada`, cerrada el 13/Oct/2026), su
  tabla de AC-1…AC-27, la evidencia de verificación y las restricciones de §7 quedan intactos:
  esta §8 es **aditiva** y registra su propia superación.
- **AC-2 sigue vigente y no se reescribe.** Su orden (`fecha_creacion` DESC, empate `ticket_id`
  DESC) pasa a ser el valor **por defecto** del selector —«Más recientes»—; la enmienda no altera
  su texto, ni su evidencia, ni el orden de respuesta de `GET /tickets/` (AC-27). «Más antiguos»
  es una lectura adicional, no un cambio de AC-2.
- **AC-6 y AC-7 siguen vigentes** y ahora se intersectan con el periodo; AC-3, AC-5 y AC-8 se leen
  sobre el conjunto filtrado con el periodo incluido y el orden excluido. La disposición de **tres
  columnas** de la 013 §10 (D-35/AC-62) es la vigente; AC-1 ya estaba superado por esa enmienda y
  no se reabre.
- **Sin feature nueva.** No se crea una Feature 028: es una enmienda aditiva a la 004. Las tareas
  **T11** —contrato de los dos selectores, semántica de periodo y orden, combinación con
  prioridad y búsqueda, contadores y vacío, con pruebas rojas primero en
  `tickets.component.spec.ts` y su implementación en el componente y el template— y **T12**
  —verificación y evidencia: `npx ng test --watch=false --browsers=ChromeHeadless`, `npx ng build`,
  recorrido en 4200 y humo en 8080 reconstruido, más la anotación en `MEMORY.md` y `roadmap.md` al
  cerrar— quedaron cerradas en `tasks.md` y verificadas el 28/Nov/2026.
- **Sin cambios de contrato ni de esquema:** `GET /tickets/` no gana parámetros ni campos; no hay
  DDL, semilla, token, matriz ni `stack.md` que actualizar. Por ser un cambio de frontend, el
  cierre exige reconstruir la imagen y verificar los dos puertos (`AGENTS.md` §8.6).
- **Dudas abiertas:** ninguna. La semántica de los bordes (inclusivo, sin cota superior, local y
  sin `fecha_cierre`) queda fijada en D-9 y §8.5.

## 9. Enmienda post-cierre (02/Dic/2026): alcance del tablero por sede del Bodeguero

> **Qué enmienda.** No crea una feature nueva ni reescribe la historia ni el cierre de la 004:
> añade un **alcance automático de presentación** al tablero ya cerrado —el **Bodeguero** solo ve
> los pedidos de su sede—, con decisiones **D-13…D-20** y criterios **AC-31…AC-40**. **No cambia la
> API, el DDL, el modelo de datos, la matriz de autorización, las capacidades, Clerk ni
> `stack.md`**: `GET /tickets/` sigue devolviendo al Bodeguero el conjunto de su institución y el
> recorte se resuelve en el cliente sobre lo ya cargado. El tablero conserva las **tres columnas**
> de la enmienda del 26/Nov/2026 de la 013 (`EnRevision`, `EnCurso` y «Terminados») y los
> controles de periodo y orden de §8. **Estado:** **aprobada (02/Dic/2026) y verificada y cerrada
> (03/Dic/2026) con `@reviewer` APROBADO** (AC-31…AC-39 acreditados; AC-40 parcial aceptada);
> `plan.md` y `tasks.md` de esta enmienda se redactan después de esa aprobación y no forman parte de
> este documento.
>
> **Superación de §3, §7 y §8.3.** Quedan superadas **solo para el Bodeguero** por esta §9, sin
> reescribir su texto histórico: la línea de §3 «Filtro por solicitante, departamento o sede: se ve
> todo el sistema»; la de §7 «Autenticación decorativa hasta la Feature 006/007: no se filtra por
> rol ni sede» (con su nota posterior); y la de §8.3 «Filtros por solicitante, departamento o sede,
> que siguen fuera de alcance desde el cierre de la 004». Para Administrador, Solicitante y
> cualquier otro rol esas líneas siguen vigentes tal como están escritas: no hay filtro de sede
> para ellos ni selector de sede para ningún rol. No se edita el texto histórico de §3, §7 ni §8.
>
> **Relación con las features vigentes.** La 007 dejó la autorización real en la API y la
> presentación en el cliente; la 008/010 aíslan por institución y esquema; la 011 agregó la
> instantánea `ticket.sede_id`; la 013 acotó el retiro a la sede del Bodeguero y responde 409
> cuando el pedido no tiene sede o es de otra; la 016 ya cuenta las acciones pendientes del
> Bodeguero solo sobre su sede; la 018 aplicó el mismo criterio fail-closed al Bodeguero sin sede
> en inventario; y la 028 refresca el tablero releyendo los GET existentes. **AC-9, AC-10 y AC-11
> de la 028 se leen dentro de este alcance**: el hub sigue invalidando y el cliente relee, pero
> presenta solo la sede del Bodeguero. Esta §9 solo hace visible en el tablero esa misma frontera
> de sede para el Bodeguero, **en el cliente**.

### 9.1 Problema

«Estados de pedidos» es una vista compartida por Administrador, Bodeguero y Solicitante. El
servidor acota la lectura de `GET /tickets/` por **institución** para Administrador y Bodeguero, y
por **propiedad** para el Solicitante, pero no por sede. En una institución con dos sedes, el
Bodeguero de una de ellas recibe en su tablero todos los pedidos de la institución.

La semilla QA lo hace evidente: el Bodeguero demo de `INST-001` pertenece a **Sede Maipu** (nombre
exacto de la semilla; la vista pinta el valor de `/auth/me`) y su tablero muestra los **8** pedidos
de la institución, aunque solo **4** (#1, #4, #7 y #8) son de su sede. Los otros 4 (#2, #3, #5 y
#6) son de **Sede Providencia**.

La incoherencia ya es visible en el resto del flujo. Desde la enmienda del 26/Nov/2026 de la 013,
el retiro de un pedido solo lo puede registrar el Bodeguero **de la sede del pedido**: si el pedido
es de otra sede o no tiene sede, la operación responde 409. Desde la 016, la matriz de
`accion_pendiente` devuelve `None` al Bodeguero cuando `ticket.sede_id` no coincide con
`usuario.sede_id`, así que la tarjeta de otra sede ya **no** muestra la insignia «Pendiente de
retiro». El tablero, en cambio, sigue presentando esa tarjeta en la cola y en los contadores de
columna del Bodeguero: el pedido ajeno ocupa espacio y cuenta como trabajo, aunque la insignia de
acción ya no lo invite a retirarlo y el retiro responda 409. El resultado es una cola inflada y una
lectura engañosa de la carga de trabajo.

El dato ya existe: `TicketRespuesta` publica `sede_id` desde la 011 y `GET /auth/me` entrega `sede`
(`{ sede_id, nombre }`) para el Bodeguero, derivada de `usuario.sede`. El tablero no usa ese par
para acotar lo que muestra. No falta información ni hace falta pedirla: falta la regla de
presentación.

### 9.2 Objetivo

Que el tablero «Estados de pedidos» muestre al **Bodeguero** únicamente los pedidos de **su sede**,
de forma automática y no desactivable, sin agregar un selector ni cambiar el contrato del servidor;
que el **Bodeguero sin sede** quede con el tablero vacío y un aviso claro en lugar de ver pedidos de
otras sedes; y que **Administrador y Solicitante conserven exactamente su vista actual**.

Al cierre:

1. Un Bodeguero con sede ve solo las tarjetas cuyo `sede_id` coincide con el de su identidad; los
   pedidos de otras sedes y los que tienen `sede_id` nulo o ausente no aparecen ni en tarjetas ni en
   contadores.
2. Un Bodeguero sin sede no ve ningún pedido y recibe un aviso explícito; la vista no inventa una
   sede ni cae a «toda la institución».
3. Administrador y Solicitante no cambian: el primero conserva todos los pedidos que el servidor
   le devuelve y el segundo, los suyos, aunque su identidad incluya una sede.
4. El alcance se combina en intersección con prioridad, periodo y búsqueda, y los contadores de
   columna describen el resultado ya acotado.
5. El alcance es visible y accesible: el Bodeguero sabe que está viendo su sede, y el estado sin
   sede no se confunde con «no hay pedidos».
6. No cambian `GET /tickets/`, `TicketRespuesta`, la matriz de permisos, OpenAPI, el DDL, la
   semilla ni el modelo de datos; el cambio es de frontend y no reabre la 007.

### 9.3 Alcance de la enmienda

#### Dentro

- Regla de presentación del tablero «Estados de pedidos» para el rol exacto `Bodeguero`, basada en
  `identidad.sede` y en `ticket.sede_id`, en `tickets.component.ts` y `tickets.component.html`.
- Exclusión, para el Bodeguero, de los pedidos con `sede_id` nulo o ausente.
- Estado fail-closed del Bodeguero sin sede, con aviso visible y sin tablero ni filtros.
- Nota visible y accesible del alcance por sede para el Bodeguero con sede.
- Combinación del alcance con los filtros existentes (prioridad, periodo, búsqueda) y con el orden
  de §8; contadores de columna y vacío coherentes con el conjunto acotado.
- Conservación de los estados de carga, error, vacío por filtros, refresco silencioso del hub de la
  028 y accesibilidad existentes.
- Pruebas de componente en `tickets.component.spec.ts`, `ng test`, `ng build`, contrato OpenAPI sin
  cambios y recorrido manual en 4200 y humo en 8080 reconstruido.
- Coherencia documental de cierre: anotación de la fila 004 en `roadmap.md`, `MEMORY.md` y
  evidencia propia en `evidencia/enmienda-sede-bodeguero.md`, sin crear una feature nueva.

#### Fuera

- Cambiar `GET /tickets/`, sus parámetros, su respuesta, `TicketRespuesta` o cualquier DTO.
- Agregar un endpoint, una operación de matriz, una capacidad, un rol, un permiso o una regla de
  autorización. La API sigue acotando por institución y el aislamiento por esquema no se toca; **no
  se reabre la matriz de la 007**.
- Cambiar la vista de detalle `/tickets/:id`, el acceso por URL a un pedido de otra sede o el
  gating de sus operaciones (013).
- Cambiar el badge de acciones pendientes (`GET /tickets/acciones-pendientes`), la campana, el
  dashboard, compras, inventario o informes. El KPI de pedidos activos del dashboard sigue siendo
  institucional por diseño.
- Acotar `GET /tickets/catalogos`, la lista de solicitantes o el catálogo de productos.
- Agregar un selector de sede al Bodeguero, al Administrador o a cualquier otro rol; agregar una
  opción «Todas las sedes»; persistir el alcance en URL, `localStorage`, preferencias o entre
  pestañas; ofrecer un control para desactivarlo.
- Reescribir, completar o migrar pedidos con `sede_id` nulo o ausente; cambiar la semilla o el DDL.
- Cambiar el contrato del hub de la 028 (dominios, frames, reconexión) o abrir una segunda conexión.
- Adelantar o alterar la Feature 015 (informes).

### 9.4 Decisiones

#### D-13 — El alcance es automático y fijo; no se agrega un selector de sede

El Bodeguero no elige sede: cuando su identidad tiene rol `Bodeguero`, el tablero aplica un alcance
fijo a la sede de su identidad. No se agrega un desplegable de sede ni una opción «Todas las
sedes».

**Por qué:** el Bodeguero opera una sola sede (`usuario.sede_id`, obligatoria desde la enmienda de
la 012); un selector tendría una única opción real y sugeriría una capacidad de elección que no
existe. Lo que se pidió es dejar de ver pedidos de otras sedes, no elegir entre ellas. Sin selector,
además, el alcance no se puede desactivar por error ni confundir con un filtro de usuario.

**Descartada:** un `<select>` de sede con una sola opción o con «Todas» —ofrecería una elección
inexistente y reabriría la pregunta de qué ve el Bodeguero al elegir otra sede—.

#### D-14 — El criterio es el rol exacto más la sede de la identidad, sobre la instantánea del pedido

Se acota solo cuando `identidad.rol === 'Bodeguero'` y `identidad.sede` no es nula ni ausente
(`null`/`undefined`); se conservan los pedidos con `ticket.sede_id === identidad.sede.sede_id`. La
comparación usa el `sede_id` de la **instantánea del pedido** (011), no la sede vigente del
departamento del solicitante ni el departamento del pedido. Un rol ausente, vacío, desconocido o
con otra grafía no acota ni concede: la regla no tiene alias (`Admin` no es `Administrador` y
tampoco existe un alias de `Bodeguero`).

**Por qué:** el rol es el único discriminador válido. El Solicitante **también** recibe `sede` en
`/auth/me` (la de su departamento), así que «tiene sede» no puede ser el disparador: acotar por
sede al Solicitante cambiaría su vista y podría ocultarle pedidos propios. La instantánea es la
misma fuente que usa el retiro de la 013 para decidir si un Bodeguero puede operar un pedido, pero
no se afirma que tablero y retiro sean el mismo dato en todo instante: la sede del tablero sale de
la identidad en memoria y un cambio de sede del usuario se refleja al recargar o al releer
`/auth/me`; si mientras tanto el retiro se intenta con una sede distinta, la API responde 409.

**Descartada:** acotar a cualquier identidad con `sede` no nula —el Solicitante también la tiene—;
comparar contra la sede actual del departamento del solicitante —la instantánea es la que gobierna
el retiro y no cambia retroactivamente—; aceptar alias de rol —contradice la 007—.

#### D-15 — Un pedido con `sede_id` nulo o ausente no pertenece a ninguna sede

Un pedido con `sede_id` nulo o ausente (`null`/`undefined`; la interfaz `Ticket` lo declara
opcional) no se considera de la sede del Bodeguero y no se pinta en su tablero. Sigue visible para
el Administrador y para el Solicitante dueño, a quienes el servidor se lo devuelva; su dato no se
reescribe ni se completa.

**Por qué:** nulo o ausente significa «sede desconocida», no «mi sede». Mostrarlo rompería la
promesa del alcance y podría presentar como propio un pedido que el Bodeguero no puede retirar: el
retiro de la 013 responde 409 cuando `ticket.sede_id` es nulo, y la acción pendiente de la 016 ya lo
trata como no propio. La alternativa de mostrarlos «por si acaso» reintroduce exactamente el ruido
que esta enmienda elimina. No hay pérdida de dato: el pedido sigue existiendo y visible para quien
corresponde.

**Descartada:** mostrar los nulos al Bodeguero con una marca «sin sede» —los volvería a poner en su
cola de trabajo sin poder operarlos—; asignarles una sede —inventaría un dato que la 011 dejó
deliberadamente nulo—; migrarlos en esta enmienda —fuera de alcance y sin fuente fiable—.

#### D-16 — Bodeguero sin sede: vacío fail-closed con aviso

Si la identidad es `Bodeguero` y `sede` es nula o ausente, el tablero no pinta pedidos ni columnas
con tarjetas; en su lugar muestra un aviso visible. No hay una sede por defecto, no se cae a «todas
las sedes» y no se ofrece un control para ver la institución completa. La barra de filtros deja de
mostrarse porque no hay conjunto que filtrar.

**Por qué:** sin sede no existe ningún pedido que pueda demostrarse propio. Mostrar los de la
institución reproduciría el problema original, con apariencia de legitimidad. Es el mismo criterio
fail-closed que la 018 aplica al Bodeguero sin sede en inventario (409) y que la 016 ya refleja en
el contador de acciones (cero). La enmienda de la 012 exige sede al crear un Bodeguero, así que
este estado es defensivo/legado; se cubre igual porque la identidad puede provenir de datos
anteriores.

**Descartada:** mostrar la institución completa «porque no hay filtro» —el peor resultado posible—;
inventar una sede por defecto —ocultaría el dato faltante—; bloquear la vista con un error de carga
—no es un fallo del servidor, es un contexto incompleto—.

#### D-17 — Se filtra antes de agrupar; contadores, filtros y orden quedan coherentes

El alcance se aplica sobre la respuesta de `GET /tickets/` **antes** de agrupar por estado. Los
filtros de prioridad, periodo y búsqueda se combinan en intersección con el alcance; los contadores
de cada columna cuentan el resultado ya acotado. El alcance **no** se agrega a `hayFiltros()`: no es
un filtro que el usuario haya puesto y no se puede limpiar. El vacío por filtros conserva su
mensaje actual y el vacío real conserva «Sin pedidos en esta columna». El orden de §8 se aplica
después, dentro de cada columna, y no cambia por el alcance.

**Por qué:** los contadores ya se derivan de las tarjetas y no existe una señal de contador aparte;
filtrar después de agrupar exigiría duplicar la regla y podría desincronizar el número del
contenido. Tratar el alcance como filtro cambiaría los textos de vacío existentes y haría creer al
Bodeguero que aplicó un filtro que no eligió. La disposición vigente es la de **tres columnas** de
la 013 §10/AC-62 —`EnRevision`, `EnCurso` y «Terminados»—, y se conservan aunque queden vacías; la
única excepción es el estado sin sede de D-16, donde no hay tablero que pintar.

**Descartada:** un `computed` aparte para el alcance aplicado después de agrupar —duplicaría el
recorrido y abriría la puerta a que contadores y vacío se desincronicen—; incluir el alcance en
`hayFiltros` —cambiaría el mensaje de vacío y sugeriría un filtro limpiable—.

#### D-18 — Es presentación, no autorización; el contrato del servidor no cambia

El alcance vive en la vista. `GET /tickets/` sigue devolviendo al Bodeguero los pedidos de su
institución y la autorización sigue siendo la de la 007 (API) más el aislamiento de la 008/010; no
se agrega parámetro, rol, capacidad ni operación. La vista de detalle (`/tickets/:id`) no se toca:
un Bodeguero que llegue por URL a un pedido de otra sede conserva el comportamiento actual de la
013. Esta enmienda no convierte el filtro en una frontera de seguridad ni reabre la matriz de la
007.

**Por qué:** se pidió explícitamente un cambio de frontend, y el modelo del proyecto ya separa
presentación (cliente) de autorización (API) desde la 007. Llevar el alcance al servidor reabriría
007/008/013, cambiaría el contrato de `GET /tickets/`, la matriz y OpenAPI, y afectaría al
Administrador y al badge de la 016. El residual —el Bodeguero puede leer por API o abrir por URL un
pedido de otra sede de su institución— es el comportamiento vigente y se registra como aceptado;
si se quisiera cerrar, sería una feature de autorización aparte, no esta enmienda.

**Descartada:** filtrar en el backend con un `sede_id` de la identidad —reabre la matriz y el
contrato—; ocultar el enlace al detalle ajeno —la tarjeta ya no se pinta; la URL directa queda fuera
de alcance—; cambiar el badge o el detalle para «compensar» —no están en el problema—.

#### D-19 — El alcance es visible: nota para el Bodeguero y aviso sin sede

Con sede, el Bodeguero ve junto al tablero el texto **«Solo se muestran los pedidos de tu sede:
{nombre de la sede}.»**. Sin sede, el aviso es **«Tu usuario no tiene una sede asignada. No se
muestran pedidos hasta que un administrador te asigne una sede.»**. Ambos son texto visible en el
orden de lectura, no dependen solo del color y no son controles: no se pueden desactivar.
Administrador y Solicitante no ven la nota. No se agrega una clave nueva al catálogo de iconos de
la 029; si se usa un icono, sale de las claves existentes y se consume con `app-icono`.

**Por qué:** un filtro automático que oculta filas sin explicación se percibe como pérdida de datos.
La nota sustituye a la señal que daría un selector («estás viendo X») sin ofrecer una elección que
no existe. El texto literal permite verificarlo en una prueba de DOM y evita que el alcance quede
implícito. Que el mensaje no use el color como único portador evita excluir a quien no distingue
colores, y no agregar una clave de icono evita reabrir la 029.

**Descartada:** un icono nuevo en `ICONOS` —reabriría el catálogo de la 029—; un aviso solo visual
con color —inaccesible—; explicar el filtro con jerga técnica (`sede_id`, «tenant») —el lenguaje
visible es de negocio—.

#### D-20 — La identidad sale de `/auth/me`; no hay segunda consulta ni parámetro de ámbito

El rol y la sede se leen de la identidad que la aplicación ya tiene (`/auth/me`, resuelta antes de
activar la ruta por el guard de rol). El tablero no repite la consulta de identidad, no pide la
sede a otro endpoint y no envía `sede_id` ni `institucion_id` en sus peticiones.

Una identidad `null` antes del montaje no activa ningún alcance ni se interpreta como «sin filtro»:
el guard de rol no activa la vista y, si el componente se montara de forma defensiva sin identidad,
no pinta pedidos (fail-closed) hasta que la identidad se resuelva; nunca cae a la institución
completa. Si la identidad se pierde **después** del montaje (por ejemplo, un cierre de sesión o un
fallo de `/auth/me`), el tablero no activa un alcance nuevo ni cae a la institución completa:
**conserva el último alcance de sede conocido** y no pinta pedidos de otras sedes. Se elige
conservar el último alcance —y no sustituir el tablero por un error— porque el riesgo relevante es
presentar datos de otra sede, no perder la vista; una recarga o una nueva relectura de `/auth/me`
resuelve la identidad y, si es otra sede, recalcula el alcance. Un error de red de la carga del
tablero sí conserva su mensaje y su reintento (AC-32/AC-37).

**Por qué:** la identidad ya es la fuente única de rol y contexto organizacional (008, AC-22), y
duplicarla abriría una segunda vía que podría desincronizarse. Enviar la sede al servidor sugeriría
que el cliente elige el ámbito, algo que la 007/008 prohíben.

**Descartada:** un parámetro `sede_id` en `GET /tickets/` —contrato y autorización nuevos—; una
consulta adicional a `/auth/me` desde el tablero —duplicaría la identidad en vuelo—.

### 9.5 Reglas del flujo

1. Clerk autentica y el guard de rol espera la identidad antes de activar la vista. El tablero
   carga `GET /tickets/catalogos` y `GET /tickets/` como hoy, sin peticiones nuevas por esta
   enmienda. Si la identidad no está disponible (`null`), el guard no activa la vista; si se pierde
   después del montaje, se conserva el último alcance de sede conocido y no se amplía a la
   institución (D-20).
2. Si la identidad es `Bodeguero` y tiene sede, el tablero aplica el alcance fijo a esa sede sobre
   la respuesta ya acotada por el servidor. No se emite ninguna petición nueva ni se agrega un
   parámetro.
3. Si la identidad es `Bodeguero` y no tiene sede (nula o ausente), el tablero se sustituye por el
   aviso de D-19; no se pintan columnas con tarjetas, no se muestran filtros y no hay fallback a la
   institución.
4. Si la identidad es `Administrador`, la vista presenta la respuesta íntegra del servidor,
   incluidas todas las sedes de su institución y los pedidos con `sede_id` nulo o ausente. No ve la
   nota de alcance.
5. Si la identidad es `Solicitante`, la vista presenta sus pedidos tal como los devuelve el
   servidor, **sin** recortarlos por la sede de su identidad y sin nota de alcance.
6. Un pedido con `sede_id` nulo o ausente no coincide con una sede concreta: queda fuera del tablero
   del Bodeguero y conserva su visibilidad para Administrador y Solicitante dueño.
7. El alcance se combina en intersección con prioridad, periodo y búsqueda, y se aplica antes de
   agrupar; los contadores de columna cuentan solo las tarjetas visibles. El alcance no se puede
   limpiar, no aparece en `hayFiltros()` y no altera el significado de los vacíos existentes.
8. El orden de §8 se aplica después de agrupar, dentro de cada columna, y no cambia por el alcance:
   «Más recientes» y «Más antiguos» siguen ordenando solo las tarjetas visibles.
9. Las tres columnas vigentes —`EnRevision`, `EnCurso` y «Terminados»— se conservan aunque queden
   vacías. La excepción es el estado sin sede de D-16, que no pinta tablero.
10. El vacío de una columna muestra «Ningún pedido coincide con los filtros» si hay periodo,
    prioridad o búsqueda activos, y «Sin pedidos en esta columna» si no hay ninguno; el estado sin
    sede no se presenta como tablero vacío.
11. El refresco del hub de la 028 relee la lista en silencio y el alcance se reaplica sobre la nueva
    respuesta; se conservan filtros, orden, búsqueda, scroll y estado de carga, y no se abre una
    segunda conexión. Ningún frame intermedio muestra pedidos de otra sede.
12. Carga y error conservan su comportamiento: el esqueleto, el mensaje de error y el reintento no
    cambian; un fallo del refresco no vacía las tarjetas ni se presenta como «sin pedidos». La
    vista no envía `sede_id`, `institucion_id` ni cabeceras nuevas, y no persiste el alcance.

### 9.6 Contrato de la interfaz

| Elemento | Contrato |
|---|---|
| Sujeto del alcance | Identidad con rol exacto `Bodeguero`. Administrador, Solicitante y cualquier otro rol no se acotan. |
| Dato de sede | `identidad.sede.sede_id` y `identidad.sede.nombre` de `/auth/me`; nula o ausente activa el estado sin sede. |
| Predicado | Se conserva el pedido si `ticket.sede_id === identidad.sede.sede_id`; `null` y `undefined` nunca coinciden. |
| Orden de aplicación | Servidor (institución/propiedad) → alcance de sede → filtros de usuario (periodo, prioridad, búsqueda) → agrupación por estado → orden de §8 → contadores. |
| Nota con sede | «Solo se muestran los pedidos de tu sede: {nombre}.», visible, no desactivable y solo para el Bodeguero. |
| Aviso sin sede | «Tu usuario no tiene una sede asignada. No se muestran pedidos hasta que un administrador te asigne una sede.»; sustituye tablero y filtros; solo para el Bodeguero. |
| Contadores | Cuentan solo las tarjetas visibles tras el alcance y los filtros de usuario. |
| Vacío | «Sin pedidos en esta columna» cuando no hay filtros de usuario; «Ningún pedido coincide con los filtros» cuando los hay; el estado sin sede no se presenta como tablero vacío. |
| Contrato del backend | Sin cambios: `GET /tickets/` no gana parámetros ni campos; `TicketRespuesta` ya publica `sede_id`; no hay endpoint, DTO, matriz ni operación OpenAPI nuevos. |
| Autorización | Sin entradas nuevas en la matriz; el alcance es presentación y no reabre la 007. El detalle y el badge conservan su comportamiento. |
| Red | Sin `sede_id`, `institucion_id` ni cabeceras nuevas; se conservan las mismas lecturas del arranque, del refresco y del alta. |
| Persistencia | Ninguna: el alcance no se guarda en URL, `localStorage`, preferencias ni entre pestañas, y no se puede desactivar. |
| Estilos y accesibilidad | Textos literales visibles, no solo color; sin `styles`/`styleUrls` ni `<style>`; solo Tailwind; sin clave de icono nueva. |

### 9.7 Criterios de aceptación (AC-31…AC-40)

> **Registro de evidencia (03/Dic/2026).** Los diez criterios quedan `[x]`: nueve acreditados por
> tests y/o recorrido manual, y **AC-40 parcial aceptada** (recorrido en 4200 y 8080 **sin recrear
> la base**, por decisión explícita del usuario; los conteos canónicos de §9.8.1 no se ejecutaron).
> **La enmienda queda verificada y cerrada el 03/Dic/2026 con `@reviewer` APROBADO** (AC-31…AC-39
> acreditados; AC-40 parcial aceptada). Evidencia en
> [`evidencia/enmienda-sede-bodeguero.md`](evidencia/enmienda-sede-bodeguero.md).

- [x] **AC-31 — El Bodeguero con sede ve únicamente los pedidos de su sede.** DADO un Bodeguero
  autenticado con `identidad.sede.sede_id = S` y una respuesta de `GET /tickets/` que contiene
  pedidos de `S` y pedidos de **otra sede** de la misma institución, CUANDO abre «Estados de
  pedidos», ENTONCES se presentan solo las tarjetas cuyo `ticket.sede_id === S`, en la columna de su
  estado; ninguna tarjeta de otra sede aparece en el DOM; los contadores de cada columna cuentan
  solo esas tarjetas; y no se ofrece ningún selector de sede ni una opción para ver otras. El caso
  `sede_id` nulo o ausente se cubre en AC-34.
  - **Evidencia prevista:** caso *«el Bodeguero con sede solo ve los pedidos de su sede»* en
    `tickets.component.spec.ts`, con un lote de dos sedes y sin nulos (el nulo es AC-34); DOM sin
    tarjetas ajenas y contadores por columna; recorrido manual 4200 con el Bodeguero demo.
  - **Evidencia (03/Dic/2026):** caso *«el Bodeguero con sede solo ve los pedidos de su sede
    (AC-31)»* en verde; manual en 4200 y 8080 con `bodeguero.test+clerk_test@example.com` (Sede
    Maipu): 6 tarjetas (#1, #4, #7, #8, #9, #10), ninguna de Sede Providencia y sin selector de
    sede. `evidencia/enmienda-sede-bodeguero.md` §4 y §8.1.

- [x] **AC-32 — Bodeguero sin sede: vacío fail-closed con aviso.** DADO un Bodeguero con
  `identidad.sede` nula o ausente (`null`/`undefined`), CUANDO abre el tablero aunque la respuesta
  traiga pedidos de su institución, ENTONCES **no se pinta el tablero ni la barra de filtros**; se
  muestra solo el aviso con el texto literal «Tu usuario no tiene una sede asignada. No se muestran
  pedidos hasta que un administrador te asigne una sede.»; el aviso no se presenta como tablero
  vacío ni como «Sin pedidos en esta columna»; la vista no ofrece una sede por defecto, no muestra
  pedidos de otras sedes y no permite limpiar el estado para verlos; y un error de carga conserva
  su mensaje y su botón de reintento, sin sustituirlos por el aviso.
  - **Evidencia prevista:** caso *«el Bodeguero sin sede ve el aviso y ningún pedido»*; la enmienda
    de la 012 exige sede al alta de Bodeguero, por lo que el caso es defensivo/legado y se prueba
    con la identidad del componente, no con un usuario nuevo en la semilla. Se cubren `sede: null`
    y `sede` omitida, y se conserva la prueba existente de error de carga con reintento.
  - **Evidencia (03/Dic/2026):** casos *«el Bodeguero sin sede ve el aviso y ningún pedido
    (AC-32)»*, *«el Bodeguero con la sede omitida también queda en el aviso (AC-32)»* y *«un error
    de carga conserva mensaje y reintento aunque no haya sede (AC-32)»* en verde. El estado sin sede
    no se forzó en el recorrido manual: se acredita por componente (§9.8.2).

- [x] **AC-33 — Administrador y Solicitante conservan su vista.** DADO un Administrador, CUANDO
  abre el tablero, ENTONCES ve exactamente los pedidos que devolvió el servidor —todas las sedes de
  su institución, incluidos los de `sede_id` nulo o ausente— y no ve la nota de alcance. DADO un
  Solicitante con `identidad.sede` no nula, ENTONCES ve exactamente los pedidos propios que devolvió
  el servidor, sin recorte por esa sede y sin nota. En ambos casos se conservan las peticiones
  actuales, sin parámetros de sede ni de institución, y un rol desconocido no activa el alcance.
  - **Evidencia prevista:** casos *«el Administrador conserva todos los pedidos de la institución»*,
    *«el Solicitante con sede conserva su vista sin recorte por sede»* y *«un rol desconocido no
    activa el alcance del Bodeguero»*; recorrido manual con Administrador y Solicitante.
  - **Evidencia (03/Dic/2026):** casos *«el Administrador conserva todos los pedidos de la
    institución (AC-33)»*, *«el Solicitante con sede conserva su vista sin recorte por sede
    (AC-33)»* y *«un rol desconocido no activa el alcance del Bodeguero (AC-33)»* en verde; manual
    en 4200 y 8080 con `admin020.test+clerk_test@example.com`: 10 tarjetas y sin nota de alcance.
    La fila del Solicitante no se registró en el recorrido y su contraste se acredita por
    componente (§9.8.2).

- [x] **AC-34 — `sede_id` nulo o ausente excluido para el Bodeguero.** DADO un Bodeguero con sede
  y un pedido legado con `sede_id` nulo o con la propiedad omitida (`null`/`undefined`; la interfaz
  `Ticket` la declara opcional), CUANDO se pinta el tablero, ENTONCES ese pedido no aparece en
  ninguna columna ni en los contadores del Bodeguero; el mismo pedido sigue visible para el
  Administrador y para su Solicitante dueño, cuyas vistas no cambian. No se reescribe, completa ni
  elimina el dato.
  - **Evidencia prevista:** caso *«el Bodeguero excluye los pedidos con sede nula o ausente»* con
    **dos fixtures**: uno con `sede_id: null` y otro que omite la propiedad; la semilla no contiene
    tickets con `sede_id` nulo o ausente, así que el caso se acredita con fixture; contraste de que
    el Administrador los conserva.
  - **Evidencia (03/Dic/2026):** caso *«el Bodeguero excluye los pedidos con sede nula o ausente
    (AC-34)»* con las dos fixtures (`sede_id: null` y propiedad omitida) en verde; la base no
    contiene tickets con `sede_id` nulo (§7 de la evidencia), así que el manual no aplica.

- [x] **AC-35 — Combinación con prioridad, periodo, búsqueda y orden; contadores y vacío.** DADO un
  Bodeguero con sede, CUANDO selecciona una prioridad, un periodo o escribe una búsqueda, ENTONCES
  el alcance de sede y los tres filtros se aplican en intersección antes de agrupar; los contadores
  de columna reflejan el resultado; ninguna combinación recupera pedidos de otra sede ni con
  `sede_id` nulo o ausente; y el orden de §8 se aplica después, dentro de cada columna. CUANDO los
  filtros de usuario vuelven a su valor por defecto, ENTONCES se recuperan todos los pedidos de la
  sede del Bodeguero, nunca los de otras. `hayFiltros()` sigue distinguiendo el vacío por filtros del
  vacío real, y una columna vacía conserva sus dos mensajes actuales.
  - **Evidencia prevista:** casos *«el alcance se combina con periodo, prioridad y búsqueda y ajusta
    contadores y vacío»*, *«limpiar los filtros de usuario no amplía el alcance»* y *«el orden de
    §8 sigue aplicándose solo a las tarjetas visibles»*.
  - **Evidencia (03/Dic/2026):** los tres casos en verde; el alcance combinado con periodo,
    prioridad, búsqueda y orden se acredita por componente. No se combinaron filtros en el
    recorrido manual confirmado.

- [x] **AC-36 — El alcance es visible y accesible (presentación de AC-33).** DADO un Bodeguero con
  sede `S` y nombre `N`, CUANDO se pinta el tablero, ENTONCES se muestra el texto literal «Solo se
  muestran los pedidos de tu sede: N.» como contenido visible en el flujo, no solo `textContent`:
  el elemento no está `sr-only`, `hidden` ni con `display:none`, y no depende solo del color; no es
  un control desactivable. DADO un Administrador o un Solicitante, ENTONCES la nota no aparece. DADO
  el estado sin sede de AC-32, ENTONCES el aviso es visible y usa el texto literal de AC-32. La
  vista no declara `styles`/`styleUrls` ni incluye `<style>` en el template, y no agrega una clave
  nueva al catálogo de iconos de la 029. AC-36 verifica la presentación del alcance y la ausencia de
  la nota en los roles de AC-33; no añade una regla funcional nueva.
  - **Evidencia prevista:** caso *«la nota de alcance muestra el nombre de la sede y solo la ve el
    Bodeguero»*; aserción de visibilidad real (no `sr-only`/`hidden`/`display:none`, texto en el
    flujo) y de su ausencia por rol; comprobación de fuente: el componente no declara
    `styles`/`styleUrls` y el template no contiene `<style>`; recorrido manual.
  - **Evidencia (03/Dic/2026):** caso *«la nota de alcance muestra el nombre de la sede y solo la
    ve el Bodeguero (AC-36)»* y comprobación de fuente (sin `styles`/`styleUrls` ni `<style>`) en
    verde; manual en 4200 y 8080: nota «Solo se muestran los pedidos de tu sede: Sede Maipu» visible
    para el Bodeguero y ausente para el Administrador.

- [x] **AC-37 — Refresco en vivo y estados de carga/error.** DADO el hub de la 028 emitiendo
  `pedidos` o `inventario`, CUANDO el tablero relee en silencio, ENTONCES el alcance de sede se
  reaplica sobre la nueva respuesta, se conservan filtros, orden y búsqueda, no se abre una segunda
  conexión y ningún frame intermedio muestra pedidos de otra sede. DADO un error de carga, la vista
  conserva su mensaje y su botón de reintento; un fallo del refresco no vacía las tarjetas ni se
  presenta como «sin pedidos».
  - **Evidencia prevista:** caso *«el refresco del hub reaplica el alcance sin perder filtros»* con
    el doble de `TiempoRealService`; las pruebas existentes de carga y error se conservan.
  - **Evidencia (03/Dic/2026):** casos *«el refresco del hub reaplica el alcance sin perder filtros
    (AC-37)»* y *«un fallo del refresco conserva las tarjetas de la sede y no se presenta como «sin
    pedidos» (AC-37)»* en verde, sin segunda conexión y con las pruebas de carga/error intactas.

- [x] **AC-38 — Sin cambios de contrato, datos ni permisos; presentación y no autorización.** DADO
  el cambio, CUANDO se revisan la red y el contrato, ENTONCES `GET /tickets/` y
  `GET /tickets/catalogos` conservan su método, ruta, respuesta y parámetros; la vista no envía
  `sede_id`, `institucion_id` ni cabeceras nuevas; no se agrega endpoint, campo, DTO, permiso ni
  capacidad; `MATRIZ_PERMISOS` y `/openapi.json` conservan su cardinalidad **sin cambios respecto de
  la línea base de la enmienda (hoy 77 y 79)**: se verifica el delta (mismas operaciones y mismas
  claves que antes), no un absoluto aislado; no hay cambios de DDL, semilla, token de esquema ni
  modelo de datos; y la vista de detalle y el badge de acciones pendientes conservan su
  comportamiento. La API sigue siendo la frontera de autorización y no se reabre la matriz de la
  007.
  - **Evidencia prevista:** caso *«el tablero no envía parámetros de sede ni de institución»* con
    `HttpTestingController` (`expectNone` de parámetros y cabeceras de ámbito); comparación de la
    matriz y de OpenAPI contra la línea base registrada al iniciar la enmienda (delta 0, sin altas
    ni bajas); `git diff` acotado a frontend y documentación. La ejecución de las suites se acredita
    en AC-39.
  - **Evidencia (03/Dic/2026):** casos *«el tablero no envía parámetros de sede ni de institución
    (AC-38)»* y *«el alta de pedidos tampoco envía la sede ni la institución (AC-38)»* en verde;
    `MATRIZ_PERMISOS` **77** y OpenAPI **79** (delta 0); `git diff` sin cambios en `backend/` ni en
    `database/`. `evidencia/enmienda-sede-bodeguero.md` §3.

- [x] **AC-39 — Pruebas automatizadas.** DADO el cambio, CUANDO se ejecuta la suite del frontend,
  ENTONCES existen casos que cubren AC-31…AC-37 y las aserciones de red de AC-38 en
  `tickets.component.spec.ts` (o en el spec hermano que corresponda si la regla se extrae) y
  `ng test --watch=false --browsers=ChromeHeadless` queda en verde; `ng build` compila; y `pytest`
  del backend permanece en verde sin cambios de producción. Los casos verifican el rol exacto
  `Bodeguero`, la exclusión de `sede_id` nulo o ausente, la ausencia de nota para los otros roles y
  la no emisión de parámetros de sede o institución. La comprobación de contrato (matriz/OpenAPI)
  se acredita en AC-38; AC-39 solo ejecuta las suites y el build.
  - **Evidencia prevista:** salida de `ng test` y `ng build`; `pytest`; nombres y resultados de los
    casos nuevos registrados en la evidencia de cierre.
  - **Evidencia (03/Dic/2026):** `ng test` **951 SUCCESS / 0 FAILED** (spec del tablero **140**);
    `pytest` **2575 passed, 145 skipped, 0 failed**; `ng build` limpio con Initial **391,87 kB**
    (`main-4UARFUHH.js`). `evidencia/enmienda-sede-bodeguero.md` §5.

- [x] **AC-40 — Recorrido manual en 4200 y humo en 8080 reconstruido.** DADO la base **recreada con
  la semilla canónica** (`docker compose -f docker-compose.yml down -v` + `up -d`, o `reset-db`),
  CUANDO el Bodeguero demo de `INST-001` (Sede Maipu, nombre que devuelve `/auth/me`) abre el
  tablero en 4200, ENTONCES ve **4 de los 8** pedidos de la institución (#1, #4, #7 y #8) y los
  contadores **2 / 0 / 2**; el Administrador conserva los **8** (#1…#8) con **4 / 2 / 2**; y un
  Solicitante conserva sus pedidos propios (por ejemplo, `diego.munoz`, dueño de #1 y #4).
  CUANDO se reconstruye la imagen del frontend
  (`docker compose -f docker-compose.yml build frontend` + `up -d frontend`), el recorrido de humo
  en 8080 muestra el mismo alcance. No se acepta 8080 sin reconstruir como evidencia. Si la
  identidad Clerk de `marcela.nunez` (usuario 7, rol 3, Sede Providencia) existe en el entorno, se
  contrasta el resultado complementario esperado (**#2, #3, #5 y #6**, contadores **2 / 2 / 0**);
  si no existe, la fila se declara no ejecutada y se acredita por componente.
  - **Evidencia prevista:** recorrido funcional 4200 con lectura real y humo 8080 en
    `docs/spec/features/004-tablero-kanban/evidencia/enmienda-sede-bodeguero.md`; tabla de pedidos
    visibles y contadores por rol; precondición de base recreada anotada; captura o registro del
    aviso si se fuerza el estado sin sede.
  - **Evidencia (03/Dic/2026) — parcial aceptada:** recorrido manual confirmado por el usuario en
    **4200 y 8080** con la base **no recreada** (decisión explícita): Bodeguero de Sede Maipu → 6
    tarjetas (#1, #4, #7, #8, #9, #10) y **2 / 1 / 3**, sin #2/#3/#5/#6 (Providencia), nota «Solo se
    muestran los pedidos de tu sede: Sede Maipu» y sin selector; Administrador → 10 tarjetas y
    **4 / 3 / 3**, sin nota. Los conteos canónicos de §9.8.1 (4 de 8 y 2/0/2; 8 y 4/2/2) **no se
    ejecutaron**, por lo que el criterio queda **parcial aceptada**, igual que AC-20/AC-21 de la
    016. `evidencia/enmienda-sede-bodeguero.md` §8.

### 9.8 Verificación y evidencia esperada

Los nombres de los casos son **previstos**; al aprobarse la enmienda, `plan.md` y `tasks.md`
concretarán los archivos, el orden TDD y los comandos sin alterar el qué de estos AC. La evidencia
de esta §9 se registra en un archivo propio,
`docs/spec/features/004-tablero-kanban/evidencia/enmienda-sede-bodeguero.md`, y no se mezcla con el
`evidencia/README.md` de §8.

| Criterio | Tipo de prueba | Evidencia esperada |
|---|---|---|
| AC-31 | Componente (`ng test`) + manual | Caso con un lote de dos sedes, sin nulos (el nulo es AC-34); DOM sin tarjetas de otra sede; contadores; ausencia de selector. Manual 4200: 4 de 8 y **2 / 0 / 2**. |
| AC-32 | Componente | Identidad `Bodeguero` con `sede: null` y con `sede` omitida; solo el aviso, sin tablero ni barra de filtros; texto literal; sin fallback; error de carga con mensaje y reintento. |
| AC-33 | Componente + manual | Administrador con lote de dos sedes y `sede_id` nulo o ausente → todo visible y sin nota; Solicitante con `sede` no nula → solo sus pedidos y sin nota; rol desconocido no acota. Manual con Administrador y Solicitante. |
| AC-34 | Componente | Dos fixtures: `sede_id: null` y propiedad omitida (`undefined`); excluidos para Bodeguero, conservados para Administrador y para el Solicitante dueño. |
| AC-35 | Componente | Intersección con periodo, prioridad y búsqueda; contadores; limpiar filtros de usuario no recupera otras sedes; orden de §8 sobre lo visible; mensajes de vacío intactos. |
| AC-36 | Componente (DOM) + fuente + manual | Texto literal de la nota con el nombre de la sede; visibilidad real (no `sr-only`/`hidden`/`display:none`); ausencia en Administrador/Solicitante (presentación de AC-33); aviso sin sede; sin `styles`/`styleUrls` ni `<style>`; sin clave de icono nueva. |
| AC-37 | Componente (hub falso) + regresión | Emisión de `pedidos`/`inventario` y relectura con lote mixto → solo la sede; filtros conservados; sin segunda conexión; carga/error intactos. |
| AC-38 | Red + contrato | Sin `sede_id`/`institucion_id`/cabeceras nuevas; matriz y OpenAPI con **delta 0** respecto de la línea base (hoy 77/79); `TicketRespuesta` intacta; detalle y badge sin cambios; `git diff` sin backend ni `database/`. La ejecución de suites se acredita en AC-39. |
| AC-39 | Suites | `npx ng test --watch=false --browsers=ChromeHeadless` en verde; `ng build` limpio; `pytest` en verde sin cambios de producción. La comprobación de contrato se acredita en AC-38. |
| AC-40 | Manual 4200 + humo 8080 | Base recreada con la semilla canónica; tabla de pedidos visibles y contadores por rol; 8080 reconstruido antes del humo; registro en `evidencia/enmienda-sede-bodeguero.md`. |

#### 9.8.1 Recorrido manual previsto con la semilla QA

**Precondición:** la base debe estar **recreada con la semilla canónica** (`docker compose -f
docker-compose.yml down -v` y luego `up -d`, o `reset-db`) para la acreditación plena. La base de
desarrollo conserva pedidos de recorridos anteriores (#12 y otros) y, sin recrearla, los conteos
4/8, 2/0/2 y 4/2/2 no son reproducibles; en ese caso el recorrido no acredita AC-40 en pleno. La
parcial con la base vigente se aceptó por decisión del usuario y fue ratificada por el `@reviewer`
(AC-40 parcial aceptada). El nombre de la sede se pinta tal como lo devuelve `/auth/me`; en la
semilla es `Sede Maipu`, sin tilde.

| Rol | Sede | Pedidos visibles de `INST-001` | Contadores EnRevision / EnCurso / Terminados |
|---|---|---|---|
| Bodeguero demo (`bodeguero.test…`) | Sede Maipu | #1, #4, #7, #8 | 2 / 0 / 2 |
| `marcela.nunez` (usuario 7, rol 3), si su identidad Clerk existe en el entorno | Sede Providencia | #2, #3, #5, #6 | 2 / 2 / 0 |
| Administrador | — | #1…#8 | 4 / 2 / 2 |
| Solicitante `diego.munoz` (dueño de #1 y #4) | — | #1, #4 | — |

Los pedidos #5 y #6 son `EnCurso` de Sede Providencia: el Bodeguero de Sede Maipu debe ver la
columna «EnCurso» vacía, no con esos dos pedidos. Los pedidos #7 y #8 son `Cerrado` de Sede Maipu y
se agrupan en «Terminados».

#### 9.8.2 Límites de la evidencia

- La semilla no contiene pedidos con `sede_id` nulo o ausente: ambos casos se acreditan con las
  **dos fixtures** de AC-34, no con el recorrido manual.
- La enmienda de la 012 exige sede al alta de un Bodeguero; el estado sin sede se acredita con la
  identidad del componente y no se fuerza en la semilla.
- El contraste «sin recorte por sede» del Solicitante **solo se demuestra en componente**: en la
  semilla sus pedidos propios pertenecen a su sede actual.
- La fila de `marcela.nunez` depende de que su identidad Clerk exista en el entorno. Si no existe,
  la fila se declara **no ejecutada** y el caso se acredita por componente; no se inventa una
  cuenta.
- El residual de D-18 (lectura directa de la API o del detalle por URL) no se corrige en esta
  enmienda y no se presenta como una garantía de aislamiento.
- 8080 sirve un build congelado: el humo exige reconstruir la imagen (`AGENTS.md` §8.6).
- La base de desarrollo conserva pedidos de recorridos anteriores; sin recrearla, el recorrido no
  acredita AC-40 en pleno (ver 9.8.1). La acreditación plena exige recrear la base, pero se aceptó la
  parcial con la base vigente por decisión del usuario, ratificada por el `@reviewer`.

### 9.9 Superación y cierre

- **La 004 no reescribe su cierre.** El estado histórico (`aprobada`, cerrada el 13/Oct/2026), su
  tabla de AC-1…AC-27, la evidencia de verificación, §7 y la enmienda §8 quedan **sin reescribir**:
  esta §9 es **aditiva** y registra su propia superación.
- **AC-2, AC-3, AC-5, AC-6, AC-7, AC-8 y AC-28…AC-30 siguen vigentes.** El alcance de sede se suma
  como un predicado de presentación antes de agrupar; los contadores y los vacíos se leen sobre el
  conjunto ya acotado, y el orden de §8 no cambia. No se reescribe ninguno de sus textos.
- **§3, §7 y §8.3 quedan superados solo para el Bodeguero, sin reescribir su texto histórico.**
  Quedan superadas las líneas «Filtro por solicitante, departamento o sede: se ve todo el sistema»
  (§3), «no se filtra por rol ni sede» (§7) y «Filtros por solicitante, departamento o sede, que
  siguen fuera de alcance desde el cierre de la 004» (§8.3). Para Administrador, Solicitante y
  cualquier otro rol siguen vigentes: no hay filtro de sede para ellos; no se reabre la 007 ni se
  cambia la matriz.
- **Sin feature nueva.** Es una enmienda aditiva a la 004. `plan.md` y `tasks.md` de la enmienda se
  redactan **después de la aprobación** del usuario; este documento no los incluye. El **cierre
  (03/Dic/2026)** se registra al final de esta §9.
- **Sin cambios de contrato ni de esquema:** `GET /tickets/` no gana parámetros ni campos; no hay
  DDL, semilla, token, matriz ni `stack.md` que actualizar. Por ser un cambio de frontend, el cierre
  exigirá reconstruir la imagen y verificar los dos puertos (`AGENTS.md` §8.6), además de
  `ng test`, `ng build`, la evidencia propia en
  `evidencia/enmienda-sede-bodeguero.md` (sin mezclarla con el `README.md` de §8), la anotación de
  la fila 004 en `roadmap.md` y `MEMORY.md`.
- **Dudas abiertas:** no quedan dudas de diseño. Se cierran en esta revisión: `sede_id` nulo o
  ausente se trata igual (D-15/AC-34); la identidad nula antes del montaje no activa la vista y, si
  se pierde después, se conserva el último alcance de sede (D-20/§9.5); el cambio de sede en vuelo
  se refleja al releer `/auth/me` y el retiro responde 409 si difiere (D-14); y la 028 se lee dentro
  del alcance de sede (párrafo de relación). La acreditación plena de AC-40 exige recrear la base con
  la semilla canónica; la parcial con la base vigente se aceptó por decisión del usuario y fue
  ratificada por el `@reviewer`.
- **Cierre (03/Dic/2026).** La enmienda queda **verificada y cerrada** con veredicto de `@reviewer`
  **APROBADO**: AC-31…AC-39 acreditados y **AC-40 parcial aceptada** (recorrido 4200/8080 sin recrear
  la base, decisión del usuario; los conteos canónicos de §9.8.1 no se ejecutaron). Suites `ng test`
  **951 / 140 SUCCESS**, `pytest` **2575 passed / 145 skipped / 0 failed**, build **391,87 kB**
  (`main-4UARFUHH.js`), matriz **77** / OpenAPI **79**. La evidencia es la **confirmación textual del
  usuario** —**sin capturas**, excepción aceptada— y vive en
  [`evidencia/enmienda-sede-bodeguero.md`](evidencia/enmienda-sede-bodeguero.md). `roadmap.md` y
  `MEMORY.md` registran el cierre sin reescribir la historia de la 004.
- **Residual de D-18 cerrado por la enmienda 007, cerrada el 04/Dic/2026.** La enmienda post-cierre de la Feature 007 «lectura de tickets —
  Bodeguero por sede, Solicitante por departamento» lleva al servidor la regla que esta §9
  resolvió como presentación: `GET /tickets/`, `GET /tickets/{id}`,
  `GET /tickets/{id}/historial` y `POST /tickets/{id}/rechazo` quedan acotados a
  `usuario.sede_id` para el rol exacto `Bodeguero`. Esta §9 **no se reabre ni se reescribe**:
  su filtro de presentación se conserva como defensa en profundidad y AC-38 sigue siendo
  cierto para el diff de esta §9 (solo frontend). La nota solo registra que el residual
  de autorización que D-18 dejó aceptado se cierra en la 007. El alcance de lectura del
  Solicitante por departamento también se registra en la 007 y no cambia esta §9, que sigue
  siendo solo del Bodeguero. La 004 sigue cerrada.
- **Lectura de AC-33, §9.2 y §9.5 tras la 007 (03/Dic/2026).** La frase de AC-33 «el
  Solicitante ve exactamente los pedidos propios que devolvió el servidor» se lee, tras esta
  enmienda de la 007, como «los pedidos de su departamento que devolvió el servidor». La
  misma lectura alcanza §9.2 (punto 3) y §9.5 (regla 5) cuando dicen «los suyos» o «sus
  pedidos»: se leen como «los de su departamento». AC-33 y §9.2/§9.5 no se reescriben; su
  evidencia del 03/Dic/2026 queda como registro y el filtro de esta §9 sigue siendo solo del
  Bodeguero.
