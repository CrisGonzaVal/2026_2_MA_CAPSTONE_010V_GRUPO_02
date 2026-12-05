"""(Feature 009, T6): contrato del read model `obtener_dashboard_analitico`.

Seam bajo prueba: la funcion publica de `app.services.dashboard_service` sobre un
motor SQLite en memoria. Como en `test_ambito_institucional_008.py`, la suite es
de **servicio** y no de HTTP: aqui se fija el contrato que T7 consumira desde el
router. Las respuestas HTTP equivalentes (200/401/403, response_model, OpenAPI)
se prueban en `tests/api/test_dashboard_analitico.py`, que queda rojo hasta que
T7 publique la ruta.

Las expectativas se derivan de las decisiones D-1..D-5 de la spec
(`docs/spec/features/009-dashboard-analitico-alertas/spec.md`):

  * unidades en stock: escalar global unico para Superadmin, por institucion para
    el resto (D-4 #1);
  * tickets activos: excluye solo el nombre literal "Cerrado" y respeta el
    alcance de tickets por rol (D-4 #2);
  * departamentos: por PK, incluidos los que no tienen inventario (D-4 #3);
  * alertas: filas criticas con `stock_actual <= stock_minimo`, y el KPI equivale
    a `len(alertas)` (D-1/D-4 #4/AC-5);
  * actividad: disponible para Superadmin/Administrador/Bodeguero, con orden
    `fecha DESC, id DESC` y limite 10; para Solicitante, `False` y lista vacia
    (D-5/AC-10);
  * ambito irresoluble para rol limitado: **403** (D-3/AC-11).
"""

from __future__ import annotations

from datetime import datetime

import pytest
from fastapi import HTTPException
from sqlalchemy.orm import Session, sessionmaker

from app.models import (
    Categoria,
    Departamento,
    EstadoTicket,
    Institucion,
    MovimientoInventario,
    Prioridad,
    Producto,
    Rol,
    Sede,
    StockSede,
    Ticket,
    Usuario,
)
from app.services import ambito_service, dashboard_service
from app.services.auth_service import IdentidadAutenticada

#: Stock minimo del producto "Papel Bond" y sus filas de borde (M-1/M/M+1).
M_PAPEL = 10


def _identidad(
    rol: str,
    departamento_id: int | None,
    usuario_id: int = 9999,
    sede_id: int | None = None,
) -> IdentidadAutenticada:
    """Identidad autenticada con el rol, el departamento, el usuario y la sede.

    El usuario no se persiste: la autorizacion solo lee `usuario.rol.nombre_rol`
    y `usuario.departamento_id -> departamento` por ORM, igual que en el resto de
    la suite. `sede_id` puebla `usuario.sede_id`, la sede operativa del Bodeguero
    (enmienda 009 §10, D-8).
    """
    usuario = Usuario(
        usuario_id=usuario_id,
        nombre="Sonda",
        apellido="Servicio",
        correo="sonda.servicio@compustock.cl",
        departamento_id=departamento_id,
        rol_id=1,
    )
    usuario.rol = Rol(nombre_rol=rol)
    if sede_id is not None:
        usuario.sede_id = sede_id
    return IdentidadAutenticada(usuario=usuario, sub="sub-dashboard-servicio")


@pytest.fixture
def escenario(motor):
    """Dos instituciones con valores distinguibles por cada regla del KPI.

    INSTA "Instituto Alfa":
      * departamentos "Operaciones", "Bodega", "Archivo" y "Sin Inventario"
        (vacio) => 4 registros (AC-3).
      * "Papel Bond" (minimo 10) con filas 9 (M-1), 10 (M) y 11 (M+1) (AC-4).
      * "Insumo Cero" (minimo 0) con una fila 0 (AC-4).
      * "Producto Sin Inventario" (minimo 5) sin filas (AC-4).
      * tickets con estados "Cerrado", "cerrado", "CERRADO", "EnCurso",
        "Cancelado" y "Anulado" (AC-2; la 013 excluye los dos nombres literales
        terminales). Los tickets llevan la instantanea `ticket.sede_id` de la
        011: Operaciones (2 activos), Bodega (1 activo) y uno con `sede_id` nulo.
      => unidades 9+10+11+0 = 30; departamentos 4; alertas 3; tickets activos 4.

    INSTB "Instituto Beta":
      * "Operaciones" homonimo de INSTA (AC-3) y "Papel Bond" homonimo (minimo
        10) con una fila 3 (AC-4).
      * un ticket activo en su sede.
      => unidades 3; departamentos 1; alertas 1.

    El tercer solicitante `solic3_a` vive en "Bodega" y no tiene tickets por
    defecto: las pruebas de exclusion entre departamentos siembran los suyos.
    """
    db = sessionmaker(bind=motor)()
    try:
        inst_a = Institucion(institucion_id="INSTA", nombre="Instituto Alfa")
        inst_b = Institucion(institucion_id="INSTB", nombre="Instituto Beta")
        db.add_all([inst_a, inst_b])
        db.flush()

        roles: dict[str, Rol] = {}
        for nombre in ("Superadmin", "Administrador", "Bodeguero", "Solicitante"):
            rol = Rol(nombre_rol=nombre, descripcion=f"Rol {nombre}")
            db.add(rol)
            db.flush()
            roles[nombre] = rol

        def departamento(nombre: str, institucion_id: str) -> Departamento:
            dep = Departamento(
                nombre_dep=nombre, descripcion=nombre, institucion_id=institucion_id
            )
            db.add(dep)
            db.flush()
            return dep

        dep_op_a = departamento("Operaciones", "INSTA")
        dep_bod_a = departamento("Bodega", "INSTA")
        dep_arc_a = departamento("Archivo", "INSTA")
        dep_vacia_a = departamento("Sin Inventario", "INSTA")
        dep_op_b = departamento("Operaciones", "INSTB")

        def usuario(nombre: str, rol: str, departamento_id: int) -> Usuario:
            u = Usuario(
                nombre=nombre,
                apellido="Escenario",
                correo=f"{nombre.lower()}.{rol.lower()}@compustock.cl",
                departamento_id=departamento_id,
                rol_id=roles[rol].rol_id,
            )
            db.add(u)
            db.flush()
            return u

        admin_a = usuario("Ada", "Administrador", dep_op_a.departamento_id)
        solic1_a = usuario("Sol", "Solicitante", dep_op_a.departamento_id)
        solic2_a = usuario("Dos", "Solicitante", dep_op_a.departamento_id)
        solic3_a = usuario("Tres", "Solicitante", dep_bod_a.departamento_id)
        admin_b = usuario("Beto", "Administrador", dep_op_b.departamento_id)

        def categoria(institucion_id: str) -> Categoria:
            cat = Categoria(
                nombre_cat="Papeleria",
                descripcion_cat="Papeleria",
                institucion_id=institucion_id,
            )
            db.add(cat)
            db.flush()
            return cat

        cat_a = categoria("INSTA")
        cat_b = categoria("INSTB")

        def producto(nombre: str, stock_minimo: int, cat: Categoria) -> Producto:
            prod = Producto(
                nombre=nombre,
                descripcion=nombre,
                unidad_medida="UNIDAD",
                stock_minimo=stock_minimo,
                categoria_id=cat.categoria_id,
                institucion_id=cat.institucion_id,
            )
            db.add(prod)
            db.flush()
            return prod

        papel_a = producto("Papel Bond", M_PAPEL, cat_a)
        cero_a = producto("Insumo Cero", 0, cat_a)
        producto("Producto Sin Inventario", 5, cat_a)
        papel_b = producto("Papel Bond", M_PAPEL, cat_b)

        # Feature 026: el saldo vigente vive unicamente por sede. Se crea una
        # sede por departamento y las filas de stock equivalentes; ya no hay
        # filas legadas de `inventario`.
        def sede(nombre: str, dep: Departamento, institucion_id: str) -> Sede:
            fila = Sede(nombre=nombre, institucion_id=institucion_id)
            db.add(fila)
            db.flush()
            dep.sede_id = fila.sede_id
            db.flush()
            return fila

        sede_op_a = sede("Operaciones", dep_op_a, "INSTA")
        sede_bod_a = sede("Bodega", dep_bod_a, "INSTA")
        sede_arc_a = sede("Archivo", dep_arc_a, "INSTA")
        sede("Sin Inventario", dep_vacia_a, "INSTA")
        sede_op_b = sede("Operaciones", dep_op_b, "INSTB")

        def stock_por_sede(prod: Producto, sde: Sede, stock: int) -> StockSede:
            fila = StockSede(
                stock_actual=stock,
                sede_id=sde.sede_id,
                producto_id=prod.producto_id,
                institucion_id=prod.institucion_id,
            )
            db.add(fila)
            db.flush()
            return fila

        stock_papel_op_a = stock_por_sede(papel_a, sede_op_a, M_PAPEL - 1)
        stock_papel_bod_a = stock_por_sede(papel_a, sede_bod_a, M_PAPEL)
        stock_por_sede(papel_a, sede_arc_a, M_PAPEL + 1)
        stock_por_sede(cero_a, sede_op_a, 0)
        stock_papel_b = stock_por_sede(papel_b, sede_op_b, 3)

        prioridad = Prioridad(nombre="ALTA", descripcion="Prioridad alta")
        db.add(prioridad)
        db.flush()

        estados: dict[str, EstadoTicket] = {}
        for nombre in (
            "Cerrado",
            "cerrado",
            "CERRADO",
            "EnCurso",
            "Cancelado",
            "Anulado",
        ):
            estado = EstadoTicket(nombre=nombre, descripcion=nombre)
            db.add(estado)
            db.flush()
            estados[nombre] = estado

        def ticket(
            u: Usuario,
            estado_nombre: str,
            institucion_id: str,
            sede_id: int | None = None,
        ) -> Ticket:
            t = Ticket(
                usuario_id=u.usuario_id,
                prioridad_id=prioridad.prioridad_id,
                estado_id=estados[estado_nombre].estado_id,
                asunto=f"Ticket {estado_nombre}",
                descripcion="Sembrado para el escenario de servicio.",
                institucion_id=institucion_id,
                sede_id=sede_id,
            )
            db.add(t)
            db.flush()
            return t

        # Instantanea de sede (011): Operaciones 2 activos, Bodega 1 activo y un
        # ticket con `sede_id` nulo que solo debe contar al Administrador.
        ticket(solic1_a, "EnCurso", "INSTA", sede_op_a.sede_id)
        ticket(solic1_a, "Cerrado", "INSTA", sede_op_a.sede_id)
        ticket(solic1_a, "cerrado", "INSTA", sede_op_a.sede_id)
        ticket(solic2_a, "CERRADO", "INSTA", sede_bod_a.sede_id)
        ticket(solic2_a, "Anulado", "INSTA", sede_op_a.sede_id)
        ticket(solic2_a, "Cancelado", "INSTA", None)
        ticket(admin_b, "EnCurso", "INSTB", sede_op_b.sede_id)
        db.commit()

        return {
            "dep_op_a": dep_op_a.departamento_id,
            "dep_bod_a": dep_bod_a.departamento_id,
            "dep_op_b": dep_op_b.departamento_id,
            "dep_vacia_a": dep_vacia_a.departamento_id,
            "admin_a": admin_a.usuario_id,
            "solic1_a": solic1_a.usuario_id,
            "solic2_a": solic2_a.usuario_id,
            "solic3_a": solic3_a.usuario_id,
            "prioridad_id": prioridad.prioridad_id,
            "estado_ids": {
                nombre: estado.estado_id for nombre, estado in estados.items()
            },
            "producto_papel_a": papel_a.producto_id,
            "producto_papel_b": papel_b.producto_id,
            "sede_op_a": sede_op_a.sede_id,
            "sede_bod_a": sede_bod_a.sede_id,
            "sede_op_b": sede_op_b.sede_id,
            "stock_sede_papel_op_a": stock_papel_op_a.stock_sede_id,
            "stock_sede_papel_bod_a": stock_papel_bod_a.stock_sede_id,
            "stock_sede_papel_b": stock_papel_b.stock_sede_id,
        }
    finally:
        db.close()


# ---------------------------------------------------------------------------
# AC-13/AC-1: sin datos
# ---------------------------------------------------------------------------


def test_sin_datos_devuelve_ceros_y_listas_vacias(motor):
    """Sin filas, el servicio responde KPI en cero y listas vacias (AC-1/AC-13)."""
    db = sessionmaker(bind=motor)()
    try:
        resultado = dashboard_service.obtener_dashboard_analitico(
            db, _identidad("Superadmin", None)
        )
    finally:
        db.close()

    assert resultado.kpi.model_dump() == {
        "unidades_en_stock": 0,
        "tickets_activos": 0,
        "total_departamentos": 0,
        "total_alertas": 0,
    }
    assert resultado.alertas == []
    assert resultado.actividad_disponible is True
    assert resultado.actividad_movimientos == []


# ---------------------------------------------------------------------------
# AC-1: unidades en stock por ambito
# ---------------------------------------------------------------------------


def test_unidades_en_stock_suma_solo_el_ambito(motor, escenario):
    """AC-1/AC-8: la suma no cruza instituciones y el global es un unico escalar."""
    db = sessionmaker(bind=motor)()
    try:
        insta = dashboard_service.obtener_dashboard_analitico(
            db, _identidad("Administrador", escenario["dep_op_a"])
        )
        instb = dashboard_service.obtener_dashboard_analitico(
            db, _identidad("Administrador", escenario["dep_op_b"])
        )
        global_ = dashboard_service.obtener_dashboard_analitico(
            db, _identidad("Superadmin", None)
        )
    finally:
        db.close()

    assert insta.kpi.unidades_en_stock == 30
    assert instb.kpi.unidades_en_stock == 3
    assert isinstance(global_.kpi.unidades_en_stock, int)
    assert global_.kpi.unidades_en_stock == 33


# ---------------------------------------------------------------------------
# AC-2: tickets activos
# ---------------------------------------------------------------------------


def test_tickets_activos_excluye_solo_el_nombre_literal(motor, escenario):
    """AC-2: solo "Cerrado" y "Anulado" exactos se excluyen; otro casing cuenta.

    INSTA tiene 7 tickets y 4 activos: "Cerrado"/"Anulado" se excluyen por
    nombre literal (013 D-12/AC-22) y el "Cancelado" con `sede_id` nulo si
    cuenta al Administrador.
    """
    db = sessionmaker(bind=motor)()
    try:
        insta = dashboard_service.obtener_dashboard_analitico(
            db, _identidad("Administrador", escenario["dep_op_a"])
        )
    finally:
        db.close()

    assert insta.kpi.tickets_activos == 4


def test_tickets_activos_solicitante_cuenta_los_de_su_departamento(motor, escenario):
    """AC-20/D-9: el Solicitante cuenta los tickets del departamento actual del autor.

    Sol y Dos comparten "Operaciones": 4 activos (EnCurso, "cerrado", "CERRADO",
    "Cancelado"), incluidos los de colegas; "Cerrado"/"Anulado" no cuentan.
    """
    db = sessionmaker(bind=motor)()
    try:
        insta = dashboard_service.obtener_dashboard_analitico(
            db,
            _identidad("Solicitante", escenario["dep_op_a"], escenario["solic1_a"]),
        )
    finally:
        db.close()

    assert insta.kpi.tickets_activos == 4


def test_tickets_activos_solicitante_incluye_otros_roles_y_excluye_otro_departamento(
    motor, escenario
):
    """AC-20/AC-23: incluye autores de otros roles del departamento, no otros departamentos.

    Se suma un ticket activo de la Administradora de "Operaciones" (mismo
    departamento => 5) y otro de una Solicitante de "Bodega" (otro departamento
    => excluido).
    """
    db = sessionmaker(bind=motor)()
    try:
        for usuario_id, sede_id in (
            (escenario["admin_a"], escenario["sede_op_a"]),
            (escenario["solic3_a"], escenario["sede_bod_a"]),
        ):
            db.add(
                Ticket(
                    usuario_id=usuario_id,
                    prioridad_id=escenario["prioridad_id"],
                    estado_id=escenario["estado_ids"]["EnCurso"],
                    asunto="Ticket activo del escenario de alcance",
                    descripcion="Sembrado para el alcance del Solicitante.",
                    institucion_id="INSTA",
                    sede_id=sede_id,
                )
            )
        db.commit()

        insta = dashboard_service.obtener_dashboard_analitico(
            db,
            _identidad("Solicitante", escenario["dep_op_a"], escenario["solic1_a"]),
        )
    finally:
        db.close()

    assert insta.kpi.tickets_activos == 5


# ---------------------------------------------------------------------------
# AC-3: departamentos por PK
# ---------------------------------------------------------------------------


def test_departamentos_cuenta_por_pk_incluido_sin_inventario(motor, escenario):
    """AC-3: se cuentan registros de departamento, incluido uno sin inventario."""
    db = sessionmaker(bind=motor)()
    try:
        insta = dashboard_service.obtener_dashboard_analitico(
            db, _identidad("Administrador", escenario["dep_op_a"])
        )
        global_ = dashboard_service.obtener_dashboard_analitico(
            db, _identidad("Superadmin", None)
        )
    finally:
        db.close()

    assert insta.kpi.total_departamentos == 4
    assert global_.kpi.total_departamentos == 5


# ---------------------------------------------------------------------------
# AC-4/AC-5: alertas por fila y KPI == len(alertas)
# ---------------------------------------------------------------------------


def test_alertas_por_fila_y_kpi_igual_al_listado(motor, escenario):
    """AC-4/AC-5: critico es `stock_actual <= stock_minimo` por fila; M+1 queda fuera."""
    db = sessionmaker(bind=motor)()
    try:
        insta = dashboard_service.obtener_dashboard_analitico(
            db, _identidad("Administrador", escenario["dep_op_a"])
        )
        global_ = dashboard_service.obtener_dashboard_analitico(
            db, _identidad("Superadmin", None)
        )
    finally:
        db.close()

    claves = {
        (a.producto_nombre, a.sede_nombre, a.stock_actual)
        for a in insta.alertas
    }
    assert claves == {
        ("Papel Bond", "Operaciones", 9),
        ("Papel Bond", "Bodega", 10),
        ("Insumo Cero", "Operaciones", 0),
    }
    assert insta.kpi.total_alertas == len(insta.alertas) == 3
    assert global_.kpi.total_alertas == len(global_.alertas) == 4


def test_alerta_incluye_minimo_cero_y_atribucion_global(motor, escenario):
    """AC-4/AC-7: una fila con stock 0 y minimo 0 es critica; Superadmin atribuye."""
    db = sessionmaker(bind=motor)()
    try:
        global_ = dashboard_service.obtener_dashboard_analitico(
            db, _identidad("Superadmin", None)
        )
    finally:
        db.close()

    cero = next(
        a for a in global_.alertas if a.producto_nombre == "Insumo Cero"
    )
    assert cero.stock_actual == 0
    assert cero.stock_minimo == 0

    papel = [a for a in global_.alertas if a.producto_nombre == "Papel Bond"]
    assert {a.producto_id for a in papel} == {
        escenario["producto_papel_a"],
        escenario["producto_papel_b"],
    }
    assert {a.institucion_id for a in papel} == {"INSTA", "INSTB"}
    assert {a.institucion_nombre for a in papel} == {
        "Instituto Alfa",
        "Instituto Beta",
    }

    assert "Producto Sin Inventario" not in {a.producto_nombre for a in global_.alertas}


# ---------------------------------------------------------------------------
# AC-6/AC-7: actividad (orden, limite, atribucion)
# ---------------------------------------------------------------------------


def test_actividad_ordena_por_fecha_y_id_descendente_con_limite(motor, escenario):
    """AC-6: solo las diez mas recientes, `fecha DESC` y desempate `id DESC`."""
    db = sessionmaker(bind=motor)()
    try:
        stock_sede_id = escenario["stock_sede_papel_op_a"]
        nueva = datetime(2026, 3, 10, 9, 0, 0)
        media = datetime(2026, 2, 10, 9, 0, 0)
        vieja = datetime(2026, 1, 10, 9, 0, 0)

        def sembrar(fecha: datetime) -> int:
            mov = MovimientoInventario(
                tipo_movimiento="ENTRADA",
                cantidad=1,
                fecha_movimiento=fecha,
                observacion="Sembrado para la actividad",
                stock_sede_id=stock_sede_id,
            )
            db.add(mov)
            db.flush()
            return mov.movimiento_id

        nuevas = [sembrar(nueva) for _ in range(6)]
        medias = [sembrar(media) for _ in range(3)]
        viejas = [sembrar(vieja) for _ in range(3)]
        db.commit()

        resultado = dashboard_service.obtener_dashboard_analitico(
            db, _identidad("Administrador", escenario["dep_op_a"])
        )
        solicitante = dashboard_service.obtener_dashboard_analitico(
            db,
            _identidad("Solicitante", escenario["dep_op_a"], escenario["solic1_a"]),
        )
    finally:
        db.close()

    ids = [m.movimiento_id for m in resultado.actividad_movimientos]
    esperado = sorted(nuevas, reverse=True) + sorted(medias, reverse=True) + [max(viejas)]
    assert ids == esperado
    assert len(ids) == 10

    fechas = [m.fecha_movimiento for m in resultado.actividad_movimientos]
    assert fechas == sorted(fechas, reverse=True)

    assert solicitante.actividad_disponible is False
    assert solicitante.actividad_movimientos == []


# ---------------------------------------------------------------------------
# Enmienda 009 §10 (D-8..D-12): alcance por sede del Bodeguero y por
# departamento/sede del Solicitante
# ---------------------------------------------------------------------------


def _sembrar_movimiento(
    db: Session,
    stock_sede_id: int,
    fecha: datetime,
    *,
    observacion: str = "Sembrado para el alcance por sede",
) -> int:
    """Inserta una fila de auditoria con fecha explicita y devuelve su id."""
    movimiento = MovimientoInventario(
        tipo_movimiento="ENTRADA",
        cantidad=1,
        fecha_movimiento=fecha,
        observacion=observacion,
        stock_sede_id=stock_sede_id,
    )
    db.add(movimiento)
    db.flush()
    return movimiento.movimiento_id


def test_bodeguero_ve_su_sede_en_los_cinco_bloques(motor, escenario):
    """AC-17/AC-18/AC-19: unidades, tickets, departamentos, alertas y actividad de su sede.

    Sede Operaciones: 9 unidades, 2 tickets activos (EnCurso y "cerrado"; fuera
    "Cerrado", "Anulado", el "CERRADO" de Bodega y el de `sede_id` nulo), 1
    departamento y 2 alertas. La actividad solo trae los movimientos de la sede,
    ordenados por fecha descendente; no los de Bodega ni los de INSTB.
    """
    db = sessionmaker(bind=motor)()
    try:
        propio_viejo = _sembrar_movimiento(
            db, escenario["stock_sede_papel_op_a"], datetime(2026, 6, 1, 9, 0, 0)
        )
        propio_nuevo = _sembrar_movimiento(
            db, escenario["stock_sede_papel_op_a"], datetime(2026, 6, 2, 9, 0, 0)
        )
        _sembrar_movimiento(
            db, escenario["stock_sede_papel_bod_a"], datetime(2026, 6, 3, 9, 0, 0)
        )
        _sembrar_movimiento(
            db, escenario["stock_sede_papel_b"], datetime(2026, 6, 4, 9, 0, 0)
        )
        db.commit()

        resultado = dashboard_service.obtener_dashboard_analitico(
            db,
            _identidad(
                "Bodeguero",
                escenario["dep_op_a"],
                sede_id=escenario["sede_op_a"],
            ),
        )
    finally:
        db.close()

    assert resultado.kpi.model_dump() == {
        "unidades_en_stock": 9,
        "tickets_activos": 2,
        "total_departamentos": 1,
        "total_alertas": 2,
    }
    assert resultado.kpi.total_alertas == len(resultado.alertas) == 2
    assert {a.sede_id for a in resultado.alertas} == {escenario["sede_op_a"]}
    assert {(a.producto_nombre, a.stock_actual) for a in resultado.alertas} == {
        ("Papel Bond", M_PAPEL - 1),
        ("Insumo Cero", 0),
    }

    assert resultado.actividad_disponible is True
    assert [m.movimiento_id for m in resultado.actividad_movimientos] == [
        propio_nuevo,
        propio_viejo,
    ]
    assert {m.sede_id for m in resultado.actividad_movimientos} == {
        escenario["sede_op_a"]
    }


def test_bodeguero_de_la_sede_bodega_no_ve_la_sede_operaciones(motor, escenario):
    """AC-17/AC-18/AC-23: el recorte por sede tambien funciona en la otra sede.

    Sede Bodega: 10 unidades, 1 ticket activo ("CERRADO"; el "Cancelado" tiene
    `sede_id` nulo y los activos de Operaciones son de otra sede), 1
    departamento y 1 alerta (Papel 10 = minimo).
    """
    db = sessionmaker(bind=motor)()
    try:
        resultado = dashboard_service.obtener_dashboard_analitico(
            db,
            _identidad(
                "Bodeguero",
                escenario["dep_bod_a"],
                sede_id=escenario["sede_bod_a"],
            ),
        )
    finally:
        db.close()

    assert resultado.kpi.model_dump() == {
        "unidades_en_stock": 10,
        "tickets_activos": 1,
        "total_departamentos": 1,
        "total_alertas": 1,
    }
    assert {a.sede_id for a in resultado.alertas} == {escenario["sede_bod_a"]}
    assert resultado.actividad_disponible is True
    assert resultado.actividad_movimientos == []


def test_bodeguero_sin_sede_devuelve_dto_vacio(motor, escenario):
    """AC-24/D-12: Bodeguero sin sede => DTO vacio, sin `IS NULL` ni institucion.

    La institucion se resuelve por su departamento, pero los cuatro KPI quedan en
    cero, sin alertas ni actividad; `actividad_disponible` sigue `True` con lista
    vacia. El movimiento sembrado en la institucion no se filtra.
    """
    db = sessionmaker(bind=motor)()
    try:
        _sembrar_movimiento(
            db, escenario["stock_sede_papel_op_a"], datetime(2026, 6, 1, 9, 0, 0)
        )
        db.commit()

        resultado = dashboard_service.obtener_dashboard_analitico(
            db,
            _identidad("Bodeguero", escenario["dep_op_a"], sede_id=None),
        )
    finally:
        db.close()

    assert resultado.kpi.model_dump() == {
        "unidades_en_stock": 0,
        "tickets_activos": 0,
        "total_departamentos": 0,
        "total_alertas": 0,
    }
    assert resultado.alertas == []
    assert resultado.actividad_disponible is True
    assert resultado.actividad_movimientos == []


def test_bodeguero_con_sede_e_institucion_irresoluble_responde_403(motor, escenario):
    """AC-24/AC-11: la institucion no resuelta precede a la sede y responde 403."""
    db = sessionmaker(bind=motor)()
    try:
        with pytest.raises(HTTPException) as excinfo:
            dashboard_service.obtener_dashboard_analitico(
                db,
                _identidad(
                    "Bodeguero", None, sede_id=escenario["sede_op_a"]
                ),
            )
    finally:
        db.close()

    assert excinfo.value.status_code == 403


def test_solicitante_ve_unidades_y_alertas_de_la_sede_de_su_departamento(
    motor, escenario
):
    """AC-21/D-9/D-10: stock/alertas de la sede del departamento; departamentos = 1.

    El Solicitante de "Operaciones" recibe 9 unidades y 2 alertas de la sede
    Operaciones (no 30/3 institucionales), `total_departamentos=1` (su propio
    departamento, no los cuatro de la institucion) y no consulta actividad.
    """
    db = sessionmaker(bind=motor)()
    try:
        resultado = dashboard_service.obtener_dashboard_analitico(
            db,
            _identidad(
                "Solicitante", escenario["dep_op_a"], escenario["solic1_a"]
            ),
        )
    finally:
        db.close()

    assert resultado.kpi.model_dump() == {
        "unidades_en_stock": 9,
        "tickets_activos": 4,
        "total_departamentos": 1,
        "total_alertas": 2,
    }
    assert resultado.kpi.total_alertas == len(resultado.alertas) == 2
    assert {a.sede_id for a in resultado.alertas} == {escenario["sede_op_a"]}
    assert escenario["producto_papel_b"] not in {
        a.producto_id for a in resultado.alertas
    }
    assert resultado.actividad_disponible is False
    assert resultado.actividad_movimientos == []


def test_solicitante_departamento_sin_sede_responde_409(motor, escenario):
    """AC-24/D-12: departamento sin sede => 409 con el detail de stock/alertas.

    No es un 409 de la lectura de tickets: el departamento resuelve institucion,
    pero no la sede de `stock_sede`, asi que no se devuelve un 200 parcial con
    ceros ni se cae a la institucion.
    """
    db = sessionmaker(bind=motor)()
    try:
        departamento = Departamento(
            nombre_dep="Sin Sede",
            descripcion="Departamento sin sede para el borde 409",
            institucion_id="INSTA",
        )
        db.add(departamento)
        db.commit()
        db.refresh(departamento)

        with pytest.raises(HTTPException) as excinfo:
            dashboard_service.obtener_dashboard_analitico(
                db,
                _identidad("Solicitante", departamento.departamento_id),
            )
    finally:
        db.close()

    assert excinfo.value.status_code == 409
    assert excinfo.value.detail == (
        "El departamento del solicitante no tiene una sede asignada"
    )


def test_administrador_conserva_alcance_institucional_con_dos_sedes(
    motor, escenario
):
    """AC-22: el Administrador conserva la institucion en los cinco bloques.

    30 unidades, 4 tickets activos (incluido el "Cancelado" con `sede_id` nulo),
    4 departamentos y 3 alertas de las dos sedes; la actividad incluye
    movimientos de ambas sedes y de ningun otro sitio.
    """
    db = sessionmaker(bind=motor)()
    try:
        movimiento_op = _sembrar_movimiento(
            db, escenario["stock_sede_papel_op_a"], datetime(2026, 6, 2, 9, 0, 0)
        )
        movimiento_bod = _sembrar_movimiento(
            db, escenario["stock_sede_papel_bod_a"], datetime(2026, 6, 2, 9, 0, 0)
        )
        db.commit()

        resultado = dashboard_service.obtener_dashboard_analitico(
            db, _identidad("Administrador", escenario["dep_op_a"])
        )
    finally:
        db.close()

    assert resultado.kpi.model_dump() == {
        "unidades_en_stock": 30,
        "tickets_activos": 4,
        "total_departamentos": 4,
        "total_alertas": 3,
    }
    assert {a.sede_id for a in resultado.alertas} == {
        escenario["sede_op_a"],
        escenario["sede_bod_a"],
    }
    assert {m.movimiento_id for m in resultado.actividad_movimientos} == {
        movimiento_op,
        movimiento_bod,
    }


# ---------------------------------------------------------------------------
# AC-11: ambito irresoluble de un rol limitado
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("rol", ["Administrador", "Bodeguero", "Solicitante"])
def test_ambito_irresoluble_responde_403(motor, escenario, rol):
    """AC-11: un rol limitado sin institucion resoluble recibe 403, nunca global."""
    db = sessionmaker(bind=motor)()
    try:
        with pytest.raises(HTTPException) as excinfo:
            dashboard_service.obtener_dashboard_analitico(
                db, _identidad(rol, None)
            )
    finally:
        db.close()

    assert excinfo.value.status_code == 403


def test_alcance_institucional_global_para_superadmin(motor):
    """D-3: solo Superadmin resuelve `None` (alcance global); no exige institucion."""
    db = sessionmaker(bind=motor)()
    try:
        assert (
            ambito_service.alcance_institucional(db, _identidad("Superadmin", None))
            is None
        )
    finally:
        db.close()
