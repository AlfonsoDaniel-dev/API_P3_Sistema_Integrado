"""Módulo P3: estaciones de la línea, lista de materiales y órdenes de producción."""

from dataclasses import dataclass
from typing import Optional

from .comun import escribir_csv, leer_csv, siguiente_consecutivo
from .errores import (
    CantidadInvalidaError,
    EntidadNoEncontradaError,
    MaterialInsuficienteError,
    ProductoSinListaError,
    TransicionInvalidaError,
    VinculoPedidoError,
)
from .inventario import GestorInventario, MateriaPrima, formato, numero

ESTADOS_ORDEN: tuple[str, ...] = ("creada", "liberada", "en_proceso", "terminada", "cancelada")
TRANSICIONES_ORDEN: dict[str, tuple[str, ...]] = {
    "creada": ("liberada", "cancelada"),
    "liberada": ("en_proceso",),
    "en_proceso": ("terminada",),
    "terminada": (),
    "cancelada": (),
}
ESTADOS_ACTIVOS = ("liberada", "en_proceso")


# ------------------------------------------------------------------ Estaciones
@dataclass
class Estacion:
    clave: str
    nombre: str
    secuencia: int
    tiempo_min: float
    requiere_inspeccion: bool

    def to_dict(self) -> dict[str, str]:
        return {"clave": self.clave, "nombre": self.nombre, "secuencia": str(self.secuencia),
                "tiempo_min": formato(self.tiempo_min),
                "requiere_inspeccion": "si" if self.requiere_inspeccion else "no"}


class GestorEstaciones:
    """Lee estaciones.csv y entrega la línea ordenada por secuencia."""

    CAMPOS_CSV = ["clave", "nombre", "secuencia", "tiempo_min", "requiere_inspeccion"]

    def __init__(self, ruta_archivo: str = "estaciones.csv") -> None:
        self.ruta_archivo = str(ruta_archivo)
        self.estaciones: list[Estacion] = []
        self.cargar()

    def cargar(self) -> None:
        estaciones = []
        for fila in leer_csv(self.ruta_archivo):
            tiempo = numero(fila["tiempo_min"])
            if tiempo <= 0:
                raise CantidadInvalidaError(f"Tiempo inválido en {fila['clave']}")
            estaciones.append(Estacion(fila["clave"].strip(), fila["nombre"].strip(),
                                       int(fila["secuencia"]), tiempo,
                                       fila["requiere_inspeccion"].strip().lower() in ("si", "sí")))
        self.estaciones = sorted(estaciones, key=lambda e: e.secuencia)

    def guardar(self) -> None:
        escribir_csv(self.ruta_archivo, self.CAMPOS_CSV, (e.to_dict() for e in self.estaciones))

    def listar(self) -> list[Estacion]:
        return list(self.estaciones)

    def puntos_calidad(self) -> list[str]:
        return [e.clave for e in self.estaciones if e.requiere_inspeccion]


# ---------------------------------------------------------- Lista de materiales
@dataclass
class RenglonLista:
    producto: str
    materia_prima: str
    cantidad_por_unidad: float
    estacion_consumo: str

    def to_dict(self) -> dict[str, str]:
        return {"producto": self.producto, "materia_prima": self.materia_prima,
                "cantidad_por_unidad": formato(self.cantidad_por_unidad),
                "estacion_consumo": self.estacion_consumo}


class GestorListaMateriales:
    """Lista de materiales (BOM): qué consume cada producto por unidad."""

    CAMPOS_CSV = ["producto", "materia_prima", "cantidad_por_unidad", "estacion_consumo"]

    def __init__(self, inventario: GestorInventario, ruta_archivo: str = "lista_materiales.csv") -> None:
        self.inventario = inventario
        self.ruta_archivo = str(ruta_archivo)
        self.renglones: list[RenglonLista] = []
        self.cargar()

    def cargar(self) -> None:
        self.renglones = []
        for fila in leer_csv(self.ruta_archivo):
            self.agregar(fila["producto"], fila["materia_prima"], fila["cantidad_por_unidad"],
                         fila.get("estacion_consumo", ""), guardar=False)

    def guardar(self) -> None:
        escribir_csv(self.ruta_archivo, self.CAMPOS_CSV, (r.to_dict() for r in self.renglones))

    def agregar(self, producto: str, materia_prima: str, cantidad, estacion: str = "",
                guardar: bool = True) -> RenglonLista:
        """R-PRO-01: la materia prima debe existir y la cantidad por unidad ser mayor a 0."""
        self.inventario.obtener(materia_prima)
        valor = numero(cantidad)
        if valor <= 0:
            raise CantidadInvalidaError("La cantidad por unidad debe ser mayor a 0")
        renglon = RenglonLista(producto.strip(), materia_prima.strip(), valor, estacion.strip())
        self.renglones.append(renglon)
        if guardar:
            self.guardar()
        return renglon

    def productos(self) -> set[str]:
        return {r.producto for r in self.renglones}

    def de_producto(self, producto: str) -> list[RenglonLista]:
        renglones = [r for r in self.renglones if r.producto == producto]
        if not renglones:
            raise ProductoSinListaError(f"El producto {producto!r} no tiene lista de materiales")
        return renglones

    def requerimientos(self, producto: str, cantidad: int) -> dict[str, float]:
        """R-PRO-02: requerido = cantidad × cantidad por unidad, por insumo."""
        if isinstance(cantidad, bool) or not isinstance(cantidad, int) or cantidad < 0:
            raise CantidadInvalidaError("Cantidad inválida: debe ser un entero no negativo")
        return {r.materia_prima: round(cantidad * r.cantidad_por_unidad, 6)
                for r in self.de_producto(producto)}

    def capacidad_por_material(self, producto: str, respetar_minimo: bool = False) -> dict[str, int]:
        """Unidades máximas que permite cada insumo con la existencia actual."""
        resultado = {}
        for r in self.de_producto(producto):
            mp = self.inventario.obtener(r.materia_prima)
            disponible = mp.existencia - (mp.stock_minimo if respetar_minimo else 0)
            resultado[r.materia_prima] = max(0, int(disponible // r.cantidad_por_unidad))
        return resultado


# ------------------------------------------------------- Órdenes de producción
@dataclass
class OrdenProduccion:
    folio: str
    producto: str
    cantidad: int
    id_pedido: str = ""
    estado: str = "creada"

    def to_dict(self) -> dict[str, str]:
        return {"folio": self.folio, "producto": self.producto, "cantidad": str(self.cantidad),
                "id_pedido": self.id_pedido, "estado": self.estado}


class GestorOrdenes:
    """CRUD de órdenes, vínculo con pedidos y liberación con la regla de todo o nada."""

    CAMPOS_CSV = ["folio", "producto", "cantidad", "id_pedido", "estado"]

    def __init__(self, lista: GestorListaMateriales, gestor_pedidos=None,
                 ruta_archivo: str = "ordenes_produccion.csv") -> None:
        self.lista = lista
        self.inventario = lista.inventario
        self.gestor_pedidos = gestor_pedidos
        self.ruta_archivo = str(ruta_archivo)
        self.ordenes: list[OrdenProduccion] = []
        self.cargar()

    # ---------- CRUD ----------
    def crear(self, producto: str, cantidad: int, id_pedido: str = "") -> OrdenProduccion:
        if isinstance(cantidad, bool) or not isinstance(cantidad, int) or cantidad <= 0:
            raise CantidadInvalidaError("Cantidad inválida: debe ser un entero mayor a 0")
        self.lista.de_producto(producto)
        id_pedido = str(id_pedido or "").strip()
        if id_pedido:
            self._validar_vinculo(producto, cantidad, id_pedido)
        folio = siguiente_consecutivo([o.folio for o in self.ordenes], "OP", 4)
        orden = OrdenProduccion(folio, producto, cantidad, id_pedido)
        self.ordenes.append(orden)
        self.guardar()
        return orden

    def _validar_vinculo(self, producto: str, cantidad: int, id_pedido: str) -> None:
        """R-INT-01: el pedido existe, está pendiente, es del mismo producto y no se sobreproduce."""
        if self.gestor_pedidos is None:
            raise VinculoPedidoError("No hay gestor de pedidos para validar el vínculo")
        pedido = self.gestor_pedidos.buscar(id_pedido)
        if pedido is None:
            raise VinculoPedidoError(f"Llave foránea rota: el pedido '{id_pedido}' no existe")
        if pedido.estado != "pendiente":
            raise VinculoPedidoError(f"El pedido {id_pedido} no está pendiente ({pedido.estado})")
        if pedido.producto != producto:
            raise VinculoPedidoError(
                f"El pedido {id_pedido} es de {pedido.producto}, no de {producto}")
        comprometido = sum(o.cantidad for o in self.de_pedido(id_pedido) if o.estado != "cancelada")
        if comprometido + cantidad > pedido.cantidad:
            raise VinculoPedidoError(
                f"Sobreproducción: el pedido pide {pedido.cantidad} y ya hay {comprometido} en órdenes")

    def buscar(self, folio: str) -> Optional[OrdenProduccion]:
        folio = str(folio).strip()
        return next((o for o in self.ordenes if o.folio == folio), None)

    def obtener(self, folio: str) -> OrdenProduccion:
        orden = self.buscar(folio)
        if orden is None:
            raise EntidadNoEncontradaError(f"No existe la orden {folio!r}")
        return orden

    def listar(self) -> list[OrdenProduccion]:
        return list(self.ordenes)

    def de_pedido(self, id_pedido: str) -> list[OrdenProduccion]:
        return [o for o in self.ordenes if o.id_pedido == id_pedido]

    def terminadas_de_pedido(self, id_pedido: str) -> int:
        return sum(o.cantidad for o in self.de_pedido(id_pedido) if o.estado == "terminada")

    # ---------- Estados ----------
    def _transicionar(self, orden: OrdenProduccion, nuevo: str) -> None:
        if nuevo not in TRANSICIONES_ORDEN.get(orden.estado, ()):
            raise TransicionInvalidaError(
                f"Cambio no permitido: la orden {orden.folio} no pasa de '{orden.estado}' a '{nuevo}'")
        orden.estado = nuevo

    def liberar(self, folio: str) -> list[MateriaPrima]:
        """R-PRO-03 todo o nada: si un insumo no alcanza no se descuenta ninguno."""
        orden = self.obtener(folio)
        if orden.estado != "creada":
            raise TransicionInvalidaError(
                f"Cambio no permitido: solo se libera una orden 'creada' (actual: '{orden.estado}')")
        requeridos = self.lista.requerimientos(orden.producto, orden.cantidad)
        faltan = self.inventario.faltantes(requeridos)
        if faltan:
            raise MaterialInsuficienteError(faltan)
        self.inventario.retirar_lote(requeridos)
        self._transicionar(orden, "liberada")
        self.guardar()
        return [self.inventario.obtener(c) for c in requeridos if self.inventario.obtener(c).bajo_minimo]

    def iniciar(self, folio: str) -> OrdenProduccion:
        orden = self.obtener(folio)
        self._transicionar(orden, "en_proceso")
        self.guardar()
        return orden

    def terminar(self, folio: str) -> OrdenProduccion:
        orden = self.obtener(folio)
        self._transicionar(orden, "terminada")
        self.guardar()
        return orden

    def cancelar(self, folio: str) -> OrdenProduccion:
        orden = self.obtener(folio)
        self._transicionar(orden, "cancelada")
        self.guardar()
        return orden

    # ---------- Persistencia ----------
    def guardar(self) -> None:
        escribir_csv(self.ruta_archivo, self.CAMPOS_CSV, (o.to_dict() for o in self.ordenes))

    def cargar(self) -> None:
        self.ordenes = []
        for fila in leer_csv(self.ruta_archivo):
            estado = fila["estado"].strip()
            if estado not in ESTADOS_ORDEN:
                raise ValueError(f"Estado de orden inválido: {estado!r}")
            self.ordenes.append(OrdenProduccion(fila["folio"].strip(), fila["producto"].strip(),
                                                int(fila["cantidad"]),
                                                (fila.get("id_pedido") or "").strip(), estado))
