"""Jerarquía única de excepciones de negocio del sistema integrado del Bajío."""


class ErrorDominio(ValueError):
    """Base de todas las excepciones de negocio; hereda de ValueError."""


# --- Comunes ---
class CantidadInvalidaError(ErrorDominio):
    """La cantidad no es un número válido para la operación."""


class EntidadNoEncontradaError(ErrorDominio):
    """No existe la clave o folio solicitado."""


class TransicionInvalidaError(ErrorDominio):
    """La máquina de estados no permite el cambio solicitado."""


class FilaLoteInvalidaError(ErrorDominio):
    """Una fila individual de un CSV incumple las reglas de limpieza o de negocio."""


class EstructuraLoteError(ErrorDominio):
    """El archivo de lote carece de columnas obligatorias."""


# --- P1 Inventario ---
class RetiroInvalidoError(ErrorDominio):
    """Un retiro de materia prima excede la existencia disponible."""


# --- P2 Logística ---
class ClienteNoRegistradoError(ErrorDominio):
    """El cliente indicado no existe en GestorClientes."""


class RutaInvalidaError(ErrorDominio):
    """La ruta indicada no existe en GestorRutas."""


class AsignacionRutaError(ErrorDominio):
    """Se intentó asignar ruta fuera de 'pendiente' o por segunda vez."""


# --- P3 Producción e integración ---
class ProductoSinListaError(ErrorDominio):
    """El producto no tiene lista de materiales registrada."""


class MaterialInsuficienteError(ErrorDominio):
    """Algún insumo no alcanza para liberar la orden; no se descuenta nada."""

    def __init__(self, faltantes: dict[str, float]) -> None:
        self.faltantes = dict(faltantes)
        detalle = ", ".join(f"{clave}: faltan {cant:g}" for clave, cant in faltantes.items())
        super().__init__(f"Material insuficiente, la orden no se libera ({detalle})")


class VinculoPedidoError(ErrorDominio):
    """La orden no puede vincularse al pedido indicado."""


class DespachoNoPermitidoError(ErrorDominio):
    """El pedido no puede salir o cancelarse por el estado de su producción."""
