"""Módulo P2: clientes, rutas y pedidos de Rutas del Bajío con máquina de estados y carga por lote."""

from typing import Any, Callable, Optional, Union

from .comun import (
    RegistroRechazo,
    ReporteLote,
    escribir_csv,
    leer_csv,
    siguiente_consecutivo,
)
from .errores import (
    AsignacionRutaError,
    CantidadInvalidaError,
    ClienteNoRegistradoError,
    EntidadNoEncontradaError,
    EstructuraLoteError,
    FilaLoteInvalidaError,
    RutaInvalidaError,
    TransicionInvalidaError,
)

SIN_RUTA = "Sin ruta"
ESTADOS_PEDIDO: tuple[str, ...] = ("pendiente", "en_transito", "entregado", "cancelado")
TRANSICIONES_PEDIDO: dict[str, tuple[str, ...]] = {
    "pendiente": ("en_transito", "cancelado"),
    "en_transito": ("entregado",),
    "entregado": (),
    "cancelado": (),
}


class Cliente:
    """Cliente registrado; se identifica por su clave CLI-NNN."""

    def __init__(self, clave: str, nombre: str, ciudad: str, telefono: str = "") -> None:
        if not str(clave).strip() or not str(nombre).strip() or not str(ciudad).strip():
            raise ValueError("Clave, nombre y ciudad del cliente son obligatorios")
        self.clave = str(clave).strip()
        self.nombre = str(nombre).strip()
        self.ciudad = str(ciudad).strip()
        self.telefono = str(telefono).strip()

    def to_dict(self) -> dict[str, str]:
        return {"clave": self.clave, "nombre": self.nombre, "ciudad": self.ciudad,
                "telefono": self.telefono}

    def __eq__(self, otro: object) -> bool:
        if isinstance(otro, str):
            return self.clave == otro
        return isinstance(otro, Cliente) and self.to_dict() == otro.to_dict()


class Ruta:
    """Ruta logística; se identifica por su clave RUTA-NNN."""

    def __init__(self, clave: str, origen: str, destino: str, transportista: str = "") -> None:
        if not str(clave).strip() or not str(origen).strip() or not str(destino).strip():
            raise ValueError("Clave, origen y destino de la ruta son obligatorios")
        self.clave = str(clave).strip()
        self.origen = str(origen).strip()
        self.destino = str(destino).strip()
        self.transportista = str(transportista).strip()

    def to_dict(self) -> dict[str, str]:
        return {"clave": self.clave, "origen": self.origen, "destino": self.destino,
                "transportista": self.transportista}

    def __eq__(self, otro: object) -> bool:
        if isinstance(otro, str):
            return self.clave == otro
        return isinstance(otro, Ruta) and self.to_dict() == otro.to_dict()


class Pedido:
    """Pedido de un cliente; compone Cliente y Ruta y guarda solo sus claves en el CSV."""

    def __init__(self, folio: str, cliente: Union[Cliente, str], producto: str, cantidad: int,
                 origen: str, destino: str, estado: str = "pendiente",
                 ruta: Union[Ruta, str] = SIN_RUTA) -> None:
        if isinstance(cantidad, bool) or not isinstance(cantidad, int) or cantidad <= 0:
            raise CantidadInvalidaError("Cantidad inválida: debe ser un entero mayor a 0")
        if estado not in ESTADOS_PEDIDO:
            raise ValueError(f"Estado inválido: {estado!r}")
        if not all(str(v).strip() for v in (folio, producto, origen, destino)):
            raise ValueError("Folio, producto, origen y destino son obligatorios")
        self.folio = str(folio).strip()
        self.cliente = cliente
        self.producto = str(producto).strip()
        self.cantidad = cantidad
        self.origen = str(origen).strip()
        self.destino = str(destino).strip()
        self.estado = estado
        self.ruta: Union[Ruta, str] = ruta or SIN_RUTA

    def puede_transicionar_a(self, nuevo_estado: str) -> bool:
        return nuevo_estado in TRANSICIONES_PEDIDO.get(self.estado, ())

    def cambiar_estado(self, nuevo_estado: str) -> None:
        """R-PED-04 y R-PED-05: solo transiciones de la tabla y ruta obligatoria para salir."""
        if not self.puede_transicionar_a(nuevo_estado):
            raise TransicionInvalidaError(
                f"Cambio no permitido: no se puede pasar de '{self.estado}' a '{nuevo_estado}'"
            )
        if nuevo_estado == "en_transito" and self.ruta == SIN_RUTA:
            raise TransicionInvalidaError(
                "Cambio no permitido: el pedido necesita una ruta asignada antes de 'en_transito'"
            )
        self.estado = nuevo_estado

    def to_dict(self) -> dict[str, Any]:
        cliente = self.cliente.clave if isinstance(self.cliente, Cliente) else str(self.cliente)
        ruta = self.ruta.clave if isinstance(self.ruta, Ruta) else str(self.ruta)
        return {"folio": self.folio, "cliente": cliente, "producto": self.producto,
                "cantidad": self.cantidad, "origen": self.origen, "destino": self.destino,
                "estado": self.estado, "ruta": ruta}


def limpiar_fila_pedido(fila: dict[str, Any]) -> dict[str, Any]:
    """Limpieza pura de una fila de lote: strip, tipos y coherencia estado-ruta."""
    campos = ("folio", "cliente", "producto", "cantidad", "origen", "destino", "estado", "ruta")
    limpia = {c: str(fila.get(c) if fila.get(c) is not None else "").strip() for c in campos}
    if not limpia["folio"]:
        raise FilaLoteInvalidaError("Folio duplicado o vacío")
    if not limpia["producto"] or not limpia["origen"] or not limpia["destino"]:
        raise FilaLoteInvalidaError("Campo obligatorio vacío (producto, origen o destino)")
    try:
        cantidad = int(limpia["cantidad"])
    except ValueError as exc:
        raise FilaLoteInvalidaError("Cantidad inválida: debe ser un entero mayor a 0") from exc
    if cantidad <= 0:
        raise FilaLoteInvalidaError("Cantidad inválida: debe ser un entero mayor a 0")
    estado = (limpia["estado"] or "pendiente").lower()
    ruta = limpia["ruta"] or SIN_RUTA
    if estado not in ESTADOS_PEDIDO or (estado in ("en_transito", "entregado") and ruta == SIN_RUTA):
        raise FilaLoteInvalidaError("Estado inválido o incoherente con la ruta asignada")
    limpia.update(cantidad=cantidad, estado=estado, ruta=ruta)
    return limpia


class _GestorCatalogo:
    """Base común de GestorClientes y GestorRutas."""

    CAMPOS_CSV: list[str] = []
    PREFIJO = ""
    ANCHO = 3

    def __init__(self, ruta_archivo: str) -> None:
        self.ruta_archivo = str(ruta_archivo)
        self.elementos: list = []
        self.cargar()

    def _construir(self, fila: dict[str, str]):
        raise NotImplementedError

    def buscar(self, clave: str):
        clave = str(clave).strip()
        return next((e for e in self.elementos if e.clave == clave), None)

    def listar(self) -> list:
        return list(self.elementos)

    def _agregar(self, elemento):
        self.elementos.append(elemento)
        self.guardar()
        return elemento

    def _nueva_clave(self) -> str:
        return siguiente_consecutivo([e.clave for e in self.elementos], self.PREFIJO, self.ANCHO)

    def guardar(self) -> None:
        escribir_csv(self.ruta_archivo, self.CAMPOS_CSV, (e.to_dict() for e in self.elementos))

    def cargar(self) -> None:
        self.elementos = [self._construir(f) for f in leer_csv(self.ruta_archivo)]


class GestorClientes(_GestorCatalogo):
    CAMPOS_CSV = ["clave", "nombre", "ciudad", "telefono"]
    PREFIJO = "CLI"

    def __init__(self, ruta_archivo: str = "clientes.csv") -> None:
        super().__init__(ruta_archivo)

    def _construir(self, fila):
        return Cliente(fila["clave"], fila["nombre"], fila["ciudad"], fila.get("telefono", ""))

    def crear(self, nombre: str, ciudad: str, telefono: str = "") -> Cliente:
        return self._agregar(Cliente(self._nueva_clave(), nombre, ciudad, telefono))


class GestorRutas(_GestorCatalogo):
    CAMPOS_CSV = ["clave", "origen", "destino", "transportista"]
    PREFIJO = "RUTA"

    def __init__(self, ruta_archivo: str = "rutas.csv") -> None:
        super().__init__(ruta_archivo)

    def _construir(self, fila):
        return Ruta(fila["clave"], fila["origen"], fila["destino"], fila.get("transportista", ""))

    def crear(self, origen: str, destino: str, transportista: str = "") -> Ruta:
        return self._agregar(Ruta(self._nueva_clave(), origen, destino, transportista))


ValidadorTransicion = Callable[[Pedido, str], None]


class GestorPedidos:
    """CRUD de pedidos, composición con clientes y rutas, estados y carga por lote."""

    CAMPOS_CSV = ["folio", "cliente", "producto", "cantidad", "origen", "destino", "estado", "ruta"]

    def __init__(self, gestor_clientes: GestorClientes, gestor_rutas: GestorRutas,
                 ruta_archivo: str = "pedidos.csv") -> None:
        self.gestor_clientes = gestor_clientes
        self.gestor_rutas = gestor_rutas
        self.ruta_archivo = str(ruta_archivo)
        self.pedidos: list[Pedido] = []
        self.descartados: list[RegistroRechazo] = []
        self.validadores: list[ValidadorTransicion] = []
        self.cargar()

    def registrar_validador(self, validador: ValidadorTransicion) -> None:
        """Punto de extensión: otro módulo puede vetar una transición sin que este lo importe."""
        self.validadores.append(validador)

    def crear(self, cliente: Union[Cliente, str], producto: str, cantidad: int,
              origen: str = "Celaya", destino: str = "Guanajuato") -> Pedido:
        if isinstance(cantidad, bool) or not isinstance(cantidad, int) or cantidad <= 0:
            raise CantidadInvalidaError("Cantidad inválida: debe ser un entero mayor a 0")
        clave = cliente.clave if isinstance(cliente, Cliente) else str(cliente).strip()
        cliente_obj = self.gestor_clientes.buscar(clave)
        if cliente_obj is None:
            raise ClienteNoRegistradoError(
                f"Llave foránea rota: el cliente '{clave}' no existe en GestorClientes")
        folio = siguiente_consecutivo([p.folio for p in self.pedidos], "PED", 4)
        pedido = Pedido(folio, cliente_obj, producto, cantidad, origen, destino)
        self.pedidos.append(pedido)
        self.guardar()
        return pedido

    def buscar(self, folio: str) -> Optional[Pedido]:
        folio = str(folio).strip()
        return next((p for p in self.pedidos if p.folio == folio), None)

    def obtener(self, folio: str) -> Pedido:
        pedido = self.buscar(folio)
        if pedido is None:
            raise EntidadNoEncontradaError(f"No existe el pedido con folio {folio!r}")
        return pedido

    def listar(self) -> list[Pedido]:
        return list(self.pedidos)

    def asignar_ruta(self, folio: str, clave_ruta: Union[Ruta, str]) -> Pedido:
        """R-PED-06: solo en 'pendiente' y una sola vez; la ruta debe existir."""
        pedido = self.obtener(folio)
        if pedido.estado != "pendiente":
            raise AsignacionRutaError(
                f"Solo se puede asignar ruta en estado 'pendiente' (actual: {pedido.estado!r})")
        if pedido.ruta != SIN_RUTA:
            raise AsignacionRutaError("El pedido ya cuenta con una ruta asignada")
        clave = clave_ruta.clave if isinstance(clave_ruta, Ruta) else str(clave_ruta).strip()
        ruta = self.gestor_rutas.buscar(clave)
        if ruta is None:
            raise RutaInvalidaError(f"Llave foránea rota: la ruta '{clave}' no existe")
        pedido.ruta = ruta
        self.guardar()
        return pedido

    def cambiar_estado(self, folio: str, nuevo_estado: str) -> Pedido:
        pedido = self.obtener(folio)
        if not pedido.puede_transicionar_a(nuevo_estado):
            pedido.cambiar_estado(nuevo_estado)  # lanza TransicionInvalidaError
        for validador in self.validadores:
            validador(pedido, nuevo_estado)
        pedido.cambiar_estado(nuevo_estado)
        self.guardar()
        return pedido

    def guardar(self) -> None:
        escribir_csv(self.ruta_archivo, self.CAMPOS_CSV, (p.to_dict() for p in self.pedidos))

    def _construir(self, fila: dict[str, Any], vistos: set[str]) -> Pedido:
        limpia = limpiar_fila_pedido(fila)
        if limpia["folio"] in vistos or self.buscar(limpia["folio"]) is not None:
            raise FilaLoteInvalidaError("Folio duplicado o vacío")
        cliente = self.gestor_clientes.buscar(limpia["cliente"])
        if cliente is None:
            raise FilaLoteInvalidaError("Llave foránea rota: el cliente no existe en GestorClientes")
        ruta: Union[Ruta, str] = SIN_RUTA
        if limpia["ruta"] != SIN_RUTA:
            ruta = self.gestor_rutas.buscar(limpia["ruta"])
            if ruta is None:
                raise FilaLoteInvalidaError("Llave foránea rota: la ruta no existe en GestorRutas")
        return Pedido(limpia["folio"], cliente, limpia["producto"], limpia["cantidad"],
                      limpia["origen"], limpia["destino"], limpia["estado"], ruta)

    def _procesar(self, filas: list[dict[str, str]], reporte: ReporteLote) -> list[Pedido]:
        aceptados: list[Pedido] = []
        vistos: set[str] = set()
        for linea, fila in enumerate(filas, start=2):
            reporte.leidas += 1
            try:
                pedido = self._construir(fila, vistos)
            except FilaLoteInvalidaError as error:
                rechazo = RegistroRechazo(linea, str(fila.get("folio") or "").strip(),
                                          str(error), dict(fila))
                reporte.rechazadas.append(rechazo)
                self.descartados.append(rechazo)
                continue
            vistos.add(pedido.folio)
            aceptados.append(pedido)
        reporte.aceptadas = len(aceptados)
        return aceptados

    def cargar(self) -> None:
        self.pedidos, self.descartados = [], []
        self.pedidos = self._procesar(leer_csv(self.ruta_archivo), ReporteLote())

    def cargar_lote(self, ruta_lote: str, ruta_rechazos: Optional[str] = None) -> ReporteLote:
        """Carga por lote: rechaza fila por fila y detiene todo si faltan columnas."""
        filas = leer_csv(ruta_lote)
        with open(ruta_lote, "r", encoding="utf-8") as archivo:
            encabezados = [c.strip() for c in archivo.readline().strip().split(",")]
        faltantes = [c for c in self.CAMPOS_CSV if c not in encabezados]
        if faltantes:
            raise EstructuraLoteError(f"Error estructural de archivo: columnas faltantes {faltantes}")
        reporte = ReporteLote()
        self.pedidos.extend(self._procesar(filas, reporte))
        self.guardar()
        if ruta_rechazos is not None:
            escribir_csv(ruta_rechazos, ["linea", "folio", "motivo"],
                         ({"linea": r.linea, "folio": r.clave, "motivo": r.motivo}
                          for r in reporte.rechazadas))
        return reporte
