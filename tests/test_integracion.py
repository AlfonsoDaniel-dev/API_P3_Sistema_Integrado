"""Integración P1 + P2 + P3: los cuatro puntos de integración con el pedido PED-0101 (R-INT-01 a R-INT-04)."""

import pytest

from bajio.errores import DespachoNoPermitidoError, VinculoPedidoError
from bajio.integracion import SistemaBajio

pytestmark = pytest.mark.integracion


def test_int01_orden_vinculada_a_pedido(sistema):
    """Punto 1: la orden guarda el id_pedido del pedido de Rutas del Bajío."""
    orden = sistema.ordenes.crear("GAB-400", 20, "PED-0101")
    assert orden.id_pedido == "PED-0101"
    assert sistema.ordenes.de_pedido("PED-0101") == [orden]


def test_int02_orden_sin_pedido_para_inventario(sistema):
    """R-INT-02: producción para inventario sin pedido."""
    assert sistema.ordenes.crear("GAB-400", 5).id_pedido == ""


@pytest.mark.parametrize("producto, cantidad, folio, motivo", [
    ("GAB-400", 5, "PED-9999", "no existe"),
    ("GAB-400", 21, "PED-0101", "Sobreproducción"),
])
def test_int03_vinculo_invalido(sistema, producto, cantidad, folio, motivo):
    """R-INT-01: pedido inexistente o sobreproducción."""
    with pytest.raises(VinculoPedidoError, match=motivo):
        sistema.ordenes.crear(producto, cantidad, folio)
    assert sistema.ordenes.listar() == []


def test_int04_vinculo_con_producto_distinto(sistema):
    pedido = sistema.pedidos.crear("CLI-010", "GAB-600", 3)
    sistema.lista.agregar("GAB-600", "MP-001", 8)
    with pytest.raises(VinculoPedidoError, match="es de GAB-600"):
        sistema.ordenes.crear("GAB-400", 3, pedido.folio)


def test_int05_dos_ordenes_parciales_no_exceden_pedido(sistema):
    sistema.ordenes.crear("GAB-400", 12, "PED-0101")
    sistema.ordenes.crear("GAB-400", 8, "PED-0101")
    with pytest.raises(VinculoPedidoError):
        sistema.ordenes.crear("GAB-400", 1, "PED-0101")


def test_int06_orden_cancelada_libera_cupo(sistema):
    o = sistema.ordenes.crear("GAB-400", 20, "PED-0101")
    sistema.ordenes.cancelar(o.folio)
    assert sistema.ordenes.crear("GAB-400", 20, "PED-0101").folio == "OP-0002"


def test_int07_no_hay_despacho_sin_produccion_completa(sistema):
    """R-INT-03, punto 4: con ruta pero sin gabinetes terminados el pedido no sale."""
    sistema.rutas.crear("Celaya", "Guanajuato Capital", "Rutas del Bajío")
    sistema.pedidos.asignar_ruta("PED-0101", "RUTA-001")
    o = sistema.ordenes.crear("GAB-400", 20, "PED-0101")
    sistema.ordenes.liberar(o.folio)
    sistema.ordenes.iniciar(o.folio)
    with pytest.raises(DespachoNoPermitidoError, match="0 de 20"):
        sistema.pedidos.cambiar_estado("PED-0101", "en_transito")
    assert sistema.pedidos.obtener("PED-0101").estado == "pendiente"


def test_int08_terminada_habilita_entrega(sistema):
    """Punto 4 de punta a punta: inventario → orden → línea → ruta → entrega."""
    sistema.rutas.crear("Celaya", "Guanajuato Capital", "Rutas del Bajío")
    o = sistema.ordenes.crear("GAB-400", 20, "PED-0101")
    sistema.ordenes.liberar(o.folio)
    sistema.ordenes.iniciar(o.folio)
    sistema.ordenes.terminar(o.folio)
    sistema.pedidos.asignar_ruta("PED-0101", "RUTA-001")
    sistema.pedidos.cambiar_estado("PED-0101", "en_transito")
    sistema.pedidos.cambiar_estado("PED-0101", "entregado")
    assert sistema.pedidos.obtener("PED-0101").estado == "entregado"


def test_int09_terminada_sin_ruta_no_sale(sistema):
    """R-PED-05 con producción completa: sigue haciendo falta la ruta."""
    o = sistema.ordenes.crear("GAB-400", 20, "PED-0101")
    for paso in ("liberar", "iniciar", "terminar"):
        getattr(sistema.ordenes, paso)(o.folio)
    with pytest.raises(ValueError, match="ruta asignada"):
        sistema.pedidos.cambiar_estado("PED-0101", "en_transito")


def test_int10_no_se_cancela_pedido_con_orden_activa(sistema):
    """R-INT-04: cancelar el pedido con material ya descontado se rechaza."""
    o = sistema.ordenes.crear("GAB-400", 20, "PED-0101")
    sistema.ordenes.liberar(o.folio)
    with pytest.raises(DespachoNoPermitidoError, match="órdenes activas"):
        sistema.pedidos.cambiar_estado("PED-0101", "cancelado")


def test_int11_pedido_no_fabricado_no_requiere_produccion(sistema):
    """Los pedidos de reventa del P2 siguen funcionando sin órdenes."""
    sistema.clientes.crear("Calzado León", "León")
    sistema.rutas.crear("León", "Querétaro")
    p = sistema.pedidos.crear("CLI-011", "Calzado industrial", 5)
    sistema.pedidos.asignar_ruta(p.folio, "RUTA-001")
    sistema.pedidos.cambiar_estado(p.folio, "en_transito")
    assert p.estado == "en_transito"


def test_int12_informe_ped0101(sistema):
    """Las tres preguntas del jefe de producción con los datos del caso."""
    inf = sistema.informe_pedido("PED-0101")
    assert inf.alcanza and inf.alertas == ["MP-003"]
    assert (inf.flujo_continuo_min, inf.lote_secuencial_min) == (278, 1000)
    assert inf.puntos_calidad == ["EST-03", "EST-04", "EST-06"]


def test_int13_estado_completo_persiste_al_reiniciar(sistema, tmp_path):
    o = sistema.ordenes.crear("GAB-400", 20, "PED-0101")
    sistema.ordenes.liberar(o.folio)
    nuevo = SistemaBajio(str(tmp_path))
    assert nuevo.ordenes.obtener("OP-0001").id_pedido == "PED-0101"
    assert nuevo.inventario.obtener("MP-003").existencia == 70
    with pytest.raises(DespachoNoPermitidoError):
        nuevo.pedidos.cambiar_estado("PED-0101", "cancelado")
