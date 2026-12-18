from typing import List

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api import dependencies
from app.core.capacidades import CapacidadesAccion
from app.schemas.ticket_schema import (
    AccionesPendientesRespuesta,
    CatalogosTicketRespuesta,
    HistorialTransicionRespuesta,
    TicketActualizarEstado,
    TicketCrear,
    TicketDetalleRespuesta,
    TicketEditar,
    TicketMotivo,
    TicketRespuesta,
    TicketRetiro,
)
from app.services import ticket_service
from app.services import global_service
from app.services.auth_service import IdentidadAutenticada

router = APIRouter(prefix="/tickets", tags=["Tickets y Solicitudes"])


@router.get(
    "/catalogos",
    response_model=CatalogosTicketRespuesta,
    status_code=status.HTTP_200_OK,
    summary="Consultar los catalogos del formulario de alta de ticket",
    description=(
        "Devuelve **las cuatro listas en una sola peticion**: prioridades, estados, "
        "productos y solicitantes. Se agrupan aqui, y no en cuatro endpoints, para "
        "que el modal abra con una request en vez de cuatro.\n\n"
        "Feature 008: el catalogo es institucional. `productos` lista solo los "
        "productos de la institucion del usuario y su `stock_total` agrega "
        "unicamente las existencias de las sedes de esa institucion "
        "(ningun stock de otra institucion influye); cada producto lleva su "
        "`institucion_id`. Un producto sin existencias aparece con `stock_total` "
        "en 0 y su marca `es_critico`, calculada con la misma regla por sede que "
        "`GET /inventario/existencias`: critico si alguna sede esta en o bajo el "
        "minimo (Feature 011, D-2/D-6).\n\n"
        "`solicitantes` se acota por rol (Feature 007, enmienda 03/Dic/2026 "
        "D-28/AC-48): el Solicitante recibe a **todos los usuarios de su "
        "departamento**, cualquiera sea su rol, no solo su identidad; "
        "Administrador y Bodeguero conservan el catalogo institucional, que sigue "
        "siendo consulta y no pedido. Un Solicitante sin departamento resoluble "
        "recibe **403** de la enmienda D-31, nunca `solicitantes: []`. Feature 017 "
        "(D-9/AC-15): es una lectura de negocio, por lo que el Superadmin recibe "
        "**403** sin datos; su superficie es `/control/*`.\n\n"
        "El orden es determinista: prioridades y estados por su id (que es el "
        "orden del flujo), productos por nombre, solicitantes por apellido."
    ),
    responses=dependencies.respuestas_de_autorizacion(),
    dependencies=[
        Depends(dependencies.requiere_capacidad("GET", "/api/v1/tickets/catalogos"))
    ],
)
def obtener_catalogos(
    identidad: IdentidadAutenticada = Depends(
        dependencies.requiere_operacion("GET", "/api/v1/tickets/catalogos")
    ),
    db: Session = Depends(dependencies.get_db_negocio),
):
    return ticket_service.obtener_catalogos(db, identidad)


@router.get(
    "/acciones-pendientes",
    response_model=AccionesPendientesRespuesta,
    status_code=status.HTTP_200_OK,
    summary="Contar los tickets que requieren una accion del usuario",
    description=(
        "Devuelve `{total}`: el numero de **tickets** con `accion_pendiente` en "
        "`aprobar`, `retirar` o `confirmar_entrega` para la identidad "
        "autenticada (enmienda AC-27). No cuenta `esperar_stock` (estado "
        "neutro) ni notificaciones, y no expone ids, asuntos ni avisos no "
        "leidos.\n\n"
        "La semantica es la de la matriz de accion del pedido: el "
        "**Administrador** cuenta los `EnRevision` de su institucion con la "
        "capacidad `kanban`; el **Bodeguero**, los `EnCurso` con "
        "`stock_disponible` de su sede y su institucion con `kanban`; el "
        "**Solicitante dueño**, los `Cerrado` sin confirmar con la capacidad "
        "`tickets`. El prefiltro de lectura es el de `GET /tickets/` "
        "(institucion, sede del Bodeguero y departamento del Solicitante), pero "
        "la accion es personal. Desde la enmienda 03/Dic/2026 "
        "(D-29/AC-41/AC-49) ese prefiltro no amplia el conteo: los pedidos de "
        "colegas del mismo departamento y los de otra sede no suman al "
        "Solicitante ni al Bodeguero; sus badges siguen siendo los `Cerrado` sin "
        "confirmar del dueño y los `EnCurso` de su sede. "
        "Un Solicitante sin departamento resoluble recibe **403** (D-31), no "
        "`{total: 0}`; un Bodeguero sin sede con institucion resoluble recibe "
        "`{total: 0}` (AC-41).\n\n"
        "La ruta es **estatica** y se declara antes de `/{ticket_id}`; no tiene "
        "query ni cuerpo, por lo que no produce **404** ni **422**. Sin sesion "
        "responde **401**; el **Superadmin** recibe **403** por matriz y la "
        "capacidad `tickets` apagada responde **403**. Con `kanban` apagada el "
        "endpoint sigue en **200** y solo desaparecen las acciones de "
        "Administrador y Bodeguero. La consulta se resuelve en lote, sin N+1."
    ),
    responses=dependencies.respuestas_de_autorizacion(),
    dependencies=[
        Depends(
            dependencies.requiere_capacidad(
                "GET", "/api/v1/tickets/acciones-pendientes"
            )
        )
    ],
)
def contar_acciones_pendientes(
    identidad: IdentidadAutenticada = Depends(
        dependencies.requiere_operacion(
            "GET", "/api/v1/tickets/acciones-pendientes"
        )
    ),
    db: Session = Depends(dependencies.get_db_negocio),
    capacidades: CapacidadesAccion = Depends(
        dependencies.get_capacidades_accion
    ),
):
    return AccionesPendientesRespuesta(
        total=ticket_service.contar_acciones_pendientes(
            db, identidad, capacidades
        )
    )


@router.get(
    "/",
    response_model=List[TicketRespuesta],
    status_code=status.HTTP_200_OK,
    summary="Listar tickets",
    description=(
        "Devuelve los tickets con sus detalles. `estado_id` acota el resultado a "
        "un estado. El orden es determinista: `fecha_creacion` descendente y, en "
        "empate, `ticket_id` descendente.\n\n"
        "El alcance depende del rol (Feature 007; enmienda 03/Dic/2026, "
        "D-21/D-26/AC-35/AC-44): el **Bodeguero** recibe solo los tickets de su "
        "institucion cuyo `sede_id` coincide con `usuario.sede_id`; no ve otras "
        "sedes ni los de `sede_id` nulo y, sin sede, recibe **200 `[]`** sin "
        "fallback. El **Administrador** conserva todos los tickets de su "
        "institucion, incluidas todas las sedes y los `sede_id` nulos; el "
        "**Solicitante** recibe los tickets cuyo autor pertenece **actualmente** a "
        "su departamento -los suyos y los de sus colegas, de cualquier rol-, no "
        "los de otros departamentos ni de otra institucion. Una institucion no "
        "resoluble responde **403**; un Solicitante sin departamento resoluble "
        "recibe **403** de D-31, nunca `[]`. `estado_id` y el orden no amplian "
        "ese conjunto; la sede y el departamento salen de la identidad, no de un "
        "parametro. "
        "Feature 017 (D-9/AC-15): el **Superadmin no tiene esta lectura** y "
        "recibe **403** sin datos."
    ),
    responses=dependencies.respuestas_de_autorizacion(),
    dependencies=[
        Depends(dependencies.requiere_capacidad("GET", "/api/v1/tickets/"))
    ],
)
def listar_tickets(
    estado_id: int = None,
    identidad: IdentidadAutenticada = Depends(
        dependencies.requiere_operacion("GET", "/api/v1/tickets/")
    ),
    db: Session = Depends(dependencies.get_db_negocio),
    capacidades: CapacidadesAccion = Depends(
        dependencies.get_capacidades_accion
    ),
):
    return global_service.agregar_lista_global(
        db,
        identidad,
        lambda sesion: ticket_service.listar_tickets(
            sesion, estado_id, identidad, capacidades
        ),
    )


@router.post(
    "/",
    response_model=TicketRespuesta,
    status_code=status.HTTP_201_CREATED,
    summary="Crear ticket con sus detalles",
    description=(
        "Crea el ticket y sus lineas de detalle **en una sola transaccion**: si "
        "alguna falla, no queda ticket sin detalle. La escritura no valida stock "
        "ni descuenta inventario (es la peticion, no la entrega).\n\n"
        "El `201` devuelve el **read model de proceso** ya poblado "
        "(`etiqueta_proceso`, `explicacion_proceso`, `stock_disponible`, "
        "`entrega_confirmada` y los dos gestores), igual que el listado y el "
        "detalle: el tablero inserta esta respuesta sin reconsultar.\n\n"
        "Un `prioridad_id`, `estado_id` o `producto_id` que no exista devuelve "
        "**404** nombrando la referencia, no 500. Los errores de forma del payload "
        "(asunto de menos de 3 caracteres, `detalles` vacio, cantidad no positiva) "
        "devuelven **422**.\n\n"
        "Estado inicial (enmienda 26/Nov/2026, D-27/AC-51): todo ticket nuevo "
        "nace en `EnRevision`. `estado_id` es obligatorio y debe ser el id de "
        "ese estado (resuelto por nombre canonico); cualquier otro id existente "
        "—o un catalogo sin `EnRevision`— devuelve **409** sin escribir nada. "
        "No se admite nacer en `Cerrado`: ese estado solo se alcanza por el "
        "retiro transaccional.\n\n"
        "Atribucion (enmienda 22/Oct/2026 de 003/007/008): la autoria es **siempre "
        "la identidad autenticada**. `usuario_id` es opcional e ignorado: enviarlo "
        "(propio, ajeno o inexistente) no produce 404 ni 422 ni cambia el autor.\n\n"
        "Actores (enmienda 26/Nov/2026, D-11/D-12): **solo el Solicitante** crea "
        "pedidos de insumo. Administrador, Bodeguero y Superadmin reciben **403** "
        "por matriz, con un cuerpo JSON parseable válido o inválido, y ningún "
        "rechazo deja filas. El Bodeguero abastece, el Administrador administra y "
        "el Superadmin opera `/control/*`: un ticket de esos roles no representa "
        "la demanda de un Solicitante ni nace con dueño que pueda confirmar la "
        "entrega.\n\n"
        "Feature 008 (AC-11): el ticket y sus detalles se anclan a la institucion "
        "de la identidad de sesion y **todos** los productos del detalle deben ser "
        "de esa misma institucion. Un producto ajeno devuelve **404** (ocultacion, "
        "igual que un id inexistente) y no deja ticket ni detalle parciales. Si el "
        "departamento de la identidad no tiene sede, el alta responde **409** sin "
        "escribir nada."
    ),
    responses={
        **dependencies.respuestas_de_autorizacion(),
        **dependencies.respuesta_recurso_oculto(),
    },
    dependencies=[
        Depends(dependencies.requiere_capacidad("POST", "/api/v1/tickets/"))
    ],
)
def crear_ticket(
    datos: TicketCrear,
    identidad: IdentidadAutenticada = Depends(
        dependencies.requiere_operacion("POST", "/api/v1/tickets/")
    ),
    db: Session = Depends(dependencies.get_db_negocio),
    capacidades: CapacidadesAccion = Depends(
        dependencies.get_capacidades_accion
    ),
):
    return ticket_service.crear_ticket(db, datos, identidad, capacidades)


@router.post(
    "/{ticket_id}/retiro",
    response_model=TicketRespuesta,
    status_code=status.HTTP_200_OK,
    summary="Registrar el retiro de un ticket y rebajar su inventario",
    description=(
        "Registra el retiro de un ticket que esta en el estado `EnCurso` y lo "
        "lleva a `Cerrado`, **rebajando el stock de la sede del pedido, fijando "
        "las cantidades entregadas y registrando una salida de auditoria por "
        "detalle en una sola transaccion** (enmienda 26/Nov/2026, D-29). La "
        "entrega es completa: cada detalle entrega su `cantidad_solicitada`.\n\n"
        "Actores: **solo el Bodeguero** de la sede del pedido (D-30/AC-55). El "
        "Administrador, el Solicitante y el Superadmin reciben **403** por "
        "matriz; un Bodeguero sin sede asignada, **409**. El ticket inexistente, "
        "el de otra sede y un `usuario_id` inexistente devuelven **404** "
        "identico, sin revelar existencia (D-30/AC-56).\n\n"
        "El estado no elegible (ya retirado), el catalogo sin los nombres "
        "requeridos, un ticket sin detalles, un detalle sin producto resoluble, "
        "el stock ausente, el stock insuficiente y una referencia cruzada de "
        "institucion (producto o stock de otra institucion que la del ticket, "
        "Feature 008) devuelven **409** sin escribir nada. Un payload invalido o "
        "un `usuario_id` ausente/no entero devuelven **422**. La observacion de "
        "cada `SALIDA` es `Salida por retiro del ticket #{ticket_id}; "
        "detalle_id={detalle_ticket_id}; producto_id={producto_id}`."
    ),
    responses={
        **dependencies.respuestas_de_autorizacion(),
        **dependencies.respuesta_recurso_oculto(),
        **dependencies.respuesta_conflicto(),
    },
    dependencies=[
        Depends(
            dependencies.requiere_capacidad(
                "POST", "/api/v1/tickets/{ticket_id}/retiro"
            )
        )
    ],
)
def registrar_retiro_ticket(
    ticket_id: int,
    datos: TicketRetiro,
    identidad: IdentidadAutenticada = Depends(
        dependencies.requiere_operacion(
            "POST", "/api/v1/tickets/{ticket_id}/retiro"
        )
    ),
    db: Session = Depends(dependencies.get_db_negocio),
):
    return ticket_service.registrar_retiro_ticket(db, ticket_id, datos, identidad)


@router.post(
    "/{ticket_id}/aprobacion",
    response_model=TicketRespuesta,
    status_code=status.HTTP_200_OK,
    summary="Aprobar un pedido y dejarlo en EnCurso",
    description=(
        "Aprueba el pedido y lo deja **siempre** en `EnCurso`, con stock o sin "
        "el (Feature 013, ampliacion 25/Nov/2026, spec D-15/D-17): la aprobacion "
        "es una operacion semantica propia del Administrador Institucional y "
        "**no** evalua stock, no reserva, no incluye el pedido en ninguna "
        "simulacion y no toca `fecha_cierre`, el inventario ni Compras. El stock "
        "solo decide la etiqueta de proceso posterior (`En confirmación de stock "
        "local` o `Por comprar`); el retiro sigue siendo la "
        "validacion real y el unico camino a `Cerrado`.\n\n"
        "Origen: solo `EnRevision` (enmienda 26/Nov/2026, D-28/AC-52). "
        "Cualquier otro estado —`EnCurso`, `Cerrado`, "
        "`Anulado` o uno fuera del catalogo— responde **409** sin escribir, "
        "igual que un catalogo sin `EnCurso` (fail-closed).\n\n"
        "Registra **exactamente una** fila de historial con el origen real, "
        "destino `EnCurso`, el actor de la sesion, el motivo literal "
        "`Aprobación del pedido` y `orden_compra_id` nulo, en la misma "
        "transaccion que el cambio de estado (si la fila falla, el pedido "
        "conserva su estado).\n\n"
        "Actores: solo el Administrador Institucional (matriz y capacidad "
        "`kanban`). El Bodeguero, el Solicitante y el Superadmin reciben **403**; "
        "sin sesion, **401**. La precedencia es 401 -> 403 -> 404 -> 409. Un "
        "pedido inexistente o de otra institucion responde **404** identico "
        "(ocultamiento). No hay payload obligatorio ni 422 por cuerpo."
    ),
    responses={
        **dependencies.respuestas_de_autorizacion(),
        **dependencies.respuesta_recurso_oculto(),
        **dependencies.respuesta_conflicto(),
    },
    dependencies=[
        Depends(
            dependencies.requiere_capacidad(
                "POST", "/api/v1/tickets/{ticket_id}/aprobacion"
            )
        )
    ],
)
def aprobar_ticket(
    ticket_id: int,
    identidad: IdentidadAutenticada = Depends(
        dependencies.requiere_operacion(
            "POST", "/api/v1/tickets/{ticket_id}/aprobacion"
        )
    ),
    db: Session = Depends(dependencies.get_db_negocio),
    capacidades: CapacidadesAccion = Depends(
        dependencies.get_capacidades_accion
    ),
):
    return ticket_service.aprobar_ticket(
        db, ticket_id, identidad, capacidades
    )


@router.post(
    "/{ticket_id}/confirmacion-entrega",
    response_model=TicketRespuesta,
    status_code=status.HTTP_200_OK,
    summary="Confirmar la entrega de un pedido retirado",
    description=(
        "Registra que el **Solicitante dueño** recibio los insumos de un pedido "
        "ya retirado (Feature 013, ampliacion 25/Nov/2026, spec §9.9, "
        "D-25/D-26). Es un **evento** del ciclo de vida, no una transicion de "
        "estado: el pedido sigue en `Cerrado` y no se reabre.\n\n"
        "Escribe **exactamente una** fila de historial con origen y destino "
        "`Cerrado`, el actor de la sesion, `fecha_transicion` del servidor, el "
        "motivo literal `Entrega confirmada por el solicitante` y "
        "`orden_compra_id` nulo; la etiqueta de proceso pasa a «Entregado». "
        "**No** toca `fecha_cierre`, el stock, los movimientos ni Compras, y no "
        "crea columnas ni tablas (reutiliza el precedente `EnCurso -> EnCurso` "
        "de la 021).\n\n"
        "Actores: solo el Solicitante de la matriz, y ademas debe ser el dueño "
        "del pedido. El Administrador, el Bodeguero y el Superadmin reciben "
        "**403** por matriz; sin sesion, **401**. La precedencia es "
        "401 -> 403 -> 404 -> 409. Un pedido inexistente o de otro Solicitante "
        "responde **404** identico (ocultamiento), uno que no esta `Cerrado` "
        "responde **409** sin escribir y una segunda confirmacion responde "
        "**409** sin duplicar la fila. Un pedido creado por un Administrador o "
        "un Bodeguero no tiene dueño `Solicitante`: permanece «Retirado». No "
        "hay payload obligatorio ni 422 por cuerpo."
    ),
    responses={
        **dependencies.respuestas_de_autorizacion(),
        **dependencies.respuesta_recurso_oculto(),
        **dependencies.respuesta_conflicto(),
    },
    dependencies=[
        Depends(
            dependencies.requiere_capacidad(
                "POST", "/api/v1/tickets/{ticket_id}/confirmacion-entrega"
            )
        )
    ],
)
def confirmar_entrega_ticket(
    ticket_id: int,
    identidad: IdentidadAutenticada = Depends(
        dependencies.requiere_operacion(
            "POST", "/api/v1/tickets/{ticket_id}/confirmacion-entrega"
        )
    ),
    db: Session = Depends(dependencies.get_db_negocio),
    capacidades: CapacidadesAccion = Depends(
        dependencies.get_capacidades_accion
    ),
):
    return ticket_service.confirmar_entrega_ticket(
        db, ticket_id, identidad, capacidades
    )


@router.patch(
    "/{ticket_id}/estado",
    response_model=TicketRespuesta,
    status_code=status.HTTP_200_OK,
    summary="Actualizar el estado de un ticket",
    description=(
        "**Contrato de legado** (Feature 013, ampliacion 25/Nov/2026): cambia "
        "el estado del ticket dentro del flujo lineal del catálogo y solo se "
        "concede al **Administrador Institucional**; los demás roles reciben "
        "**403** por matriz. La interfaz ya no lo invoca: las acciones "
        "semanticas del detalle son Aprobar, Rechazar, Anular, Editar, "
        "Despachar y Confirmar entrega. El destino es **siempre el "
        "solicitado**: solo se acepta **avanzar o retroceder un paso** entre "
        "estados contiguos (el orden del catálogo es el orden del flujo). "
        "Saltar estados o pedir el estado que el ticket ya tiene se rechazan "
        "con **409** y no modifican el ticket.\n\n"
        "`Cerrado` y `Anulado` son los dos estados terminales, resueltos por "
        "su **nombre canónico** y nunca por su posición en el catálogo "
        "(Feature 013, enmienda D-4/AC-26): una petición cuyo origen sea "
        "`Anulado` responde **409** con un detalle que dirige a la operación "
        "de anulación o rechazo correspondiente, y una cuyo origen sea "
        "`Cerrado` responde **409** con un detalle que declara que el cierre "
        "es definitivo; ninguna petición puede llevar el ticket **a** "
        "`Anulado` ni **a** `Cerrado`, con el mismo detalle dirigido. Todo "
        "ello **en cualquier catálogo**, sin modificar el ticket.\n\n"
        "Un ticket inexistente devuelve **404**; en ese orden, también **404** "
        "si el estado pedido no existe en el catálogo. Un ticket de otra "
        "institucion (rol limitado) tambien devuelve **404** sin modificar nada "
        "(Feature 007).\n\n"
        "El paso de `EnCurso` a `Cerrado` está **reservado al retiro** "
        "(Feature 005): cualquier petición cuyo destino sea el `Cerrado` "
        "canónico —ambos por nombre, con menor `estado_id` ante "
        "duplicados— responde **409** sin modificar estado ni fecha, con el "
        "detalle exacto `El cierre requiere retiro; use POST "
        "/api/v1/tickets/{ticket_id}/retiro`.\n\n"
        "`fecha_cierre` ya no se sella en esta operación: los dos caminos "
        "vigentes de sellado del cierre son el alta directa (004 AC-17) y el "
        "retiro transaccional, y ninguno de los dos la sobrescribe."
    ),
    responses={
        **dependencies.respuestas_de_autorizacion(),
        **dependencies.respuesta_recurso_oculto(),
        **dependencies.respuesta_conflicto(),
    },
    dependencies=[
        Depends(
            dependencies.requiere_capacidad("PATCH", "/api/v1/tickets/{ticket_id}/estado")
        )
    ],
)
def actualizar_estado_ticket(
    ticket_id: int,
    datos: TicketActualizarEstado,
    identidad: IdentidadAutenticada = Depends(
        dependencies.requiere_operacion(
            "PATCH", "/api/v1/tickets/{ticket_id}/estado"
        )
    ),
    db: Session = Depends(dependencies.get_db_negocio),
):
    return ticket_service.actualizar_estado_ticket(
        db, ticket_id, datos.estado_id, identidad
    )


@router.post(
    "/{ticket_id}/anulacion",
    response_model=TicketRespuesta,
    status_code=status.HTTP_200_OK,
    summary="Anular un ticket con motivo",
    description=(
        "Anula un ticket con motivo y lo lleva al estado terminal `Anulado`, "
        "**con su fila de historial y el motivo literal en la misma "
        "transaccion** (Feature 013, spec D-1/D-3/D-6; enmienda 26/Nov/2026, "
        "D-32/D-33/D-34). Desde `EnRevision` no se escribe stock ni movimiento "
        "de inventario: la anulacion no es un cierre por retiro y "
        "`fecha_cierre` queda nula.\n\n"
        "Enmienda 26/Nov/2026 (D-32): el **Administrador** puede anular un "
        "retiro `Cerrado` **sin confirmar**; la operacion **devuelve el "
        "stock** con una `ENTRADA` por detalle entregado, resetea las "
        "cantidades entregadas, deja `fecha_cierre` nula y registra "
        "`Cerrado -> Anulado` en la misma transaccion. Si el Solicitante ya "
        "confirmo la entrega, responde **409** sin borrar ni reescribir la "
        "fila canonica de confirmacion (D-34/AC-61); un ticket `Cerrado` sin "
        "sede tambien responde **409** (D-40.2).\n\n"
        "Actores: el dueño Solicitante y el Administrador de la institucion "
        "(matriz AC-17). La anulacion del retiro es **solo administrativa**: el "
        "Solicitante dueño recibe **409** aunque la matriz le conceda la ruta "
        "(D-33). El orden de respuesta es estricto (AC-7): **404** si el ticket "
        "no existe o esta fuera del alcance del rol (indistinguibles, "
        "ocultamiento D-8); **409** de estado (`EnCurso`, `Anulado`, o "
        "`Cerrado` por `/rechazo`), de rol, de confirmacion previa o de sede "
        "ausente; por ultimo **422** si el motivo falta, esta vacio o excede "
        "los 500 caracteres (lo valida el servicio). Ningun rechazo deja "
        "escritura parcial.\n\n"
        "Superadmin no opera tickets: **403** en toda escritura (AC-17)."
    ),
    responses={
        **dependencies.respuestas_de_autorizacion(),
        **dependencies.respuesta_recurso_oculto(),
        **dependencies.respuesta_conflicto(),
    },
    dependencies=[
        Depends(
            dependencies.requiere_capacidad(
                "POST", "/api/v1/tickets/{ticket_id}/anulacion"
            )
        )
    ],
)
def anular_ticket(
    ticket_id: int,
    datos: TicketMotivo,
    identidad: IdentidadAutenticada = Depends(
        dependencies.requiere_operacion(
            "POST", "/api/v1/tickets/{ticket_id}/anulacion"
        )
    ),
    db: Session = Depends(dependencies.get_db_negocio),
):
    return ticket_service.anular_ticket(db, ticket_id, datos.motivo, identidad)


@router.post(
    "/{ticket_id}/rechazo",
    response_model=TicketRespuesta,
    status_code=status.HTTP_200_OK,
    summary="Rechazar un ticket con motivo",
    description=(
        "Rechaza un ticket en `EnRevision` llevandolo al mismo "
        "estado terminal `Anulado` que la anulacion (Feature 013, spec "
        "D-1/D-3/D-6): lo que distingue un rechazo de una anulacion es el "
        "actor y el motivo registrados en el historial, no una fila de "
        "catalogo aparte. Mismo contrato, codigos, payload y orden "
        "404 -> 409 -> 422 (AC-7) que `POST .../anulacion`.\n\n"
        "Actores: el Bodeguero y el Administrador de la institucion (matriz "
        "AC-17). Desde la enmienda 03/Dic/2026 (D-22/AC-38), el **Bodeguero** "
        "solo rechaza un ticket de **su sede**: uno de otra sede, con `sede_id` "
        "nulo o inexistente responde **404** identico y sin mutar -estado, "
        "`fecha_cierre`, historial, notificaciones ni stock-, cualquiera sea su "
        "estado y antes de validar el motivo; un Bodeguero sin sede tambien "
        "recibe **404** sin mutar. El **Administrador** conserva su institucion. "
        "Superadmin no opera tickets: **403** en toda escritura."
    ),
    responses={
        **dependencies.respuestas_de_autorizacion(),
        **dependencies.respuesta_recurso_oculto(),
        **dependencies.respuesta_conflicto(),
    },
    dependencies=[
        Depends(
            dependencies.requiere_capacidad(
                "POST", "/api/v1/tickets/{ticket_id}/rechazo"
            )
        )
    ],
)
def rechazar_ticket(
    ticket_id: int,
    datos: TicketMotivo,
    identidad: IdentidadAutenticada = Depends(
        dependencies.requiere_operacion(
            "POST", "/api/v1/tickets/{ticket_id}/rechazo"
        )
    ),
    db: Session = Depends(dependencies.get_db_negocio),
):
    return ticket_service.rechazar_ticket(db, ticket_id, datos.motivo, identidad)


@router.put(
    "/{ticket_id}",
    response_model=TicketRespuesta,
    status_code=status.HTTP_200_OK,
    summary="Editar un ticket en estado EnRevision",
    description=(
        "Edita asunto, descripcion, prioridad y el **conjunto completo** de "
        "items detallados de un ticket en `EnRevision` (Feature 013, spec D-9; "
        "enmienda 26/Nov/2026, D-28/AC-53). "
        "El payload es equivalente al del alta, menos la autoria: no lleva "
        "`usuario_id` (el solicitante no cambia) ni `estado_id`. El conjunto "
        "de detalles reemplaza al previo por completo y cabecera + detalles se "
        "escriben en **una sola transaccion** (sin items parciales). Estado, "
        "solicitante, sede e institucion quedan intactos; editar no registra "
        "fila de historial (no es una mutacion de estado).\n\n"
        "Actores: el dueño Solicitante y el Administrador de la institucion "
        "(matriz AC-17). El orden de respuesta (AC-15): **404** de ocultamiento "
        "si el ticket no existe o esta fuera del alcance; **409** si el ticket "
        "no esta en `EnRevision`; **404** nombrando la referencia ante una "
        "prioridad o un producto inexistente o ajeno a la institucion; "
        "**422** ante forma invalida (asunto, cantidad no positiva o detalles "
        "vacios). La validacion total del payload precede a la primera "
        "escritura. Superadmin y Bodeguero no editan: **403**."
    ),
    responses={
        **dependencies.respuestas_de_autorizacion(),
        **dependencies.respuesta_recurso_oculto(),
        **dependencies.respuesta_conflicto(),
    },
    dependencies=[
        Depends(dependencies.requiere_capacidad("PUT", "/api/v1/tickets/{ticket_id}"))
    ],
)
def editar_ticket(
    ticket_id: int,
    datos: TicketEditar,
    identidad: IdentidadAutenticada = Depends(
        dependencies.requiere_operacion("PUT", "/api/v1/tickets/{ticket_id}")
    ),
    db: Session = Depends(dependencies.get_db_negocio),
):
    return ticket_service.editar_ticket(db, ticket_id, datos, identidad)


@router.get(
    "/{ticket_id}",
    response_model=TicketDetalleRespuesta,
    status_code=status.HTTP_200_OK,
    summary="Consultar el detalle completo de un ticket",
    description=(
        "Devuelve la cabecera del ticket (asunto, prioridad, solicitante con "
        "su departamento, sede instantanea y fechas de creacion y, si existe, "
        "de cierre), sus items con las cantidades solicitadas y entregadas y "
        "los campos resueltos de presentacion (`estado_nombre`, "
        "`prioridad_nombre`, `solicitante_*`, `departamento_nombre`, "
        "`sede_nombre`) —Feature 013, spec §6/D-13—. La vista de detalle "
        "sustituye el \"fuera de alcance\" de la 004: es la superficie desde "
        "la que se operan todas las acciones del ciclo de vida.\n\n"
        "Legible por el **Bodeguero** solo si el ticket es de su sede y su "
        "institucion; uno de otra sede, con `sede_id` nulo o de otra institucion "
        "responde **404** identico al inexistente. El **Solicitante** lee por el "
        "departamento actual del autor: el ticket de un colega del mismo "
        "departamento se lee con **200**, pero uno de otro departamento, de otra "
        "institucion o inexistente responde **404**; sin departamento resoluble, "
        "**403** de D-31. El **Administrador** conserva su institucion. Feature "
        "017 (D-9/AC-15): el **Superadmin no tiene esta lectura** y recibe "
        "**403** sin datos. Un ticket fuera del alcance responde **404** "
        "identico, sin revelar existencia (AC-18). Solo lectura: no concede "
        "ninguna capacidad de escritura; las escrituras del Solicitante siguen "
        "siendo **solo del dueño** y el ticket de un colega responde **404** sin "
        "mutar (D-27/AC-47)."
    ),
    responses={
        **dependencies.respuestas_de_autorizacion(),
        **dependencies.respuesta_recurso_oculto(),
    },
    dependencies=[
        Depends(
            dependencies.requiere_capacidad("GET", "/api/v1/tickets/{ticket_id}")
        )
    ],
)
def obtener_ticket_detalle(
    ticket_id: int,
    identidad: IdentidadAutenticada = Depends(
        dependencies.requiere_operacion("GET", "/api/v1/tickets/{ticket_id}")
    ),
    db: Session = Depends(dependencies.get_db_negocio),
    capacidades: CapacidadesAccion = Depends(
        dependencies.get_capacidades_accion
    ),
):
    return global_service.leer_global_unico(
        db,
        identidad,
        lambda sesion: ticket_service.obtener_ticket_detalle(
            sesion, ticket_id, identidad, capacidades
        ),
        no_encontrado=ticket_service.DETALLE_TICKET_NO_ENCONTRADO,
    )


@router.get(
    "/{ticket_id}/historial",
    response_model=List[HistorialTransicionRespuesta],
    status_code=status.HTTP_200_OK,
    summary="Consultar el historial de transiciones de un ticket",
    description=(
        "Lista las transiciones del ticket —estado de origen y destino, "
        "actor, marca de tiempo y motivo— en orden determinista: "
        "`fecha_transicion` descendente con desempate por "
        "`historial_transicion_id` descendente (Feature 013, spec §6, "
        "AC-9/AC-10). La lista vacia significa \"sin transiciones registradas"
        "\": un ticket anterior a la 013 no lleva filas inventadas (AC-12). "
        "Bajo esta ruta solo existe `GET`: el historial es inmutable por API, "
        "sus filas se escriben junto con cada mutacion del ciclo de vida.\n\n"
        "Mismo alcance por rol y mismo **404** de ocultamiento que el "
        "detalle (AC-18; enmienda 03/Dic/2026, D-22/D-26/AC-37/AC-46): "
        "**Bodeguero** solo el historial de un ticket de su sede e institucion "
        "-otra sede, `sede_id` nulo o inexistente -> **404**-; **Solicitante** "
        "solo si el autor es de su departamento actual (colega -> **200**; otro "
        "departamento, otra institucion o inexistente -> **404**); "
        "**Administrador**, su institucion. Sin departamento resoluble, **403** "
        "de D-31. Feature 017 (D-9/AC-15): el **Superadmin no tiene esta "
        "lectura** y recibe **403** sin datos."
    ),
    responses={
        **dependencies.respuestas_de_autorizacion(),
        **dependencies.respuesta_recurso_oculto(),
    },
    dependencies=[
        Depends(
            dependencies.requiere_capacidad(
                "GET", "/api/v1/tickets/{ticket_id}/historial"
            )
        )
    ],
)
def obtener_historial_ticket(
    ticket_id: int,
    identidad: IdentidadAutenticada = Depends(
        dependencies.requiere_operacion("GET", "/api/v1/tickets/{ticket_id}/historial")
    ),
    db: Session = Depends(dependencies.get_db_negocio),
):
    return global_service.leer_global_unico(
        db,
        identidad,
        lambda sesion: ticket_service.obtener_historial_ticket(
            sesion, ticket_id, identidad
        ),
        no_encontrado=ticket_service.DETALLE_TICKET_NO_ENCONTRADO,
    )
