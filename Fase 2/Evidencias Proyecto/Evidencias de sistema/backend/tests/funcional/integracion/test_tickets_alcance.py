"""T4 (Feature 007): propiedad, atribucion y ambito institucional en tickets.

Seam bajo prueba: la **interfaz HTTP del `app` real** (`TestClient`). Se siembran
**dos instituciones** (INST01 propia y INST02 ajena) con usuarios y tickets de cada
una y se observa, por rol, que:

  * `GET /tickets/`: el Bodeguero ve solo los de su sede y el Solicitante los de
    su departamento; el Administrador, los de su institucion (D-3, AC-6, AC-8;
    enmienda 03/Dic/2026, AC-35/AC-44).
  * `GET /tickets/catalogos`: `solicitantes` se acota por rol (el Solicitante
    recibe los usuarios de su departamento; Administrador/Bodeguero su
    institucion; Superadmin global), y con la Feature 008 los `productos` y su
    `stock_total` pasan a ser institucionales (D-1, AC-6): el rol limitado solo
    ve (y suma el stock de) su institucion.
  * En una operacion permitida sobre un ticket de otra institucion (PATCH estado,
    despacho) el rol limitado recibe **404**, igual que para un id inexistente, sin
    mutar datos (D-5, AC-6).
  * `POST /tickets/`: **solo el Solicitante** crea y queda atribuido a su
    identidad de sesion; `usuario_id` es opcional y su valor (propio, ajeno o
    inexistente) se ignora sin 422/403/404 (enmienda D-33/D-35 de la 003, AC-21
    de la 007 y AC-11 de la 008). La institucion del ticket y de sus detalles es
    la de sesion. Administrador y Bodeguero reciben 403 por matriz.
  * El despacho del ticket propio sigue siendo una transaccion ACID (Feature 005).

Fuera de alcance de T4: el 403 de rol (e.g. Solicitante en PATCH/despacho) ya lo fija
T2; aqui no se duplica.

Enmienda 03/Dic/2026 (D-19…D-31, AC-35…AC-53): este modulo incorpora la fase
roja del alcance por sede del Bodeguero y por departamento del Solicitante. Los
casos historicos de «solo sus tickets» / «solo su identidad» se ajustaron a la
lectura departamental en E03D-6 (AC-44/AC-48).
"""

from __future__ import annotations

from contextlib import contextmanager

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from app.api import dependencies
from app.main import app
from app.models import (
    Categoria,
    Departamento,
    DetalleTicket,
    EstadoTicket,
    HistorialTransicionTicket,
    Institucion,
    Notificacion,
    StockSede,
    Producto,
    Rol,
    Sede,
    StockSede,
    Ticket,
    Usuario,
)
from app.services.auth_service import IdentidadAutenticada

RUTA_TICKETS = "/api/v1/tickets/"
RUTA_CATALOGOS = "/api/v1/tickets/catalogos"
RUTA_ACCIONES = "/api/v1/tickets/acciones-pendientes"

#: Detalle unico del 404 de ticket (inexistente y oculto por alcance).
DETALLE_TICKET_NO_ENCONTRADO = "Ticket no encontrado"

#: Motivo valido para las anulaciones y rechazos de las pruebas de alcance.
MOTIVO_VALIDO = "Sin stock disponible en la bodega"


# ---------------------------------------------------------------------------
# Sembrado: INST01 (datos_base) + INST02 completa, con tickets de cada una
# ---------------------------------------------------------------------------


@pytest.fixture
def ambito_tickets(motor, datos_base):
    """`datos_base` (INST01) + INST02 con un solicitante ajeno y tickets cruzados.

    INST01 (propia): departamento "Operaciones", solicitante persistido y tres
    tickets suyos (EnRevision, EnCurso).

    INST02 (ajena): institucion, departamento "Bodega Sur", un usuario persistido,
    un producto del catalogo compartido con una sede en cada institucion (para
    demostrar el `stock_total` global de 47) y los tres tickets equivalentes pero
    ajenos. El producto de los tickets conserva una sola fila de inventario para
    no romper la regla de despacho de Feature 005 (exactamente una por producto).
    """
    db = sessionmaker(bind=motor)()
    try:
        # Estados canonicos del flujo (mismo catalogo que usa la 004/005).
        db.query(EstadoTicket).delete()
        db.flush()
        estados: dict[str, int] = {}
        for nombre in ("EnRevision", "EnCurso", "Cerrado", "Anulado"):
            estado = EstadoTicket(nombre=nombre, descripcion=f"Estado {nombre}")
            db.add(estado)
            db.flush()
            estados[nombre] = estado.estado_id

        # Enmienda 03/Dic/2026: rol Solicitante real para los colegas del
        # departamento; el rol persistido no autoriza (la identidad de prueba lo
        # inyecta), pero el catalogo de AC-48 expone usuarios de cualquier rol.
        rol_solicitante = Rol(
            nombre_rol="Solicitante", descripcion="Rol limitado de prueba"
        )
        db.add(rol_solicitante)
        db.flush()

        # Solicitante propio (INST01), persistido para que la atribucion lo acepte.
        solicitante = Usuario(
            nombre="Sofi",
            apellido="Solicitante",
            correo="sofi.solicitante@compustock.cl",
            departamento_id=datos_base["departamento_id"],
            rol_id=datos_base["rol_id"],
        )
        db.add(solicitante)
        db.flush()

        # Feature 011 (T9): el departamento de INST01 y sus tickets necesitan sede;
        # el despacho rebaja `stock_sede` (no el inventario departamental legado).
        sede_propia = Sede(
            nombre="Sede Operaciones", institucion_id=datos_base["institucion_id"]
        )
        db.add(sede_propia)
        db.flush()
        departamento_propio = db.get(Departamento, datos_base["departamento_id"])
        departamento_propio.sede_id = sede_propia.sede_id
        db.add(
            StockSede(
                sede_id=sede_propia.sede_id,
                producto_id=datos_base["producto_id"],
                stock_actual=50,
                institucion_id=datos_base["institucion_id"],
            )
        )
        db.flush()

        # Enmienda 03/Dic/2026 (AC-36/37/38): segunda sede de INST01 para probar
        # el recorte del Bodeguero por sede y no solo por institucion. El saldo
        # permite observar que el retiro de otra sede no muta stock.
        sede_alterna = Sede(
            nombre="Sede Alterna", institucion_id=datos_base["institucion_id"]
        )
        db.add(sede_alterna)
        db.flush()
        db.add(
            StockSede(
                sede_id=sede_alterna.sede_id,
                producto_id=datos_base["producto_id"],
                stock_actual=30,
                institucion_id=datos_base["institucion_id"],
            )
        )
        db.flush()

        # Enmienda 03/Dic/2026 (AC-44): segundo departamento de INST01, con la
        # sede alterna, para distinguir el alcance por departamento del
        # aislamiento institucional.
        departamento_secundario = Departamento(
            nombre_dep="Departamento Secundario",
            descripcion="Segundo departamento de la institucion propia",
            institucion_id=datos_base["institucion_id"],
            sede_id=sede_alterna.sede_id,
        )
        db.add(departamento_secundario)
        db.flush()

        # Colega del departamento propio y usuario de otro departamento: el
        # Solicitante lee los pedidos de su departamento (incluidos colegas y
        # otros roles) y nunca los de otro departamento.
        usuario_colega = Usuario(
            nombre="Colega",
            apellido="Solicitante",
            correo="colega.departamento@compustock.cl",
            departamento_id=datos_base["departamento_id"],
            rol_id=rol_solicitante.rol_id,
        )
        db.add(usuario_colega)
        db.flush()
        usuario_otro_dep = Usuario(
            nombre="Otro",
            apellido="Departamento",
            correo="otro.departamento@compustock.cl",
            departamento_id=departamento_secundario.departamento_id,
            rol_id=rol_solicitante.rol_id,
        )
        db.add(usuario_otro_dep)
        db.flush()

        # Institucion ajena INST02.
        institucion_ajena = Institucion(
            institucion_id="INST02",
            nombre="Instituto Ajeno",
        )
        db.add(institucion_ajena)
        db.flush()

        departamento_ajeno = Departamento(
            nombre_dep="Bodega Sur",
            descripcion="Deposito de la institucion ajena",
            institucion_id=institucion_ajena.institucion_id,
        )
        db.add(departamento_ajeno)
        db.flush()
        sede_ajena = Sede(
            nombre="Sede Bodega Sur", institucion_id=institucion_ajena.institucion_id
        )
        db.add(sede_ajena)
        db.flush()
        departamento_ajeno.sede_id = sede_ajena.sede_id

        usuario_ajeno = Usuario(
            nombre="Beto",
            apellido="Ajeno",
            correo="beto.ajeno.tickets@compustock.cl",
            departamento_id=departamento_ajeno.departamento_id,
            rol_id=datos_base["rol_id"],
        )
        db.add(usuario_ajeno)
        db.flush()

        # Feature 008 (D-1/AC-6): el catalogo es institucional. Para demostrar el
        # aislamiento se crean dos productos **homonimos independientes** (mismo
        # nombre, id distinto), uno por institucion, cada uno con su propia
        # existencia: el `stock_total` del catalogo de una institucion no puede
        # sumar el de la otra.
        categoria_ajena = Categoria(
            nombre_cat="Insumos Ajenos",
            descripcion_cat="Catalogo de la institucion ajena",
            institucion_id=institucion_ajena.institucion_id,
        )
        db.add(categoria_ajena)
        db.flush()

        producto_institucional = Producto(
            nombre="Insumo Compartido",
            descripcion="Homonimo de INST01 (Operaciones)",
            unidad_medida="UNIDAD",
            stock_minimo=0,
            categoria_id=datos_base["categoria_id"],
            institucion_id=datos_base["institucion_id"],
        )
        db.add(producto_institucional)
        db.flush()
        # Feature 011 (M2): el catalogo agrega el saldo por sede, no el inventario
        # departamental legado.
        db.add(
            StockSede(
                sede_id=sede_propia.sede_id,
                producto_id=producto_institucional.producto_id,
                stock_actual=40,
                institucion_id=datos_base["institucion_id"],
            )
        )

        producto_homonimo_ajeno = Producto(
            nombre="Insumo Compartido",
            descripcion="Homonimo de INST02 (Bodega Sur)",
            unidad_medida="UNIDAD",
            stock_minimo=0,
            categoria_id=categoria_ajena.categoria_id,
            institucion_id=institucion_ajena.institucion_id,
        )
        db.add(producto_homonimo_ajeno)
        db.flush()
        db.add(
            StockSede(
                sede_id=sede_ajena.sede_id,
                producto_id=producto_homonimo_ajeno.producto_id,
                stock_actual=7,
                institucion_id=institucion_ajena.institucion_id,
            )
        )
        db.flush()

        def nuevo_ticket(
            usuario_id: int,
            estado_id: int,
            asunto: str,
            producto_id: int,
            institucion_id: str,
            sede_id: int | None = None,
        ) -> int:
            # Feature 008 (T9): token institucional coherente. El detalle referencia
            # un producto de la misma institucion que el ticket, de modo que se
            # satisfacen las claves compuestas (detalle -> ticket y detalle ->
            # producto) y el esquema endurecido a NOT NULL (AC-4).
            # Feature 011 (T9): los tickets de INST01 llevan la instantanea de sede.
            ticket = Ticket(
                usuario_id=usuario_id,
                prioridad_id=datos_base["prioridad_id"],
                estado_id=estado_id,
                asunto=asunto,
                descripcion="Sembrado para pruebas de alcance.",
                institucion_id=institucion_id,
                sede_id=sede_id,
            )
            db.add(ticket)
            db.flush()
            db.add(
                DetalleTicket(
                    ticket_id=ticket.ticket_id,
                    producto_id=producto_id,
                    cantidad_solicitada=1,
                    cantidad_entregada=0,
                    institucion_id=institucion_id,
                )
            )
            return ticket.ticket_id

        ids = {
            **datos_base,
            "inst_propia": "INST01",
            "inst_ajena": "INST02",
            "solicitante_id": solicitante.usuario_id,
            "dep_ajeno_id": departamento_ajeno.departamento_id,
            "usuario_ajeno_id": usuario_ajeno.usuario_id,
            "producto_institucional_id": producto_institucional.producto_id,
            "producto_homonimo_ajeno_id": producto_homonimo_ajeno.producto_id,
            "sede_id": sede_propia.sede_id,
            "sede_alterna_id": sede_alterna.sede_id,
            "departamento_secundario_id": departamento_secundario.departamento_id,
            "rol_solicitante_id": rol_solicitante.rol_id,
            "usuario_colega_id": usuario_colega.usuario_id,
            "usuario_otro_dep_id": usuario_otro_dep.usuario_id,
            "estado_en_revision_id": estados["EnRevision"],
            "estado_en_curso_id": estados["EnCurso"],
            "estado_cerrado_id": estados["Cerrado"],
            "estado_anulado_id": estados["Anulado"],
            "ticket_propio_id": nuevo_ticket(
                solicitante.usuario_id,
                estados["EnRevision"],
                "Propio Revision",
                datos_base["producto_id"],
                datos_base["institucion_id"],
                sede_propia.sede_id,
            ),
            "ticket_ajeno_id": nuevo_ticket(
                usuario_ajeno.usuario_id,
                estados["EnRevision"],
                "Ajeno Revision",
                producto_homonimo_ajeno.producto_id,
                institucion_ajena.institucion_id,
            ),
            "ticket_estado_propio_id": nuevo_ticket(
                solicitante.usuario_id,
                estados["EnRevision"],
                "Propio EnRevision",
                datos_base["producto_id"],
                datos_base["institucion_id"],
                sede_propia.sede_id,
            ),
            "ticket_estado_ajeno_id": nuevo_ticket(
                usuario_ajeno.usuario_id,
                estados["EnRevision"],
                "Ajeno EnRevision",
                producto_homonimo_ajeno.producto_id,
                institucion_ajena.institucion_id,
            ),
            "ticket_despacho_propio_id": nuevo_ticket(
                solicitante.usuario_id,
                estados["EnCurso"],
                "Propio EnCurso",
                datos_base["producto_id"],
                datos_base["institucion_id"],
                sede_propia.sede_id,
            ),
            # AC-51: ticket de otra institucion cuya `sede_id` coincide con la
            # del Bodeguero; el aislamiento institucional manda y debe ser 404.
            "ticket_despacho_ajeno_id": nuevo_ticket(
                usuario_ajeno.usuario_id,
                estados["EnCurso"],
                "Ajeno EnCurso",
                producto_homonimo_ajeno.producto_id,
                institucion_ajena.institucion_id,
                sede_propia.sede_id,
            ),
            # AC-36/37/38: tickets de la segunda sede de INST01.
            "ticket_otro_dep_revision_id": nuevo_ticket(
                usuario_otro_dep.usuario_id,
                estados["EnRevision"],
                "Otro departamento EnRevision",
                datos_base["producto_id"],
                datos_base["institucion_id"],
                sede_alterna.sede_id,
            ),
            "ticket_otro_dep_en_curso_id": nuevo_ticket(
                usuario_otro_dep.usuario_id,
                estados["EnCurso"],
                "Otro departamento EnCurso",
                datos_base["producto_id"],
                datos_base["institucion_id"],
                sede_alterna.sede_id,
            ),
            "ticket_ajeno_misma_sede_id": nuevo_ticket(
                usuario_ajeno.usuario_id,
                estados["EnRevision"],
                "Ajeno con la misma sede",
                producto_homonimo_ajeno.producto_id,
                institucion_ajena.institucion_id,
                sede_propia.sede_id,
            ),
            # AC-35/39: el ticket sin sede no pertenece a la sede de nadie.
            "ticket_sin_sede_id": nuevo_ticket(
                usuario_colega.usuario_id,
                estados["EnRevision"],
                "Colega sin sede",
                datos_base["producto_id"],
                datos_base["institucion_id"],
                None,
            ),
            # AC-44/45/46/47: autor del mismo departamento que el Solicitante.
            "ticket_colega_revision_id": nuevo_ticket(
                usuario_colega.usuario_id,
                estados["EnRevision"],
                "Colega EnRevision",
                datos_base["producto_id"],
                datos_base["institucion_id"],
                sede_propia.sede_id,
            ),
            "ticket_colega_cerrado_id": nuevo_ticket(
                usuario_colega.usuario_id,
                estados["Cerrado"],
                "Colega Cerrado",
                datos_base["producto_id"],
                datos_base["institucion_id"],
                sede_propia.sede_id,
            ),
            "ticket_admin_dep_id": nuevo_ticket(
                datos_base["usuario_id"],
                estados["EnRevision"],
                "Administrador del departamento",
                datos_base["producto_id"],
                datos_base["institucion_id"],
                sede_propia.sede_id,
            ),
        }
        db.commit()
        return ids
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Helpers: identidad por rol, cliente real y lecturas por HTTP
# ---------------------------------------------------------------------------


def _identidad(
    rol: str, departamento_id, usuario_id: int, sede_id: int | None = None
) -> IdentidadAutenticada:
    """Identidad autenticada con rol, departamento e id de usuario dados.

    El usuario no se persiste: el filtro institucional lee `departamento_id`, la
    propiedad lee `usuario_id` y la autorizacion solo lee `rol.nombre_rol`.
    `sede_id` es opcional y solo lo usa la prueba de AC-20 (007) para distinguir
    `usuario.sede_id` de `departamento.sede_id`.
    """
    usuario = Usuario(
        usuario_id=usuario_id,
        nombre="Sonda",
        apellido="Alcance",
        correo=f"sonda.{rol.lower()}@compustock.cl",
        departamento_id=departamento_id,
        rol_id=1,
        sede_id=sede_id,
    )
    usuario.rol = Rol(nombre_rol=rol)
    return IdentidadAutenticada(usuario=usuario, sub=f"sub-{rol.lower()}")


@contextmanager
def _cliente(motor, rol: str, departamento_id, usuario_id: int = 9999, sede_id=None):
    Fabrica = sessionmaker(autocommit=False, autoflush=False, bind=motor)

    def _db_de_prueba():
        db = Fabrica()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[dependencies.get_db] = _db_de_prueba
    app.dependency_overrides[dependencies.get_current_user] = (
        lambda: _identidad(rol, departamento_id, usuario_id, sede_id)
    )
    try:
        with TestClient(app) as cliente:
            yield cliente
    finally:
        app.dependency_overrides.clear()


def _ticket(coleccion, ticket_id: int) -> dict:
    return next(t for t in coleccion if t["ticket_id"] == ticket_id)


def _ids(coleccion) -> set[int]:
    return {t["ticket_id"] for t in coleccion}


def _stock_sede(motor, sede_id: int, producto_id: int) -> int:
    """Saldo persistido de un producto en una sede (Feature 011)."""
    with sessionmaker(bind=motor)() as db:
        fila = db.execute(
            select(StockSede).where(
                StockSede.sede_id == sede_id,
                StockSede.producto_id == producto_id,
            )
        ).scalar_one()
        return fila.stock_actual


def _payload(datos: dict, usuario_id: int | None = None) -> dict:
    """Payload valido del alta; `usuario_id` solo viaja si se pide.

    Enmienda D-33: el campo es opcional y su valor se ignora, asi que la omision
    es una variante valida del contrato.
    """
    cuerpo = {
        "prioridad_id": datos["prioridad_id"],
        "estado_id": datos["estado_en_revision_id"],
        "asunto": "Alta de ticket en pruebas de alcance",
        "descripcion": "Atribucion y ambito de tickets.",
        "detalles": [{"producto_id": datos["producto_id"], "cantidad_solicitada": 1}],
    }
    if usuario_id is not None:
        cuerpo["usuario_id"] = usuario_id
    return cuerpo


def _payload_edicion(datos: dict, asunto: str = "Edicion de pruebas de alcance") -> dict:
    """Payload valido de `PUT /tickets/{id}` (sin `usuario_id` ni `estado_id`)."""
    return {
        "asunto": asunto,
        "descripcion": "Edicion para las pruebas de alcance por sede y departamento.",
        "prioridad_id": datos["prioridad_id"],
        "detalles": [{"producto_id": datos["producto_id"], "cantidad_solicitada": 2}],
    }


def _marcar_cerrado(motor, ticket_id: int, estado_cerrado_id: int) -> None:
    """Lleva un ticket a `Cerrado` por ORM para las pruebas de confirmacion."""
    with sessionmaker(bind=motor)() as db:
        ticket = db.get(Ticket, ticket_id)
        ticket.estado_id = estado_cerrado_id
        db.commit()


def _estado_y_cierre(motor, ticket_id: int) -> tuple[int | None, object]:
    """Estado y `fecha_cierre` persistidos, para los casos de no mutacion."""
    with sessionmaker(bind=motor)() as db:
        ticket = db.get(Ticket, ticket_id)
        return ticket.estado_id, ticket.fecha_cierre


def _contar(motor, modelo) -> int:
    with sessionmaker(bind=motor)() as db:
        return db.query(modelo).count()


def _instituciones_persistidas(motor, ticket_id: int) -> dict:
    """`institucion_id` de la cabecera y de cada detalle del ticket."""
    with sessionmaker(bind=motor)() as db:
        ticket = db.get(Ticket, ticket_id)
        detalles = (
            db.query(DetalleTicket)
            .filter(DetalleTicket.ticket_id == ticket_id)
            .all()
        )
        return {
            "usuario_id": ticket.usuario_id,
            "sede_id": ticket.sede_id,
            "ticket": ticket.institucion_id,
            "detalles": [d.institucion_id for d in detalles],
        }


# ---------------------------------------------------------------------------
# Listado GET /tickets/: propiedad y ambito institucional
# ---------------------------------------------------------------------------


def test_solicitante_lista_su_departamento_y_no_tickets_ajenos(motor, ambito_tickets):
    """Enmienda 03/Dic/2026 (AC-44): la lectura del Solicitante es departamental.

    Sustituye la expectativa historica «solo sus tickets»: incluye los pedidos
    de sus colegas del departamento (cualquier rol) y excluye los de otro
    departamento o institucion. La escritura sigue siendo solo del dueño.
    """
    with _cliente(
        motor, "Solicitante", ambito_tickets["departamento_id"], ambito_tickets["solicitante_id"]
    ) as cliente:
        respuesta = cliente.get(RUTA_TICKETS)
    assert respuesta.status_code == 200, respuesta.text

    filas = respuesta.json()
    ids = _ids(filas)
    autores_del_departamento = {
        ambito_tickets["usuario_id"],
        ambito_tickets["solicitante_id"],
        ambito_tickets["usuario_colega_id"],
    }
    assert {
        ambito_tickets["ticket_propio_id"],
        ambito_tickets["ticket_estado_propio_id"],
        ambito_tickets["ticket_despacho_propio_id"],
    } <= ids
    assert ambito_tickets["ticket_colega_revision_id"] in ids
    assert ambito_tickets["ticket_admin_dep_id"] in ids
    assert all(fila["usuario_id"] in autores_del_departamento for fila in filas)
    assert ambito_tickets["ticket_otro_dep_revision_id"] not in ids
    assert ambito_tickets["ticket_ajeno_id"] not in ids
    assert ambito_tickets["ticket_ajeno_misma_sede_id"] not in ids


def test_solicitante_lista_todos_los_tickets_de_su_departamento_ac_44(
    motor, ambito_tickets
):
    """AC-44: lee todos los pedidos cuyo autor pertenece a su departamento.

    Incluye los de colegas y los de otros roles del mismo departamento; no es
    «solo los suyos». Excluye otros departamentos y otras instituciones.
    """
    with _cliente(
        motor,
        "Solicitante",
        ambito_tickets["departamento_id"],
        ambito_tickets["solicitante_id"],
    ) as cliente:
        respuesta = cliente.get(RUTA_TICKETS)
    assert respuesta.status_code == 200, respuesta.text

    assert _ids(respuesta.json()) == {
        ambito_tickets["ticket_propio_id"],
        ambito_tickets["ticket_estado_propio_id"],
        ambito_tickets["ticket_despacho_propio_id"],
        ambito_tickets["ticket_colega_revision_id"],
        ambito_tickets["ticket_colega_cerrado_id"],
        ambito_tickets["ticket_admin_dep_id"],
        ambito_tickets["ticket_sin_sede_id"],
    }


def test_solicitante_lista_excluye_otros_departamentos_e_instituciones_ac_44(
    motor, ambito_tickets
):
    """AC-44: otro departamento y otra institucion quedan fuera del conjunto."""
    with _cliente(
        motor,
        "Solicitante",
        ambito_tickets["departamento_id"],
        ambito_tickets["solicitante_id"],
    ) as cliente:
        respuesta = cliente.get(
            RUTA_TICKETS,
            params={"estado_id": ambito_tickets["estado_cerrado_id"]},
        )
    assert respuesta.status_code == 200, respuesta.text

    # El filtro `estado_id` no amplia el alcance: solo el Cerrado del colega del
    # departamento; ni los de otro departamento ni los de INST02.
    assert _ids(respuesta.json()) == {ambito_tickets["ticket_colega_cerrado_id"]}
    ids = _ids(respuesta.json())
    assert ambito_tickets["ticket_otro_dep_revision_id"] not in ids
    assert ambito_tickets["ticket_otro_dep_en_curso_id"] not in ids
    assert ambito_tickets["ticket_ajeno_id"] not in ids
    assert ambito_tickets["ticket_ajeno_misma_sede_id"] not in ids


def test_administrador_lista_solo_su_institucion(motor, ambito_tickets):
    with _cliente(motor, "Administrador", ambito_tickets["departamento_id"]) as cliente:
        respuesta = cliente.get(RUTA_TICKETS)
    assert respuesta.status_code == 200, respuesta.text

    ids = _ids(respuesta.json())
    assert ambito_tickets["ticket_propio_id"] in ids
    assert ambito_tickets["ticket_ajeno_id"] not in ids
    assert ambito_tickets["ticket_estado_ajeno_id"] not in ids
    assert ambito_tickets["ticket_despacho_ajeno_id"] not in ids


def test_bodeguero_lista_solo_los_tickets_de_su_sede_ac_35(motor, ambito_tickets):
    """AC-35: el Bodeguero solo ve los tickets de su sede dentro de su institucion."""
    with _cliente(
        motor,
        "Bodeguero",
        ambito_tickets["departamento_id"],
        sede_id=ambito_tickets["sede_id"],
    ) as cliente:
        respuesta = cliente.get(RUTA_TICKETS)
    assert respuesta.status_code == 200, respuesta.text

    assert _ids(respuesta.json()) == {
        ambito_tickets["ticket_propio_id"],
        ambito_tickets["ticket_estado_propio_id"],
        ambito_tickets["ticket_despacho_propio_id"],
        ambito_tickets["ticket_colega_revision_id"],
        ambito_tickets["ticket_colega_cerrado_id"],
        ambito_tickets["ticket_admin_dep_id"],
    }


def test_bodeguero_lista_excluye_tickets_con_sede_nula_ac_35(motor, ambito_tickets):
    """AC-35: ni otra sede, ni `sede_id` nulo, ni otra institucion con la misma sede."""
    with _cliente(
        motor,
        "Bodeguero",
        ambito_tickets["departamento_id"],
        sede_id=ambito_tickets["sede_id"],
    ) as cliente:
        respuesta = cliente.get(RUTA_TICKETS)
    assert respuesta.status_code == 200, respuesta.text

    ids = _ids(respuesta.json())
    assert ambito_tickets["ticket_otro_dep_revision_id"] not in ids
    assert ambito_tickets["ticket_otro_dep_en_curso_id"] not in ids
    assert ambito_tickets["ticket_sin_sede_id"] not in ids
    assert ambito_tickets["ticket_ajeno_misma_sede_id"] not in ids


def test_bodeguero_lista_estado_no_amplia_el_alcance_ac_35(motor, ambito_tickets):
    """AC-35: `estado_id` no amplia el conjunto; sigue siendo solo su sede."""
    with _cliente(
        motor,
        "Bodeguero",
        ambito_tickets["departamento_id"],
        sede_id=ambito_tickets["sede_id"],
    ) as cliente:
        respuesta = cliente.get(
            RUTA_TICKETS,
            params={"estado_id": ambito_tickets["estado_en_curso_id"]},
        )
    assert respuesta.status_code == 200, respuesta.text
    assert _ids(respuesta.json()) == {ambito_tickets["ticket_despacho_propio_id"]}


def test_bodeguero_sin_sede_lista_vacia_sin_fallback_ac_35_ac_39(
    motor, ambito_tickets
):
    """AC-35/AC-39: sin sede responde `200 []`; nunca la institucion completa."""
    with _cliente(
        motor,
        "Bodeguero",
        ambito_tickets["departamento_id"],
        sede_id=None,
    ) as cliente:
        respuesta = cliente.get(RUTA_TICKETS)
    assert respuesta.status_code == 200, respuesta.text
    assert respuesta.json() == []


def test_bodeguero_institucion_no_resoluble_con_sede_403_ac_51(
    motor, ambito_tickets
):
    """AC-51: sede presente pero institucion no resoluble conserva el 403 de D-4."""
    with _cliente(
        motor,
        "Bodeguero",
        987654,
        sede_id=ambito_tickets["sede_id"],
    ) as cliente:
        listado = cliente.get(RUTA_TICKETS)
        detalle = cliente.get(
            f"{RUTA_TICKETS}{ambito_tickets['ticket_estado_propio_id']}"
        )
    assert listado.status_code == 403, listado.text
    assert detalle.status_code == 403, detalle.text


def test_superadmin_recibe_403_en_listado_ac_15(motor, ambito_tickets):
    """Feature 017 (D-9/AC-15): el listado de tickets se retira al Superadmin."""
    with _cliente(motor, "Superadmin", None) as cliente:
        respuesta = cliente.get(RUTA_TICKETS)
    assert respuesta.status_code == 403, respuesta.text
    assert respuesta.json() == {"detail": "Permiso insuficiente para la operacion"}


# ---------------------------------------------------------------------------
# Catalogo GET /tickets/catalogos: solicitantes acotados, stock global
# ---------------------------------------------------------------------------


def test_catalogo_solicitante_solo_su_departamento(motor, ambito_tickets):
    """Enmienda 03/Dic/2026 (AC-48): `solicitantes` es el departamento, no la identidad.

    Sustituye la expectativa historica «solo su identidad»: incluye a todos los
    usuarios del departamento (el Administrador y los colegas, de cualquier rol)
    y excluye los de otro departamento o institucion.
    """
    with _cliente(
        motor, "Solicitante", ambito_tickets["departamento_id"], ambito_tickets["solicitante_id"]
    ) as cliente:
        respuesta = cliente.get(RUTA_CATALOGOS)
    assert respuesta.status_code == 200, respuesta.text

    solicitantes = {s["usuario_id"] for s in respuesta.json()["solicitantes"]}
    assert solicitantes == {
        ambito_tickets["usuario_id"],
        ambito_tickets["solicitante_id"],
        ambito_tickets["usuario_colega_id"],
    }
    assert ambito_tickets["usuario_otro_dep_id"] not in solicitantes
    assert ambito_tickets["usuario_ajeno_id"] not in solicitantes


def test_catalogo_solicitante_incluye_su_departamento_ac_48(
    motor, ambito_tickets
):
    """AC-48: `solicitantes` incluye a todos los usuarios del departamento.

    No solo la identidad del actor y no solo el rol Solicitante: tambien el
    Administrador y los colegas del departamento, con nombre y apellido.
    """
    with _cliente(
        motor,
        "Solicitante",
        ambito_tickets["departamento_id"],
        ambito_tickets["solicitante_id"],
    ) as cliente:
        respuesta = cliente.get(RUTA_CATALOGOS)
    assert respuesta.status_code == 200, respuesta.text

    solicitantes = {
        s["usuario_id"]: s for s in respuesta.json()["solicitantes"]
    }
    assert set(solicitantes) == {
        ambito_tickets["usuario_id"],
        ambito_tickets["solicitante_id"],
        ambito_tickets["usuario_colega_id"],
    }
    assert solicitantes[ambito_tickets["usuario_id"]]["nombre"] == "Ana"
    assert solicitantes[ambito_tickets["usuario_colega_id"]]["nombre"] == "Colega"
    assert (
        solicitantes[ambito_tickets["usuario_colega_id"]]["departamento_nombre"]
        == "Operaciones"
    )


def test_catalogo_solicitante_excluye_otros_departamentos_ac_48(
    motor, ambito_tickets
):
    """AC-48: no expone otros departamentos ni otras instituciones."""
    with _cliente(
        motor,
        "Solicitante",
        ambito_tickets["departamento_id"],
        ambito_tickets["solicitante_id"],
    ) as cliente:
        respuesta = cliente.get(RUTA_CATALOGOS)
    assert respuesta.status_code == 200, respuesta.text

    cuerpo = respuesta.json()
    assert set(cuerpo) == {"prioridades", "estados", "productos", "solicitantes"}
    solicitantes = {s["usuario_id"] for s in cuerpo["solicitantes"]}
    assert ambito_tickets["usuario_otro_dep_id"] not in solicitantes
    assert ambito_tickets["usuario_ajeno_id"] not in solicitantes


def test_catalogo_administrador_solo_su_institucion(motor, ambito_tickets):
    with _cliente(motor, "Administrador", ambito_tickets["departamento_id"]) as cliente:
        respuesta = cliente.get(RUTA_CATALOGOS)
    assert respuesta.status_code == 200, respuesta.text

    solicitantes = {s["usuario_id"] for s in respuesta.json()["solicitantes"]}
    assert ambito_tickets["solicitante_id"] in solicitantes
    assert ambito_tickets["usuario_ajeno_id"] not in solicitantes


def test_catalogo_superadmin_recibe_403_ac_15(motor, ambito_tickets):
    """Feature 017 (D-9/AC-15, T10): el catalogo del modal es lectura de negocio.

    Superadmin gobernaba el SaaS y no inspecciona productos, stock ni
    solicitantes del tenant; los roles institucionales conservan el permiso.
    """
    with _cliente(motor, "Superadmin", None) as cliente:
        respuesta = cliente.get(RUTA_CATALOGOS)
    assert respuesta.status_code == 403, respuesta.text
    assert respuesta.json() == {"detail": "Permiso insuficiente para la operacion"}


def test_catalogo_productos_y_stock_son_institucionales(motor, ambito_tickets):
    """Feature 008 (D-1/AC-6): el `stock_total` del catalogo solo suma la sede de
    la institucion del solicitante; el homonimo de la institucion ajena ni
    siquiera aparece, aunque comparta nombre."""
    with _cliente(
        motor, "Solicitante", ambito_tickets["departamento_id"], ambito_tickets["solicitante_id"]
    ) as cliente:
        respuesta = cliente.get(RUTA_CATALOGOS)
    assert respuesta.status_code == 200, respuesta.text

    productos = {p["producto_id"]: p for p in respuesta.json()["productos"]}
    # El producto propio aparece con su stock (40) y NO con el de la institucion
    # ajena (7); el homonimo ajeno no se filtra dentro del catalogo.
    propio = productos[ambito_tickets["producto_institucional_id"]]
    assert propio["stock_total"] == 40
    assert propio["institucion_id"] == "INST01"
    assert ambito_tickets["producto_homonimo_ajeno_id"] not in productos


# ---------------------------------------------------------------------------
# Mutacion por id: ticket ajeno oculto como 404, sin mutar
# ---------------------------------------------------------------------------


def test_administrador_patch_ticket_ajeno_404_sin_mutar(motor, ambito_tickets):
    # Feature 017 (D-9/AC-15): el Superadmin ya no lista tickets; el estado se
    # observa por ORM antes y despues.
    with sessionmaker(bind=motor)() as db:
        antes = db.get(Ticket, ambito_tickets["ticket_estado_ajeno_id"]).estado_id

    with _cliente(motor, "Administrador", ambito_tickets["departamento_id"]) as cliente:
        respuesta = cliente.patch(
            f"{RUTA_TICKETS}{ambito_tickets['ticket_estado_ajeno_id']}/estado",
            json={"estado_id": ambito_tickets["estado_en_curso_id"]},
        )

    with sessionmaker(bind=motor)() as db:
        despues = db.get(Ticket, ambito_tickets["ticket_estado_ajeno_id"]).estado_id

    assert respuesta.status_code == 404, respuesta.text
    assert despues == antes


def test_administrador_patch_ticket_inexistente_404(motor, ambito_tickets):
    with _cliente(motor, "Administrador", ambito_tickets["departamento_id"]) as cliente:
        respuesta = cliente.patch(
            f"{RUTA_TICKETS}999999/estado",
            json={"estado_id": ambito_tickets["estado_en_curso_id"]},
        )
    assert respuesta.status_code == 404, respuesta.text


def test_administrador_patch_ticket_propio_200(motor, ambito_tickets):
    # Actor persistido: el cambio de estado registra su fila de historial con
    # FK a `usuario` (013, AC-9); la sonda sintetica 9999 no existe en la BD.
    with _cliente(
        motor,
        "Administrador",
        ambito_tickets["departamento_id"],
        ambito_tickets["usuario_id"],
    ) as cliente:
        respuesta = cliente.patch(
            f"{RUTA_TICKETS}{ambito_tickets['ticket_estado_propio_id']}/estado",
            json={"estado_id": ambito_tickets["estado_en_curso_id"]},
        )
    assert respuesta.status_code == 200, respuesta.text
    assert respuesta.json()["estado_id"] == ambito_tickets["estado_en_curso_id"]


def test_bodeguero_retiro_ticket_ajeno_404_sin_mutar(motor, ambito_tickets):
    with sessionmaker(bind=motor)() as db:
        antes = db.get(Ticket, ambito_tickets["ticket_despacho_ajeno_id"]).estado_id

    with _cliente(
        motor,
        "Bodeguero",
        ambito_tickets["departamento_id"],
        ambito_tickets["usuario_id"],
        ambito_tickets["sede_id"],
    ) as cliente:
        respuesta = cliente.post(
            f"{RUTA_TICKETS}{ambito_tickets['ticket_despacho_ajeno_id']}/retiro",
            json={"usuario_id": ambito_tickets["usuario_id"]},
        )

    with sessionmaker(bind=motor)() as db:
        despues = db.get(Ticket, ambito_tickets["ticket_despacho_ajeno_id"]).estado_id

    assert respuesta.status_code == 404, respuesta.text
    assert despues == antes


def test_bodeguero_retiro_ticket_inexistente_404(motor, ambito_tickets):
    with _cliente(
        motor,
        "Bodeguero",
        ambito_tickets["departamento_id"],
        ambito_tickets["usuario_id"],
        ambito_tickets["sede_id"],
    ) as cliente:
        respuesta = cliente.post(
            f"{RUTA_TICKETS}999999/retiro",
            json={"usuario_id": ambito_tickets["usuario_id"]},
        )
    assert respuesta.status_code == 404, respuesta.text


def test_bodeguero_retiro_propio_200_sigue_transaccional(motor, ambito_tickets):
    """El retiro del ticket propio no se rompe y sigue rebajando stock."""
    # Actor persistido: el retiro registra su fila de historial (013, AC-9).
    with _cliente(
        motor,
        "Bodeguero",
        ambito_tickets["departamento_id"],
        ambito_tickets["usuario_id"],
        ambito_tickets["sede_id"],
    ) as cliente:
        stock_antes = _stock_sede(
            motor,
            ambito_tickets["sede_id"],
            ambito_tickets["producto_id"],
        )
        respuesta = cliente.post(
            f"{RUTA_TICKETS}{ambito_tickets['ticket_despacho_propio_id']}/retiro",
            json={"usuario_id": ambito_tickets["usuario_id"]},
        )
        stock_despues = _stock_sede(
            motor,
            ambito_tickets["sede_id"],
            ambito_tickets["producto_id"],
        )
        ticket = _ticket(
            cliente.get(RUTA_TICKETS).json(), ambito_tickets["ticket_despacho_propio_id"]
        )

    assert respuesta.status_code == 200, respuesta.text
    assert ticket["estado_id"] == ambito_tickets["estado_cerrado_id"]
    assert stock_despues == stock_antes - 1


# ---------------------------------------------------------------------------
# Lectura por sede del Bodeguero (AC-36/37/38/39/51)
# ---------------------------------------------------------------------------


def test_bodeguero_detalle_de_su_sede_200_ac_36(motor, ambito_tickets):
    """AC-36: el ticket de su sede y de su institucion se lee con 200."""
    with _cliente(
        motor,
        "Bodeguero",
        ambito_tickets["departamento_id"],
        sede_id=ambito_tickets["sede_id"],
    ) as cliente:
        respuesta = cliente.get(
            f"{RUTA_TICKETS}{ambito_tickets['ticket_estado_propio_id']}"
        )
    assert respuesta.status_code == 200, respuesta.text
    assert respuesta.json()["ticket_id"] == ambito_tickets["ticket_estado_propio_id"]


def test_bodeguero_detalle_de_otra_sede_404_ac_36(motor, ambito_tickets):
    """AC-36: otra sede, `sede_id` nulo u otra institucion responden 404 identico."""
    with _cliente(
        motor,
        "Bodeguero",
        ambito_tickets["departamento_id"],
        sede_id=ambito_tickets["sede_id"],
    ) as cliente:
        otra_sede = cliente.get(
            f"{RUTA_TICKETS}{ambito_tickets['ticket_otro_dep_revision_id']}"
        )
        sin_sede = cliente.get(
            f"{RUTA_TICKETS}{ambito_tickets['ticket_sin_sede_id']}"
        )
        otra_institucion = cliente.get(
            f"{RUTA_TICKETS}{ambito_tickets['ticket_ajeno_misma_sede_id']}"
        )
        inexistente = cliente.get(f"{RUTA_TICKETS}999999")

    assert otra_sede.status_code == 404, otra_sede.text
    assert sin_sede.status_code == 404, sin_sede.text
    assert otra_institucion.status_code == 404, otra_institucion.text
    assert inexistente.status_code == 404, inexistente.text
    assert otra_sede.json() == inexistente.json()
    assert sin_sede.json() == inexistente.json()
    assert otra_institucion.json() == inexistente.json()
    assert inexistente.json()["detail"] == DETALLE_TICKET_NO_ENCONTRADO


def test_bodeguero_historial_de_su_sede_200_ac_37(motor, ambito_tickets):
    """AC-37: el historial del ticket de su sede se lee con 200 (vacio si no hay)."""
    with _cliente(
        motor,
        "Bodeguero",
        ambito_tickets["departamento_id"],
        sede_id=ambito_tickets["sede_id"],
    ) as cliente:
        respuesta = cliente.get(
            f"{RUTA_TICKETS}{ambito_tickets['ticket_estado_propio_id']}/historial"
        )
    assert respuesta.status_code == 200, respuesta.text
    assert respuesta.json() == []


def test_bodeguero_historial_de_otra_sede_404_ac_37(motor, ambito_tickets):
    """AC-37: otra sede, sin sede u otra institucion no revelan transiciones."""
    with _cliente(
        motor,
        "Bodeguero",
        ambito_tickets["departamento_id"],
        sede_id=ambito_tickets["sede_id"],
    ) as cliente:
        otra_sede = cliente.get(
            f"{RUTA_TICKETS}{ambito_tickets['ticket_otro_dep_revision_id']}/historial"
        )
        sin_sede = cliente.get(
            f"{RUTA_TICKETS}{ambito_tickets['ticket_sin_sede_id']}/historial"
        )
        otra_institucion = cliente.get(
            f"{RUTA_TICKETS}{ambito_tickets['ticket_ajeno_misma_sede_id']}/historial"
        )
        inexistente = cliente.get(f"{RUTA_TICKETS}999999/historial")

    assert otra_sede.status_code == 404, otra_sede.text
    assert sin_sede.status_code == 404, sin_sede.text
    assert otra_institucion.status_code == 404, otra_institucion.text
    assert inexistente.status_code == 404, inexistente.text
    assert otra_sede.json() == inexistente.json()
    assert sin_sede.json() == inexistente.json()
    assert otra_institucion.json() == inexistente.json()


def test_bodeguero_rechazo_de_su_sede_en_revision_200_ac_38(
    motor, ambito_tickets
):
    """AC-38: ticket de su sede y `EnRevision` con motivo valido -> `Anulado`."""
    historial_antes = _contar(motor, HistorialTransicionTicket)
    with _cliente(
        motor,
        "Bodeguero",
        ambito_tickets["departamento_id"],
        ambito_tickets["usuario_id"],
        ambito_tickets["sede_id"],
    ) as cliente:
        respuesta = cliente.post(
            f"{RUTA_TICKETS}{ambito_tickets['ticket_estado_propio_id']}/rechazo",
            json={"motivo": MOTIVO_VALIDO},
        )

    assert respuesta.status_code == 200, respuesta.text
    assert respuesta.json()["estado_id"] == ambito_tickets["estado_anulado_id"]
    assert _contar(motor, HistorialTransicionTicket) == historial_antes + 1


def test_bodeguero_rechazo_de_otra_sede_404_sin_mutar_ac_38(
    motor, ambito_tickets
):
    """AC-38: otra sede o `sede_id` nulo -> 404 sin mutar, cualquiera sea el estado.

    El 404 de sede precede a la validacion de estado: un ticket `EnCurso` de otra
    sede responde 404, no 409.
    """
    objetivos = (
        ambito_tickets["ticket_otro_dep_revision_id"],
        ambito_tickets["ticket_otro_dep_en_curso_id"],
        ambito_tickets["ticket_sin_sede_id"],
    )
    antes = {ticket_id: _estado_y_cierre(motor, ticket_id) for ticket_id in objetivos}
    historial_antes = _contar(motor, HistorialTransicionTicket)
    avisos_antes = _contar(motor, Notificacion)

    with _cliente(
        motor,
        "Bodeguero",
        ambito_tickets["departamento_id"],
        ambito_tickets["usuario_id"],
        ambito_tickets["sede_id"],
    ) as cliente:
        respuestas = [
            cliente.post(
                f"{RUTA_TICKETS}{ticket_id}/rechazo",
                json={"motivo": MOTIVO_VALIDO},
            )
            for ticket_id in objetivos
        ]

    for respuesta in respuestas:
        assert respuesta.status_code == 404, respuesta.text
    for ticket_id in objetivos:
        assert _estado_y_cierre(motor, ticket_id) == antes[ticket_id]
    assert _contar(motor, HistorialTransicionTicket) == historial_antes
    assert _contar(motor, Notificacion) == avisos_antes


def test_bodeguero_sin_sede_detalle_historial_rechazo_404_ac_39(
    motor, ambito_tickets
):
    """AC-39: sin sede, detalle/historial/rechazo son 404 y el rechazo no muta."""
    ticket_id = ambito_tickets["ticket_estado_propio_id"]
    antes = _estado_y_cierre(motor, ticket_id)
    historial_antes = _contar(motor, HistorialTransicionTicket)
    avisos_antes = _contar(motor, Notificacion)

    with _cliente(
        motor,
        "Bodeguero",
        ambito_tickets["departamento_id"],
        ambito_tickets["usuario_id"],
        sede_id=None,
    ) as cliente:
        detalle = cliente.get(f"{RUTA_TICKETS}{ticket_id}")
        historial = cliente.get(f"{RUTA_TICKETS}{ticket_id}/historial")
        rechazo = cliente.post(
            f"{RUTA_TICKETS}{ticket_id}/rechazo", json={"motivo": MOTIVO_VALIDO}
        )

    assert detalle.status_code == 404, detalle.text
    assert historial.status_code == 404, historial.text
    assert rechazo.status_code == 404, rechazo.text
    assert _estado_y_cierre(motor, ticket_id) == antes
    assert _contar(motor, HistorialTransicionTicket) == historial_antes
    assert _contar(motor, Notificacion) == avisos_antes


def test_bodeguero_sin_sede_retiro_conserva_409_y_otra_sede_404_ac_39(
    motor, ambito_tickets
):
    """AC-39: el retiro conserva el orden 409/404 de la 013."""
    stock_antes = _stock_sede(
        motor, ambito_tickets["sede_alterna_id"], ambito_tickets["producto_id"]
    )
    with _cliente(
        motor,
        "Bodeguero",
        ambito_tickets["departamento_id"],
        ambito_tickets["usuario_id"],
        sede_id=None,
    ) as cliente:
        sin_sede = cliente.post(
            f"{RUTA_TICKETS}{ambito_tickets['ticket_despacho_propio_id']}/retiro",
            json={"usuario_id": ambito_tickets["usuario_id"]},
        )

    with _cliente(
        motor,
        "Bodeguero",
        ambito_tickets["departamento_id"],
        ambito_tickets["usuario_id"],
        ambito_tickets["sede_id"],
    ) as cliente:
        otra_sede = cliente.post(
            f"{RUTA_TICKETS}{ambito_tickets['ticket_otro_dep_en_curso_id']}/retiro",
            json={"usuario_id": ambito_tickets["usuario_id"]},
        )

    assert sin_sede.status_code == 409, sin_sede.text
    assert "sede" in sin_sede.json()["detail"].lower()
    assert otra_sede.status_code == 404, otra_sede.text
    assert (
        _estado_y_cierre(motor, ambito_tickets["ticket_otro_dep_en_curso_id"])[0]
        == ambito_tickets["estado_en_curso_id"]
    )
    assert (
        _stock_sede(
            motor,
            ambito_tickets["sede_alterna_id"],
            ambito_tickets["producto_id"],
        )
        == stock_antes
    )


# ---------------------------------------------------------------------------
# Lectura y escritura por departamento del Solicitante (AC-45/46/47/50/51)
# ---------------------------------------------------------------------------


def test_solicitante_detalle_de_su_departamento_200_ac_45(
    motor, ambito_tickets
):
    """AC-45: el detalle es 200 para el autor del departamento, colega incluido."""
    with _cliente(
        motor,
        "Solicitante",
        ambito_tickets["departamento_id"],
        ambito_tickets["solicitante_id"],
    ) as cliente:
        propio = cliente.get(
            f"{RUTA_TICKETS}{ambito_tickets['ticket_estado_propio_id']}"
        )
        colega = cliente.get(
            f"{RUTA_TICKETS}{ambito_tickets['ticket_colega_revision_id']}"
        )
        otro_rol = cliente.get(
            f"{RUTA_TICKETS}{ambito_tickets['ticket_admin_dep_id']}"
        )

    assert propio.status_code == 200, propio.text
    assert colega.status_code == 200, colega.text
    assert otro_rol.status_code == 200, otro_rol.text
    assert colega.json()["ticket_id"] == ambito_tickets["ticket_colega_revision_id"]


def test_solicitante_detalle_de_otro_departamento_404_ac_45(
    motor, ambito_tickets
):
    """AC-45: otro departamento, otra institucion o inexistente -> 404 identico."""
    with _cliente(
        motor,
        "Solicitante",
        ambito_tickets["departamento_id"],
        ambito_tickets["solicitante_id"],
    ) as cliente:
        otro_departamento = cliente.get(
            f"{RUTA_TICKETS}{ambito_tickets['ticket_otro_dep_revision_id']}"
        )
        otra_institucion = cliente.get(
            f"{RUTA_TICKETS}{ambito_tickets['ticket_ajeno_id']}"
        )
        inexistente = cliente.get(f"{RUTA_TICKETS}999999")

    assert otro_departamento.status_code == 404, otro_departamento.text
    assert otra_institucion.status_code == 404, otra_institucion.text
    assert inexistente.status_code == 404, inexistente.text
    assert otro_departamento.json() == inexistente.json()
    assert otra_institucion.json() == inexistente.json()


def test_solicitante_historial_de_su_departamento_200_ac_46(
    motor, ambito_tickets
):
    """AC-46: el historial es 200 para el autor del departamento."""
    with _cliente(
        motor,
        "Solicitante",
        ambito_tickets["departamento_id"],
        ambito_tickets["solicitante_id"],
    ) as cliente:
        colega = cliente.get(
            f"{RUTA_TICKETS}{ambito_tickets['ticket_colega_revision_id']}/historial"
        )
        otro_rol = cliente.get(
            f"{RUTA_TICKETS}{ambito_tickets['ticket_admin_dep_id']}/historial"
        )

    assert colega.status_code == 200, colega.text
    assert otro_rol.status_code == 200, otro_rol.text
    assert colega.json() == []


def test_solicitante_historial_de_otro_departamento_404_ac_46(
    motor, ambito_tickets
):
    """AC-46: otro departamento, otra institucion o inexistente -> 404 identico."""
    with _cliente(
        motor,
        "Solicitante",
        ambito_tickets["departamento_id"],
        ambito_tickets["solicitante_id"],
    ) as cliente:
        otro_departamento = cliente.get(
            f"{RUTA_TICKETS}{ambito_tickets['ticket_otro_dep_revision_id']}/historial"
        )
        otra_institucion = cliente.get(
            f"{RUTA_TICKETS}{ambito_tickets['ticket_ajeno_id']}/historial"
        )
        inexistente = cliente.get(f"{RUTA_TICKETS}999999/historial")

    assert otro_departamento.status_code == 404, otro_departamento.text
    assert otra_institucion.status_code == 404, otra_institucion.text
    assert inexistente.status_code == 404, inexistente.text
    assert otro_departamento.json() == inexistente.json()
    assert otra_institucion.json() == inexistente.json()


def test_solicitante_no_edita_anula_ni_confirma_ticket_de_colega_404_sin_mutar_ac_47(
    motor, ambito_tickets
):
    """AC-47: la lectura de departamento no concede escritura sobre el colega."""
    en_revision = ambito_tickets["ticket_colega_revision_id"]
    cerrado = ambito_tickets["ticket_colega_cerrado_id"]
    antes = {
        ticket_id: _estado_y_cierre(motor, ticket_id)
        for ticket_id in (en_revision, cerrado)
    }
    historial_antes = _contar(motor, HistorialTransicionTicket)
    avisos_antes = _contar(motor, Notificacion)

    with _cliente(
        motor,
        "Solicitante",
        ambito_tickets["departamento_id"],
        ambito_tickets["solicitante_id"],
    ) as cliente:
        edicion = cliente.put(
            f"{RUTA_TICKETS}{en_revision}", json=_payload_edicion(ambito_tickets)
        )
        anulacion = cliente.post(
            f"{RUTA_TICKETS}{en_revision}/anulacion",
            json={"motivo": MOTIVO_VALIDO},
        )
        confirmacion = cliente.post(
            f"{RUTA_TICKETS}{cerrado}/confirmacion-entrega"
        )

    assert edicion.status_code == 404, edicion.text
    assert anulacion.status_code == 404, anulacion.text
    assert confirmacion.status_code == 404, confirmacion.text
    for ticket_id in (en_revision, cerrado):
        assert _estado_y_cierre(motor, ticket_id) == antes[ticket_id]
    assert _contar(motor, HistorialTransicionTicket) == historial_antes
    assert _contar(motor, Notificacion) == avisos_antes


def test_solicitante_conserva_escrituras_de_su_ticket_ac_47(
    motor, ambito_tickets
):
    """AC-47: sobre su propio ticket conserva el comportamiento de la 013."""
    _marcar_cerrado(
        motor,
        ambito_tickets["ticket_despacho_propio_id"],
        ambito_tickets["estado_cerrado_id"],
    )

    with _cliente(
        motor,
        "Solicitante",
        ambito_tickets["departamento_id"],
        ambito_tickets["solicitante_id"],
    ) as cliente:
        edicion = cliente.put(
            f"{RUTA_TICKETS}{ambito_tickets['ticket_estado_propio_id']}",
            json=_payload_edicion(ambito_tickets),
        )
        anulacion = cliente.post(
            f"{RUTA_TICKETS}{ambito_tickets['ticket_propio_id']}/anulacion",
            json={"motivo": MOTIVO_VALIDO},
        )
        confirmacion = cliente.post(
            f"{RUTA_TICKETS}{ambito_tickets['ticket_despacho_propio_id']}"
            "/confirmacion-entrega"
        )

    assert edicion.status_code == 200, edicion.text
    assert edicion.json()["estado_id"] == ambito_tickets["estado_en_revision_id"]
    assert anulacion.status_code == 200, anulacion.text
    assert anulacion.json()["estado_id"] == ambito_tickets["estado_anulado_id"]
    assert confirmacion.status_code == 200, confirmacion.text
    assert confirmacion.json()["entrega_confirmada"] is True


def test_solicitante_sin_departamento_403_en_lectura_ac_50(
    motor, ambito_tickets
):
    """AC-50/D-31: lista, badge, catalogo, detalle e historial responden 403."""
    ticket_id = ambito_tickets["ticket_estado_propio_id"]
    with _cliente(
        motor,
        "Solicitante",
        None,
        ambito_tickets["solicitante_id"],
    ) as cliente:
        listado = cliente.get(RUTA_TICKETS)
        badge = cliente.get(RUTA_ACCIONES)
        catalogo = cliente.get(RUTA_CATALOGOS)
        detalle = cliente.get(f"{RUTA_TICKETS}{ticket_id}")
        historial = cliente.get(f"{RUTA_TICKETS}{ticket_id}/historial")

    respuestas = (listado, badge, catalogo, detalle, historial)
    for respuesta in respuestas:
        assert respuesta.status_code == 403, respuesta.text
    detalle_403 = listado.json()["detail"]
    assert all(
        respuesta.json()["detail"] == detalle_403 for respuesta in respuestas
    )


def test_solicitante_sin_departamento_403_en_escrituras_sin_mutar_ac_50(
    motor, ambito_tickets
):
    """AC-50/D-31: el 403 precede a toda escritura y no deja commit seguido de 403."""
    _marcar_cerrado(
        motor,
        ambito_tickets["ticket_despacho_propio_id"],
        ambito_tickets["estado_cerrado_id"],
    )
    objetivos = (
        ambito_tickets["ticket_estado_propio_id"],
        ambito_tickets["ticket_propio_id"],
        ambito_tickets["ticket_despacho_propio_id"],
    )
    antes = {ticket_id: _estado_y_cierre(motor, ticket_id) for ticket_id in objetivos}
    historial_antes = _contar(motor, HistorialTransicionTicket)
    avisos_antes = _contar(motor, Notificacion)

    with _cliente(
        motor,
        "Solicitante",
        None,
        ambito_tickets["solicitante_id"],
    ) as cliente:
        edicion = cliente.put(
            f"{RUTA_TICKETS}{ambito_tickets['ticket_estado_propio_id']}",
            json=_payload_edicion(ambito_tickets),
        )
        anulacion = cliente.post(
            f"{RUTA_TICKETS}{ambito_tickets['ticket_propio_id']}/anulacion",
            json={"motivo": MOTIVO_VALIDO},
        )
        confirmacion = cliente.post(
            f"{RUTA_TICKETS}{ambito_tickets['ticket_despacho_propio_id']}"
            "/confirmacion-entrega"
        )

    for respuesta in (edicion, anulacion, confirmacion):
        assert respuesta.status_code == 403, respuesta.text
    for ticket_id in objetivos:
        assert _estado_y_cierre(motor, ticket_id) == antes[ticket_id]
    assert _contar(motor, HistorialTransicionTicket) == historial_antes
    assert _contar(motor, Notificacion) == avisos_antes


def test_solicitante_sin_departamento_id_inexistente_404_ac_50(
    motor, ambito_tickets
):
    """AC-50: un id inexistente conserva el 404 de la carga previa al 403."""
    with _cliente(
        motor,
        "Solicitante",
        None,
        ambito_tickets["solicitante_id"],
    ) as cliente:
        detalle = cliente.get(f"{RUTA_TICKETS}999999")
        historial = cliente.get(f"{RUTA_TICKETS}999999/historial")
        edicion = cliente.put(
            f"{RUTA_TICKETS}999999", json=_payload_edicion(ambito_tickets)
        )
        anulacion = cliente.post(
            f"{RUTA_TICKETS}999999/anulacion", json={"motivo": MOTIVO_VALIDO}
        )
        confirmacion = cliente.post(
            f"{RUTA_TICKETS}999999/confirmacion-entrega"
        )

    for respuesta in (detalle, historial, edicion, anulacion, confirmacion):
        assert respuesta.status_code == 404, respuesta.text
        assert respuesta.json()["detail"] == DETALLE_TICKET_NO_ENCONTRADO


def test_aislamiento_institucional_solicitante_y_bodeguero_404_ac_51(
    motor, ambito_tickets
):
    """AC-51: otra institucion no entra aunque la sede coincida."""
    with _cliente(
        motor,
        "Bodeguero",
        ambito_tickets["departamento_id"],
        sede_id=ambito_tickets["sede_id"],
    ) as cliente:
        bodeguero = cliente.get(
            f"{RUTA_TICKETS}{ambito_tickets['ticket_ajeno_misma_sede_id']}"
        )

    with _cliente(
        motor,
        "Solicitante",
        ambito_tickets["departamento_id"],
        ambito_tickets["solicitante_id"],
    ) as cliente:
        solicitante = cliente.get(
            f"{RUTA_TICKETS}{ambito_tickets['ticket_ajeno_id']}"
        )

    assert bodeguero.status_code == 404, bodeguero.text
    assert solicitante.status_code == 404, solicitante.text


# ---------------------------------------------------------------------------
# Creacion POST /tickets/: atribucion y contrato
# ---------------------------------------------------------------------------


def test_solicitante_crea_y_se_atribuye_su_identidad(motor, ambito_tickets):
    """Aunque envie el `usuario_id` de otro, el ticket es del Solicitante."""
    with _cliente(
        motor, "Solicitante", ambito_tickets["departamento_id"], ambito_tickets["solicitante_id"]
    ) as cliente:
        respuesta = cliente.post(
            RUTA_TICKETS, json=_payload(ambito_tickets, ambito_tickets["usuario_ajeno_id"])
        )
    assert respuesta.status_code == 201, respuesta.text
    assert respuesta.json()["usuario_id"] == ambito_tickets["solicitante_id"]

    persistido = _instituciones_persistidas(motor, respuesta.json()["ticket_id"])
    assert persistido["ticket"] == "INST01"
    assert persistido["detalles"] == ["INST01"]


@pytest.mark.parametrize(
    ("rol", "esperado"),
    [("Solicitante", 201), ("Administrador", 403), ("Bodeguero", 403)],
)
@pytest.mark.parametrize("variante", ["omitido", "propio", "ajeno", "inexistente"])
def test_solo_el_solicitante_atiende_la_identidad_de_sesion(
    motor, ambito_tickets, rol, esperado, variante
):
    """AC-21/AC-22/AC-23: la autoatribucion es del Solicitante y los demas 403.

    Para el unico rol autorizado, las cuatro variantes de `usuario_id` (omitido,
    propio, ajeno o inexistente) dan 201 y el autor es la identidad de sesion.
    Administrador y Bodeguero reciben 403 por matriz sin escribir una fila.
    """
    enviado = {
        "omitido": None,
        "propio": ambito_tickets["solicitante_id"],
        "ajeno": ambito_tickets["usuario_ajeno_id"],
        "inexistente": 987654,
    }[variante]
    inicio = _contar(motor, Ticket)

    with _cliente(
        motor,
        rol,
        ambito_tickets["departamento_id"],
        ambito_tickets["solicitante_id"],
    ) as cliente:
        respuesta = cliente.post(
            RUTA_TICKETS, json=_payload(ambito_tickets, enviado)
        )

    assert respuesta.status_code == esperado, (rol, variante, respuesta.text)
    if esperado == 403:
        assert respuesta.json() == {
            "detail": "Permiso insuficiente para la operacion"
        }
        assert _contar(motor, Ticket) == inicio, "un 403 no puede escribir"
        return

    cuerpo = respuesta.json()
    assert cuerpo["usuario_id"] == ambito_tickets["solicitante_id"]
    assert cuerpo["sede_id"] == ambito_tickets["sede_id"]
    assert _contar(motor, Ticket) == inicio + 1

    persistido = _instituciones_persistidas(motor, cuerpo["ticket_id"])
    assert persistido["usuario_id"] == ambito_tickets["solicitante_id"]
    assert persistido["ticket"] == "INST01"
    assert persistido["detalles"] == ["INST01"]


def test_administrador_403_aunque_el_payload_nombre_un_solicitante_ajeno(
    motor, ambito_tickets
):
    """AC-22: el Administrador no crea; el `usuario_id` ajeno ni se evalua."""
    inicio = _contar(motor, Ticket)

    with _cliente(
        motor,
        "Administrador",
        ambito_tickets["departamento_id"],
        ambito_tickets["usuario_id"],
    ) as cliente:
        respuesta = cliente.post(
            RUTA_TICKETS, json=_payload(ambito_tickets, ambito_tickets["usuario_ajeno_id"])
        )

    assert respuesta.status_code == 403, respuesta.text
    assert respuesta.json() == {"detail": "Permiso insuficiente para la operacion"}
    assert _contar(motor, Ticket) == inicio, "un 403 no puede escribir"


def test_administrador_no_crea_para_un_solicitante_propio_403(
    motor, ambito_tickets
):
    """AC-22: el Administrador tampoco crea aunque el payload nombre al Solicitante."""
    inicio = _contar(motor, Ticket)

    with _cliente(
        motor,
        "Administrador",
        ambito_tickets["departamento_id"],
        ambito_tickets["usuario_id"],
    ) as cliente:
        respuesta = cliente.post(
            RUTA_TICKETS, json=_payload(ambito_tickets, ambito_tickets["solicitante_id"])
        )

    assert respuesta.status_code == 403, respuesta.text
    assert respuesta.json() == {"detail": "Permiso insuficiente para la operacion"}
    assert _contar(motor, Ticket) == inicio, "un 403 no puede escribir"


def test_departamento_sin_sede_responde_409_sin_ticket_detalle_ni_historial(
    motor, ambito_tickets
):
    """D-35/AC-20: sin sede departamental el alta es 409 y no escribe nada."""
    with sessionmaker(bind=motor)() as db:
        departamento = db.get(Departamento, ambito_tickets["departamento_id"])
        departamento.sede_id = None
        db.commit()

    tickets_antes = _contar(motor, Ticket)
    detalles_antes = _contar(motor, DetalleTicket)
    historial_antes = _contar(motor, HistorialTransicionTicket)

    with _cliente(
        motor,
        "Solicitante",
        ambito_tickets["departamento_id"],
        ambito_tickets["solicitante_id"],
    ) as cliente:
        respuesta = cliente.post(
            RUTA_TICKETS, json=_payload(ambito_tickets, ambito_tickets["solicitante_id"])
        )

    assert respuesta.status_code == 409, respuesta.text
    assert _contar(motor, Ticket) == tickets_antes
    assert _contar(motor, DetalleTicket) == detalles_antes
    assert _contar(motor, HistorialTransicionTicket) == historial_antes


def test_departamento_sin_sede_ignora_usuario_sede_id_y_responde_409(
    motor, ambito_tickets
):
    """AC-20 (007, enmienda 22/Oct/2026): no hay fallback a `usuario.sede_id`.

    El departamento de la identidad no tiene sede, pero el usuario de sesion
    apunta a una sede **valida**. Si el servicio usara `usuario.sede_id` como
    sustituto de `departamento.sede_id`, el alta responderia 201; la regla
    vigente exige **409** sin ticket, detalle ni historial. Este caso es el que
    distingue ambas fuentes de sede; los demas tests de 409 usan
    `usuario.sede_id = NULL` y no protegen esta clausura.
    """
    sede_valida = ambito_tickets["sede_id"]
    with sessionmaker(bind=motor)() as db:
        departamento = db.get(Departamento, ambito_tickets["departamento_id"])
        departamento.sede_id = None
        db.commit()

    tickets_antes = _contar(motor, Ticket)
    detalles_antes = _contar(motor, DetalleTicket)
    historial_antes = _contar(motor, HistorialTransicionTicket)

    # La identidad de sesion si tiene una sede valida: el fallback la usaria.
    with _cliente(
        motor,
        "Solicitante",
        ambito_tickets["departamento_id"],
        ambito_tickets["solicitante_id"],
        sede_id=sede_valida,
    ) as cliente:
        respuesta = cliente.post(
            RUTA_TICKETS, json=_payload(ambito_tickets, ambito_tickets["solicitante_id"])
        )

    assert respuesta.status_code == 409, respuesta.text
    assert _contar(motor, Ticket) == tickets_antes
    assert _contar(motor, DetalleTicket) == detalles_antes
    assert _contar(motor, HistorialTransicionTicket) == historial_antes


def test_ticket_guarda_la_sede_del_departamento_no_la_del_usuario(
    motor, ambito_tickets
):
    """AC-20 (007, enmienda 22/Oct/2026): la sede del ticket es la departamental.

    La identidad de sesion tiene `usuario.sede_id` apuntando a una sede
    **distinta** de la de su departamento. El alta responde 201 y la instantanea
    `ticket.sede_id` copia `departamento.sede_id`, nunca `usuario.sede_id`.
    """
    sede_departamento = ambito_tickets["sede_id"]
    with sessionmaker(bind=motor)() as db:
        sede_usuario = Sede(
            nombre="Sede Alterna del Usuario",
            institucion_id=ambito_tickets["institucion_id"],
        )
        db.add(sede_usuario)
        db.commit()
        sede_usuario_id = sede_usuario.sede_id

    assert sede_usuario_id != sede_departamento, "el caso debe distinguir las sedes"

    with _cliente(
        motor,
        "Solicitante",
        ambito_tickets["departamento_id"],
        ambito_tickets["solicitante_id"],
        sede_id=sede_usuario_id,
    ) as cliente:
        respuesta = cliente.post(
            RUTA_TICKETS, json=_payload(ambito_tickets, ambito_tickets["solicitante_id"])
        )

    assert respuesta.status_code == 201, respuesta.text
    cuerpo = respuesta.json()
    assert cuerpo["sede_id"] == sede_departamento
    assert cuerpo["sede_id"] != sede_usuario_id

    persistido = _instituciones_persistidas(motor, cuerpo["ticket_id"])
    assert persistido["sede_id"] == sede_departamento
    assert persistido["sede_id"] != sede_usuario_id
