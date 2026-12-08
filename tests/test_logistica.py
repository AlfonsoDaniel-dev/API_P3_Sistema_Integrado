"""P2. Pedidos y logística: base heredada del P2 con nombres unificados (R-PED-01 a R-PED-08)."""

import csv

import pytest

from bajio.logistica import ESTADOS_PEDIDO, TRANSICIONES_PEDIDO, GestorPedidos


def test_ped01_pedido_nace_pendiente_y_sin_ruta(gestor_pedidos):
    pedido = gestor_pedidos.crear("CLI-001", "Cajas de piel", 5)
    assert (pedido.folio, pedido.estado, pedido.ruta) == ("PED-0001", "pendiente", "Sin ruta")


@pytest.mark.parametrize("cantidad", [0, -1, True, 2.5])
def test_ped02_rechaza_cantidad_invalida_sin_consumir_folio(gestor_pedidos, cantidad):
    """R-PED-01 y R-PED-03: el rechazo no guarda el pedido ni consume folio."""
    with pytest.raises(ValueError, match="Cantidad inválida"):
        gestor_pedidos.crear("CLI-001", "X", cantidad)
    assert gestor_pedidos.crear("CLI-001", "Y", 1).folio == "PED-0001"


def test_ped03_rechaza_cliente_inexistente(gestor_pedidos):
    """R-PED-02: llave foránea rota."""
    with pytest.raises(ValueError, match="CLI-099"):
        gestor_pedidos.crear("CLI-099", "X", 3)
    assert gestor_pedidos.listar() == []


def test_ped04_ruta_solo_en_pendiente(gestor_pedidos, pedido_pendiente):
    """R-PED-06."""
    gestor_pedidos.asignar_ruta(pedido_pendiente.folio, "RUTA-001")
    gestor_pedidos.cambiar_estado(pedido_pendiente.folio, "en_transito")
    with pytest.raises(ValueError, match="pendiente"):
        gestor_pedidos.asignar_ruta(pedido_pendiente.folio, "RUTA-002")
    assert pedido_pendiente.ruta == "RUTA-001"


def test_ped05_ruta_una_sola_vez(gestor_pedidos, pedido_pendiente):
    gestor_pedidos.asignar_ruta(pedido_pendiente.folio, "RUTA-001")
    with pytest.raises(ValueError, match="ya cuenta"):
        gestor_pedidos.asignar_ruta(pedido_pendiente.folio, "RUTA-002")


def test_ped06_ruta_inexistente(gestor_pedidos, pedido_pendiente):
    with pytest.raises(ValueError, match="RUTA-099"):
        gestor_pedidos.asignar_ruta(pedido_pendiente.folio, "RUTA-099")
    assert pedido_pendiente.ruta == "Sin ruta"


@pytest.mark.parametrize("origen, destino", [
    ("pendiente", "entregado"), ("en_transito", "pendiente"), ("en_transito", "cancelado"),
    ("entregado", "pendiente"), ("entregado", "cancelado"), ("cancelado", "pendiente"),
    ("cancelado", "en_transito"),
])
def test_ped07_transiciones_prohibidas(gestor_pedidos, origen, destino):
    """R-PED-04, transición de estados: los caminos fuera de la tabla se rechazan sin cambio."""
    pedido = gestor_pedidos.crear("CLI-001", "Tarimas", 4)
    gestor_pedidos.asignar_ruta(pedido.folio, "RUTA-001")
    camino = {"pendiente": [], "en_transito": ["en_transito"],
              "entregado": ["en_transito", "entregado"], "cancelado": ["cancelado"]}[origen]
    for paso in camino:
        gestor_pedidos.cambiar_estado(pedido.folio, paso)
    with pytest.raises(ValueError, match="Cambio no permitido"):
        gestor_pedidos.cambiar_estado(pedido.folio, destino)
    assert pedido.estado == origen


@pytest.mark.parametrize("origen, destino", [
    ("pendiente", "en_transito"), ("pendiente", "cancelado"), ("en_transito", "entregado")])
def test_ped08_transiciones_permitidas(gestor_pedidos, origen, destino):
    pedido = gestor_pedidos.crear("CLI-001", "Insumos", 6)
    gestor_pedidos.asignar_ruta(pedido.folio, "RUTA-001")
    if origen == "en_transito":
        gestor_pedidos.cambiar_estado(pedido.folio, "en_transito")
    gestor_pedidos.cambiar_estado(pedido.folio, destino)
    assert pedido.estado == destino


def test_ped09_en_transito_exige_ruta(gestor_pedidos, pedido_pendiente):
    """R-PED-05."""
    with pytest.raises(ValueError, match="ruta asignada"):
        gestor_pedidos.cambiar_estado(pedido_pendiente.folio, "en_transito")


def test_ped10_tabla_de_transiciones_coherente():
    assert set(TRANSICIONES_PEDIDO) == set(ESTADOS_PEDIDO)
    assert TRANSICIONES_PEDIDO["entregado"] == () and TRANSICIONES_PEDIDO["cancelado"] == ()


@pytest.mark.integracion
def test_ped11_folio_continua_con_huecos(tmp_path, gestor_pedidos):
    """R-PED-03: con PED-0001 y PED-0003 en el CSV, el siguiente es PED-0004."""
    ruta = tmp_path / "huecos.csv"
    ruta.write_text("folio,cliente,producto,cantidad,origen,destino,estado,ruta\n"
                    "PED-0001,CLI-001,A,4,León,Celaya,pendiente,Sin ruta\n"
                    "PED-0003,CLI-001,B,8,León,Celaya,pendiente,Sin ruta\n", encoding="utf-8")
    g = GestorPedidos(gestor_pedidos.gestor_clientes, gestor_pedidos.gestor_rutas, str(ruta))
    assert g.crear("CLI-001", "C", 1).folio == "PED-0004"


@pytest.mark.integracion
def test_ped12_estado_y_ruta_persisten(gestor_pedidos, pedido_pendiente):
    gestor_pedidos.asignar_ruta(pedido_pendiente.folio, "RUTA-001")
    gestor_pedidos.cambiar_estado(pedido_pendiente.folio, "en_transito")
    g = GestorPedidos(gestor_pedidos.gestor_clientes, gestor_pedidos.gestor_rutas,
                      gestor_pedidos.ruta_archivo)
    p = g.buscar("PED-0001")
    assert (p.estado, p.ruta) == ("en_transito", "RUTA-001")


@pytest.mark.integracion
def test_ped13_carga_lote_limpia_y_rechaza_por_fila(gestor_pedidos, escribir_lote, tmp_path):
    """R-PED-07: 1 fila válida con espacios y 6 rechazadas, cada una con su motivo."""
    lote = escribir_lote([
        " PED-0010 , CLI-001 , Calzado , 15 , León , Querétaro , pendiente , ",
        "PED-0011,CLI-099,Huérfano,5,León,Celaya,pendiente,Sin ruta",
        "PED-0012,CLI-001,Cero,0,León,Celaya,pendiente,Sin ruta",
        "PED-0013,CLI-001,Ruta rota,4,León,Celaya,pendiente,RUTA-099",
        "PED-0014,CLI-001,Incoherente,4,León,Celaya,en_transito,Sin ruta",
        "PED-0015,CLI-001,,4,León,Celaya,pendiente,Sin ruta",
        "PED-0010,CLI-001,Repetido,8,León,Celaya,pendiente,Sin ruta",
    ])
    rechazos = tmp_path / "rechazos.csv"
    reporte = gestor_pedidos.cargar_lote(lote, str(rechazos))
    assert (reporte.leidas, reporte.aceptadas, len(reporte.rechazadas)) == (7, 1, 6)
    assert gestor_pedidos.buscar("PED-0010").producto == "Calzado"
    with open(rechazos, encoding="utf-8") as f:
        assert [r["linea"] for r in csv.DictReader(f)] == ["3", "4", "5", "6", "7", "8"]


@pytest.mark.integracion
def test_ped14_lote_sin_columnas_aborta(gestor_pedidos, escribir_lote):
    """R-PED-08: un error estructural detiene el lote completo."""
    lote = escribir_lote(["PED-0001,CLI-001,X"], encabezado="folio,cliente,producto")
    with pytest.raises(ValueError, match="columnas faltantes"):
        gestor_pedidos.cargar_lote(lote)
    assert gestor_pedidos.listar() == []
