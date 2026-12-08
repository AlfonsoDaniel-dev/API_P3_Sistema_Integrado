"""Fixtures aisladas con tmp_path: cada prueba trabaja sobre sus propios CSV."""

import pytest

from bajio.datos_caso import escribir_datos_caso
from bajio.integracion import SistemaBajio
from bajio.inventario import GestorInventario
from bajio.logistica import GestorClientes, GestorPedidos, GestorRutas


@pytest.fixture
def sistema(tmp_path):
    """Sistema completo cargado con los datos del caso (inventario, estaciones, BOM, PED-0101)."""
    escribir_datos_caso(str(tmp_path))
    return SistemaBajio(str(tmp_path))


@pytest.fixture
def inventario(sistema):
    return sistema.inventario


@pytest.fixture
def inventario_vacio(tmp_path):
    return GestorInventario(str(tmp_path / "mp_vacio.csv"))


@pytest.fixture
def gestor_pedidos(tmp_path):
    """GestorPedidos de P2 sin producción, con CLI-001, RUTA-001 y RUTA-002."""
    clientes = GestorClientes(str(tmp_path / "c.csv"))
    rutas = GestorRutas(str(tmp_path / "r.csv"))
    clientes.crear("Comercializadora del Centro", "León", "477-100-2000")
    rutas.crear("León", "Querétaro", "Autotransportes Bajío")
    rutas.crear("León", "Guadalajara", "Logística de Occidente")
    return GestorPedidos(clientes, rutas, str(tmp_path / "p.csv"))


@pytest.fixture
def pedido_pendiente(gestor_pedidos):
    return gestor_pedidos.crear("CLI-001", "Calzado industrial", 5, "León", "Querétaro")


@pytest.fixture
def escribir_lote(tmp_path):
    def _escribir(filas, encabezado="folio,cliente,producto,cantidad,origen,destino,estado,ruta",
                  nombre="lote.csv"):
        archivo = tmp_path / nombre
        archivo.write_text("\n".join([encabezado, *filas]) + "\n", encoding="utf-8")
        return str(archivo)
    return _escribir
