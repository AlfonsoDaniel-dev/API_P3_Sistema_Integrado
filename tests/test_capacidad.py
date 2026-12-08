"""P3. Capacidad de la línea: ciclo, cuello de botella, takt time y escenarios (R-PRO-06, R-INT-05)."""

import pytest

from bajio import capacidad as cap
from bajio.errores import CantidadInvalidaError


@pytest.fixture
def linea(sistema):
    return sistema.estaciones.listar()


def test_cap01_tiempo_de_una_unidad(linea):
    assert cap.tiempo_unidad(linea) == 50


def test_cap02_cuello_estandar_es_soldadura(linea):
    assert cap.cuello_botella(linea) == ("EST-03", 12)


@pytest.mark.parametrize("n, continuo, secuencial", [
    (0, 0, 0), (1, 50, 50), (20, 278, 1000), (41, 530, 2050), (75, 938, 3750),
    (76, 950, 3800), (100, 1238, 5000)])
def test_cap03_tiempos_casos_borde(linea, n, continuo, secuencial):
    """CA3, CA5, CA6 y CA8: los siete casos borde calculados a mano en el acta del P3."""
    assert cap.tiempo_flujo_continuo(linea, n) == continuo
    assert cap.tiempo_lote_secuencial(linea, n) == secuencial


def test_cap04_cantidad_negativa(linea):
    with pytest.raises(CantidadInvalidaError):
        cap.tiempo_flujo_continuo(linea, -1)


def test_cap05_segunda_soldadora_mueve_el_cuello_a_pintura(linea):
    """Teoría de restricciones: con dos soldadoras el ciclo baja de 12 a 10 min, no a 6."""
    assert cap.cuello_botella(linea, {"EST-03": 2}) == ("EST-04", 10)
    assert cap.tiempo_flujo_continuo(linea, 20, {"EST-03": 2}) == 240


def test_cap06_utilizacion(linea):
    u = cap.utilizacion(linea)
    assert u["EST-03"] == 1.0
    assert round(u["EST-06"], 3) == 0.417


def test_cap07_unidades_en_un_turno(linea):
    """Un turno de 480 min produce 36 gabinetes en flujo continuo: (480 − 50) // 12 + 1."""
    assert cap.unidades_en(linea, 480) == 36
    assert cap.unidades_en(linea, 49) == 0


def test_cap08_takt_time(linea):
    """Supuesto: 5 turnos de 480 min para 20 gabinetes; takt de 120 min, ciclo de 12 min."""
    assert cap.takt_time(5 * 480, 20) == 120
    with pytest.raises(CantidadInvalidaError):
        cap.takt_time(480, 0)


def test_cap09_unidades_prometibles(sistema, linea):
    """R-INT-05: en un turno la línea limita a 36; en tres turnos el material limita a 75."""
    material = sistema.lista.capacidad_por_material("GAB-400")
    assert cap.unidades_prometibles(material, linea, 480) == 36
    assert cap.unidades_prometibles(material, linea, 3 * 480) == 75


def test_cap10_turnos_necesarios():
    assert (cap.turnos_necesarios(278), cap.turnos_necesarios(1000), cap.turnos_necesarios(0)) == (1, 3, 0)
