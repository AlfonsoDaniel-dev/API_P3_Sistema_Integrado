"""Escribe los CSV iniciales con los datos del caso Gabinetes Eléctricos del Bajío."""

import os

from .comun import escribir_csv

MATERIAS_PRIMAS = [
    ("MP-001", "Lámina de acero calibre 20", "kg", 450, 200),
    ("MP-002", 'Tornillo hexagonal 1/4"', "pieza", 12000, 5000),
    ("MP-003", "Pintura industrial gris RAL 7035", "L", 80, 100),
    ("MP-004", "Cable eléctrico calibre 12 AWG", "m", 300, 150),
]
ESTACIONES = [
    ("EST-01", "Corte de lámina", 1, 6, "no"),
    ("EST-02", "Doblez", 2, 8, "no"),
    ("EST-03", "Soldadura y armado", 3, 12, "si"),
    ("EST-04", "Pintura electrostática", 4, 10, "si"),
    ("EST-05", "Ensamble eléctrico", 5, 9, "no"),
    ("EST-06", "Inspección final y empaque", 6, 5, "si"),
]
LISTA_MATERIALES = [
    ("GAB-400", "MP-001", 6, "EST-01"),
    ("GAB-400", "MP-002", 16, "EST-03"),
    ("GAB-400", "MP-003", 0.5, "EST-04"),
    ("GAB-400", "MP-004", 3, "EST-05"),
]
CLIENTES = [("CLI-010", "Constructora Guanajuato S.A.", "Guanajuato", "")]
PEDIDOS = [("PED-0101", "CLI-010", "GAB-400", 20, "Celaya", "Guanajuato Capital", "pendiente", "Sin ruta")]


def escribir_datos_caso(directorio: str) -> None:
    os.makedirs(directorio, exist_ok=True)
    ruta = lambda n: os.path.join(directorio, n)  # noqa: E731
    escribir_csv(ruta("materias_primas.csv"), ["clave", "descripcion", "unidad", "existencia", "stock_minimo"],
                 (dict(zip(["clave", "descripcion", "unidad", "existencia", "stock_minimo"], f))
                  for f in MATERIAS_PRIMAS))
    escribir_csv(ruta("estaciones.csv"), ["clave", "nombre", "secuencia", "tiempo_min", "requiere_inspeccion"],
                 (dict(zip(["clave", "nombre", "secuencia", "tiempo_min", "requiere_inspeccion"], f))
                  for f in ESTACIONES))
    escribir_csv(ruta("lista_materiales.csv"),
                 ["producto", "materia_prima", "cantidad_por_unidad", "estacion_consumo"],
                 (dict(zip(["producto", "materia_prima", "cantidad_por_unidad", "estacion_consumo"], f))
                  for f in LISTA_MATERIALES))
    escribir_csv(ruta("clientes.csv"), ["clave", "nombre", "ciudad", "telefono"],
                 (dict(zip(["clave", "nombre", "ciudad", "telefono"], f)) for f in CLIENTES))
    escribir_csv(ruta("rutas.csv"), ["clave", "origen", "destino", "transportista"], [])
    escribir_csv(ruta("pedidos.csv"),
                 ["folio", "cliente", "producto", "cantidad", "origen", "destino", "estado", "ruta"],
                 (dict(zip(["folio", "cliente", "producto", "cantidad", "origen", "destino", "estado",
                            "ruta"], f)) for f in PEDIDOS))
    escribir_csv(ruta("ordenes_produccion.csv"), ["folio", "producto", "cantidad", "id_pedido", "estado"], [])
