"""Inyecta defectos uno a la vez y comprueba que la suite los detecte (pruebas de mutación)."""

import datetime
import os
import subprocess
import sys

MUTACIONES = [
    ("M1", "bajio/produccion.py",
     "        if faltan:\n            raise MaterialInsuficienteError(faltan)\n", "",
     "liberar() deja de bloquear cuando falta material (R-PRO-03)"),
    ("M2", "bajio/inventario.py",
     "        faltan = self.faltantes(requerimientos)\n        if faltan:",
     "        faltan = {}\n        if faltan:",
     "retirar_lote() descuenta sin validar existencias (R-INV-03)"),
    ("M3", "bajio/inventario.py",
     "return self.existencia < self.stock_minimo",
     "return self.existencia <= self.stock_minimo",
     "La alerta se dispara también cuando la existencia es igual al mínimo (R-INV-04)"),
    ("M4", "bajio/integracion.py",
     "            if terminadas < pedido.cantidad:",
     "            if terminadas < 0:",
     "El pedido sale aunque la producción no esté terminada (R-INT-03)"),
    ("M5", "bajio/produccion.py",
     "        if comprometido + cantidad > pedido.cantidad:",
     "        if cantidad > pedido.cantidad:",
     "Se permite sobreproducir con varias órdenes parciales (R-INT-01)"),
    ("M6", "bajio/capacidad.py",
     "    return tiempo_unidad(estaciones) + (cantidad - 1) * ciclo",
     "    return tiempo_unidad(estaciones) + cantidad * ciclo",
     "Error de un ciclo en el tiempo de flujo continuo (R-PRO-06)"),
    ("M7", "bajio/logistica.py",
     "        if pedido.ruta != SIN_RUTA:\n            raise AsignacionRutaError",
     "        if False:\n            raise AsignacionRutaError",
     "Se permite reasignar ruta (R-PED-06)"),
    ("M8", "bajio/produccion.py",
     '    "liberada": ("en_proceso",),', '    "liberada": ("en_proceso", "cancelada"),',
     "Se permite cancelar una orden con material ya descontado (R-PRO-04)"),
]


def correr_suite() -> int:
    entorno = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    return subprocess.run([sys.executable, "-m", "pytest", "-q", "-x", "-p", "no:cacheprovider"],
                          capture_output=True, text=True, env=entorno).returncode


def main() -> None:
    print("Fecha de ejecución:", datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    if correr_suite() != 0:
        print("La suite no está en verde; no se ejecutan mutaciones.")
        return
    detectadas = 0
    for clave, archivo, antes, despues, descripcion in MUTACIONES:
        with open(archivo, encoding="utf-8") as f:
            original = f.read()
        assert original.count(antes) == 1, f"Bloque no encontrado para {clave}"
        try:
            with open(archivo, "w", encoding="utf-8") as f:
                f.write(original.replace(antes, despues, 1))
            codigo = correr_suite()
        finally:
            with open(archivo, "w", encoding="utf-8") as f:
                f.write(original)
        estado = "DETECTADA" if codigo == 1 else "SOBREVIVIÓ"
        detectadas += codigo == 1
        print(f"  {clave} {estado:<10} {descripcion}")
    print(f"Resultado: {detectadas} de {len(MUTACIONES)} mutaciones detectadas. Código restaurado.")


if __name__ == "__main__":
    main()
