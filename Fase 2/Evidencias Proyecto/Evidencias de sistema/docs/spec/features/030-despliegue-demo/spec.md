# Feature 030: Despliegue de la demostración en la nube (Neon + Render + Vercel)

**Estado:** aprobada (01/Dic/2026); `@reviewer` **APROBADO** (01/Dic/2026, tras cuatro rondas de QA)
**Release:** 2.0 — Sprint 7 (cierre del Hito 2)
**Tipo:** Despliegue de infraestructura, configuración por entorno e higiene de secretos; sin cambios de modelo de datos, contrato de negocio ni permisos, y sin cambios del **mecanismo** de autenticación
**Sucede a:** Feature 029 (marca e iconografía, implementada el 30/Nov/2026 y **no cerrada**); la 029 no se reabre
**Hito:** 2 — 11/Dic/2026

> **Relación con 015 y 029.** La 030 es un incremento de **operación**, no de producto: no
> reabre la 029 ni altera el orden de la 015. La 029 queda pendiente de su validación y de su
> recorrido manual; la 030 no toca marca, iconografía, paleta ni shell.
>
> **Relación con la 024, 025 y 028.** La 030 **consume** su contrato y no lo reescribe: `/health` y
> `/ready` (024), el limitador distribuido con Redis (025), el canal SSE y el hub de invalidación
> (028) y la campana/contador (016) siguen siendo lo que su norma dice. Lo único que cambia es de
> dónde salen sus valores por entorno y cómo se verifica el conjunto fuera de la máquina de
> desarrollo.
>
> **Revisión 2 (01/Dic/2026, `@reviewer`).** Se corrigen los bloqueantes del veredicto: el Redis del
> demo es la **URL interna** `redis://` (el `rediss://` es el acceso externo y no se usa); la barra
> final del rewrite deja de asumirse y se **verifica en las dos formas** antes del cierre; la
> comprobación de secretos acota su raíz al proyecto y busca `.env` anidados y variantes en la
> historia; el tope de 600/min se verifica de forma **determinista en aislamiento** y el del demo se
> registra como observado; y el **canal SSE es requisito de cierre**, no una degradación aceptable.
>
> **Revisión 3 (01/Dic/2026, `@reviewer`).** Se cierran los cinco bloqueantes: la comprobación de
> secretos **excluye las plantillas** del filtro y de la historia y su caso negativo se **genera en
> tiempo de ejecución** (la spec ya no contiene fixtures con forma de secreto); el canal SSE va
> **siempre por el mismo origen**, sin contingencia de URL directa, y se resuelve con reglas exactas o
> cabeceras; el runbook declara `ALLOWED_ORIGINS` y `AZP_PERMITIDOS` **juntos** en el paso 4 y prueba el
> canal **completo** justo después; y la barra final se cubre con **reglas exactas para las dos formas**.
>
> **Revisión 4 (01/Dic/2026, `@reviewer`).** Se cierra la tercera ronda: la forma sin barra del rewrite
> va **directamente** al destino del backend con barra (el proveedor no encadena reescrituras); la
> cabecera de cacheo vive en el arreglo **de nivel superior** `headers`; los patrones del escáner son
> **ERE ejecutable** y el umbral de Redis sube a 16; y los fixtures del test unitario con host `h` se
> **normalizan** a `host_falso` en la implementación, con los hosts reservados `.example` admitidos.
>
> **Decisión de operación (01/Dic/2026).** La pregunta abierta sobre el tope del limitador de tasa en
> el entorno de demostración quedó resuelta con la opción recomendada: limitador **encendido**, tope
> de **600 peticiones por minuto**, `LIMITE_TASA_CONFIAR_PROXY=false` y sin leer `X-Forwarded-For`
> (D-16). No quedan dudas que bloqueen la aprobación.
>
> **La base de datos ya está sembrada.** El proyecto Neon de la demostración existe, está sembrado y
> verificado (4 tenants, 26 tablas en `control`, 23 por tenant, token `016.1`). Esta feature **no la
> resiembra**: documenta el procedimiento como prerrequisito cumplido y lo deja como evidencia. **Ni
> la cadena de conexión ni la contraseña aparecen en este documento**, ni en ningún archivo
> versionado.

## 1. Problema

### 1.1 El sistema solo existe en una máquina

Hoy CompuStock ERP se ejecuta únicamente en local: PostgreSQL y Redis en Docker Compose, el backend
en `localhost:8000`, la SPA en `localhost:4200` o `localhost:8080` y Clerk con dos orígenes
hardcodeados. Todo lo que el Hito 2 tiene que demostrar —cuatro roles, tablero en vivo, campana,
compras, multi-tenant por esquemas— depende de que el evaluador esté frente a esa máquina.

Llevar el sistema a internet no es "copiar el `docker-compose.yml`": los proveedores gratuitos
tienen restricciones que hoy el proyecto no cumple.

### 1.2 Lo que impide desplegar hoy

Cinco bloqueos concretos y verificables, todos en el árbol actual:

1. **El puerto está fijo.** La imagen del backend arranca en `8000` y su `HEALTHCHECK` consulta
   `localhost:8000`. Render inyecta el puerto del servicio en una variable y, si el proceso escucha
   en otro, el router no encuentra la aplicación y el despliegue queda sin tráfico.
2. **El origen del token está hardcodeado.** La validación del JWT de Clerk exige que la claim `azp`
   pertenezca a una lista literal con `localhost:4200` y `localhost:8080`. Cualquier login desde otro
   dominio responde **401**: falla cerrado, no es una vulnerabilidad, pero deja la demostración
   inservible (DT-02).
3. **Las conexiones del pool mueren con la base.** Neon gratuito suspende el cómputo a los 5 minutos
   de inactividad. El motor de negocio se crea sin comprobación previa de la conexión, así que la
   primera petición después de una suspensión puede recibir una conexión ya cerrada y responder
   **500** sin que nadie haya tocado nada.
4. **La SPA no tiene proxy fuera de Docker.** La aplicación llama a `/api/v1` en relativo. En 4200 lo
   resuelve el proxy del dev server y en 8080, nginx. En un hosting de estáticos no hay ninguno de
   los dos: sin una regla de reescritura, cada llamada a la API devuelve el `index.html` o un 404.
5. **La higiene de secretos no está garantizada por nada.** `.gitignore` ignora `.env` pero **no** sus
   variantes (`.env.local`, `.env.production`, `.env.neon`), no contempla claves ni certificados, y no
   existe ninguna comprobación automatizada que impida versionar un valor real. La única defensa hoy
   es la memoria de quien hace el commit.

### 1.3 El requisito de seguridad es de primer nivel

El usuario fijó la higiene de secretos como requisito **del mismo nivel** que el despliegue. Un
secreto versionado no se arregla con un commit de borrado: queda en la historia, en los forks, en las
cachés y en los despliegues automáticos que ya lo consumieron. Borrar el archivo no borra el valor.
Por eso la feature no se conforma con "revisar antes de subir": exige una **comprobación ejecutable**
que falle y un procedimiento de rotación documentado.

### 1.4 Lo que ya existe y hace viable la solución

- **La base ya está en la nube.** El proyecto Neon (PostgreSQL 16, región de Ohio) está sembrado y
  verificado con los mismos conteos que el local: `control` 26 tablas, 4 tenants de 23 tablas,
  `version_esquema 016.1`, mapa de 17 usuarios, 28 filas de funciones por institución (4 × 7) y 3
  proveedores. La cadena directa exige TLS (`sslmode=require`).
- **El backend ya acepta una cadena completa.** `DB_URL` tiene prioridad sobre los componentes
  `DB_*` y **normaliza el esquema sin driver** (`postgres://` y `postgresql://`) a
  `postgresql+psycopg2://`, de modo que la cadena de Neon y la de cualquier proveedor sirven **tal
  cual**, con `?sslmode=require`, sin cambios de código.
- **`/health` es liveness y no toca la base** (Feature 024): es exactamente la sonda que necesita un
  proveedor que reinicia por salud y que duerme el servicio por inactividad.
- **El limitador ya acepta las dos formas de URL de Redis** (Feature 025): `redis://` para la red
  privada del proveedor y `rediss://` para un acceso externo con TLS. El demo usa la **interna**
  (D-17) y el cliente falla abierto: si el almacén no responde, la aplicación sigue operando.
- **La SPA ya está preparada para el mismo origen.** `URL_API` es relativo y no hay
  `environment.prod.ts`; un rewrite en el hosting de estáticos basta, sin recompilar ni filtrar una
  URL de API en el bundle.
- **La imagen del backend ya sirve para un proveedor de contenedores.** Es multi-stage, no incluye
  tests ni `requirements-dev.txt` y arranca con `uvicorn` sin `--reload`.
- **La suite ya tiene dónde poner la comprobación de secretos.** `no_funcional/seguridad/` aloja los
  controles de seguridad y la suite corre sin red, con `stdlib` y sin dependencias nuevas.

## 2. Objetivo

Que CompuStock ERP se pueda demostrar el 11/Dic/2026 desde cualquier navegador, con el **mismo código,
el mismo lockfile y la misma configuración** que corre en local —cada proveedor construye su artefacto
desde ese árbol, no se reutiliza un binario— y con la garantía de que ningún valor **sensible** quedó
versionado.

Al cierre:

1. **Un solo entorno de demostración** en la nube además del local, sin staging ni producción
   separadas, y sin un segundo conjunto de código.
2. **El backend se despliega desde la imagen existente** escuchando el puerto que el proveedor
   inyecta y respondiendo a su sonda de salud en `/health`.
3. **La autorización del token deja de estar hardcodeada**: el origen autorizado se declara por
   entorno, con el default local intacto y fallo cerrado ante un origen desconocido.
4. **La aplicación sobrevive a la suspensión de la base** sin 500 y sin reinicios del servicio.
5. **La SPA se sirve desde el hosting de estáticos** y habla con la API por el mismo origen, con
   rutas profundas, favicons correctos y el **canal en vivo funcionando** (requisito de cierre).
6. **Nada sensible está versionado** y eso se comprueba con una prueba que falla, no con una
   convención.
7. **El procedimiento es reproducible**: orden de despliegue, variable por variable y verificación
   por verificación, sin un solo valor sensible en el repositorio (las URLs públicas y la clave
   publicable sí se versionan).

## 3. Alcance

### 3.1 Dentro de alcance

- **Puerto del contenedor del backend por entorno**, con `8000` como default local, aplicado tanto al
  arranque como a la sonda de la imagen.
- **Sonda de la plataforma en `/health`** (liveness, sin base de datos) y no en `/ready`.
- **Origen autorizado del token de Clerk por entorno**: nueva variable de configuración, leída en el
  punto de validación, con default local y una regla de formato explícita que impide arrancar con una
  lista vacía, un comodín o un origen mal formado (D-6).
- **Validación de la lista de orígenes CORS**: la misma regla rechaza `*`, comodines y orígenes mal
  formados al arrancar (H-12).
- **Comprobación previa de conexión en el motor de negocio** (`pool_pre_ping`), sin tocar el motor
  dedicado a `/ready`.
- **Redis de la demostración** apuntado por la **URL interna** del proveedor (`redis://host:6379`,
  red privada) y el limitador encendido con un tope de **600 peticiones por minuto** y sin confiar en
  el proxy (D-16, D-17). El `rediss://` externo queda fuera de alcance.
- **Reescritura del mismo origen en el hosting de la SPA**: `/api/:path*` hacia el backend, **reglas
  exactas para las dos formas de la barra final** y fallback de rutas profundas hacia `index.html`, con
  el directorio de salida del build declarado dentro del archivo (D-18).
- **Canal en vivo verificado a través del hosting**, **por el mismo origen** y como requisito de
  cierre: apertura del flujo, frame `listo`, latido y un `cambio` propagado entre dos sesiones
  (D-18, AC-17).
- **Higiene de secretos**: `.gitignore` completo (`.env`, `.env.*`, negación de las plantillas,
  claves privadas y certificados, carpeta de secretos), plantillas versionadas con **nombres y
  placeholders**, y una **prueba automatizada** en la suite de seguridad que falle ante un valor
  sensible versionado, acotada a la raíz de este proyecto (D-10).
- **Runbook de despliegue** con el orden Neon → Redis → backend → SPA → segundo pase de dominios,
  variables por proveedor (**solo nombres**), verificación por paso y rutina de calentamiento previa
  a la demostración.
- **Documentación de rotación de secretos** y de la protección de secretos del repositorio (escaneo y
  bloqueo de push) como pasos manuales.
- **Limpieza menor del Compose local**: retiro de la clave `version:` obsoleta y publicación del
  puerto de PostgreSQL solo en `127.0.0.1` (DT-03, alcance local).
- **Evidencia de la feature** en `docs/spec/features/030-despliegue-demo/evidencia/README.md`, con
  los valores sensibles siempre enmascarados.

### 3.2 Fuera de alcance

- **CI/CD.** No se crean flujos de GitHub Actions ni pipelines. Ambos proveedores despliegan con
  build-on-push; la integración continua queda para una feature posterior (DT-07 sigue abierta) y
  **GitHub Advanced Security no se contrata**.
- **Staging y producción separadas.** Un solo entorno de demostración además del local.
- **Alta disponibilidad, réplicas, balanceo, respaldos y recuperación ante desastres.** Los planes
  gratuitos no los ofrecen y no se simulan.
- **Migraciones y resiembra de la base.** `database/` no se ejecuta contra la nube en esta feature;
  la base ya está sembrada. Un cambio de esquema sigue resolviéndose recreando, nunca migrando.
- **Dominio propio, TLS propio, CDN o WAF.** Se usan los dominios gratuitos de cada proveedor.
- **Clerk en producción.** Se mantiene la instancia **dev**; no se migran usuarios, no se cambia a
  claves de producción y el banner de desarrollo es aceptado (DT-09 sigue abierta).
- **Cualquier cambio de contrato de negocio**: endpoints, DTOs, matriz de permisos, roles,
  capacidades, modelo de datos, versiones de esquema y semilla quedan intactos.
- **Cambios del mecanismo de autenticación ni del flujo de sesión.** Clerk sigue siendo la única
  autoridad: no se reintroduce JWT local, no se agregan tokens propios y no se modifica el flujo de
  sesión. Lo único que cambia es la **allowlist de `azp` parametrizada** (D-6), que sigue fallando
  cerrado ante un origen desconocido.
- **Cierre de `/docs`, `/redoc` y `/openapi.json`.** Quedan abiertos **a propósito** en el entorno de
  demostración (ver D-13 y §9.2); DT-08 sigue abierta para producción.
- **La Feature 029 (marca e iconografía) y la Feature 015 (informes).** No se reabren; la 029
  conserva su pendiente de validación y recorrido manual.
- **Cambios en el shell, la paleta, los iconos o las vistas de negocio.**
- **`render.yaml` / blueprint de infraestructura como código.** La configuración se hace en el panel
  del proveedor y se documenta en el runbook (ver D-11).
- **Pruebas de carga, escalabilidad o compatibilidad de navegadores en la nube.**
- **Cualquier valor sensible de credencial en el repositorio**, incluida la evidencia y las capturas.
  Las URLs públicas (backend, SPA) y la clave publicable de la identidad sí se versionan.

## 4. Decisiones

### D-1 — Un único entorno de demostración, además del local

Se despliega **un solo entorno en la nube** con fines de demostración (Hito 2). No hay staging, no
hay producción separada y no hay un segundo juego de variables por "calidad". El local sigue siendo
el entorno de desarrollo y de pruebas, y la nube es el escaparate.

**Por qué:** el proyecto tiene una sola fecha de entrega y un solo equipo; dos entornos en la nube
duplican configuración, dominios y superficies de error sin aportar nada a la demostración. La
diferencia entre local y demo se resuelve **solo con variables de entorno** (D-12), no con código.

**Alternativa descartada:** staging + producción en planes gratuitos — dos servicios que se duermen,
dos bases, dos instancias de Clerk y el doble de configuración para un único recorrido.

### D-2 — La base de Neon ya está sembrada; esta feature no la toca

El proyecto Neon de la demostración existe y está verificado con los conteos del entorno local. La
feature **no** ejecuta `database/` contra la nube, no crea tablas y no siembra. El procedimiento de
siembra queda documentado en la evidencia como **prerrequisito cumplido**, con sus conteos de
verificación.

**Por qué:** `02_datos_semilla.sql` es destructivo por diseño (guardia fail-closed) y `database/` se
monta solo en el `initdb` del contenedor local. Un despliegue no es un reset. Reescribir la base en
cada despliegue borraría los datos del recorrido y haría irreproducible la demostración.

**Alternativa descartada:** sembrar la base en cada despliegue del backend — destruye datos, no es
idempotente y no aporta nada.

### D-3 — Render para el backend y el Redis; Vercel para la SPA; Neon para los datos

- **Neon Free** (PostgreSQL 16) para la base.
- **Render Free** para el backend como servicio web con Docker y para el almacén de Redis (Key Value).
- **Vercel Hobby** para la SPA Angular como sitio estático.
- **Clerk dev** para la identidad: la **misma** instancia que usa el local.

**Por qué:** los tres proveedores permiten un despliegue real sin tarjeta, cada uno cubre la pieza
que mejor encaja con su modelo (base gestionada, contenedor con build-on-push, estáticos con CDN) y
el equipo ya validó el 8080 con la misma imagen que se va a subir. Mantener una sola instancia de
Clerk evita migrar identidades y conserva los usuarios de la semilla.

**Alternativa descartada:** un VPS único con el Compose completo — sin tarjeta no hay VPS estable, y
el Compose publica PostgreSQL y fija el puerto; además obligaría a administrar sistema operativo,
cortafuegos y TLS. **Alternativa descartada:** un proveedor todo-en-uno — obliga a elegir un runtime
que no es el del proyecto.

### D-4 — El backend escucha el puerto que inyecta el proveedor, con 8000 por defecto

El arranque del contenedor y su sonda interna deben **resolver el puerto en tiempo de ejecución**:
el valor que llegue por la variable de puerto y, si no llega, `8000`. La imagen local no cambia de
comportamiento y el servicio en la nube escucha donde el router lo espera.

**Por qué:** el proveedor asigna el puerto y lo comunica por variable; escribir `8000` en el arranque
deja la aplicación fuera de alcance aunque el contenedor esté sano. La expansión en el propio
contenedor evita mantener dos imágenes.

**Alternativa descartada:** fijar el puerto desde el panel del proveedor — el contenedor seguiría
escuchando en `8000`; el valor del panel solo describe lo que se espera, no lo que el proceso hace.

### D-5 — La sonda de la plataforma es `/health`, nunca `/ready`

El servicio declara su ruta de salud en **`/health`** (liveness: responde 200 sin tocar la base).
`/ready` sigue existiendo, pero **no** es la sonda de la plataforma.

**Por qué:** `ready` mide PostgreSQL con su propio motor y un tiempo de espera corto. Con Neon
suspendida —el estado normal tras 5 minutos de inactividad— devuelve 503 y el proveedor interpretaría
que el servicio está roto: reinicios, despliegues fallidos o el servicio fuera de rotación por una
causa que no es suya. La sonda correcta para "¿está vivo el proceso?" es la que no depende de un
tercero, y esa es `/health` desde la 024.

**Alternativa descartada:** `/ready` como sonda — convierte la suspensión de la base en una caída del
servicio. **Alternativa descartada:** una sonda nueva — duplicaría `/health` sin aportar nada.

### D-6 — El origen autorizado del token es configurable, con default local y fallo cerrado

Se agrega una variable de configuración que enumera los orígenes admitidos como `azp` del token de
sesión, separados por coma. Su default es exactamente el comportamiento actual
(`http://localhost:4200,http://localhost:8080`). La comparación sigue siendo de igualdad exacta
contra la claim y un origen ausente o desconocido sigue devolviendo **401**.

**Regla de formato (normativa).** Cada entrada es un origen absoluto: esquema `http://` o `https://`,
host, puerto opcional, **sin path**, **sin barra final**, sin comodines, sin credenciales y sin
espacios. Se recortan los espacios de cada entrada y se descartan las vacías, pero la lista debe
conservar **al menos una**. La comparación con la claim es literal: el esquema y el puerto cuentan.
Impide arrancar cualquiera de estos valores: lista vacía, `*`, `http://*`, un host sin esquema
(`dominio.com`), una barra final (`https://dominio/`), un path (`https://dominio/app`), un esquema
distinto de `http`/`https` (`ftp://dominio`) o un host vacío (`http://:4200`). **La misma regla se
aplica a `ALLOWED_ORIGINS`** (H-12): un `*` en la lista CORS también impide arrancar.

**Por qué:** el dominio de la SPA no se conoce al compilar ni se quiere tocar código para
desplegar (DT-02). El default preserva a la suite y al entorno local **sin cambios**, y la validación
fail-fast evita el diagnóstico más caro: un 401 general por una variable mal escrita. Rechazar el
comodín cierra una vía real de ampliación accidental del permiso (H-12).

**Alternativa descartada:** derivar la lista de la lista de orígenes CORS — son dos controles
distintos (CORS protege respuestas del navegador; `azp` protege contra tokens emitidos para otra
aplicación) y acoplarlos haría que abrir CORS abriera también la aceptación de tokens.
**Alternativa descartada:** un comodín por sufijo de dominio — permitiría tokens de cualquier
aplicación del proveedor de identidad. **Alternativa descartada:** validar solo en el panel — una
variable mal escrita pasaría el despliegue y fallaría en el primer login.

### D-7 — Comprobación previa de conexión en el motor de negocio

El motor que atiende las peticiones de negocio comprueba la conexión antes de entregarla
(`pool_pre_ping`). El motor dedicado a `/ready` **no** cambia: sigue con `NullPool` y sus tiempos
cortos.

**Por qué:** Neon gratuito suspende el cómputo a los 5 minutos. Una conexión del pool sobrevive en el
cliente pero murió en el servidor; sin comprobación previa, la primera petición después de una pausa
falla como 500 y el usuario cree que el sistema está roto. La comprobación es barata (un round-trip
ligero) y solo ocurre al sacar una conexión del pool.

**Alternativa descartada:** subir el tiempo de vida de las conexiones o aumentar el pool — no evita
la suspensión, solo la retrasa. **Alternativa descartada:** un reintento en el servicio — esconde el
problema en cada consulta y no cubre las transacciones ya iniciadas.

### D-8 — La SPA sigue llamando a `/api/v1` en relativo; el hosting reescribe

No se introduce una URL de API en el build ni un `environment.prod.ts`. El hosting de estáticos
publica una regla que reenvía `/api/:path*` al backend y otra que devuelve `index.html` para
cualquier ruta profunda. El archivo de configuración del hosting **no lleva ningún secreto**: la URL
del backend es pública por definición.

**Por qué:** el navegador sigue hablando con un solo origen (el de la SPA), así que CORS no interviene
en el camino normal, las cookies y el Bearer no cambian y no hace falta reconstruir el bundle por
entorno. Un `environment.prod.ts` con la URL del backend acoplaría el binario al proveedor y
obligaría a un segundo build.

**Alternativa descartada:** apuntar la SPA directamente al backend — obliga a CORS real, expone el
host del backend en el bundle y rompe la regla de "API por mismo origen" de la 024. **Alternativa
descartada:** proxy propio con nginx en la nube — un servicio más que administrar.

**Orden de las reglas:** la reescritura de `/api/:path*` debe evaluarse **antes** que el fallback de
rutas; si el fallback va primero, las llamadas a la API reciben `index.html` con 200 y el cliente
falla al parsear JSON.

### D-9 — Orden de despliegue con dependencia circular de dominios, resuelta en dos pases

El orden es **Neon → Redis → backend → SPA → segundo pase al backend**. El backend se despliega
primero para obtener su URL, que necesita la reescritura de la SPA; la SPA se despliega después para
obtener su dominio, que necesita la lista de orígenes CORS y de `azp` del backend. El ciclo se corta
con un segundo pase **de solo variables** sobre el backend, que reinicia sin cambiar la imagen.

**Por qué:** cada proveedor necesita el dato del anterior y ninguno de los dos dominios existe hasta
que el servicio se crea. Planificar el ciclo evita descubrirlo a mitad del despliegue, con un login
que devuelve 401 y ninguna pista.

**Alternativa descartada:** adivinar el dominio de la SPA antes de crearlo — el proyecto de Vercel
asigna el dominio al crearse y un dominio supuesto produce un login roto con 401 indistinguible de un
token inválido.

### D-10 — La higiene de secretos se comprueba con una prueba, no con una convención

Además de completar `.gitignore` y de dejar las plantillas con placeholders, la suite de seguridad
incorpora una comprobación ejecutable que falla si:

1. **Un `.env` o una variante está versionado** (`git ls-files`), **incluido un `.env` anidado**
   (`backend/.env`): la comprobación filtra por nombre, no por ruta exacta, y **excluye las
   plantillas** (`**/.env.example`), que son archivos permitidos.
2. **Un `.env` no está ignorado** (la regla desapareció o se rompió la negación de las plantillas).
   Se comprueba **ruta por ruta**, porque una sola coincidencia no demuestra que todas estén cubiertas.
3. **Un archivo versionado contiene un patrón sensible**: claves secretas del proveedor de identidad
   (prefijo `sk_live_`/`sk_test_` seguido de una cola alfanumérica de longitud real), cadenas de
   conexión con credenciales hacia un host que no es **local ni reservado** (`postgres://`,
   `postgresql://` y `postgresql+psycopg2://`), URL de Redis con contraseña —incluida la forma con
   usuario vacío (V-07)— y bloques de clave privada. Los hosts reservados son `*.example`, `*.test`,
   `*.invalid` y `host_falso`.
4. **Un `.env` aparece en la historia**, en cualquier profundidad **y excluyendo las plantillas**. La
   consulta no se limita a la raíz: usa `git log --all --name-only` y filtra nombres, o *pathspecs*
   con globo (`:(glob)**/.env` y `:(glob)**/.env.*`) más la exclusión `:(glob,exclude)**/.env.example`
   (V-01).

**Raíz acotada (normativa).** La comprobación corre sobre la **raíz de este proyecto**
(`Fase 2/Evidencias Proyecto/Evidencias de sistema`), definida de forma explícita e inyectable: por omisión, un parámetro
`raiz_repositorio` derivado de la ubicación del propio archivo de test (`parents[4]`) y, para el caso
negativo, un repositorio temporal que se le pasa por el mismo parámetro. **No** se usa
`git rev-parse --show-toplevel`: el repositorio git contiene las fases hermanas, que están fuera de
alcance, así que todos los *pathspecs* se prefijan con la raíz del proyecto y la prueba **afirma**
que está escaneando esa raíz (no la del repositorio).

**Allowlist cerrada.** Solo se permiten **literales exactos y fixtures ya existentes**
(`sk_test_falso`, `sk_test_falso_017`, `sk_test_valor_falso`), la plantilla vacía, las credenciales
locales (`postgres:postgres`), los **hosts locales** (`localhost`, `127.0.0.1`, `db`, `redis`) y los
**hosts reservados** (`*.example`, `*.test`, `*.invalid`, `host_falso`), además de los marcadores de
plantilla (`xxx`, `tu_usuario:tu_clave`, `ejemplo`, `placeholder`, `falso`). **Nunca un prefijo
genérico:** permitir `sk_test_` por prefijo dejaría pasar la clave real de la instancia dev, que empieza
exactamente así. Los casos negativos incluyen un `sk_test_` de longitud real que **no** está en la
allowlist.

Se **omite** si no hay `git` disponible. Sin dependencias nuevas: solo biblioteca estándar y el
ejecutable de `git`.

**Por qué:** una regla que solo vive en un documento se salta sin consecuencias; una prueba que falla
convierte "no subas secretos" en un resultado verificable y repetible. La comprobación cubre también
las variantes y la historia, que son los dos agujeros que `.gitignore` no tapa.

**Alternativa descartada:** un hook local de pre-commit — no se comparte por defecto con el
repositorio, se desactiva con `--no-verify` y no cubre lo ya versionado. **Alternativa descartada:**
una herramienta externa de escaneo — agrega una dependencia y una cuenta para algo que la suite puede
hacer.

### D-11 — Sin infraestructura como código: configuración en el panel y runbook

No se versiona un blueprint del proveedor (`render.yaml`). Las variables se declaran en el panel y se
documentan **por nombre** en el runbook; los únicos archivos versionados del despliegue son la
configuración de la SPA (sin secretos) y las plantillas de entorno (con placeholders).

**Por qué:** un blueprint que incluye valores es un vector directo de fuga, y uno con referencias a
secretos obliga a mantener la sintaxis del proveedor y su estado, con el riesgo de que el panel y el
archivo se contradigan. Para **un** servicio de demostración, el panel + un runbook verificable
cubren lo mismo con menos superficie.

**Alternativa descartada:** blueprint con secretos marcados como no sincronizados — correcto en
general, pero añade un archivo que puede divergir del panel y que no aporta nada a un solo servicio.
Si en el futuro hay varios entornos, se reabre con su propia spec.

### D-12 — Mismo código y misma configuración; cada proveedor construye su artefacto

Local y demo comparten repositorio, `package.json`, lockfile, configuración de build e imagen del
backend. La diferencia se expresa en una tabla de entornos (base, backend, Redis, frontend, identidad,
secretos y datos) y se resuelve con variables por proveedor. Ninguna rama, ningún
`if entorno == demo`, ninguna compilación condicional.

**Precisión (H-25):** no hay un "mismo build" binario. El hosting de estáticos **vuelve a ejecutar**
`ng build` desde el mismo árbol y el mismo lockfile; el resultado debería ser equivalente, pero es un
artefacto nuevo. Lo que se garantiza es la igualdad de **código y configuración**, no de bytes.

**Por qué:** un segundo árbol o una bifurcación de código crea dos productos que se desincronizan; el
build del proveedor parte del mismo `main` que se prueba en local. La demostración debe poder
reproducirse desde el repositorio, no desde un artefacto guardado a mano.

**Alternativa descartada:** una rama `demo` — todo lo que se arregle en clase hay que llevarlo a la
rama y nadie lo hace.

### D-13 — `/docs`, `/redoc` y `/openapi.json` quedan abiertos en la demostración

El backend expone su documentación interactiva y su contrato en el entorno de demostración. No se
agrega un interruptor ni un control de acceso en esta feature.

**Por qué:** el Hito 2 se evalúa, entre otras cosas, con el contrato: la matriz y los 79 paths
documentados en `/openapi.json` son evidencia. Cerrarlos obligaría a un cambio de producto (bandera,
middleware o dependencia de rol) para una superficie que en el local ya está expuesta y que no
contiene datos. DT-08 sigue abierta como riesgo de producción, no de demostración.

**Superficie operativa expuesta (DT-01, R-03).** Al no haber borde nginx en la nube, el puerto del
backend es público y con él `/metrics`. En local lo protege el borde (404) y la red; en el demo no hay
ninguna de las dos. Se acepta y se declara: `/metrics` no expone PII por diseño (etiqueta `route` como
plantilla, 024), pero sí datos operativos. **R-03 se activa en el demo** (su condición de invalidez
—"publicar el puerto sin restricción adicional"— se cumple), y **DT-01 queda mitigado** por
`LIMITE_TASA_CONFIAR_PROXY=false`: sin borde no se confía en `X-Real-IP` y no se puede falsificar el
origen del límite. Cerrar `/metrics` exigiría una credencial nueva o un cambio de producto, y queda
como deuda para producción (ver §9.2 y §10).

**Alternativa descartada:** cerrarlos también en el demo — quita evidencia y agrega alcance.
**Alternativa descartada:** protegerlos con una clave compartida — una credencial más que rotar y un
paso más en la demostración.

### D-14 — Rotación primero, limpieza de la historia después

Si un secreto se filtra, el procedimiento es: **1)** rotar en el proveedor de origen (Neon, Clerk o
Redis), **2)** actualizar solo el valor en los paneles y en el `.env` local, **3)** recién después
evaluar la limpieza de la historia. Borrar el commit, reescribir el historial o eliminar el archivo
**no** revierte la fuga.

**Por qué:** el valor estuvo expuesto mientras pudo leerse; una vez rotado, lo filtrado deja de
servir. Invertir el orden deja la ventana abierta mientras se reescribe la historia, que además no
llega a forks, clones, cachés ni despliegues que ya lo consumieron.

**Alternativa descartada:** limpiar la historia y "avisar" — no reduce la exposición y rompe el
historial compartido.

### D-15 — Limpieza del Compose local, sin tocar la nube

Se retira del `docker-compose.yml` la clave `version:` (obsoleta en Compose v2 y con advertencia
real que ya rompió un parseo) y el puerto de PostgreSQL se publica **solo en `127.0.0.1`** (DT-03).
No se toca nada más del Compose: los servicios, los volúmenes, la red y las variables se conservan.

**Por qué:** son dos correcciones pequeñas, seguras y verificables que reducen ruido y exposición
local; no alteran el despliegue en la nube (que no usa Compose) pero sí la higiene del entorno que se
documenta como referencia. La exposición del puerto es irrelevante en una máquina de desarrollo, pero
un `5433` abierto a la red local con `postgres/postgres` no tiene defensa.

**Alternativa descartada:** dejar el puerto abierto "porque es local" — la regla de la propia deuda
(DT-03) dice lo contrario y el cambio no rompe ninguna suite.

**Condición:** los tests gated que apuntan a `localhost:5433` deben seguir pasando; si el resolvedor
eligiera IPv6, se documenta `127.0.0.1:5433`, mismo patrón ya usado con Redis.

### D-16 — El límite de tasa del demo queda encendido con 600/min y sin confiar en el proxy

En el entorno de demostración el limitador de la 025 sigue **encendido**, con la ventana de **60 s**,
el tope en **600 peticiones por minuto** y `LIMITE_TASA_CONFIAR_PROXY` en **falso**. No se lee
`X-Forwarded-For` y no se modifica el código del limitador.

**Por qué 600 y no 120.** Detrás del proveedor, las peticiones llegan desde la IP de su proxy (una o
pocas, según el balanceo): el contador de la 025, que es por IP, tiende a ser **uno solo** para todas
las sesiones. Con 120/min, una demostración de cuatro roles con navegación, tablero, campana y
reconexiones del canal puede agotar el presupuesto sin que nadie haya hecho nada anómalo, y un **429**
en plena defensa se lee como una caída. 600/min (10 por segundo sostenidos) deja margen para varias
sesiones simultáneas y sigue cortando una avalancha.

**Por qué no se apaga.** El limitador es una capacidad entregada por la 025 y apagarlo en el único
entorno público dejaría el backend sin ninguna protección de tasa; además, sería una configuración que
no se prueba en ningún sitio antes de producción.

**Por qué `confiar_proxy=false`.** El limitador solo lee `X-Real-IP` cuando se le autoriza. El
hosting de estáticos **sí reenvía** `x-real-ip`/`x-forwarded-for` (H-14), pero el proxy inmediato del
backend es el de contenedores y cualquier cliente que llame a la URL del backend **directamente**
puede escribir esa cabecera: con la confianza activa obtendría un contador nuevo por petición y
evadiría el límite. Desactivada, se usa la IP del par TCP —la del proxy del proveedor—, que es la que
produce el contador compartido.

**Por qué no se lee `X-Forwarded-For`.** La 025 decide deliberadamente no leerla: es una lista que el
cliente puede falsificar. Leerla exigiría cambiar el código del limitador y abrir una decisión de
seguridad aparte (qué proxies se consideran de confianza y en qué orden), fuera del alcance de esta
feature.

**Alternativas descartadas:** dejar 120/min y asumir los 429 durante la demostración; apagar el
limitador (`LIMITE_TASA_HABILITADO=false`), que contradice la 025; leer `X-Forwarded-For`, que reabre
el código del limitador y su modelo de confianza.

**Determinismo (H-06).** El "contador compartido" es una **observación del entorno**, no una garantía
de diseño: el proveedor puede usar más de una IP de salida y repartir el tráfico entre varios
contadores, y una ráfaga secuencial de 610 peticiones contra un servicio de 0,1 CPU puede superar la
ventana de 60 s. Por eso el mecanismo se acredita de forma **determinista en aislamiento** (peer
conocido, almacén controlado y el mismo tope) y el comportamiento del demo se registra como
**observado / best-effort**; la ráfaga de 610 no se exige en la nube.

**Fail-open (H-07).** Se verifica en aislamiento, con el almacén que falla o una URL inalcanzable
(patrón de la 025). En el demo **no se provoca**: destruir el almacén o cambiar `REDIS_URL` exige
reiniciar el servicio y restaurarlo, con riesgo real de dejar la demostración sin limitador.

**Alcance del cambio:** solo variables del entorno de demostración. El tope pasa a `600` y
`LIMITE_TASA_CONFIAR_PROXY` se declara explícitamente en falso (que ya es su valor por defecto). El
**default de la configuración** sigue en `false`; el Compose local mantiene `true` porque está detrás
de nginx y **no se toca** (H-13). El comportamiento de la 025 no cambia.

### D-17 — El demo usa la URL interna del Redis (`redis://`); el `rediss://` es solo para acceso externo

El almacén del demo se consume por su **dirección interna** (`redis://<host-interno>:6379`), que vive
en la red privada del proveedor y **no usa TLS** ni autenticación por defecto. La forma
`rediss://` corresponde al **acceso externo** (habilitar exposición, lista de permitidos y contraseña)
y no se usa en esta feature. Si se habilitara autenticación interna, la URL sería
`redis://default:<clave>@<host-interno>:6379` y **la clave se trataría como secreto** (solo en el
panel). El validador de configuración acepta ambos esquemas.

**Por qué:** el tráfico no sale de la red privada del proveedor, así que TLS no protege de nada que ya
esté protegido por el aislamiento y en cambio añadiría una credencial más que rotar y un modo de fallo
más (certificado, puerto externo, lista de permitidos). La conexión interna es la que el panel ofrece
por defecto y la que menor latencia tiene.

**Alternativa descartada:** usar la URL externa con `rediss://` — expone el almacén a internet, exige
habilitar el acceso externo, mantener la lista de permitidos y rotar la contraseña; todo eso para
cruzar la misma nube. **Alternativa descartada:** habilitar autenticación interna sin necesidad — una
credencial más que versionar mal y rotar.

### D-18 — El canal en vivo es requisito de cierre y la barra final del rewrite se verifica, no se asume

Dos exigencias que van juntas:

1. **SSE obligatorio y por el mismo origen.** El canal de la 028 debe funcionar a través del hosting de
   estáticos: apertura, frame `listo`, latido y un `cambio` propagado entre dos sesiones. **No se
   acepta la degradación** como resultado del demo (decisión del usuario, 01/Dic/2026). Tampoco se
   acepta **apuntar el flujo a la URL del backend**: `tiempo-real.service.ts` construye
   `${URL_API}/eventos/` sobre el mismo origen y cambiarlo reabriría la 028; una llamada directa
   dejaría de ser el mismo origen y exigiría CORS real (V-03).
2. **Barra final preservada.** La SPA llama rutas canónicas **con barra final** (`/api/v1/eventos/`,
   `/api/v1/tickets/`, `/api/v1/dashboard/`, `/api/v1/notificaciones/`). La reescritura debe conservar
   ruta **y** barra: una barra perdida hace que el backend responda **307** con `Location` hacia el
   host del backend, lo que rompe el mismo origen (y el SSE, que no puede seguir un redirect
   cross-origin).

**Cómo se garantiza (opción elegida: reglas exactas para ambas formas).** Se declara un **par de reglas
exactas por ruta canónica** que la SPA llama con barra —`/api/v1/eventos`, `/api/v1/tickets`,
`/api/v1/dashboard`, `/api/v1/notificaciones`— antes de la regla general de `/api/:path*`. La forma con
barra va al destino del backend con barra y la forma **sin** barra se reescribe **directamente al
destino del backend con barra**: el proveedor **no encadena reescrituras**, así que una regla que
apunte a otra ruta del mismo proyecto no se vuelve a evaluar (C-01). El navegador permanece en el mismo
origen porque **la URL pública no cambia**; lo único que cambia es el destino que consulta el proxy.
Cualquier otra ruta que el *preview* detecte con 307 hacia el host del backend recibe su par. No se
habilitan `trailingSlash` ni `cleanUrls`, que normalizarían `/api` (V-05).

**Cabeceras.** El backend ya envía `Cache-Control: no-store` y `X-Accel-Buffering: no` (028); si el
hosting aun así bufferizara, se ajustan las cabeceras en el **arreglo de nivel superior** `headers` del
archivo de configuración (nunca dentro de una reescritura) y se documentan (C-02).

**Momento de la prueba.** El transporte se comprueba **temprano** en el *preview* con un **token
controlado** (no es la prueba de la SPA); la prueba **completa** —dos sesiones, mutación y `cambio`, con
las dos formas del recurso— se ejecuta **inmediatamente después del paso 4**, cuando `ALLOWED_ORIGINS` y
`AZP_PERMITIDOS` ya están declarados (V-04).

**Si la propagación falla**, es un **hallazgo bloqueante**: se corrige la regla exacta o las cabeceras
antes del cierre. No hay degradación aceptable ni salida por URL directa (V-03).

**Por qué:** el Hito 2 demuestra el tablero en vivo con dos sesiones; un canal caído convierte la
demostración en una foto. Y la barra final es la clase de detalle que solo falla en el proveedor: en
local la resuelve el proxy y nginx, que no normalizan.

**Alternativa descartada:** asumir que la plataforma conserva la barra — es exactamente el fallo que
el veredicto detectó. **Alternativa descartada:** cambiar la SPA para llamar sin barra — reabre el
contrato de la 028 y la 016 y obliga a tocar código de negocio por una limitación del hosting.
**Alternativa descartada:** apuntar el flujo (o la API) a la URL del backend con CORS — contradice el
mismo origen, obliga a modificar el cliente de la 028 y deja dos orígenes que mantener (V-03).

## 5. Criterios de aceptación

Cada criterio es verificable con un comando, una salida esperada o un recorrido con evidencia. Los
dominios y URLs se escriben con placeholders: `<backend>.onrender.com`, `<app>.vercel.app`.

### Bloque A — Higiene de secretos

- [ ] **AC-1** `.gitignore` cubre las variantes de entorno (`.env`, `.env.local`, `.env.production`,
      `.env.neon`), las claves privadas y certificados (`*.pem`, `*.key`, `*.p12`, `*.pfx`), la carpeta
      `secrets/` y **niega** las plantillas (`!.env.example`). Cada ruta se evalúa por separado: una
      coincidencia global no demuestra que todas estén cubiertas (H-18).
  - **Verificación:** una ejecución **por ruta**, con `--quiet` (sin `-v`): `git check-ignore --no-index --quiet .env`, `.env.local`, `.env.production`, `.env.neon`, `secrets/clave.pem`, `clave.pem` y `clave.key` → **exit 0** en cada una (está ignorada); `git check-ignore --no-index --quiet env.example` y `git check-ignore --no-index --quiet backend/.env.example` → **exit 1** en cada una (no está ignorada); `git ls-files --error-unmatch env.example backend/.env.example` → **exit 0** (las plantillas siguen versionadas). Lectura de `.gitignore`. **No se usa `-v` para las plantillas:** con `-v` la negación `!.env.example` también aparece en la salida y el exit code no distingue “ignorado” de “no ignorado”; con `--quiet` sí.

- [ ] **AC-2** Ningún archivo de entorno real está versionado ni aparece en la historia, **en ninguna
      profundidad**: ni `.env`, ni variantes, ni un `.env` anidado (`backend/.env`, `frontend/.env`).
      Las **plantillas** (`env.example`, `backend/.env.example`) quedan fuera del filtro: son
      permitidas aunque aparezcan en la historia (V-01).
  - **Verificación:** `git ls-files` filtrado por nombre (`.env` o `.env.<algo>`) **excluyendo**
    `**/.env.example` solo devuelve las plantillas; la historia se consulta con *pathspecs* con globo
    más la exclusión de la plantilla:
    `git log --all --oneline -- ':(glob)**/.env' ':(glob)**/.env.*' ':(glob,exclude)**/.env.example'`
    → **vacío** en el repositorio actual (los commits que tocan `backend/.env.example` —4 en la
    historia vigente— no cuentan). Equivalente: `git log --all --name-only --pretty=format:` y filtrar
    los nombres `.env*` quitando los que terminan en `.env.example`.

- [ ] **AC-3** Las plantillas versionadas enumeran **todas** las variables que la demostración
      necesita, incluida la nueva variable de orígenes `azp`, y solo contienen defaults locales o
      placeholders (`postgres`, vacío, `xxx`, `tu_usuario:tu_clave`, `host_falso`). No contienen claves
      de servicio, cadenas de conexión con credenciales hacia un host no local ni URL de Redis con
      contraseña. La plantilla de `DB_URL` usa `tu_usuario:tu_clave@host_falso` —no `usuario:clave` ni un
      host con forma de proveedor— (H-20, N-01). Las coincidencias legítimas del repositorio son los
      hosts locales o reservados; el test unitario con el host `h` se normaliza en la implementación
      (C-04).
  - **Verificación:** lectura de `env.example` y `backend/.env.example`; comprobación de que las variables que el runbook declara para el demo aparecen en alguna plantilla o están marcadas como opcionales; `git grep -nE 'sk_(live|test)_[A-Za-z0-9_-]{20,}'` sin resultados; `git grep -nE 'postgres(ql)?(\+psycopg2)?://[^:@/[:space:]]+:[^@/[:space:]]+@'` con revisión de cada coincidencia: solo hosts locales (`localhost`, `127.0.0.1`, `db`, `redis`), reservados (`*.example`, `*.test`, `*.invalid`, `host_falso`) o el placeholder `tu_usuario:tu_clave`; ninguna hacia un host real (H-19, C-04).

- [ ] **AC-4** Existe una prueba automatizada en `backend/tests/no_funcional/seguridad/` que cubre los
      cuatro casos de D-10 —archivo de entorno versionado (**incluido uno anidado**), archivo de
      entorno no ignorado, patrón sensible en un archivo versionado y archivo de entorno en la
      historia—, **acota su raíz a este proyecto** y se **omite** si no hay `git`. No agrega
      dependencias: solo biblioteca estándar y `git` por `subprocess`.
  - **Verificación — raíz y alcance (H-04):** la prueba recibe la raíz por un parámetro
    `raiz_repositorio` cuyo valor por omisión se deriva de su propia ubicación (`parents[4]` →
    `Fase 2/Evidencias Proyecto/Evidencias de sistema`); no usa `git rev-parse --show-toplevel`; todos los *pathspecs* van
    prefijados con esa raíz y la prueba **afirma** que está escaneando esa raíz (y no la del
    repositorio, que incluye las fases hermanas). Se verifica leyendo el test y su salida.
  - **Verificación — cuatro casos, un pase (H-21):** `cd backend && pytest
    tests/no_funcional/seguridad/test_secretos_versionado_030.py -v` ejecuta los cuatro casos
    parametrizados en una sola corrida, en verde sobre el proyecto.
  - **Verificación — caso positivo (V-01):** un repositorio temporal cuya historia **solo** contiene
    `backend/.env.example` **no** produce hallazgo: la plantilla está excluida del filtro y de la
    consulta de historia.
  - **Verificación — caso negativo (H-03, H-05, H-19, H-21, V-01, V-02):** el mismo chequeo, apuntado
    a un **repositorio temporal** creado por la prueba (`git -c user.name=… -c user.email=…`),
    **falla** con los cuatro diagnósticos sobre un fixture construido **en tiempo de ejecución**
    dentro de ese repositorio, con credenciales y hosts **generados por la prueba** (no escritos en
    este documento): un `backend/.env` **anidado**, versionado y con una cadena de conexión de
    credenciales generadas, más un `.env.local` no ignorado; un `sk_test_` de **longitud real** que no
    está en la allowlist (y también un `sk_live_`) en un archivo versionado; una cadena
    `postgresql+psycopg2` con credenciales y host generados y una URL de Redis con contraseña generada
    y usuario vacío, ambas en archivos versionados; y un `.env` anidado **real** en la historia del
    repositorio temporal. La plantilla `backend/.env.example` convive en ese repositorio y **no**
    produce hallazgo (caso positivo). La prueba no toca el repositorio real ni su historia.
  - **Sin fixtures con forma de secreto en la spec (V-02):** la prueba **no** contiene cadenas con
    host ni credenciales literales; cualquier valor con forma de secreto se genera en memoria
    (`secrets.token_hex()`) o se compone dentro del repositorio temporal, de modo que el `git grep` de
    AC-3 y el propio escaneo de la spec quedan en verde.
  - **Verificación — fixtures existentes (C-04):** sobre el repositorio actual, la prueba **no** marca
    las cadenas con host reservado (`*.example`, `*.test`, `*.invalid`, `host_falso`) ni con hosts
    locales, aunque lleven credenciales; sí marca las de host no reservado. Los fixtures del test
    unitario de configuración que usan el host `h` se actualizan a `host_falso` en la implementación;
    el test de secretos **no** incorpora esos literales a la allowlist.
  - **Allowlist (H-05):** solo literales exactos (`sk_test_falso`, `sk_test_falso_017`,
    `sk_test_valor_falso`), plantilla vacía, hosts **locales** (`localhost`, `127.0.0.1`, `db`,
    `redis`) y **reservados** (`*.example`, `*.test`, `*.invalid`, `host_falso`), más los marcadores;
    **ningún prefijo genérico** de `sk_test_`.

- [ ] **AC-5** Los archivos versionados del despliegue no contienen valores sensibles: el archivo de
      configuración de la SPA solo lleva rutas y la URL pública del backend; no hay tokens, contraseñas
      ni cadenas de conexión con credenciales hacia hosts no locales en él, ni en la spec, ni en el
      runbook, ni en la evidencia. **Salvo** los fixtures locales y reservados (hosts
      `localhost`/`127.0.0.1`/`db`/`redis`/`host_falso` y los dominios reservados `*.example`,
      `*.test`, `*.invalid`) y los marcadores como `tu_usuario:tu_clave`, o los que la prueba genera en
      tiempo de ejecución: no son secretos y se marcan como tales (V-02, V-09, C-04).
  - **Verificación:** lectura de `frontend/vercel.json`; `git grep -nE 'sk_(live|test)_[A-Za-z0-9_-]{20,}|-----BEGIN'` sin resultados; `git grep -nE 'rediss?://([^:@/[:space:]]*):[^@/[:space:]]{16,}@'` **sin resultados** (ERE con grupo capturante, ejecutable por `git grep -E`; cubre la forma con usuario vacío y el umbral de 16 deja fuera los placeholders, C-03 y N-02); `git grep -nE 'postgres(ql)?(\+psycopg2)?://[^:@/[:space:]]+:[^@/[:space:]]+@'` con revisión de cada coincidencia: solo hosts locales o reservados y marcadores evidentes; ninguna hacia un host real (H-19, C-04); revisión de las capturas de la evidencia con los paneles de variables enmascarados.

- [ ] **AC-6** La suite de seguridad completa sigue en verde con la prueba nueva; ningún test existente
      cambia de resultado.
  - **Verificación:** `cd backend && pytest tests/no_funcional/seguridad` sin fallos; `pytest` global con el conteo de AC-22.

### Bloque B — Backend en el proveedor de contenedores

- [ ] **AC-7** La imagen escucha el puerto recibido por variable y usa `8000` cuando no llega; la
      sonda interna de la imagen consulta ese mismo puerto.
  - **Verificación:** `docker build -t compustock-backend-030 ./backend`; `docker run --rm -e PORT=9090 -p 9090:9090 -e DB_URL=sqlite+pysqlite:///:memory: compustock-backend-030` y `curl -fsS http://localhost:9090/health` → `{"status":"healthy"}`; la misma ejecución **sin** `PORT` responde en `8000`. Lectura del `Dockerfile` (arranque y sonda sobre la misma variable).

- [ ] **AC-8** En el servicio desplegado, la sonda de la plataforma es `/health` y responde 200 con la
      base suspendida; `/ready` no se usa como sonda. El 503 de `/ready` con la base inalcanzable se
      comprueba **en aislamiento**, sin romper el demo (H-09).
  - **Verificación (demo):** `curl -s -o NUL -w "%{http_code}" https://<backend>.onrender.com/health` → `200` durante el arranque en frío; `curl -s https://<backend>.onrender.com/ready` → `{"status":"ready"}` con la base despierta; el panel del proveedor muestra `/health` como ruta de salud y el historial de eventos no registra reinicios por salud. **No se induce** una base inalcanzable sobre Neon: la base se deja suspender por inactividad, nunca se rompe ni se cambia su cadena.
  - **Verificación (aislamiento):** contenedor local con `DB_URL` apuntando a un puerto cerrado y a un host ficticio (`postgresql+psycopg2://tu_usuario:tu_clave@127.0.0.1:1/ninguna`, fixture local y ficticio, V-09): `/health` → `200` y `/ready` → `503 {"status":"not_ready"}`, sin reinicio del proceso ni filtración del motor.

- [ ] **AC-9** El origen autorizado del token es configurable con una **regla de formato explícita**
      (D-6): con el default local, un token con `azp` local es aceptado y uno con otro origen es **401**;
      con la variable declarada con el dominio de la SPA, un token emitido desde ese dominio es aceptado
      y uno con un origen ajeno sigue en **401**. Un valor vacío, un comodín, un host sin esquema, una
      barra final, un path, un esquema distinto de `http`/`https` o un host vacío **impiden arrancar**.
  - **Verificación:** pruebas de integración de `azp` en `tests/no_funcional/seguridad/` con estos casos: default local aceptado; dominio nuevo aceptado; origen ajeno → **401**; y arranque fallido por `""`, `*`, `http://*`, `dominio.com`, `https://dominio/`, `https://dominio/app`, `ftp://dominio` y `http://:4200` (H-28). En el demo, login desde `https://<app>.vercel.app` con **200** en `/api/v1/auth/me` y `401` con un token de `azp` inventado; la suite heredada sigue en verde sin declarar la variable.

- [ ] **AC-10** El motor de negocio comprueba la conexión antes de entregarla y el motor de `/ready` no
      cambia. Tras una suspensión de la base (≥ 6 minutos sin tráfico), la primera petición de negocio
      responde 200 y el servicio no se reinicia.
  - **Verificación:** prueba automatizada del atributo del pool de negocio y de la ausencia de ese atributo en el motor de readiness; evidencia manual con marcas de tiempo: `curl` a un endpoint de negocio con Bearer válido después de ≥ 6 minutos de inactividad → `200`, y el historial del proveedor sin reinicio ni despliegue entre ambas marcas.

- [ ] **AC-11** El demo reconoce el origen de la SPA: una petición con `Origin: https://<app>.vercel.app`
      al backend devuelve `Access-Control-Allow-Origin` con ese origen; los orígenes locales siguen
      permitidos y la lista **no admite comodines ni queda vacía** (H-12).
  - **Verificación:** `curl -sI -H "Origin: https://<app>.vercel.app" https://<backend>.onrender.com/health | Select-String -Pattern 'access-control-allow-origin'` → `https://<app>.vercel.app`; la misma prueba con `http://localhost:4200` → ese origen; `curl -sI -H "Origin: https://otro.example" ...` sin cabecera de permiso; lectura de la variable en el panel. Además, prueba de arranque fallido con `ALLOWED_ORIGINS=*` y con un origen mal formado (`https://dominio/`, `dominio.com`), y `*` no aparece en ninguna respuesta CORS.

- [ ] **AC-12** El backend del demo usa la **URL interna** del almacén
      (`redis://<host-interno>:6379`, red privada, sin TLS; `rediss://` queda para el acceso externo y
      no se usa — D-17), el limitador sigue activo con el tope del demo en **600 peticiones por
      minuto** y `LIMITE_TASA_CONFIAR_PROXY=false`, y sigue fallando abierto. El mecanismo —tope, 429 y
      fail-open— se acredita de forma **determinista en aislamiento**; el comportamiento del demo se
      registra como **observado**, no como garantía de diseño.
  - **Verificación (determinista, H-06):** prueba local/integración con el limitador y el mismo tope
    sobre un **peer conocido** y un almacén controlado: las primeras 600 peticiones de la ventana
    pasan y la **601** devuelve **429** con `detail` y `Retry-After`; al agotarse la ventana, la
    siguiente vuelve a pasar.
  - **Verificación (fail-open, H-07):** prueba con el almacén que falla o una URL inalcanzable (patrón
    de la 025): la petición pasa sin **5xx**, se incrementa `resultado="error"` y se emite el aviso de
    degradación. **En el demo no se provoca** (destruir el almacén o cambiar `REDIS_URL` exige
    reiniciar y restaurar).
  - **Verificación (demo, observada):** en el panel, `REDIS_URL` empieza por `redis://` y apunta al
    host interno; tras unas peticiones a `/api/v1/auth/me`, `/metrics` muestra
    `compustock_rate_limit_requests_total{resultado="permitida"}` creciendo y ninguna serie `"error"`.
    La ráfaga de 610 en la nube **no se exige**: el proveedor puede repartir el tráfico entre varias
    IP de proxy y la ventana de 60 s puede vencer antes; si se intenta, el resultado se registra como
    observación.

### Bloque C — SPA en el hosting de estáticos

- [ ] **AC-13** La configuración versionada del hosting contiene, **en este orden**, las **reglas
      exactas de barra final** y la reescritura de `/api/:path*` hacia el backend, antes del fallback
      `/(.*)` hacia `index.html`; declara `"outputDirectory": "dist/frontend-app/browser"` **dentro del
      archivo** (H-27); desactiva el cacheo de la reescritura (H-10); no habilita `trailingSlash` ni
      `cleanUrls` (H-02); y no contiene secretos. El archivo de referencia de §7.3 es **la forma
      completa exigida**: si le falta la desactivación de cacheo o las reglas exactas, no cumple (V-08).
  - **Verificación:** lectura de `frontend/vercel.json` y validación de JSON (`Get-Content frontend/vercel.json | ConvertFrom-Json`); el archivo contiene `outputDirectory`, los **pares de reglas exactas** de las rutas canónicas declaradas (`/api/v1/eventos`, `/api/v1/tickets`, `/api/v1/dashboard`, `/api/v1/notificaciones`, con y sin barra) antes de la regla general, la regla de `/api/:path*` antes de `/(.*)` y ninguna clave `trailingSlash` ni `cleanUrls`; **ninguna reescritura lleva `headers`** y el cacheo se desactiva con la entrada **de nivel superior** `headers` (`source` `/api/:path*`, `x-vercel-enable-rewrite-caching` `0`), o con `Cache-Control: private, no-store` en la API (C-02); una respuesta de la API a través del rewrite **no** llega con `Cache-Control` público (`curl -sI https://<app>.vercel.app/api/v1/auth/me | Select-String -Pattern 'cache-control|x-vercel-cache'` → sin `public`/`s-maxage`); configuración del proyecto con **solo** el directorio raíz `Fase 2/Evidencias Proyecto/Evidencias de sistema/frontend` (relativo a la raíz del repositorio) en el panel.

- [ ] **AC-14** Una ruta profunda de la SPA responde `200` con `text/html` (no 404), la raíz sirve la
      aplicación y los favicons y assets de marca se sirven con su **tipo de contenido y contenido
      correctos** (H-11); no existe `environment.prod.ts` y `URL_API` sigue siendo `/api/v1`.
  - **Verificación:** `curl -s -o NUL -w "%{http_code} %{content_type}" https://<app>.vercel.app/tickets` → `200 text/html`; `/dashboard` y `/control` idem; una ruta SPA inexistente **sin extensión** (`…/ruta-que-no-existe`) → `200 text/html` (fallback); `curl -s -o NUL -w "%{http_code} %{content_type}" https://<app>.vercel.app/favicon.ico` → `200 image/x-icon` (o `image/vnd.microsoft.icon`) y cuerpo no vacío; `…/favicon.svg` → `200 image/svg+xml` con `<svg` en el cuerpo; `…/marca/isotipo.svg` → `200 image/svg+xml` con `<svg` en el cuerpo. **Caso negativo (V-06, N-03):** `…/marca/archivo-inexistente.svg` devuelve **404 o 200 `text/html`**, nunca `image/*` ni el JSON del backend; la aserción **no presupone** cuál de las dos y se documenta la observada. `git ls-files frontend/src/environments` solo lista `environment.ts`; grep de `URL_API` en `url-api.ts`.

- [ ] **AC-15** Las llamadas de la SPA llegan al backend por el mismo origen, **con y sin barra final**:
      `/api/v1/...` a través del dominio de la SPA devuelve la respuesta del backend (JSON con
      `X-Request-ID`), no el `index.html`, ni un 404 del hosting, ni un **307** hacia el host del
      backend (H-02).
  - **Verificación:** `curl -s -i https://<app>.vercel.app/api/v1/auth/me` → `401` con cuerpo JSON y cabecera `X-Request-ID`; `curl -s -o NUL -w "%{http_code}" https://<app>.vercel.app/api/v1/ruta-inexistente` → `404` JSON del backend, no HTML. Las dos formas de las **cuatro rutas canónicas declaradas** (eventos, tickets, dashboard, notificaciones), cubiertas por los pares de reglas exactas de D-18 (V-05, C-01): cada forma va **directamente** al destino del backend con barra y la URL pública no cambia; `curl -s -o NUL -w "%{http_code} %{redirect_url}"` sobre cada una con y sin barra → **ninguna** devuelve `307` con `redirect_url` hacia `<backend>.onrender.com`.

- [ ] **AC-16** El login desde el dominio de la SPA funciona para los **cuatro roles** contra la misma
      instancia de identidad del local: cada sesión obtiene `/api/v1/auth/me` con su rol y su ámbito, y
      la navegación por rol se comporta como en 4200. Una mutación real persiste en la base de Neon y se
      verifica **por relectura** (H-22).
  - **Verificación:** recorrido manual documentado con tabla rol → inicio de sesión → vista inicial → mutación (alta de pedido como Solicitante o movimiento de inventario como Bodeguero) → **`GET` del recurso creado y de su historial** en la misma sesión y en otra, con los valores esperados (estado, cantidades, actor y transición); capturas con datos de sesión enmascarados. No se usa el conteo global de la base como prueba de la mutación.

- [ ] **AC-17 (requisito de cierre, sin degradación)** El canal de actualización funciona **por el mismo
      origen** a través del hosting de estáticos: la conexión SSE se abre en
      `https://<app>.vercel.app/api/v1/eventos/`, emite `listo`, mantiene el latido y un cambio
      confirmado desde otra sesión emite `cambio` y refresca la vista. Es **pass/fail**: no se acepta
      la degradación ni una URL directa al backend —esta última rompería el mismo origen y obligaría a
      tocar la 028 (V-03)—.
  - **Verificación (transporte, temprana y no es la prueba de la SPA):** en el *preview*, con un
    **token controlado** y antes del paso 4, `curl -N …/api/v1/eventos/` → `Content-Type:
    text/event-stream` y un frame `listo` en menos de 5 s. Sirve para detectar el búfer del hosting,
    no para acreditar el login (el `azp` aún no está declarado) (V-04).
  - **Verificación (completa, inmediatamente después del paso 4):** con la sesión real de la SPA y
    `ALLOWED_ORIGINS` y `AZP_PERMITIDOS` ya declarados: frame `listo`, comentario `: latido` en menos de
    30 s y, con dos sesiones, una mutación en una refresca el tablero de la otra; las **dos formas** del
    recurso (`…/api/v1/eventos/` y `…/api/v1/eventos`) **no** producen `307` hacia
    `<backend>.onrender.com`: ambas van directamente al destino del backend con barra y la URL pública
    no cambia (reglas exactas de D-18, V-05 y C-01); DevTools muestra `text/event-stream` sin
    búfer y consola limpia. Si la propagación falla, es **hallazgo bloqueante**: se corrige la regla
    exacta o las cabeceras antes del cierre; **el cierre no avanza con el canal caído**.

### Bloque D — Proceso, entornos y cierre

- [ ] **AC-18** Está documentada una tabla de entornos **local vs demo** con las siete filas (base,
      backend, Redis, frontend, identidad, secretos y datos) y otra de variables **por proveedor con
      solo nombres**, sin valores **sensibles**. Cada fila es comprobable desde el runbook.
  - **Verificación:** lectura de la tabla en la spec y en el runbook; cada fila menciona el proveedor, el nombre de la variable y la forma de comprobarla; ninguna celda contiene contraseñas, claves ni cadenas de conexión. Las URLs públicas (backend, SPA) y la clave publicable de la identidad sí aparecen: son datos públicos por diseño (H-16).

- [ ] **AC-19** Existe el runbook de despliegue con el orden Neon → Redis (**URL interna**) → backend →
      SPA → segundo pase de dominios, la verificación de cada paso (`/health`, `/ready`,
      `/openapi.json`, login y mutación real), el **paso 4 declarando `ALLOWED_ORIGINS` y
      `AZP_PERMITIDOS` a la vez** y la **prueba SSE completa de dos sesiones inmediatamente después**
      (el paso 3 solo hace la prueba de transporte con token controlado, V-04), la rutina de
      calentamiento previa a la demostración y la declaración del prerrequisito de la base ya sembrada
      con sus conteos.
  - **Verificación:** lectura de `docs/spec/features/030-despliegue-demo/evidencia/README.md`; el runbook se ejecutó al menos una vez de principio a fin el día de la evidencia y cada paso tiene su salida o captura.

- [ ] **AC-20** Están documentados el procedimiento de rotación (rotar en el proveedor **antes** de
      limpiar la historia) y la activación del escaneo y la protección de push del repositorio como
      pasos manuales, con la limitación declarada de que sin CI la comprobación es local y del lado del
      repositorio. **GHAS no se contrata**: si el plan privado no ofrece las funciones, se declara la
      limitación y el escaneo local de la suite queda como control (H-26).
  - **Verificación:** lectura de la sección correspondiente del runbook; el panel del repositorio muestra el escaneo de secretos y la protección de push activos, o la limitación del plan privado declarada sin ofrecer una compra como mitigación.

- [ ] **AC-21** El Compose local queda sin la clave `version:` y el puerto de PostgreSQL se publica solo
      en `127.0.0.1`; `docker compose config` no emite advertencias y las pruebas gated de PostgreSQL
      siguen pasando con `localhost:5433` (o `127.0.0.1:5433` documentado).
  - **Verificación:** `docker compose -f docker-compose.yml config -q` sin la advertencia de `version`; `docker compose up -d db` y `$env:POSTGRES_TEST_URL = "postgresql://postgres:postgres@localhost:5433/postgres"` → `pytest tests/funcional/sistema` en verde; `docker ps` muestra el mapeo `127.0.0.1:5433->5432/tcp`.

- [ ] **AC-22** No hay regresión local ni de contrato: las suites vigentes siguen en verde, el contrato
      no cambia (matriz **77**, `/openapi.json` **79**), el esquema no cambia (**26/23** tablas,
      **`016.1`**, 22 entidades) y el recorrido de humo en **4200** y **8080** confirma el
      comportamiento anterior. El cierre **no** exige reconstruir 8080: `frontend/vercel.json` no forma
      parte de la salida del build (los assets se copian solo desde `public/`) ni de la imagen, así que
      el contenido servido por 8080 no cambia; su humo es **solo de regresión** y queda declarado que
      8080 **no** refleja el entorno de Vercel (H-24).
  - **Verificación:** `cd backend && pytest` con **≥ 2508 passed / 145 skipped / 0 failed** más los casos nuevos y los gated (`POSTGRES_TEST_URL`, `REDIS_TEST_URL`); `cd frontend && npx ng test --watch=false --browsers=ChromeHeadless` con **≥ 906 SUCCESS / 0 failed** y `CHROME_BIN` apuntando a Edge; `ng build` limpio; `curl -s https://<backend>.onrender.com/openapi.json | ConvertFrom-Json` con **79** paths (77 de `/api/v1`); humo en 4200 y 8080 con `/health` y una lectura autenticada.

## 6. Reglas del flujo de despliegue

El orden es normativo: cada paso depende del anterior y **no se salta ninguno**.

| # | Paso | Qué se obtiene | Verificación del paso |
|---|---|---|---|
| 0 | **Base de datos (prerrequisito cumplido)** | Base sembrada en Neon con TLS | Conteos: `control` 26 tablas, 23 por tenant, `016.1`, mapa 17, 28 filas de funciones, 3 proveedores |
| 1 | **Redis** | **URL interna** del almacén (`redis://<host-interno>:6379`, red privada) | Instancia en la misma región que el backend; el host interno responde; `rediss://` externo **no** se habilita (D-17) |
| 2 | **Backend** | URL del servicio (`https://<backend>.onrender.com`) y **Root Directory `Fase 2/Evidencias Proyecto/Evidencias de sistema/backend`** (relativo a la raíz del repositorio) | `/health` 200 y `/ready` 200 con la base despierta; `/openapi.json` 79 paths; limitador en **600/min** con `confiar_proxy=false` y `REDIS_URL` interno |
| 3 | **SPA** | Dominio de la SPA (`https://<app>.vercel.app`) y **Root Directory `Fase 2/Evidencias Proyecto/Evidencias de sistema/frontend`** (relativo a la raíz del repositorio) | Ruta profunda 200 HTML; `/api/v1/...` con `X-Request-ID`; **ambas formas con y sin barra final** sin 307; **transporte SSE con token controlado** (no es la prueba de la SPA, D-18) |
| 4 | **Segundo pase al backend** | `ALLOWED_ORIGINS` **y** `AZP_PERMITIDOS` declarados **a la vez** con el dominio de la SPA | CORS con el origen de la SPA; login 200 y `/auth/me` con rol; **prueba SSE completa de dos sesiones inmediatamente después de este paso** (V-04) |
| 5 | **Verificación final** | Evidencia | `/health`, `/ready`, login, mutación real, **SSE en vivo (obligatorio)**, arranque en frío, suspensión de la base |

Reglas:

1. **Nunca se ejecuta `database/` contra la nube.** La base es un prerrequisito, no un paso.
2. **El segundo pase al backend es de variables, no de código.** Si obligara a reconstruir la imagen,
   algo del diseño está mal y se detiene.
3. **Los valores sensibles se transcriben del panel al panel.** Nunca de un panel al repositorio. Las
   **URLs públicas** (backend y SPA) sí van al repositorio: el rewrite de la SPA las necesita y no son
   secretas (H-15).
4. **Antes de la demostración se calienta el servicio** (una petición a `/health` y un login) y se
   confirma que la base respondió; el arranque en frío se declara con su duración medida.
5. **Cada paso deja su salida o captura** en la evidencia, con los valores sensibles enmascarados.
6. **El tope del limitador del demo es 600/min con `LIMITE_TASA_CONFIAR_PROXY=false`** (D-16) y se
   declara en el runbook junto al resto de los valores de §7.1.1; la verificación determinista del
   mecanismo se hace en aislamiento, no con una ráfaga de 610 en la nube.
7. **El canal en vivo se prueba en dos momentos:** el **transporte** en el paso 3, con un token
   controlado (no es la prueba de la SPA), y la prueba **completa** de dos sesiones **inmediatamente
   después del paso 4**, cuando `ALLOWED_ORIGINS` y `AZP_PERMITIDOS` ya están declarados (V-04). Si el
   hosting no propaga el flujo, se corrige la regla exacta o las cabeceras y el cierre no avanza; no
   hay degradación ni URL directa (V-03).

## 7. Contratos de configuración

### 7.1 Variables por proveedor (solo nombres)

| Proveedor | Variables | Notas |
|---|---|---|
| **Neon** | — | El servicio ya existe; su cadena se copia **al panel del backend**, nunca al repositorio |
| **Backend (contenedor)** | `DB_URL`; `CLERK_SECRET_KEY`; `CLERK_ISSUER`; `ALLOWED_ORIGINS`; `AZP_PERMITIDOS` (**nueva**); `REDIS_URL`; `LIMITE_TASA_HABILITADO`; `LIMITE_TASA_MAX_PETICIONES`; `LIMITE_TASA_VENTANA_SEGUNDOS`; `LIMITE_TASA_CONFIAR_PROXY`; `TIEMPO_REAL_HABILITADO`; `TIEMPO_REAL_LATIDO_SEGUNDOS`; `LOG_LEVEL`; `LOG_FORMAT` | El puerto lo inyecta la plataforma y **no se declara**; `DB_USER`/`DB_PASSWORD`/`DB_HOST`/`DB_PORT`/`DB_NAME` son la alternativa a `DB_URL` y no se usan a la vez; `CLERK_PUBLISHABLE_KEY` está declarada en la configuración del backend pero **no se usa** allí |
| **Redis (Key Value)** | — | Su **URL interna** (`redis://<host-interno>:6379`) se copia al backend como `REDIS_URL`; el acceso externo (`rediss://`) no se habilita (D-17) |
| **SPA (estáticos)** | — | Sin variables en el hosting; la URL del backend vive en la configuración versionada (dato público) |
| **Identidad** | — | Misma instancia dev; **no** se registra el dominio de la SPA allí: el control es la allowlist `azp` del backend (D-6, H-17) |

#### 7.1.1 Valores del entorno de demostración (configuración, no secretos)

| Variable | Valor en el demo | Por qué |
|---|---|---|
| `LIMITE_TASA_HABILITADO` | `true` | La capacidad de la 025 se ejerce en el único entorno público (D-16) |
| `LIMITE_TASA_MAX_PETICIONES` | `600` | El contador puede quedar compartido por el proxy del proveedor; 600/min da margen a cuatro sesiones sin 429 y sigue cortando una avalancha (D-16) |
| `LIMITE_TASA_VENTANA_SEGUNDOS` | `60` | Ventana fija de la 025, sin cambios |
| `LIMITE_TASA_CONFIAR_PROXY` | `false` | El hosting reenvía `x-real-ip`, pero el par TCP del backend es el proxy del proveedor y un cliente directo puede falsificar la cabecera; activarlo permitiría evadir el límite (D-16, H-14) |
| `REDIS_URL` | `redis://<host-interno>:6379` | Dirección **interna** de la red privada, sin TLS ni auth por defecto. Si se habilita auth interna: `redis://default:<clave>@…` y la clave es un secreto (D-17) |
| `TIEMPO_REAL_HABILITADO` | `true` | El canal de la 028 forma parte de la demostración |
| `TIEMPO_REAL_LATIDO_SEGUNDOS` | `25` | Default de la 028, por debajo del corte de los proxies |
| `LOG_FORMAT` | `json` | Observabilidad de la 024 |
| `LOG_LEVEL` | `INFO` | Observabilidad de la 024 |

Son valores de configuración, no secretos: se documentan aquí y en el runbook, y se declaran en el panel.

Reglas transversales:

- `DB_URL` **no** es un secreto por existir, sino por su contenido: se trata como secreto.
- `LIMITE_TASA_CONFIAR_PROXY` va en **falso** en el demo: el hosting reenvía la cabecera, pero el par
  TCP del backend es el proxy del proveedor y un cliente directo puede falsificarla (H-14). El tope
  del demo es **600/min** (D-16); el **default de la configuración** y el Compose local no cambian
  (Compose lo mantiene en `true` detrás de nginx).
- `ALLOWED_ORIGINS` y `AZP_PERMITIDOS` llevan el dominio de la SPA **sin barra final** y sin comodín;
  un `*` o un origen mal formado impiden arrancar (D-6, H-12).
- Los dominios de *preview* del hosting de estáticos **no** se autorizan: solo el de producción.

### 7.2 Tabla de entornos

| Aspecto | Local | Demo |
|---|---|---|
| Base de datos | PostgreSQL 16 en Docker (`127.0.0.1:5433`) | Neon Free, PostgreSQL 16, TLS obligatorio, suspensión a los 5 min |
| Backend | `uvicorn` en el host o en Docker (`8000`); limitador 120/min y `confiar_proxy=true` detrás de nginx | Contenedor en Render Free, puerto inyectado, arranque en frío tras 15 min; limitador **600/min** y `confiar_proxy=false` |
| Redis | `redis:7.2-alpine` efímero en `127.0.0.1:6380` | Key Value del proveedor por **URL interna** (`redis://…:6379`, red privada, sin TLS), un solo almacén por espacio de trabajo |
| Frontend | `4200` (dev server) y `8080` (imagen congelada) | Estáticos con CDN, reescritura de API y fallback de rutas |
| Identidad | Clerk dev, orígenes locales | Clerk dev **la misma instancia**; el dominio de la SPA se autoriza en la allowlist `azp` del backend, no se registra en Clerk |
| Secretos | `.env` en disco, ignorado | Variables del panel; nada en el repositorio |
| Datos | Semilla QA, se recrea con `down -v` | Semilla ya cargada; **no** se recrea desde la feature |

### 7.3 Contrato de la configuración del hosting de la SPA

Un solo archivo versionado, en `frontend/`, en JSON válido. El proyecto se crea con el directorio raíz
**`Fase 2/Evidencias Proyecto/Evidencias de sistema/frontend`** —ruta **relativa a la raíz del repositorio**, no al workspace
local— y el archivo se lee desde esa raíz; **el resto de la configuración de build vive en el archivo**,
no solo en el panel.

1. `"outputDirectory": "dist/frontend-app/browser"` **dentro del archivo** (H-27). El panel solo declara
   el directorio raíz.
2. **Reglas exactas de barra final (V-05, opción elegida):** antes de la regla general se declara un
   **par por ruta canónica** que la SPA llama con barra —`/api/v1/eventos`, `/api/v1/tickets`,
   `/api/v1/dashboard` y `/api/v1/notificaciones`—. La forma con barra va al destino del backend con
   barra y la forma **sin** barra va **directamente** a ese mismo destino con barra: el proveedor **no
   encadena reescrituras**, de modo que una regla que apunte a otra ruta del mismo proyecto no se
   reevalúa (C-01). El navegador permanece en el mismo origen porque la **URL pública no cambia**. Si el
   *preview* detecta 307 hacia el host del backend en otra ruta, se le agrega su par.
3. **Regla de la API:** `/api/:path*` → `https://<backend>.onrender.com/api/:path*`. El cacheo de la
   reescritura se desactiva con una entrada **de nivel superior** `headers` para `/api/:path*`, clave
   `x-vercel-enable-rewrite-caching` y valor `0`: el objeto de una reescritura solo admite `source`,
   `destination`, `permanent`, `has` y `missing`, así que **no** se pone `headers` dentro de la regla
   (C-02). La alternativa equivalente es que la API responda `Cache-Control: private, no-store`. En
   ambos casos la verificación es **de comportamiento**: una respuesta de la API a través del rewrite no
   puede llegar con `Cache-Control` público (H-10).
4. **Fallback:** `/(.*)` → `/index.html`.
5. **Orden:** las reglas exactas y la de la API van **primero**; el fallback después. Con el orden
   invertido, la API recibe `index.html` con 200 y el cliente falla al parsear JSON.
6. **Sin `trailingSlash` ni `cleanUrls`** (H-02): normalizarían `/api` y romperían el mismo origen.
7. **Sin secretos**, sin variables de entorno, sin credenciales y sin claves de identidad. La URL del
   backend es pública y es el único dato externo del archivo.
8. **Barra final:** el *preview* se prueba con **ambas formas** de las rutas canónicas declaradas y el
   resultado se documenta; los pares de reglas exactas del punto 2 las cubren y se amplían si alguna
   otra ruta falla.

Forma de referencia **completa** (sin valores sensibles; la URL del backend va como placeholder). Es el
archivo que AC-13 exige: si falta la desactivación de cacheo o los pares de reglas exactas, no cumple
(V-08):

```json
{
  "outputDirectory": "dist/frontend-app/browser",
  "rewrites": [
    { "source": "/api/v1/eventos", "destination": "https://<backend>.onrender.com/api/v1/eventos/" },
    { "source": "/api/v1/eventos/", "destination": "https://<backend>.onrender.com/api/v1/eventos/" },
    { "source": "/api/v1/tickets", "destination": "https://<backend>.onrender.com/api/v1/tickets/" },
    { "source": "/api/v1/tickets/", "destination": "https://<backend>.onrender.com/api/v1/tickets/" },
    { "source": "/api/v1/dashboard", "destination": "https://<backend>.onrender.com/api/v1/dashboard/" },
    { "source": "/api/v1/dashboard/", "destination": "https://<backend>.onrender.com/api/v1/dashboard/" },
    { "source": "/api/v1/notificaciones", "destination": "https://<backend>.onrender.com/api/v1/notificaciones/" },
    { "source": "/api/v1/notificaciones/", "destination": "https://<backend>.onrender.com/api/v1/notificaciones/" },
    { "source": "/api/:path*", "destination": "https://<backend>.onrender.com/api/:path*" },
    { "source": "/(.*)", "destination": "/index.html" }
  ],
  "headers": [
    {
      "source": "/api/:path*",
      "headers": [ { "key": "x-vercel-enable-rewrite-caching", "value": "0" } ]
    }
  ]
}
```

La cabecera va **en el arreglo de nivel superior `headers`**, nunca dentro de una reescritura (C-02). Si
el proveedor no aplicara esa cabecera al destino, la alternativa equivalente es que la API responda
`Cache-Control: private, no-store`. El contrato no cambia: la verificación es que la respuesta de la API
no llegue cacheada.

### 7.4 Regla de secretos

**Se versiona:** nombres de variables, plantillas con placeholders, URLs públicas de los servicios,
nombre de la base y del rol, la clave publicable de la identidad (pública por diseño, ya versionada) y
los dominios.

**No se versiona:** contraseñas, cadenas de conexión con credenciales, claves secretas de la
identidad, URL de Redis con contraseña, claves privadas y certificados, tokens de sesión capturados en
evidencias y cualquier archivo `.env` o variante.

**Patrones que la comprobación busca** (en archivos versionados):

1. Claves secretas del proveedor de identidad con el prefijo `sk_live_`/`sk_test_` y una cola
   alfanumérica de **longitud real** (`[A-Za-z0-9_-]{20,}`).
2. Cadenas de conexión **con credenciales hacia un host no local ni reservado**, reconociendo
   `postgres://`, `postgresql://` y `postgresql+psycopg2://`, y las URL de Redis con contraseña,
   incluida la forma con **usuario vacío**. La expresión es **ERE ejecutable** por `git grep -E`, sin
   grupos no capturantes (C-03):
   `rediss?://([^:@/[:space:]]*):[^@/[:space:]]{16,}@`. El umbral de **16** descarta los placeholders
   (`<clave>`, `tu_clave`) y no produce falsos negativos con las claves del demo: las de los
   proveedores son de 32 caracteres o más y las de la prueba se generan con `token_hex()` (N-02). Si
   una clave real resultara más corta, se documenta y el umbral **baja con justificación**, nunca se
   elimina el patrón.
3. Bloques de clave privada (`-----BEGIN … PRIVATE KEY-----`).
4. El propio archivo de entorno en la historia, en cualquier profundidad, **excluyendo las plantillas**
   `**/.env.example` (H-03, H-19, V-01).

**Hosts permitidos:** locales (`localhost`, `127.0.0.1`, `db`, `redis`) y **reservados de
documentación** (`*.example`, `*.test`, `*.invalid`, `host_falso`). Una cadena con credenciales solo se
marca cuando el host **no** es local ni reservado, así que un fixture con el host reservado
`neon.example` es válido. Un marcador `xxx` **no** autoriza un host real: la plantilla de `DB_URL` usa
`host_falso` (o `localhost`), nunca un host con forma de proveedor (N-01).

**Fixtures existentes (decisión C-04: opción a).** El test unitario
`backend/tests/funcional/unitarios/test_configuracion_base_datos.py` contiene cadenas con el host
reservado `neon.example` (**permitidas**) y con el host `h` (ni local ni reservado: **marcadas**). La
implementación **actualiza esos fixtures** al marcador permitido `host_falso` (por ejemplo
`postgresql+psycopg2://tu_usuario:tu_clave@host_falso:5432/db`); **no** se añaden literales al
allowlist para justificarlos. La spec no se toca; el test se ajusta en su propia tarea.

**Falsos conocidos permitidos (lista cerrada):** credenciales locales (`postgres:postgres`), hosts
locales y reservados (los de arriba), la plantilla vacía y los **literales exactos**
`sk_test_falso`, `sk_test_falso_017` y `sk_test_valor_falso`. Como marcadores de plantilla se admiten
`xxx`, `tu_usuario:tu_clave`, `ejemplo`, `placeholder` y `falso` (H-05, H-20). Los marcadores genéricos
`usuario`/`clave` **no** se admiten: la plantilla se corrige a `tu_usuario:tu_clave` para que la regla
no dependa de una palabra habitual. **No se permite ningún prefijo genérico** de `sk_test_`: la clave
real de la instancia dev empieza exactamente así.

### 7.5 Superficies afectadas

| Superficie | Naturaleza del cambio |
|---|---|
| Imagen del backend (arranque y sonda) | Puerto resuelto por variable, default 8000 |
| Configuración del backend | Nueva variable de orígenes `azp`, con validación y default local |
| Validación del token | La allowlist de `azp` se lee de la configuración |
| Motor de negocio | Comprobación previa de conexión; el motor de readiness no cambia |
| Configuración del hosting de la SPA | Archivo nuevo con reglas exactas de barra final, la reescritura de la API sin cacheo y `outputDirectory` |
| `.gitignore` | Variantes de entorno, negación de plantillas, claves y certificados |
| Plantillas de entorno (raíz y backend) | Variables faltantes y la nueva, solo con placeholders |
| Suite de seguridad | Prueba automatizada de secretos versionados, acotada a la raíz del proyecto |
| Variables del demo | Tope del limitador en `600`, `LIMITE_TASA_CONFIAR_PROXY` en falso y `REDIS_URL` interno (D-16, D-17) |
| Compose local | Retiro de `version:` y publicación del puerto en `127.0.0.1` |
| Documentación | Runbook y evidencia; al cerrar, `stack.md` §1.6, `AGENTS.md` §3/§5, `MEMORY.md` y `roadmap.md` |

## 8. Restricciones

- **Sin cambios de contrato de negocio.** Endpoints, DTOs, roles, capacidades, matriz de permisos,
  modelo de datos, DDL, semilla y versiones quedan intactos (matriz **77**, `/openapi.json` **79**,
  **26/23** tablas, **`016.1`**).
- **Sin cambios del mecanismo de autenticación ni del flujo de sesión.** Clerk sigue siendo la única
  autoridad; no se reintroduce JWT local, no se agregan tokens propios y no se modifica el flujo de
  sesión. Se parametriza la allowlist de `azp` (D-6), que sigue fallando cerrado (H-29).
- **Una sola imagen del backend y un solo árbol de la SPA.** Cada proveedor construye su artefacto con
  el mismo código, `package.json` y lockfile (D-12); no se versiona un artefacto alternativo.
- **Dependencias nuevas: ninguna.** La prueba de secretos usa biblioteca estándar y `git`; el
  despliegue no agrega paquetes al backend ni a la SPA.
- **Ningún valor sensible en el repositorio**, incluidos este documento, el runbook, la evidencia y
  las capturas. Los dominios se escriben como placeholders hasta que existan; una vez creados, la URL
  del backend, el dominio de la SPA y la clave publicable de la identidad **sí** se versionan porque
  son públicas por diseño (H-16).
- **La base no se resiembra ni se migra.** `database/` no se ejecuta contra la nube.
- **Los planes gratuitos son el techo.** No se contrata nada, no se agrega tarjeta y no se asume
  disponibilidad alta.
- **La 029 no se reabre y la 015 no se adelanta.** La 029 conserva su pendiente de validación y
  recorrido manual.
- **El cierre no exige reconstruir 8080.** `frontend/vercel.json` no entra en la salida del build
  (los assets se copian solo desde `public/`) ni en la imagen, así que el contenido servido por 8080
  es idéntico; su humo es **solo de regresión** y se declara que 8080 no refleja el entorno de Vercel
  (H-24). Si en el futuro se toca `src/` o `public/`, la regla de `AGENTS.md` §8.6 vuelve a aplicar sin
  excepción.
- **La documentación de cierre va al final.** `stack.md`, `AGENTS.md`, `MEMORY.md` y `roadmap.md` se
  actualizan al cerrar, no en esta fase.
- **`deuda-tecnica.md` se actualiza al cerrar:** DT-02 queda absorbida por AC-9; DT-03 se cierra solo
  en su parte local (la nube no publica PostgreSQL) y se documenta; **R-03 se activa en el demo**
  (`/metrics` público, sin borde) y se registra como deuda de producción; **DT-01 queda mitigado** por
  `LIMITE_TASA_CONFIAR_PROXY=false` (no se confía en `X-Real-IP` sin borde) y se anota como cerrado en
  el demo con esa condición; DT-07, DT-08 y DT-09 siguen abiertas (H-23).

## 9. Riesgos, supuestos y limitaciones

### 9.1 Riesgos del entorno gratuito

| Riesgo | Probabilidad | Impacto | Mitigación |
|---|---|---|---|
| **El backend se duerme a los 15 min de inactividad** y la primera petición tarda ~1 min | Alta | Medio | Calentamiento obligatorio antes de la demostración (§6.4); sonda `/health`; medir y declarar la duración del arranque en frío |
| **0,1 CPU y 512 MB por instancia**: una consulta pesada o dos recorridos simultáneos se degradan | Media | Medio | Recorrido de una sesión por rol; evitar exportaciones y listados masivos durante la demo; declararlo en la evidencia |
| **750 h/mes de servicio**: una instancia encendida todo el mes consume casi el cupo completo | Media | Bajo | Un solo servicio; apagarlo fuera de la ventana de demostración si hiciera falta; el sueño por inactividad ayuda |
| **Un solo almacén Redis por espacio de trabajo** (25 MB, 50 conexiones, sin persistencia) | Media | Bajo | El limitador y el bus de eventos comparten la instancia existente, consumida por su **URL interna** (D-17); el estado es efímero por diseño (025/028) y se pierde al reiniciar |
| **Neon: 100 CU-horas/mes, 1 GB, sin respaldos** y suspensión fija a los 5 min | Media | Medio | La semilla se documenta como fuente de recuperación; `pool_pre_ping` (AC-10); no hay datos reales que perder |
| **Neon despierta en ~0,5 s**: `/ready` puede dar 503 durante el despertar | Alta | Bajo | La sonda de la plataforma es `/health` (D-5); la aplicación reintenta en la siguiente petición |
| **Vercel Hobby es para uso personal/no comercial** y con 100 GB | Baja | Medio | Entorno de demostración declarado; sin uso comercial; sin vídeos ni assets pesados |
| **Clerk dev muestra el banner de desarrollo y no es producción** | Alta | Bajo | Aceptado y declarado (DT-09); no se migran identidades |

### 9.2 Riesgos técnicos

| Riesgo | Probabilidad | Impacto | Mitigación |
|---|---|---|---|
| **Dependencia circular de dominios** (backend necesita el de la SPA y la SPA necesita el del backend) | Alta | Alto | D-9: dos pases, el segundo solo de variables; el orden del runbook es normativo |
| **Neon suspende y deja conexiones muertas** | Alta | Alto | `pool_pre_ping` (D-7, AC-10) con evidencia tras ≥ 6 min |
| **El hosting de estáticos no propaga el flujo SSE** (búfer o corte del proxy) | Media | **Alto** | Es **requisito de cierre** (D-18): transporte con token controlado en el paso 3 y prueba completa tras el paso 4 (AC-17); se corrige con regla exacta o cabeceras y **el cierre no avanza con el canal caído**. No se usa la URL directa al backend: rompería el mismo origen (V-03) |
| **La plataforma normaliza la barra final** y el backend responde 307 hacia su propio host | Media | **Alto** | D-18: pares de reglas exactas para las rutas canónicas declaradas, más las que detecte el *preview*; AC-15 verifica ambas formas |
| **`/ready` mal configurado como sonda de plataforma** provoca reinicios por una base dormida | Media | Alto | D-5 y AC-8 lo verifican explícitamente |
| **El origen de la SPA no se agrega a `azp`** y todos los logins devuelven 401 | Alta | Alto | D-6 y D-9; AC-9 prueba default, dominio nuevo y ajeno; el runbook pone el segundo pase como paso obligatorio |
| **Un secreto se cuela por el panel o por un commit manual** | Media | **Alto** | AC-1…AC-5, prueba automatizada (D-10), escaneo y protección de push del repositorio (AC-20) y rotación primero (D-14) |
| **Sin CI, la comprobación de secretos no corre antes de cada push** | Alta | Medio | Limitación declarada; el escaneo del repositorio es la red de seguridad; la prueba es parte del cierre y del hábito local |
| **La suite no refleja el entorno real** (SQLite en memoria contra PostgreSQL con Neon y TLS) | Media | Medio | Evidencia manual del demo (AC-16, AC-10) y gated de PostgreSQL en el cierre (AC-21) |
| **Un `5433` atado a `127.0.0.1` rompe los gated si el resolvedor elige IPv6** | Baja | Bajo | AC-21 documenta `127.0.0.1:5433`, mismo patrón ya usado con Redis |
| **Confundir 8080 con Vercel** y creer que un cambio "no se desplegó" | Media | Bajo | Regla explícita en §8 y AC-22: 8080 es una imagen local congelada y no refleja la nube |
| **La superficie operativa queda pública** (`/metrics`, `/docs`, `/openapi.json`): en la nube no hay borde nginx que devuelva 404 | Alta | Medio | Declarado en D-13 y en esta tabla; `/metrics` no lleva PII por diseño (024) y la demo no contiene datos reales; se registra como deuda de producción en §10 |
| **El límite de tasa deja de ser por cliente**: detrás del proxy del proveedor las peticiones comparten contador (y el proveedor puede usar varias IP) | Alta | Medio | Tope de demo en **600/min** con `confiar_proxy=false` (D-16); el mecanismo se acredita en aislamiento y el comportamiento del demo se registra como observado; si apareciera un 429, se espera la ventana y se documenta |
| **La clave publicable de la identidad se confunde con un secreto** y se intenta retirar | Baja | Bajo | D-12 y §7.4: es pública por diseño y se requiere en build time; se documenta su naturaleza |

### 9.3 Supuestos

- La base de Neon sigue disponible, con la semilla intacta y sin cambios de esquema durante la
  feature.
- Los planes gratuitos de los tres proveedores se mantienen disponibles sin tarjeta hasta el
  11/Dic/2026.
- **No hace falta registrar el dominio de la SPA en Clerk**: el control es la allowlist `azp` del
  backend (D-6). Si el login fallara por un 401 de `azp`, se corrige la variable, no la instancia
  (H-17).
- El host del backend se conoce recién al crear el servicio y el de la SPA al crear el proyecto; los
  placeholders de esta spec se sustituyen en la evidencia.
- La imagen del backend construye en el proveedor sin cambios en el sistema base.
- El evaluador accede desde un navegador moderno con red; no se garantiza compatibilidad con
  navegadores antiguos (fuera de alcance).

## 10. Dependencias y criterios de cierre

**Depende de:** 006 (identidad y validación del token), 024 (`/health`, `/ready`, CORS y API por mismo
origen), 025 (limitador con Redis), 028 (SSE y hub) y 016 (campana y contador). **No depende de** la
015 y **no reabre** la 029.

**Criterios de cierre:**

1. Todos los AC marcados con su evidencia en la spec y en `evidencia/README.md`.
2. `pytest` y `ng test` en verde, `ng build` limpio y contrato intacto (**77** matriz, **79** paths).
3. El runbook ejecutado de principio a fin, con los cuatro roles, una mutación real verificada por
   relectura y **el canal SSE en vivo como requisito obligatorio** (pass/fail, sin degradación) por el
   **mismo origen**, con la **prueba completa tras el paso 4** y la barra final verificada en ambas
   formas (D-18, V-03, V-04).
4. Los cuatro bloques de la comprobación de secretos en verde y el caso negativo demostrado, sobre la
   raíz del proyecto y con un `.env` anidado.
5. `deuda-tecnica.md` actualizada (DT-02 absorbida; DT-03 cerrada en su parte local; **R-03 activada**
   en el demo y la exposición de `/metrics` registrada como deuda de producción; **DT-01 mitigada** por
   `confiar_proxy=false`; DT-07, DT-08 y DT-09 abiertas), `stack.md` con la sección de entorno de
   demostración, `AGENTS.md` §3/§5 con lo que cambió, `MEMORY.md` al día y la fila de la 030 en
   `roadmap.md`.
6. Declaración explícita de que 8080 no refleja Vercel y de que la 029 sigue pendiente de su
   validación.

## 11. Preguntas abiertas

**Ninguna.** Las dos decisiones que quedaban pendientes están resueltas y documentadas:

1. **Limitador del demo:** encendido, **600 peticiones por minuto**, ventana de 60 s y
   `LIMITE_TASA_CONFIAR_PROXY=false`; no se lee `X-Forwarded-For` ni se cambia el código del
   limitador (D-16). El valor se declara en el runbook (§7.1.1); el mecanismo se verifica de forma
   determinista en aislamiento (AC-12).
2. **SSE en vivo:** es **requisito de cierre** del entorno de demostración, por el **mismo origen** y
   sin degradación (D-18, AC-17). El transporte se comprueba temprano con un token controlado y la
   prueba completa se hace **inmediatamente después del paso 4**; si el hosting no propaga el flujo, se
   corrige la regla exacta o las cabeceras antes de cerrar (sin URL directa).

El resto de las decisiones (D-1…D-15, D-17) ya estaban acordadas con el usuario y no requieren
confirmación adicional. La spec está completa para su aprobación y para generar `plan.md`.
