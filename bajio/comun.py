"""Utilidades compartidas: claves consecutivas, lectura y escritura de CSV."""

import csv
from dataclasses import dataclass, field
from typing import Any, Iterable


def siguiente_consecutivo(claves: Iterable[str], prefijo: str, ancho: int) -> str:
    """Devuelve PREFIJO-NNNN a partir del mayor sufijo numérico existente."""
    maximo = 0
    for clave in claves:
        partes = str(clave).strip().split("-")
        if len(partes) == 2 and partes[0] == prefijo and partes[1].isdigit():
            maximo = max(maximo, int(partes[1]))
    return f"{prefijo}-{maximo + 1:0{ancho}d}"


def leer_csv(ruta: str) -> list[dict[str, str]]:
    """Lee un CSV UTF-8; si el archivo no existe devuelve lista vacía."""
    try:
        with open(ruta, "r", encoding="utf-8", newline="") as archivo:
            return list(csv.DictReader(archivo))
    except FileNotFoundError:
        return []


def escribir_csv(ruta: str, campos: list[str], filas: Iterable[dict[str, Any]]) -> None:
    """Sobrescribe el CSV completo, sin duplicar registros."""
    with open(ruta, "w", encoding="utf-8", newline="") as archivo:
        escritor = csv.DictWriter(archivo, fieldnames=campos)
        escritor.writeheader()
        for fila in filas:
            escritor.writerow(fila)


@dataclass
class RegistroRechazo:
    """Fila descartada durante una carga de CSV."""

    linea: int
    clave: str
    motivo: str
    fila: dict[str, Any] = field(default_factory=dict)


@dataclass
class ReporteLote:
    """Resumen de una carga por lote."""

    leidas: int = 0
    aceptadas: int = 0
    rechazadas: list[RegistroRechazo] = field(default_factory=list)
