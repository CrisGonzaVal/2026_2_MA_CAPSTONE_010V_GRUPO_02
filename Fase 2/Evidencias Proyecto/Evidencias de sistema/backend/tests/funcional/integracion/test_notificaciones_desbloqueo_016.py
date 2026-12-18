"""T9 (Feature 016): desbloqueo por recepción, entrada manual y exclusión de OC.

Acredita AC-9, AC-10 y AC-23 de la spec 016:

* Una **recepción** de OC que desbloquea N pedidos de M dueños crea **una fila
  por `(pedido, dueño)`**; el Bodeguero actor y cualquier otro Bodeguero (de la
  sede o de otra) **no** reciben `pedido_desbloqueado` (§5 reglas 1, 2 y 6).
* Una **entrada manual** `ENTRADA` que cubre pedidos avisa a sus dueños; una
  `SALIDA` **no calcula cobertura ni crea filas**, y una entrada que no deja
  cubierto a nadie tampoco.
* La **emisión, facturación y cancelación de OC** no crean ninguna fila: no
  existe el tipo `pedido_cobertura` ni un aviso equivalente (D-15/AC-23).
* El aviso vive en la **misma transacción** de la mutación: un fallo forzado
  antes del `commit` revierte el stock, el estado y las filas; la publicación
  de la 028 ocurre **después** y un bus caído no cambia la respuesta.

El seam de mutación es la interfaz HTTP (`TestClient`) con los patrones de la
013/020/021/028; la lectura es por ORM para contar filas por tipo, destinatario
y actor.
"""

from __future__ import annotations

from contextlib import contextmanager
from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import sessionmaker

from app.models import Notificacion, OrdenCompra, ProveedorControl, Rol, StockSede, Usuario
from app.schemas.compra_schema import (
    CancelacionOrdenCompra,
    DetalleOrdenCompraCrear,
    FacturaCompraRegistrar,
    OrdenCompraCrear,
)
from app.services import compra_service, notificacion_service

from tests.funcional.integracion._soporte_ciclo_vida_catalogo_014 import (
    fijar_stock_sede,
)
from tests.funcional.integracion._soporte_eventos_028 import instalar_bus
from tests.funcional.integracion._soporte_retiro_013 import (
    cliente_rol,
    sembrar_mundo_retiro,
    sembrar_ticket_retiro,
)
from tests.funcional.integracion._soporte_sede_011 import (
    crear_sede,
    identidad,
    sesion,
)

RUTA_RECEPCION = "/api/v1/compras/ordenes/{orden_id}/recepcion"
RUTA_MOVIMIENTOS = "/api/v1/inventario/movimientos"

#: Tipo del aviso de desbloqueo (spec §5) y nombre prohibido (D-15/AC-23).
TIPO_DESBLOQUEADO = "pedido_desbloqueado"
TIPO_PROHIBIDO_OC = "pedido_cobertura"

#: Motivo literal de la publicación de recepción (spec §5.2 de la 028).
MOTIVO_RECEPCION = "recepcion"


# ---------------------------------------------------------------------------
# Mundo de prueba: dos dueños, dos Bodegueros de la sede y uno de otra sede.
# ---------------------------------------------------------------------------


def _crear_usuario(
    motor,
    mundo,
    *,
    rol_id: int,
    correo: str,
    nombre: str,
    apellido: str = "016",
    sede_id: int | None = None,
) -> int:
    """Usuario persistido del departamento del mundo con rol y sede dados."""
    with sesion(motor) as db:
        usuario = Usuario(
            nombre=nombre,
            apellido=apellido,
            correo=correo,
            departamento_id=mundo["departamento_id"],
            rol_id=rol_id,
            sede_id=sede_id,
        )
        db.add(usuario)
        db.commit()
        db.refresh(usuario)
        return usuario.usuario_id


@pytest.fixture
def mundo(motor, dos_instituciones):
    """Padrón de desbloqueo: dos dueños y Bodegueros de la sede y de otra sede."""
    datos = sembrar_mundo_retiro(motor, dos_instituciones, con_stock=False)
    with sesion(motor) as db:
        rol_solicitante_id = db.execute(
            select(Rol.rol_id).where(Rol.nombre_rol == "Solicitante")
        ).scalar_one()

    dueno_2 = _crear_usuario(
        motor,
        datos,
        rol_id=rol_solicitante_id,
        correo="solicitante.dos.016.t9@compustock.cl",
        nombre="Sofía",
        apellido="Dueña",
    )
    bodeguero_2 = _crear_usuario(
        motor,
        datos,
        rol_id=datos["rol_bodeguero_id"],
        correo="bodeguero.dos.016.t9@compustock.cl",
        nombre="Bruno",
        apellido="Bodega",
        sede_id=datos["sede_id"],
    )
    sede_otra = crear_sede(
        motor, institucion_id=datos["inst_propia"], nombre="Sede Norte 016 T9"
    )
    bodeguero_otra_sede = _crear_usuario(
        motor,
        datos,
        rol_id=datos["rol_bodeguero_id"],
        correo="bodeguero.norte.016.t9@compustock.cl",
        nombre="Nora",
        apellido="Norte",
        sede_id=sede_otra,
    )
    bodeguero_actor = datos["usuarios_inst01"]["Bodeguero"]

    return {
        **datos,
        "dueno_1": datos["usuarios_inst01"]["Solicitante"],
        "dueno_2": dueno_2,
        "bodeguero_actor": bodeguero_actor,
        "bodeguero_2": bodeguero_2,
        "bodeguero_otra_sede": bodeguero_otra_sede,
        "bodegueros": {bodeguero_actor, bodeguero_2, bodeguero_otra_sede},
        "sede_otra": sede_otra,
    }


# ---------------------------------------------------------------------------
# Preparación: pedidos, movimientos y órdenes de compra
# ---------------------------------------------------------------------------


def _pedido_en_curso(
    motor, mundo, *, usuario_id: int, cantidad: int = 3
) -> int:
    """Pedido `EnCurso` de la sede del mundo con demanda del producto base."""
    return sembrar_ticket_retiro(
        motor,
        mundo,
        estado="EnCurso",
        usuario_id=usuario_id,
        detalles=[(mundo["producto_id"], cantidad, 0)],
    )


def _stock_sede_id(motor, sede_id: int, producto_id: int) -> int:
    """`stock_sede_id` de `(sede, producto)`; falla si el escenario no lo creó."""
    with sesion(motor) as db:
        return db.execute(
            select(StockSede.stock_sede_id).where(
                StockSede.sede_id == sede_id,
                StockSede.producto_id == producto_id,
            )
        ).scalar_one()


def _admin(mundo):
    """Identidad del Administrador institucional del mundo (actor de compras)."""
    return identidad("Administrador", mundo["departamento_id"], mundo["usuario_id"])


@contextmanager
def _sesiones(motor):
    """Dos sesiones sobre el mismo motor (control y tenant en SQLite)."""
    Fabrica = sessionmaker(autocommit=False, autoflush=False, bind=motor)
    db_control = Fabrica()
    db_tenant = Fabrica()
    try:
        yield db_control, db_tenant
    finally:
        db_control.close()
        db_tenant.close()


def _proveedor(motor, *, rut: str) -> int:
    """Proveedor del catálogo global de prueba."""
    with sesion(motor) as db:
        fila = ProveedorControl(
            rut=rut, razon_social="Proveedor del desbloqueo 016", activo=True
        )
        db.add(fila)
        db.commit()
        db.refresh(fila)
        return fila.proveedor_id


def _crear_orden(motor, mundo, *, proveedor_id: int, cantidad: int) -> int:
    """Crea una OC en `Borrador` por el servicio y devuelve su id."""
    with _sesiones(motor) as (db_control, db_tenant):
        orden = compra_service.crear_orden_compra(
            db_tenant,
            db_control,
            OrdenCompraCrear(
                sede_id=mundo["sede_id"],
                proveedor_id=proveedor_id,
                items=[
                    DetalleOrdenCompraCrear(
                        producto_id=mundo["producto_id"],
                        cantidad_solicitada=cantidad,
                        precio_unitario=Decimal("2.50"),
                    )
                ],
            ),
            _admin(mundo),
        )
        return orden.orden_compra_id


def _emitir(motor, mundo, orden_id: int) -> None:
    """Emite la OC por el servicio (fuera del contexto del bus)."""
    with _sesiones(motor) as (_db_control, db_tenant):
        compra_service.emitir_orden_compra(db_tenant, orden_id, _admin(mundo))


def _facturar(motor, mundo, orden_id: int, numero: str) -> None:
    """Registra la factura de la OC por el servicio."""
    with _sesiones(motor) as (_db_control, db_tenant):
        compra_service.registrar_o_editar_factura(
            db_tenant,
            orden_id,
            FacturaCompraRegistrar(
                numero_factura=numero,
                fecha_factura=date.today(),
                monto_total=Decimal("5.00"),
            ),
            _admin(mundo),
        )


def _cancelar(motor, mundo, orden_id: int) -> None:
    """Cancela la OC emitida por el servicio."""
    with _sesiones(motor) as (_db_control, db_tenant):
        compra_service.cancelar_orden_compra(
            db_tenant,
            orden_id,
            CancelacionOrdenCompra(
                motivo_cancelacion="El proveedor ya no despacha el producto"
            ),
            _admin(mundo),
        )


def _recibir(cliente, orden_id: int):
    """`POST /compras/ordenes/{id}/recepcion` como lo haría el Bodeguero."""
    return cliente.post(RUTA_RECEPCION.format(orden_id=orden_id))


def _movimiento(cliente, *, tipo: str, cantidad: int, stock_sede_id: int):
    """`POST /inventario/movimientos` con el cuerpo del contrato de la 027."""
    return cliente.post(
        RUTA_MOVIMIENTOS,
        json={
            "tipo_movimiento": tipo,
            "cantidad": cantidad,
            "observacion": "Movimiento manual del desbloqueo 016",
            "stock_sede_id": stock_sede_id,
        },
    )


# ---------------------------------------------------------------------------
# Observación de lo persistido
# ---------------------------------------------------------------------------


def _filas(motor, tipo: str | None = None) -> list[Notificacion]:
    """Notificaciones persistidas (opcionalmente por tipo), en orden de inserción."""
    consulta = select(Notificacion).order_by(Notificacion.notificacion_id)
    if tipo is not None:
        consulta = consulta.where(Notificacion.tipo == tipo)
    with sesion(motor) as db:
        return list(db.execute(consulta).scalars().all())


def _pares(filas: list[Notificacion]) -> set[tuple[int, int]]:
    """Pares `(pedido, destinatario)` de las filas del fan-out."""
    return {(fila.ticket_id, fila.usuario_id) for fila in filas}


def _contar_todas(motor) -> int:
    """Total de filas de `notificacion` (todas las instituciones del motor)."""
    with sesion(motor) as db:
        return int(
            db.execute(select(func.count()).select_from(Notificacion)).scalar_one()
        )


def _estado_orden(motor, orden_id: int) -> str | None:
    with sesion(motor) as db:
        orden = db.get(OrdenCompra, orden_id)
        return None if orden is None else orden.estado


def _contar_todo_stock(motor, mundo) -> int:
    """Saldo de la sede del mundo para el producto base (0 si no hay fila)."""
    with sesion(motor) as db:
        fila = db.execute(
            select(StockSede).where(
                StockSede.sede_id == mundo["sede_id"],
                StockSede.producto_id == mundo["producto_id"],
            )
        ).scalar_one_or_none()
        return 0 if fila is None else fila.stock_actual


def _assert_solo_duenos(mundo, filas: list[Notificacion]) -> None:
    """Ningún Bodeguero ni Administrador recibe `pedido_desbloqueado` (AC-10)."""
    destinatarios = {fila.usuario_id for fila in filas}
    assert destinatarios.isdisjoint(mundo["bodegueros"]), (
        "el Bodeguero actor y los demás Bodegueros no reciben el desbloqueo"
    )
    assert mundo["usuario_id"] not in destinatarios, (
        "el Administrador no es destinatario de `pedido_desbloqueado`"
    )
    assert all(fila.actor_usuario_id == mundo["bodeguero_actor"] for fila in filas)


# ---------------------------------------------------------------------------
# AC-9/AC-10: recepción que desbloquea N pedidos de M dueños
# ---------------------------------------------------------------------------


def test_la_recepcion_crea_una_fila_por_pedido_y_dueno_sin_avisar_a_bodegueros(
    motor, mundo
):
    """§5 regla 6/AC-10: N=3 pedidos de M=2 dueños -> tres filas, solo dueños."""
    fijar_stock_sede(motor, mundo, mundo["producto_id"], 0)
    primer_pedido = _pedido_en_curso(
        motor, mundo, usuario_id=mundo["dueno_1"], cantidad=2
    )
    segundo_pedido = _pedido_en_curso(
        motor, mundo, usuario_id=mundo["dueno_1"], cantidad=2
    )
    tercer_pedido = _pedido_en_curso(
        motor, mundo, usuario_id=mundo["dueno_2"], cantidad=1
    )
    proveedor_id = _proveedor(motor, rut="60.000.000-1")
    orden_id = _crear_orden(motor, mundo, proveedor_id=proveedor_id, cantidad=5)
    _emitir(motor, mundo, orden_id)
    _facturar(motor, mundo, orden_id, "FAC-016-T9-REC-UNO")

    with instalar_bus():
        with cliente_rol(motor, mundo, "Bodeguero") as cliente:
            respuesta = _recibir(cliente, orden_id)

    assert respuesta.status_code == 200, respuesta.text
    assert {
        fila["ticket_id"] for fila in respuesta.json()["tickets_desbloqueados"]
    } == {primer_pedido, segundo_pedido, tercer_pedido}

    filas = _filas(motor, TIPO_DESBLOQUEADO)
    assert len(filas) == 3, "una fila por `(pedido, dueño)`, no un agregado"
    assert _pares(filas) == {
        (primer_pedido, mundo["dueno_1"]),
        (segundo_pedido, mundo["dueno_1"]),
        (tercer_pedido, mundo["dueno_2"]),
    }
    assert all(fila.detalle is None for fila in filas)
    assert all(fila.institucion_id == mundo["inst_propia"] for fila in filas)
    _assert_solo_duenos(mundo, filas)
    # La recepción solo emite el aviso de desbloqueo (ningún otro tipo).
    assert _contar_todas(motor) == 3


def test_la_recepcion_sin_pedidos_desbloqueados_no_crea_avisos(motor, mundo):
    """§9.4: sin pedidos que pasen a cubiertos no se crea ninguna fila."""
    proveedor_id = _proveedor(motor, rut="60.000.000-2")
    orden_id = _crear_orden(motor, mundo, proveedor_id=proveedor_id, cantidad=3)
    _emitir(motor, mundo, orden_id)
    _facturar(motor, mundo, orden_id, "FAC-016-T9-REC-SIN-DESBLOQUEO")

    with instalar_bus():
        with cliente_rol(motor, mundo, "Bodeguero") as cliente:
            respuesta = _recibir(cliente, orden_id)

    assert respuesta.status_code == 200, respuesta.text
    assert respuesta.json()["tickets_desbloqueados"] == []
    assert _filas(motor, TIPO_DESBLOQUEADO) == []
    assert _contar_todas(motor) == 0


# ---------------------------------------------------------------------------
# AC-9/AC-10: entrada manual del Bodeguero
# ---------------------------------------------------------------------------


def test_la_entrada_manual_que_cubre_avisa_a_los_duenos(motor, mundo):
    """§9.5/AC-9: la `ENTRADA` que cubre crea una fila por dueño; actores fuera."""
    fijar_stock_sede(motor, mundo, mundo["producto_id"], 0)
    primer_pedido = _pedido_en_curso(
        motor, mundo, usuario_id=mundo["dueno_1"], cantidad=2
    )
    segundo_pedido = _pedido_en_curso(
        motor, mundo, usuario_id=mundo["dueno_2"], cantidad=2
    )
    stock_sede_id = _stock_sede_id(
        motor, mundo["sede_id"], mundo["producto_id"]
    )

    with cliente_rol(motor, mundo, "Bodeguero") as cliente:
        respuesta = _movimiento(
            cliente, tipo="ENTRADA", cantidad=4, stock_sede_id=stock_sede_id
        )

    assert respuesta.status_code == 201, respuesta.text
    assert respuesta.json()["nuevo_stock"] == 4

    filas = _filas(motor, TIPO_DESBLOQUEADO)
    assert _pares(filas) == {
        (primer_pedido, mundo["dueno_1"]),
        (segundo_pedido, mundo["dueno_2"]),
    }
    assert all(fila.detalle is None for fila in filas)
    _assert_solo_duenos(mundo, filas)
    assert _contar_todas(motor) == 2


def test_la_entrada_manual_sin_cobertura_no_crea_avisos(motor, mundo):
    """§9.5: solo avisa a quien **pasa** a cubierto, no a quien ya lo estaba."""
    # El primer pedido ya está cubierto antes de la entrada; el segundo sigue
    # sin estarlo después: ninguno pasa a cubierto y no hay fila nueva.
    fijar_stock_sede(motor, mundo, mundo["producto_id"], 2)
    _pedido_en_curso(motor, mundo, usuario_id=mundo["dueno_1"], cantidad=2)
    _pedido_en_curso(motor, mundo, usuario_id=mundo["dueno_2"], cantidad=3)
    stock_sede_id = _stock_sede_id(
        motor, mundo["sede_id"], mundo["producto_id"]
    )

    with cliente_rol(motor, mundo, "Bodeguero") as cliente:
        respuesta = _movimiento(
            cliente, tipo="ENTRADA", cantidad=1, stock_sede_id=stock_sede_id
        )

    assert respuesta.status_code == 201, respuesta.text
    assert respuesta.json()["nuevo_stock"] == 3
    assert _filas(motor, TIPO_DESBLOQUEADO) == []
    assert _contar_todas(motor) == 0


def test_la_salida_no_calcula_cobertura_ni_crea_avisos(motor, mundo, monkeypatch):
    """§9.5: una `SALIDA` no calcula nada; si lo hiciera, el espía fallaría."""
    fijar_stock_sede(motor, mundo, mundo["producto_id"], 3)
    _pedido_en_curso(motor, mundo, usuario_id=mundo["dueno_1"], cantidad=3)
    stock_sede_id = _stock_sede_id(
        motor, mundo["sede_id"], mundo["producto_id"]
    )

    def _no_debe_calcularse(*_args, **_kwargs):
        raise AssertionError("una SALIDA no debe calcular la cobertura de pedidos")

    monkeypatch.setattr(
        compra_service, "calcular_cobertura_tickets", _no_debe_calcularse
    )

    with cliente_rol(motor, mundo, "Bodeguero") as cliente:
        respuesta = _movimiento(
            cliente, tipo="SALIDA", cantidad=1, stock_sede_id=stock_sede_id
        )

    assert respuesta.status_code == 201, respuesta.text
    assert respuesta.json()["nuevo_stock"] == 2
    assert _filas(motor, TIPO_DESBLOQUEADO) == []
    assert _contar_todas(motor) == 0


# ---------------------------------------------------------------------------
# AC-23: emisión, facturación y cancelación de OC sin aviso
# ---------------------------------------------------------------------------


def test_la_cadena_de_oc_no_crea_avisos_ni_el_tipo_pedido_cobertura(motor, mundo):
    """AC-23/D-15: emitir, facturar y cancelar no escriben en `notificacion`."""
    fijar_stock_sede(motor, mundo, mundo["producto_id"], 0)
    # Un pedido `EnCurso` alcanzable por el plan: la emisión lo cubre en el plan.
    _pedido_en_curso(motor, mundo, usuario_id=mundo["dueno_1"], cantidad=3)
    proveedor_id = _proveedor(motor, rut="60.000.000-3")
    orden_id = _crear_orden(motor, mundo, proveedor_id=proveedor_id, cantidad=3)
    _emitir(motor, mundo, orden_id)
    assert _estado_orden(motor, orden_id) == "Emitida"
    assert _contar_todas(motor) == 0, "la emisión de OC no genera avisos"

    _facturar(motor, mundo, orden_id, "FAC-016-T9-OC")
    assert _estado_orden(motor, orden_id) == "Facturada"
    assert _contar_todas(motor) == 0, "la facturación de OC no genera avisos"

    orden_cancelada = _crear_orden(
        motor, mundo, proveedor_id=proveedor_id, cantidad=2
    )
    _emitir(motor, mundo, orden_cancelada)
    _cancelar(motor, mundo, orden_cancelada)
    assert _estado_orden(motor, orden_cancelada) == "Cancelada"
    assert _contar_todas(motor) == 0, "la cancelación de OC no genera avisos"

    assert TIPO_PROHIBIDO_OC not in notificacion_service.TIPOS_NOTIFICACION
    assert TIPO_PROHIBIDO_OC not in {fila.tipo for fila in _filas(motor)}


# ---------------------------------------------------------------------------
# AC-8: misma transacción y publicación 028 después del commit
# ---------------------------------------------------------------------------


def test_la_publicacion_de_la_recepcion_va_despues_del_commit(motor, mundo):
    """AC-8: un único sobre de la 028 con los dueños desbloqueados."""
    fijar_stock_sede(motor, mundo, mundo["producto_id"], 0)
    pedido = _pedido_en_curso(
        motor, mundo, usuario_id=mundo["dueno_1"], cantidad=3
    )
    proveedor_id = _proveedor(motor, rut="60.000.000-4")
    orden_id = _crear_orden(motor, mundo, proveedor_id=proveedor_id, cantidad=3)
    _emitir(motor, mundo, orden_id)
    _facturar(motor, mundo, orden_id, "FAC-016-T9-PUBLICA")

    with instalar_bus() as bus:
        with cliente_rol(motor, mundo, "Bodeguero") as cliente:
            respuesta = _recibir(cliente, orden_id)

    assert respuesta.status_code == 200, respuesta.text
    assert respuesta.json()["estado"] == "Recibida"
    assert len(bus.publicados) == 1
    sobre = bus.publicados[0]
    assert sobre.motivo == MOTIVO_RECEPCION
    assert sobre.institucion_id == mundo["inst_propia"]
    assert sobre.usuario_ids == frozenset({mundo["dueno_1"]})
    assert "pedidos" in sobre.dominios
    assert "inventario" in sobre.dominios
    assert _pares(_filas(motor, TIPO_DESBLOQUEADO)) == {(pedido, mundo["dueno_1"])}


def test_un_fallo_del_aviso_revierte_la_recepcion_y_no_publica(
    motor, mundo, monkeypatch
):
    """AC-8: el aviso vive antes del `commit`; un fallo no deja stock ni sobre."""
    fijar_stock_sede(motor, mundo, mundo["producto_id"], 0)
    _pedido_en_curso(motor, mundo, usuario_id=mundo["dueno_1"], cantidad=3)
    proveedor_id = _proveedor(motor, rut="60.000.000-5")
    orden_id = _crear_orden(motor, mundo, proveedor_id=proveedor_id, cantidad=3)
    _emitir(motor, mundo, orden_id)
    _facturar(motor, mundo, orden_id, "FAC-016-T9-ROLLBACK")

    real = notificacion_service.crear_desbloqueos
    insertadas: list[int] = []

    def _crear_y_fallar(db, tickets, actor_id):
        filas = real(db, tickets, actor_id)
        insertadas.append(len(filas))
        raise RuntimeError("fallo forzado antes del commit")

    monkeypatch.setattr(
        notificacion_service, "crear_desbloqueos", _crear_y_fallar
    )

    with instalar_bus() as bus:
        with cliente_rol(motor, mundo, "Bodeguero") as cliente:
            respuesta = _recibir(cliente, orden_id)

    assert respuesta.status_code == 500, respuesta.text
    assert insertadas and insertadas[0] == 1, "las filas llegaron a insertarse"
    assert bus.publicados == [], "la 028 no publica si la transacción no confirma"
    assert _filas(motor, TIPO_DESBLOQUEADO) == []
    assert _estado_orden(motor, orden_id) == "Facturada"
    assert _contar_todo_stock(motor, mundo) == 0


def test_el_bus_caido_no_cambia_la_respuesta_ni_borra_las_filas(motor, mundo):
    """AC-11: el fail-open del bus no altera el 200 ni la notificación."""
    fijar_stock_sede(motor, mundo, mundo["producto_id"], 0)
    pedido = _pedido_en_curso(
        motor, mundo, usuario_id=mundo["dueno_1"], cantidad=2
    )
    proveedor_id = _proveedor(motor, rut="60.000.000-6")
    orden_id = _crear_orden(motor, mundo, proveedor_id=proveedor_id, cantidad=2)
    _emitir(motor, mundo, orden_id)
    _facturar(motor, mundo, orden_id, "FAC-016-T9-BUS-CAIDO")

    with instalar_bus(error_al_publicar=RuntimeError("bus caído")):
        with cliente_rol(motor, mundo, "Bodeguero") as cliente:
            respuesta = _recibir(cliente, orden_id)

    assert respuesta.status_code == 200, respuesta.text
    assert respuesta.json()["estado"] == "Recibida"
    assert _pares(_filas(motor, TIPO_DESBLOQUEADO)) == {
        (pedido, mundo["dueno_1"])
    }
    assert _contar_todo_stock(motor, mundo) == 2
