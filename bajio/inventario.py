"""Módulo P1: inventario de materia prima, retiros, validaciones y persistencia CSV."""

from dataclasses import dataclass
from typing import Optional

from .comun import RegistroRechazo, escribir_csv, leer_csv, siguiente_consecutivo
from .errores import CantidadInvalidaError, EntidadNoEncontradaError, RetiroInvalidoError


def numero(valor) -> float:
    """Convierte a float rechazando booleanos, texto no numérico y NaN."""
    if isinstance(valor, bool):
        raise CantidadInvalidaError("Cantidad inválida: no es numérica")
    try:
        convertido = float(str(valor).strip())
    except (TypeError, ValueError) as exc:
        raise CantidadInvalidaError(f"Cantidad inválida: {valor!r} no es numérica") from exc
    if convertido != convertido:  # NaN
        raise CantidadInvalidaError("Cantidad inválida: NaN")
    return convertido


def formato(valor: float) -> str:
    """Escribe 450.0 como '450' y 0.5 como '0.5' en los CSV."""
    return f"{valor:g}"


@dataclass
class MateriaPrima:
    """Insumo del almacén con su existencia y su stock mínimo (punto de reorden)."""

    clave: str
    descripcion: str
    unidad: str
    existencia: float
    stock_minimo: float

    def __post_init__(self) -> None:
        if not self.clave.strip() or not self.descripcion.strip() or not self.unidad.strip():
            raise ValueError("Clave, descripción y unidad son obligatorias")
        self.existencia = numero(self.existencia)
        self.stock_minimo = numero(self.stock_minimo)
        if self.existencia < 0 or self.stock_minimo < 0:
            raise CantidadInvalidaError("Existencia y stock mínimo no pueden ser negativos")

    @property
    def bajo_minimo(self) -> bool:
        """R-INV-04: la alerta se emite cuando la existencia es menor al stock mínimo."""
        return self.existencia < self.stock_minimo

    def to_dict(self) -> dict[str, str]:
        return {
            "clave": self.clave,
            "descripcion": self.descripcion,
            "unidad": self.unidad,
            "existencia": formato(self.existencia),
            "stock_minimo": formato(self.stock_minimo),
        }


class GestorInventario:
    """CRUD de materia prima con retiros atómicos y persistencia en materias_primas.csv."""

    CAMPOS_CSV = ["clave", "descripcion", "unidad", "existencia", "stock_minimo"]

    def __init__(self, ruta_archivo: str = "materias_primas.csv") -> None:
        self.ruta_archivo = str(ruta_archivo)
        self.materias: list[MateriaPrima] = []
        self.descartados: list[RegistroRechazo] = []
        self.cargar()

    # ---------- CRUD ----------
    def crear(self, descripcion: str, unidad: str, existencia, stock_minimo) -> MateriaPrima:
        clave = siguiente_consecutivo([m.clave for m in self.materias], "MP", 3)
        materia = MateriaPrima(clave, descripcion.strip(), unidad.strip(), existencia, stock_minimo)
        self.materias.append(materia)
        self.guardar()
        return materia

    def buscar(self, clave: str) -> Optional[MateriaPrima]:
        clave = str(clave).strip()
        return next((m for m in self.materias if m.clave == clave), None)

    def obtener(self, clave: str) -> MateriaPrima:
        materia = self.buscar(clave)
        if materia is None:
            raise EntidadNoEncontradaError(f"No existe la materia prima {clave!r}")
        return materia

    def listar(self) -> list[MateriaPrima]:
        return list(self.materias)

    def actualizar_stock_minimo(self, clave: str, nuevo_minimo) -> MateriaPrima:
        materia = self.obtener(clave)
        valor = numero(nuevo_minimo)
        if valor < 0:
            raise CantidadInvalidaError("El stock mínimo no puede ser negativo")
        materia.stock_minimo = valor
        self.guardar()
        return materia

    def eliminar(self, clave: str) -> None:
        materia = self.obtener(clave)
        self.materias.remove(materia)
        self.guardar()

    # ---------- Movimientos ----------
    def registrar_entrada(self, clave: str, cantidad) -> MateriaPrima:
        """R-INV-01: una entrada exige cantidad mayor a 0."""
        materia = self.obtener(clave)
        valor = numero(cantidad)
        if valor <= 0:
            raise CantidadInvalidaError("Cantidad inválida: la entrada debe ser mayor a 0")
        materia.existencia += valor
        self.guardar()
        return materia

    def registrar_retiro(self, clave: str, cantidad) -> MateriaPrima:
        """R-INV-02 y R-INV-03: retiro mayor a 0 y no mayor a la existencia."""
        self.retirar_lote({clave: cantidad})
        return self.obtener(clave)

    def faltantes(self, requerimientos: dict[str, float]) -> dict[str, float]:
        """Devuelve, por insumo, cuánto falta para cubrir los requerimientos (vacío si alcanza)."""
        resultado: dict[str, float] = {}
        for clave, requerido in requerimientos.items():
            materia = self.obtener(clave)
            if numero(requerido) > materia.existencia:
                resultado[clave] = round(numero(requerido) - materia.existencia, 6)
        return resultado

    def retirar_lote(self, requerimientos: dict[str, float]) -> None:
        """Retira varios insumos con la regla de todo o nada: valida todo antes de tocar nada."""
        for clave, cantidad in requerimientos.items():
            if numero(cantidad) <= 0:
                raise CantidadInvalidaError(
                    f"Cantidad inválida para {clave}: el retiro debe ser mayor a 0"
                )
        faltan = self.faltantes(requerimientos)
        if faltan:
            detalle = ", ".join(f"{k}: faltan {v:g}" for k, v in faltan.items())
            raise RetiroInvalidoError(f"Retiro mayor a la existencia ({detalle})")
        for clave, cantidad in requerimientos.items():
            self.obtener(clave).existencia -= numero(cantidad)
        self.guardar()

    def bajo_minimo(self) -> list[MateriaPrima]:
        return [m for m in self.materias if m.bajo_minimo]

    # ---------- Persistencia ----------
    def guardar(self) -> None:
        escribir_csv(self.ruta_archivo, self.CAMPOS_CSV, (m.to_dict() for m in self.materias))

    def cargar(self) -> None:
        self.materias, self.descartados = [], []
        vistas: set[str] = set()
        for linea, fila in enumerate(leer_csv(self.ruta_archivo), start=2):
            clave = str(fila.get("clave") or "").strip()
            try:
                if not clave or clave in vistas:
                    raise ValueError("Clave duplicada o vacía")
                materia = MateriaPrima(
                    clave,
                    str(fila.get("descripcion") or "").strip(),
                    str(fila.get("unidad") or "").strip(),
                    fila.get("existencia"),
                    fila.get("stock_minimo"),
                )
            except ValueError as error:
                self.descartados.append(RegistroRechazo(linea, clave, str(error), dict(fila)))
                continue
            vistas.add(clave)
            self.materias.append(materia)
