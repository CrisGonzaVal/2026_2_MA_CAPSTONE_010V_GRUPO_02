"""Feature 018: DTO de la lectura de ambito — contrato exacto de campos.

Estas pruebas validan los modelos Pydantic **de forma aislada**, sin pasar por la
ruta: fijan el contrato de campos para que el cableado de la lectura solo tenga
que armar el mapping.

Contrato vigente tras la enmienda 28/Nov/2026 (spec §12, plan §8, D-17):

  * `SedeFiltroRespuesta` -> `sede_id`, `sede_nombre`.
  * `AmbitoInventarioRespuesta` -> **solo** `sedes`.
  * `DepartamentoFiltroRespuesta` **ya no existe**: la lectura no publica
    opciones departamentales y el tipo quedo sin uso.

No hay campos de institucion, usuario, ticket, producto ni stock/agregados, y los
mappings agregados no declaran `from_attributes` porque los arma el servicio a
mano (plan §1.1.1).
"""

from __future__ import annotations

import pytest

from app.schemas import inventario_schema
from app.schemas.inventario_schema import (
    AmbitoInventarioRespuesta,
    SedeFiltroRespuesta,
)

CAMPOS_SEDE = {"sede_id", "sede_nombre"}
CLAVES_AMBITO = {"sedes"}

#: Prefijos/sufijos que el contrato prohibe: ni institucion, ni identidades, ni
#: tickets, ni productos, ni saldos agregados.
PREFIJOS_PROHIBIDOS = (
    "usuario",
    "ticket",
    "producto",
    "stock",
    "sede_rol",
    "role",
    "rol",
    "institucion",
    "correo",
    "email",
    "cantidad",
    "total",
    "critico",
)


def _campos(modelo) -> set[str]:
    return set(modelo.model_fields)


# ===========================================================================
# AC-4/AC-18: fila de sede y cuerpo del ambito
# ===========================================================================


def test_dto_sede_expone_exactamente_id_y_nombre():
    """AC-4: la fila de sede solo entrega lo que el selector necesita."""
    assert _campos(SedeFiltroRespuesta) == CAMPOS_SEDE, sorted(
        _campos(SedeFiltroRespuesta)
    )


def test_dto_ambito_expone_exactamente_sedes():
    """AC-4/AC-18: el cuerpo no lleva ninguna otra coleccion ni agregado."""
    assert _campos(AmbitoInventarioRespuesta) == CLAVES_AMBITO, sorted(
        _campos(AmbitoInventarioRespuesta)
    )


@pytest.mark.parametrize(
    "campo", ["departamentos", "departamento_id", "departamento_nombre"]
)
def test_dto_ambito_no_readmite_campos_departamentales(campo):
    """AC-18/§12: la semantica departamental no reaparece en el DTO."""
    assert campo not in _campos(AmbitoInventarioRespuesta), campo
    assert campo not in _campos(SedeFiltroRespuesta), campo


def test_dto_ambito_no_publica_el_tipo_de_opcion_departamental():
    """AC-18/D-17: `DepartamentoFiltroRespuesta` se retiro por quedar sin uso."""
    assert not hasattr(inventario_schema, "DepartamentoFiltroRespuesta"), (
        "el DTO de opcion departamental no debe reaparecer en inventario_schema"
    )


# ===========================================================================
# AC-4: serializacion del agregado armado a mano por el servicio
# ===========================================================================


def test_dto_ambito_serializa_las_filas_del_mapping_del_servicio():
    """AC-4/plan §1.1.1: el servicio arma mappings y el DTO los publica tal cual."""
    ambito = AmbitoInventarioRespuesta(
        sedes=[
            {"sede_id": 1, "sede_nombre": "Norte"},
            {"sede_id": 2, "sede_nombre": "Sur"},
        ]
    )

    assert ambito.model_dump() == {
        "sedes": [
            {"sede_id": 1, "sede_nombre": "Norte"},
            {"sede_id": 2, "sede_nombre": "Sur"},
        ]
    }


def test_dto_ambito_admite_lista_de_sedes_vacia():
    """AC-4/D-5: la sede inactiva del Bodeguero deja la coleccion vacia."""
    ambito = AmbitoInventarioRespuesta(sedes=[])

    assert ambito.model_dump() == {"sedes": []}


# ===========================================================================
# AC-8/AC-9: nada fuera del contrato pactado
# ===========================================================================


@pytest.mark.parametrize("modelo", [SedeFiltroRespuesta, AmbitoInventarioRespuesta])
def test_dto_no_expone_campos_de_otras_entidades_ni_de_saldo(modelo):
    """AC-4/AC-8: ni usuarios, ni tickets, ni productos/stock, ni agregados."""
    for campo in _campos(modelo):
        assert not campo.startswith(PREFIJOS_PROHIBIDOS), (
            f"{modelo.__name__} expone `{campo}`, fuera del contrato pactado"
        )


@pytest.mark.parametrize("modelo", [SedeFiltroRespuesta, AmbitoInventarioRespuesta])
def test_dto_no_declara_from_attributes(modelo):
    """plan §1.1.1: los mappings agregados los arma el servicio, no el ORM."""
    assert modelo.model_config.get("from_attributes") is not True, (
        f"{modelo.__name__} no debe declarar from_attributes"
    )


def test_dto_ambito_ignora_campos_extra_del_mapping():
    """Contrato aditivo: un mapping con columnas de mas no rompe la respuesta.

    La politica es la predeterminada de Pydantic v2 (`extra="ignore"`): el DTO
    publica exclusivamente los campos pactados, aunque el servicio proyecte alguna
    columna adicional al armar el mapping.
    """
    ambito = AmbitoInventarioRespuesta.model_validate(
        {
            "sedes": [
                {"sede_id": 1, "sede_nombre": "Norte", "activo": True}
            ],
            # Un cliente o un mapping antiguo puede traerlo, pero no se publica.
            "departamentos": [
                {"departamento_id": 10, "departamento_nombre": "Almacen"}
            ],
        }
    )

    assert ambito.model_dump() == {
        "sedes": [{"sede_id": 1, "sede_nombre": "Norte"}]
    }
