"""Análisis de capacidad de la línea: tiempo de ciclo, cuello de botella, takt time y promesas."""

import math
from typing import Iterable, Optional

from .errores import CantidadInvalidaError
from .produccion import Estacion


def _validar_cantidad(cantidad: int) -> None:
    if isinstance(cantidad, bool) or not isinstance(cantidad, int) or cantidad < 0:
        raise CantidadInvalidaError("Cantidad inválida: debe ser un entero no negativo")


def tiempos_efectivos(estaciones: Iterable[Estacion],
                      maquinas: Optional[dict[str, int]] = None) -> dict[str, float]:
    """Tiempo por unidad de cada estación; con k máquinas en paralelo el ritmo es t / k."""
    maquinas = maquinas or {}
    resultado = {}
    for e in estaciones:
        k = maquinas.get(e.clave, 1)
        if k < 1:
            raise CantidadInvalidaError(f"Máquinas inválidas en {e.clave}")
        resultado[e.clave] = e.tiempo_min / k
    return resultado


def tiempo_unidad(estaciones: list[Estacion]) -> float:
    """Tiempo que tarda una unidad en recorrer la línea completa."""
    return sum(e.tiempo_min for e in estaciones)


def cuello_botella(estaciones: list[Estacion], maquinas: Optional[dict[str, int]] = None) -> tuple[str, float]:
    """Estación de mayor tiempo efectivo: fija el tiempo de ciclo de la línea."""
    efectivos = tiempos_efectivos(estaciones, maquinas)
    clave = max(efectivos, key=efectivos.get)
    return clave, efectivos[clave]


def tiempo_lote_secuencial(estaciones: list[Estacion], cantidad: int) -> float:
    _validar_cantidad(cantidad)
    return cantidad * tiempo_unidad(estaciones)


def tiempo_flujo_continuo(estaciones: list[Estacion], cantidad: int,
                          maquinas: Optional[dict[str, int]] = None) -> float:
    """T = tiempo de una unidad + (n − 1) × tiempo de ciclo; 0 unidades tardan 0 min."""
    _validar_cantidad(cantidad)
    if cantidad == 0:
        return 0.0
    _, ciclo = cuello_botella(estaciones, maquinas)
    return tiempo_unidad(estaciones) + (cantidad - 1) * ciclo


def unidades_en(estaciones: list[Estacion], minutos: float,
                maquinas: Optional[dict[str, int]] = None) -> int:
    """Unidades terminadas en flujo continuo dentro de un horizonte de minutos."""
    t1 = tiempo_unidad(estaciones)
    if minutos < t1:
        return 0
    _, ciclo = cuello_botella(estaciones, maquinas)
    return int((minutos - t1) // ciclo) + 1


def takt_time(minutos_disponibles: float, demanda: int) -> float:
    """Takt = tiempo disponible / demanda: ritmo al que el cliente consume."""
    if demanda <= 0:
        raise CantidadInvalidaError("La demanda debe ser mayor a 0")
    return minutos_disponibles / demanda


def utilizacion(estaciones: list[Estacion], maquinas: Optional[dict[str, int]] = None) -> dict[str, float]:
    """Fracción del ciclo que cada estación trabaja (1.0 en el cuello de botella)."""
    efectivos = tiempos_efectivos(estaciones, maquinas)
    ciclo = max(efectivos.values())
    return {clave: t / ciclo for clave, t in efectivos.items()}


def unidades_prometibles(capacidad_material: dict[str, int], estaciones: list[Estacion],
                         minutos_horizonte: float) -> int:
    """Lo que se puede prometer: el mínimo entre lo que permite el material y la línea."""
    return min(min(capacidad_material.values()), unidades_en(estaciones, minutos_horizonte))


def turnos_necesarios(minutos: float, minutos_por_turno: float = 480) -> int:
    return math.ceil(minutos / minutos_por_turno) if minutos > 0 else 0
