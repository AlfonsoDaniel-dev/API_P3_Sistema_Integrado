"""P1. Inventario de materia prima: CRUD, retiros, alertas y persistencia (R-INV-01 a R-INV-06)."""

import pytest

from bajio.errores import CantidadInvalidaError, EntidadNoEncontradaError, RetiroInvalidoError
from bajio.inventario import GestorInventario


def test_inv01_crear_asigna_claves_consecutivas(inventario_vacio):
    """R-INV-05: dos altas en un inventario vacío generan MP-001 y MP-002."""
    a = inventario_vacio.crear("Lámina", "kg", 10, 5)
    b = inventario_vacio.crear("Cable", "m", 10, 5)
    assert (a.clave, b.clave) == ("MP-001", "MP-002")


@pytest.mark.parametrize("existencia, minimo", [(-1, 0), (0, -1), ("abc", 0)])
def test_inv02_crear_rechaza_valores_invalidos(inventario_vacio, existencia, minimo):
    """R-INV-06, partición de equivalencia: negativos y texto no numérico se rechazan."""
    with pytest.raises(CantidadInvalidaError):
        inventario_vacio.crear("Lámina", "kg", existencia, minimo)
    assert inventario_vacio.listar() == []


@pytest.mark.parametrize("cantidad", [0, -5])
def test_inv03_entrada_exige_cantidad_positiva(inventario, cantidad):
    """R-INV-01, valores límite 0 y negativo."""
    with pytest.raises(CantidadInvalidaError):
        inventario.registrar_entrada("MP-001", cantidad)
    assert inventario.obtener("MP-001").existencia == 450


def test_inv04_entrada_suma_a_la_existencia(inventario):
    """R-INV-01: una entrada de 50 kg lleva la lámina de 450 a 500."""
    assert inventario.registrar_entrada("MP-001", 50).existencia == 500


@pytest.mark.parametrize("retiro, esperado", [(449, 1), (450, 0)])
def test_inv05_retiro_hasta_el_limite_exacto(inventario, retiro, esperado):
    """R-INV-03, valores límite: retirar 449 o exactamente 450 kg es válido."""
    assert inventario.registrar_retiro("MP-001", retiro).existencia == esperado


def test_inv06_retiro_mayor_a_existencia_no_modifica(inventario):
    """R-INV-03, valor límite 451: el retiro se rechaza y la existencia queda igual."""
    with pytest.raises(RetiroInvalidoError, match="faltan 1"):
        inventario.registrar_retiro("MP-001", 451)
    assert inventario.obtener("MP-001").existencia == 450


@pytest.mark.parametrize("cantidad", [0, -1])
def test_inv07_retiro_exige_cantidad_positiva(inventario, cantidad):
    """R-INV-02."""
    with pytest.raises(CantidadInvalidaError):
        inventario.registrar_retiro("MP-002", cantidad)


def test_inv08_materia_inexistente(inventario):
    with pytest.raises(EntidadNoEncontradaError):
        inventario.registrar_retiro("MP-999", 1)


def test_inv09_alerta_bajo_minimo_del_caso(inventario):
    """R-INV-04: con los datos del caso solo la pintura MP-003 (80 L < 100 L) está bajo mínimo."""
    assert [m.clave for m in inventario.bajo_minimo()] == ["MP-003"]


def test_inv10_existencia_igual_al_minimo_no_alerta(inventario):
    """R-INV-04, valor límite: existencia == stock mínimo no genera alerta."""
    inventario.registrar_retiro("MP-001", 250)
    assert inventario.obtener("MP-001").existencia == 200
    assert not inventario.obtener("MP-001").bajo_minimo


def test_inv11_retirar_lote_es_todo_o_nada(inventario):
    """R-PRO-03 en el gestor: si un insumo no alcanza, ninguno se descuenta."""
    with pytest.raises(RetiroInvalidoError):
        inventario.retirar_lote({"MP-002": 10, "MP-001": 9999})
    assert inventario.obtener("MP-002").existencia == 12000


@pytest.mark.integracion
def test_inv12_persistencia_ida_y_vuelta(inventario):
    """R-INV-06: un retiro de 0.5 L de pintura se conserva al recargar el CSV."""
    inventario.registrar_retiro("MP-003", 0.5)
    recargado = GestorInventario(inventario.ruta_archivo)
    assert recargado.obtener("MP-003").existencia == 79.5
    assert [m.clave for m in recargado.listar()] == ["MP-001", "MP-002", "MP-003", "MP-004"]


@pytest.mark.integracion
def test_inv13_carga_descarta_filas_invalidas(tmp_path):
    """R-INV-06: una fila con existencia negativa y otra duplicada se descartan con motivo."""
    ruta = tmp_path / "mp.csv"
    ruta.write_text("clave,descripcion,unidad,existencia,stock_minimo\n"
                    "MP-001,Lámina,kg,10,5\nMP-002,Cable,m,-3,1\nMP-001,Duplicada,kg,1,1\n",
                    encoding="utf-8")
    gestor = GestorInventario(str(ruta))
    assert [m.clave for m in gestor.listar()] == ["MP-001"]
    assert [(r.linea, r.clave) for r in gestor.descartados] == [(3, "MP-002"), (4, "MP-001")]


def test_inv14_actualizar_minimo_y_eliminar(inventario):
    inventario.actualizar_stock_minimo("MP-003", 60)
    assert inventario.bajo_minimo() == []
    inventario.eliminar("MP-004")
    assert inventario.buscar("MP-004") is None
