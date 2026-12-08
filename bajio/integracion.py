"""Fachada que une inventario (P1), logística (P2) y producción (P3) en un solo sistema."""

import os
from dataclasses import dataclass, field

from . import capacidad
from .errores import DespachoNoPermitidoError
from .inventario import GestorInventario
from .logistica import GestorClientes, GestorPedidos, GestorRutas, Pedido
from .produccion import ESTADOS_ACTIVOS, GestorEstaciones, GestorListaMateriales, GestorOrdenes


@dataclass
class InformePedido:
    folio: str
    requeridos: dict[str, float]
    faltantes: dict[str, float]
    alertas: list[str]
    flujo_continuo_min: float
    lote_secuencial_min: float
    puntos_calidad: list[str] = field(default_factory=list)

    @property
    def alcanza(self) -> bool:
        return not self.faltantes


class SistemaBajio:
    """Construye los gestores sobre un directorio de CSV y conecta los puntos de integración."""

    def __init__(self, directorio: str) -> None:
        ruta = lambda nombre: os.path.join(directorio, nombre)  # noqa: E731
        self.inventario = GestorInventario(ruta("materias_primas.csv"))
        self.clientes = GestorClientes(ruta("clientes.csv"))
        self.rutas = GestorRutas(ruta("rutas.csv"))
        self.pedidos = GestorPedidos(self.clientes, self.rutas, ruta("pedidos.csv"))
        self.estaciones = GestorEstaciones(ruta("estaciones.csv"))
        self.lista = GestorListaMateriales(self.inventario, ruta("lista_materiales.csv"))
        self.ordenes = GestorOrdenes(self.lista, self.pedidos, ruta("ordenes_produccion.csv"))
        self.pedidos.registrar_validador(self.validar_transicion_pedido)

    def validar_transicion_pedido(self, pedido: Pedido, nuevo_estado: str) -> None:
        """R-INT-03 y R-INT-04: el pedido fabricado sale solo completo; no se cancela con producción activa."""
        if pedido.producto not in self.lista.productos():
            return  # producto de reventa o de otro cliente de Rutas del Bajío: no requiere fabricación
        if nuevo_estado == "en_transito":
            terminadas = self.ordenes.terminadas_de_pedido(pedido.folio)
            if terminadas < pedido.cantidad:
                raise DespachoNoPermitidoError(
                    f"Despacho no permitido: {pedido.folio} tiene {terminadas} de "
                    f"{pedido.cantidad} unidades terminadas")
        if nuevo_estado == "cancelado":
            activas = [o.folio for o in self.ordenes.de_pedido(pedido.folio) if o.estado in ESTADOS_ACTIVOS]
            if activas:
                raise DespachoNoPermitidoError(
                    f"Cancelación no permitida: {pedido.folio} tiene órdenes activas {activas}")

    def informe_pedido(self, folio: str) -> InformePedido:
        """Responde las tres preguntas del jefe de producción para un pedido."""
        pedido = self.pedidos.obtener(folio)
        requeridos = self.lista.requerimientos(pedido.producto, pedido.cantidad)
        faltan = self.inventario.faltantes(requeridos)
        alertas = [c for c, req in requeridos.items()
                   if self.inventario.obtener(c).existencia - req < self.inventario.obtener(c).stock_minimo]
        est = self.estaciones.listar()
        return InformePedido(folio, requeridos, faltan, alertas,
                             capacidad.tiempo_flujo_continuo(est, pedido.cantidad),
                             capacidad.tiempo_lote_secuencial(est, pedido.cantidad),
                             self.estaciones.puntos_calidad())
