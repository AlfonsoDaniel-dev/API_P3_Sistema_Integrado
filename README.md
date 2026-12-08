# Sistema integrado Gabinetes Eléctricos del Bajío y Rutas del Bajío

Proyecto final del Parcial 3 de **Análisis de Procesos de la Industria**, Universidad La Salle Bajío, grupo ISSC-311.
Docente: MCC. Eugenio Salvador Martínez Velázquez.

Backend en Python que integra en un solo sistema, sobre archivos CSV:

- **P1 Inventario:** materia prima, entradas, retiros atómicos y alertas bajo stock mínimo.
- **P2 Logística:** clientes, rutas y pedidos de Rutas del Bajío con máquina de estados y carga por lote.
- **P3 Producción:** estaciones de la línea, lista de materiales, órdenes de producción con liberación de todo o nada y análisis de capacidad.
- **Integración:** orden vinculada a pedido por `id_pedido`, descuento de inventario al liberar, cálculo de capacidad y bloqueo del despacho mientras la producción no esté terminada.

## Estructura

```
bajio/
  errores.py       jerarquía de excepciones de negocio (ErrorDominio)
  comun.py         claves consecutivas y lectura/escritura de CSV
  inventario.py    P1: GestorInventario
  logistica.py     P2: GestorClientes, GestorRutas, GestorPedidos
  produccion.py    P3: GestorEstaciones, GestorListaMateriales, GestorOrdenes
  capacidad.py     P3: ciclo, cuello de botella, takt time, unidades prometibles
  integracion.py   fachada SistemaBajio y validador de despacho
  datos_caso.py    datos iniciales del caso (PED-0101, GAB-400)
tests/             suite de pytest (99 casos)
mutaciones.py      pruebas de mutación (8 defectos inyectados)
demo.py            corrida de punta a punta del pedido PED-0101
notebooks/         cuaderno de Google Colab con el mismo código
```

## Ejecución

Requiere Python 3.10 o superior.

```
python -m pip install -r requirements.txt
python -m pytest -v
python -m pytest -m integracion -q
python -m pytest -q --cov=bajio --cov-report=term-missing
python mutaciones.py
python demo.py
```

`demo.py` crea la carpeta `datos/` con los CSV resultantes.

En Google Colab: abrir `notebooks/EquipoN_P3_Sistema_Integrado.ipynb` y elegir **Entorno de ejecución > Ejecutar todas**.

## Resultados de referencia

| Métrica | Valor |
|---|---|
| Casos de prueba | 99 aprobados |
| Cobertura de sentencias | 96 % |
| Mutaciones detectadas | 8 de 8 |
| PED-0101, flujo continuo | 278 min |
| PED-0101, lote secuencial | 1 000 min |
| Capacidad por material | 75 gabinetes, limitada por MP-001 |

## Equipo [N]

| Rol | Integrante |
|---|---|
| Arquitecto | [Nombre] |
| Desarrollador CRUD | Alfonso Daniel Cervantes Rodríguez |
| Encargado de Pruebas | [Nombre] |
| Documentador | [Nombre] |

## Uso de inteligencia artificial

Parte del código y de las pruebas se desarrolló con asistencia de Claude (Anthropic), con autorización del docente. El detalle está en el Anexo D de la documentación técnica.
