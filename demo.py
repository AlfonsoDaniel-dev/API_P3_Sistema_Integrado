"""Corrida de punta a punta del pedido PED-0101 sobre CSV reales en el directorio datos/."""

import datetime
import shutil

from bajio import capacidad as cap
from bajio.datos_caso import escribir_datos_caso
from bajio.errores import ErrorDominio
from bajio.integracion import SistemaBajio

DIRECTORIO = "datos"


def intentar(descripcion, accion):
    try:
        accion()
        print(f"  [OK]        {descripcion}")
    except ErrorDominio as error:
        print(f"  [RECHAZADO] {descripcion} -> {type(error).__name__}: {error}")


def main() -> None:
    print("Fecha de ejecución:", datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    shutil.rmtree(DIRECTORIO, ignore_errors=True)
    escribir_datos_caso(DIRECTORIO)
    s = SistemaBajio(DIRECTORIO)
    linea = s.estaciones.listar()

    print("\n1. Informe del PED-0101")
    inf = s.informe_pedido("PED-0101")
    print("   Requerido:", inf.requeridos, "| Alcanza:", inf.alcanza, "| Alertas:", inf.alertas)
    print(f"   Flujo continuo: {inf.flujo_continuo_min:g} min | Lote secuencial: {inf.lote_secuencial_min:g} min")
    print("   Puntos de calidad:", inf.puntos_calidad)

    print("\n2. Capacidad")
    print("   Cuello estándar:", cap.cuello_botella(linea), "| con 2 soldadoras:",
          cap.cuello_botella(linea, {"EST-03": 2}))
    print("   Takt (5 turnos de 480 min, 20 gabinetes):", cap.takt_time(2400, 20), "min")
    print("   Material permite:", s.lista.capacidad_por_material("GAB-400"))
    print("   Prometibles en 1 turno:", cap.unidades_prometibles(
        s.lista.capacidad_por_material("GAB-400"), linea, 480))

    print("\n3. Regla de todo o nada")
    grande = s.ordenes.crear("GAB-400", 76)
    intentar(f"Liberar {grande.folio} de 76 gabinetes", lambda: s.ordenes.liberar(grande.folio))
    print("   Existencias tras el rechazo:", {m.clave: m.existencia for m in s.inventario.listar()})
    s.ordenes.cancelar(grande.folio)

    print("\n4. Ciclo de punta a punta del PED-0101")
    s.rutas.crear("Celaya", "Guanajuato Capital", "Rutas del Bajío")
    orden = s.ordenes.crear("GAB-400", 20, "PED-0101")
    intentar(f"Crear {orden.folio} vinculada a PED-0101", lambda: None)
    intentar("Crear otra orden de 1 para PED-0101", lambda: s.ordenes.crear("GAB-400", 1, "PED-0101"))
    intentar(f"Liberar {orden.folio}", lambda: print("   Alertas:", [m.clave for m in s.ordenes.liberar(orden.folio)]))
    print("   Existencias:", {m.clave: m.existencia for m in s.inventario.listar()})
    intentar("Cancelar PED-0101 con orden liberada", lambda: s.pedidos.cambiar_estado("PED-0101", "cancelado"))
    s.ordenes.iniciar(orden.folio)
    s.pedidos.asignar_ruta("PED-0101", "RUTA-001")
    intentar("Enviar PED-0101 con la orden en proceso",
             lambda: s.pedidos.cambiar_estado("PED-0101", "en_transito"))
    s.ordenes.terminar(orden.folio)
    intentar("Enviar PED-0101 con la orden terminada",
             lambda: s.pedidos.cambiar_estado("PED-0101", "en_transito"))
    intentar("Entregar PED-0101", lambda: s.pedidos.cambiar_estado("PED-0101", "entregado"))

    print("\n5. Archivos CSV resultantes")
    for nombre in ("materias_primas.csv", "ordenes_produccion.csv", "pedidos.csv"):
        print(f"--- {nombre} ---")
        with open(f"{DIRECTORIO}/{nombre}", encoding="utf-8") as f:
            print(f.read().strip())


if __name__ == "__main__":
    main()
