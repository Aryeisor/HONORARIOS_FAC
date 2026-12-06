"""Utilidades de las pruebas doradas.

Las pruebas doradas corren la app sobre los Excel reales de ``tests/datos/<Especialidad>/``
y comparan la salida contra:

1. ``referencia/salida_<especialidad>.xlsx``: la salida de la app guardada con
   ``tools/generar_referencia.py`` cuando se validó el comportamiento.
2. El archivo ``PEDIR FAC_*.xlsx`` trabajado por la contadora (solo las hojas que tenga).

Los datos son de pacientes: viven en ``tests/datos`` y NO se suben a Git.
"""
import os
import tempfile

from openpyxl import load_workbook

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATOS = os.path.join(RAIZ, "tests", "datos")
RUTA_METRICAS = os.path.join(RAIZ, "tests", "metricas_referencia.json")

# clave de la especialidad -> carpeta dentro de tests/datos
ESPECIALIDADES = {
    "ortopedia": "Ortopedia",
    "urologia": "Urologia",
    "cardiologia": "Cardiologia",
    "fonoaudiologia": "Fonoaudiologia",
}

# La contadora renombra AMARILLO a PARTICULAR a mano.
ALIAS_CONTADORA = {"PARTICULAR": "AMARILLO"}

# Orden final pedido por Miguel (se cumple desde la Fase 1).
ORDEN_HOJAS_FINAL = ["Sheet0", "ANULADOS", "AMARILLO", "DUPLICADOS", "PRE", "PEDIR FAC"]

_cache_salidas = {}


def carpeta(especialidad):
    return os.path.join(DATOS, ESPECIALIDADES[especialidad])


def _xlsx(especialidad):
    base = carpeta(especialidad)
    if not os.path.isdir(base):
        return []
    return sorted(
        f for f in os.listdir(base)
        if f.lower().endswith(".xlsx") and not f.startswith("~$")
    )


def buscar_entrada(especialidad):
    """Excel de entrada (el que baja de Hosvital con COOSALUD y HOSVIREPORT)."""
    candidatos = [f for f in _xlsx(especialidad) if not f.upper().startswith("PEDIR FAC")
                  and "copia" not in f.lower()]  # copias de prueba hechas a mano no son la entrada oficial
    return os.path.join(carpeta(especialidad), candidatos[0]) if candidatos else None


def buscar_contadora(especialidad):
    """Excel de salida trabajado por la contadora (PEDIR FAC_...)."""
    candidatos = [f for f in _xlsx(especialidad) if f.upper().startswith("PEDIR FAC")]
    return os.path.join(carpeta(especialidad), candidatos[0]) if candidatos else None


def ruta_referencia(especialidad):
    return os.path.join(carpeta(especialidad), "referencia", f"salida_{especialidad}.xlsx")


def generar_salida(especialidad, destino=None, bloquear=True):
    """Corre la app sobre la entrada de la especialidad y devuelve la ruta de la salida."""
    from honorarios_app.core.processor import process_excel

    entrada = buscar_entrada(especialidad)
    if destino is None:
        destino = os.path.join(tempfile.mkdtemp(prefix="dorado_"), f"{especialidad}.xlsx")
    process_excel(
        input_path=entrada,
        output_path=destino,
        especialidad=especialidad,
        bloquear_si_falta_hosvi=bloquear,
    )
    return destino


def salida_cacheada(especialidad):
    """La salida se genera una sola vez por corrida de pruebas.

    Se genera sin el bloqueo por HOSVIREPORT: el Excel de Urología de ejemplo trae a propósito
    un procedimiento que falta en HOSVIREPORT y la referencia conserva ese caso. El bloqueo
    se prueba aparte (tests/test_bloqueo_hosvi.py y test_dorado.py).
    """
    if especialidad not in _cache_salidas:
        _cache_salidas[especialidad] = generar_salida(especialidad, bloquear=False)
    return _cache_salidas[especialidad]


def normalizar(valor):
    if isinstance(valor, str):
        valor = valor.strip()
        return valor or None
    if isinstance(valor, float):
        return round(valor, 2)
    return valor


def filas_de(ws):
    """Filas de la hoja con valores normalizados y sin celdas vacías al final."""
    filas = []
    for fila in ws.iter_rows(values_only=True):
        valores = [normalizar(v) for v in fila]
        while valores and valores[-1] is None:
            valores.pop()
        filas.append(tuple(valores))
    while filas and not filas[-1]:
        filas.pop()
    return filas


def _color(color):
    if color is None:
        return None
    return getattr(color, "rgb", None) if isinstance(getattr(color, "rgb", None), str) else None


def huella_estilos(ws):
    """Resumen del formato visible: panel congelado, anchos y estilo de cada celda con valor."""
    anchos = {
        letra: round(dim.width or 0, 1)
        for letra, dim in sorted(ws.column_dimensions.items())
    }
    celdas = []
    for fila in ws.iter_rows():
        for celda in fila:
            if celda.value is None:
                continue
            relleno = celda.fill.fgColor.rgb if celda.fill and celda.fill.fill_type == "solid" else None
            celdas.append((
                celda.coordinate,
                bool(celda.font.bold),
                _color(celda.font.color),
                relleno if isinstance(relleno, str) else None,
                celda.alignment.horizontal,
                celda.border.left.style,
            ))
    return {"congelado": ws.freeze_panes, "anchos": anchos, "celdas": celdas}


def comparar_filas(nombre, obtenidas, esperadas, maximo=8):
    """Devuelve una lista corta de diferencias legibles (vacía si son iguales)."""
    problemas = []
    if len(obtenidas) != len(esperadas):
        problemas.append(f"[{nombre}] filas: app={len(obtenidas)} esperadas={len(esperadas)}")
    for i in range(min(len(obtenidas), len(esperadas))):
        a, b = obtenidas[i], esperadas[i]
        if a == b:
            continue
        for j in range(max(len(a), len(b))):
            va = a[j] if j < len(a) else None
            vb = b[j] if j < len(b) else None
            if va != vb:
                problemas.append(f"[{nombre}] fila {i + 1}, columna {j + 1}: app={va!r} esperado={vb!r}")
                break
        if len(problemas) >= maximo:
            problemas.append("...")
            break
    return problemas


def abrir(ruta):
    return load_workbook(ruta, data_only=False)


def metricas_de(ws):
    encabezado = [c.value for c in ws[1]]
    sumas = {}
    for nombre in ("SALDO", "VLR. A AUTORIZAR", "TOTAL COOSALUD"):
        if nombre not in encabezado:
            continue
        col = encabezado.index(nombre)
        total = 0.0
        for fila in ws.iter_rows(min_row=2, values_only=True):
            valor = fila[col] if col < len(fila) else None
            if isinstance(valor, (int, float)):
                total += valor
        sumas[nombre] = round(total, 2)
    filas_datos = 0
    if "CONTRATO" in encabezado:
        col = encabezado.index("CONTRATO")
        filas_datos = sum(
            1 for fila in ws.iter_rows(min_row=2, values_only=True)
            if col < len(fila) and fila[col] not in (None, "")
        )
    return {"filas_datos": filas_datos, "sumas": sumas}
