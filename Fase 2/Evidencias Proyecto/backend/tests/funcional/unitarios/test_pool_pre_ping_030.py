"""AC-10 (Feature 030): el motor de negocio comprueba la conexion antes de usarla.

Neon gratuito suspende el computo y deja conexiones muertas en el pool. El motor
de negocio activa `pool_pre_ping` para descartarlas antes de entregarlas; el
motor de `/ready` conserva su `NullPool` **sin** `pre_ping`, porque cada sonda
abre y cierra su propia conexion efimera y no debe cambiar de comportamiento.
"""

from sqlalchemy.pool import NullPool

from app.db import database


def test_el_motor_de_negocio_comprueba_la_conexion_antes_de_entregarla():
    """Una conexion muerta por la suspension de Neon no llega a la peticion."""
    assert database.engine.pool._pre_ping is True


def test_el_motor_de_readiness_sigue_con_null_pool():
    """`/ready` no cambia: cada sonda usa una conexion efimera."""
    assert isinstance(database.motor_readiness.pool, NullPool)


def test_el_motor_de_readiness_no_activa_pre_ping():
    """El pre-ping es exclusivo del pool de negocio."""
    assert database.motor_readiness.pool._pre_ping is False
