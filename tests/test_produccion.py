"""P3. Lista de materiales, órdenes y liberación todo o nada (R-PRO-01 a R-PRO-05, R-PRO-07)."""

import pytest

from bajio.errores import (
    CantidadInvalidaError,
    EntidadNoEncontradaError,
    MaterialInsuficienteError,
    ProductoSinListaError,
    TransicionInvalidaError,
)
from bajio.produccion import GestorOrdenes, TRANSICIONES_ORDEN, ESTADOS_ORDEN


def test_pro01_requerimientos_ped0101(sistema):
    """R-PRO-02: 20 gabinetes requieren 120 kg, 320 piezas, 10 L y 60 m."""
    assert sistema.lista.requerimientos("GAB-400", 20) == {
        "MP-001": 120, "MP-002": 320, "MP-003": 10, "MP-004": 60}


def test_pro02_requerimientos_cero_unidades(sistema):
    """CA5, valor límite 0: consumo cero sin error."""
    assert set(sistema.lista.requerimientos("GAB-400", 0).values()) == {0}


def test_pro03_requerimientos_negativos(sistema):
    """CA7: cantidad negativa se rechaza como dato inválido."""
    with pytest.raises(CantidadInvalidaError):
        sistema.lista.requerimientos("GAB-400", -5)


def test_pro04_producto_sin_lista(sistema):
    with pytest.raises(ProductoSinListaError):
        sistema.ordenes.crear("GAB-999", 5)


def test_pro05_lista_rechaza_materia_inexistente_y_cantidad_cero(sistema):
    """R-PRO-01."""
    with pytest.raises(EntidadNoEncontradaError):
        sistema.lista.agregar("GAB-500", "MP-999", 1)
    with pytest.raises(CantidadInvalidaError):
        sistema.lista.agregar("GAB-500", "MP-001", 0)


def test_pro06_capacidad_por_material(sistema):
    """CA10: la lámina limita a 75; respetando mínimos permite 41 y la pintura 0."""
    cap = sistema.lista.capacidad_por_material("GAB-400")
    assert cap == {"MP-001": 75, "MP-002": 750, "MP-003": 160, "MP-004": 100}
    seguro = sistema.lista.capacidad_por_material("GAB-400", respetar_minimo=True)
    assert (seguro["MP-001"], seguro["MP-003"]) == (41, 0)


@pytest.mark.parametrize("cantidad, liberable", [(1, True), (20, True), (41, True), (75, True),
                                                  (76, False), (100, False)])
def test_pro07_liberacion_por_valores_limite(sistema, cantidad, liberable):
    """R-PRO-03, valores límite del caso: hasta 75 se libera; desde 76 se bloquea."""
    orden = sistema.ordenes.crear("GAB-400", cantidad)
    if liberable:
        sistema.ordenes.liberar(orden.folio)
        assert orden.estado == "liberada"
    else:
        with pytest.raises(MaterialInsuficienteError):
            sistema.ordenes.liberar(orden.folio)
        assert orden.estado == "creada"


def test_pro08_liberar_76_no_descuenta_ningun_insumo(sistema):
    """R-PRO-03 todo o nada (CA9): faltan 6 kg de lámina y los otros tres insumos no se tocan."""
    antes = {m.clave: m.existencia for m in sistema.inventario.listar()}
    orden = sistema.ordenes.crear("GAB-400", 76)
    with pytest.raises(MaterialInsuficienteError) as error:
        sistema.ordenes.liberar(orden.folio)
    assert error.value.faltantes == {"MP-001": 6}
    assert {m.clave: m.existencia for m in sistema.inventario.listar()} == antes


def test_pro09_liberar_20_descuenta_y_alerta_pintura(sistema):
    """R-PRO-05 (CA1 y CA2): se descuenta todo y la alerta de MP-003 no bloquea."""
    orden = sistema.ordenes.crear("GAB-400", 20, "PED-0101")
    alertas = sistema.ordenes.liberar(orden.folio)
    assert [m.clave for m in alertas] == ["MP-003"]
    assert {m.clave: m.existencia for m in sistema.inventario.listar()} == {
        "MP-001": 330, "MP-002": 11680, "MP-003": 70, "MP-004": 240}


def test_pro10_dos_ordenes_compiten_por_material(sistema):
    """R-PRO-03: la segunda orden no puede usar material ya descontado por la primera."""
    a = sistema.ordenes.crear("GAB-400", 50)
    b = sistema.ordenes.crear("GAB-400", 30)
    sistema.ordenes.liberar(a.folio)
    with pytest.raises(MaterialInsuficienteError, match="MP-001: faltan 30"):
        sistema.ordenes.liberar(b.folio)


def test_pro11_ciclo_feliz_de_la_orden(sistema):
    """R-PRO-04: creada → liberada → en_proceso → terminada."""
    o = sistema.ordenes.crear("GAB-400", 5)
    sistema.ordenes.liberar(o.folio)
    sistema.ordenes.iniciar(o.folio)
    sistema.ordenes.terminar(o.folio)
    assert o.estado == "terminada"


@pytest.mark.parametrize("pasos, accion", [
    ([], "iniciar"), ([], "terminar"), (["liberar"], "liberar"), (["liberar"], "cancelar"),
    (["liberar", "iniciar", "terminar"], "cancelar"), (["cancelar"], "liberar"),
])
def test_pro12_transiciones_prohibidas_de_la_orden(sistema, pasos, accion):
    """R-PRO-04, transición de estados: no se salta, no se repite y los estados finales no cambian."""
    o = sistema.ordenes.crear("GAB-400", 2)
    for paso in pasos:
        getattr(sistema.ordenes, paso)(o.folio)
    estado = o.estado
    with pytest.raises(TransicionInvalidaError):
        getattr(sistema.ordenes, accion)(o.folio)
    assert o.estado == estado


def test_pro13_tabla_de_transiciones_de_orden():
    assert set(TRANSICIONES_ORDEN) == set(ESTADOS_ORDEN)


@pytest.mark.integracion
def test_pro14_orden_y_existencias_persisten(sistema):
    o = sistema.ordenes.crear("GAB-400", 10)
    sistema.ordenes.liberar(o.folio)
    recargada = GestorOrdenes(sistema.lista, sistema.pedidos, sistema.ordenes.ruta_archivo)
    assert recargada.obtener("OP-0001").estado == "liberada"
    assert sistema.inventario.obtener("MP-001").existencia == 390


def test_pro15_puntos_de_calidad(sistema):
    """R-PRO-07 (CA4)."""
    assert sistema.estaciones.puntos_calidad() == ["EST-03", "EST-04", "EST-06"]
