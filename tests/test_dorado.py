"""Pruebas doradas: la salida de la app no debe cambiar al refactorizar.

Si faltan los Excel de ``tests/datos/<Especialidad>/`` (datos de pacientes, fuera de Git),
las pruebas de esa especialidad se saltan.
"""
import json
import os
import tempfile

import pytest

from tests.utilidades_dorado import (
    ALIAS_CONTADORA,
    ESPECIALIDADES,
    ORDEN_HOJAS_FINAL,
    RUTA_METRICAS,
    abrir,
    buscar_contadora,
    buscar_entrada,
    comparar_filas,
    filas_de,
    huella_estilos,
    metricas_de,
    ruta_referencia,
    salida_cacheada,
)

ESPS = list(ESPECIALIDADES)


def _requiere_entrada(esp):
    if not buscar_entrada(esp):
        pytest.skip(f"No hay Excel de entrada en tests/datos/{ESPECIALIDADES[esp]}")


def _requiere_referencia(esp):
    _requiere_entrada(esp)
    if not os.path.exists(ruta_referencia(esp)):
        pytest.skip(
            "Falta la referencia. Genérala con: python tools/generar_referencia.py " + esp
        )


@pytest.mark.parametrize("esp", ESPS)
def test_salida_igual_a_la_referencia(esp):
    """Cada hoja de la referencia debe salir igual (valores y fórmulas)."""
    _requiere_referencia(esp)
    salida = abrir(salida_cacheada(esp))
    referencia = abrir(ruta_referencia(esp))

    problemas = []
    for nombre in referencia.sheetnames:
        if nombre not in salida.sheetnames:
            problemas.append(f"Falta la hoja {nombre}")
            continue
        problemas += comparar_filas(nombre, filas_de(salida[nombre]), filas_de(referencia[nombre]))
    assert not problemas, "\n".join(problemas)


@pytest.mark.parametrize("esp", ESPS)
def test_estilos_iguales_a_la_referencia(esp):
    """Relleno, negrita, anchos, alineación y panel congelado de cada hoja."""
    _requiere_referencia(esp)
    salida = abrir(salida_cacheada(esp))
    referencia = abrir(ruta_referencia(esp))

    problemas = []
    for nombre in referencia.sheetnames:
        if nombre not in salida.sheetnames:
            continue
        a, b = huella_estilos(salida[nombre]), huella_estilos(referencia[nombre])
        if a["congelado"] != b["congelado"]:
            problemas.append(f"[{nombre}] panel congelado: {a['congelado']} vs {b['congelado']}")
        if a["anchos"] != b["anchos"]:
            problemas.append(f"[{nombre}] anchos de columna distintos")
        if a["celdas"] != b["celdas"]:
            problemas.append(f"[{nombre}] estilo de celdas distinto")
    assert not problemas, "\n".join(problemas)


@pytest.mark.parametrize("esp", ESPS)
def test_contraste_con_el_archivo_de_la_contadora(esp):
    """Las hojas que la contadora conserva (PEDIR FAC_...) deben coincidir con la app."""
    _requiere_entrada(esp)
    contadora = buscar_contadora(esp)
    if not contadora:
        pytest.skip("No hay archivo de la contadora para esta especialidad")
    salida = abrir(salida_cacheada(esp))
    libro = abrir(contadora)

    problemas = []
    comparadas = 0
    for nombre in libro.sheetnames:
        destino = ALIAS_CONTADORA.get(nombre, nombre)
        if destino not in salida.sheetnames or nombre == "LIQUIDACION":
            continue
        comparadas += 1
        problemas += comparar_filas(nombre, filas_de(salida[destino]), filas_de(libro[nombre]))
    assert comparadas, "No se pudo comparar ninguna hoja"
    assert not problemas, "\n".join(problemas)


@pytest.mark.parametrize("esp", ESPS)
def test_metricas_de_referencia(esp):
    """Filas por hoja y totales (sin datos de pacientes) versionados en Git."""
    _requiere_entrada(esp)
    if not os.path.exists(RUTA_METRICAS):
        pytest.skip("Falta tests/metricas_referencia.json")
    with open(RUTA_METRICAS, encoding="utf-8") as f:
        esperado = json.load(f).get(esp)
    if not esperado:
        pytest.skip(f"Sin métricas guardadas para {esp}")

    salida = abrir(salida_cacheada(esp))
    obtenido = {nombre: metricas_de(salida[nombre]) for nombre in esperado}
    assert obtenido == esperado


@pytest.mark.parametrize("esp", ESPS)
def test_orden_final_de_hojas(esp):
    _requiere_entrada(esp)
    salida = abrir(salida_cacheada(esp))
    assert salida.sheetnames == ORDEN_HOJAS_FINAL


@pytest.mark.parametrize("esp", ESPS)
def test_sheet0_intacta_como_primera_hoja(esp):
    """Sheet0 viaja tal cual (valores, formato y anchos) como primera hoja."""
    _requiere_entrada(esp)
    entrada = abrir(buscar_entrada(esp))
    salida = abrir(salida_cacheada(esp))
    original = entrada[entrada.sheetnames[0]]
    copia = salida[salida.sheetnames[0]]

    assert copia.title == original.title
    problemas = comparar_filas("Sheet0", filas_de(copia), filas_de(original))
    assert not problemas, "\n".join(problemas)
    a, b = huella_estilos(copia), huella_estilos(original)
    assert a["celdas"] == b["celdas"]
    assert a["anchos"] == b["anchos"]
    assert copia.freeze_panes == original.freeze_panes


@pytest.mark.parametrize("esp", ["ortopedia", "urologia"])
def test_hosvireport_incompleta_bloquea_con_los_excel_reales(esp):
    """Si la entrada real trae un procedimiento sin HOSVIREPORT, no se genera el archivo."""
    from honorarios_app.core.errors import HosvireportIncompletoError
    from honorarios_app.core.processor import process_excel

    _requiere_entrada(esp)
    destino = os.path.join(tempfile.mkdtemp(prefix="bloqueo_"), "salida.xlsx")
    try:
        process_excel(buscar_entrada(esp), destino, especialidad=esp)
    except HosvireportIncompletoError as error:
        assert error.faltantes
        assert not os.path.exists(destino), "No debe quedar archivo de salida"
        assert "HOSVIREPORT" in str(error)
    else:
        pytest.skip("La entrada de ejemplo ya trae HOSVIREPORT completa")


def test_urologia_completa_la_hosvireport_y_liquida_el_caso_bloqueado():
    """Se agrega a una copia el registro que faltaba y el procedimiento ya se calcula."""
    from honorarios_app.core.errors import HosvireportIncompletoError
    from honorarios_app.core.processor import process_excel

    esp = "urologia"
    _requiere_entrada(esp)
    carpeta_tmp = tempfile.mkdtemp(prefix="completa_")
    try:
        process_excel(buscar_entrada(esp), os.path.join(carpeta_tmp, "x.xlsx"), especialidad=esp)
    except HosvireportIncompletoError as error:
        faltantes = error.faltantes
    else:
        pytest.skip("La entrada de ejemplo ya trae HOSVIREPORT completa")

    libro = abrir(buscar_entrada(esp))
    hoja = libro["HOSVIREPORT"]
    encabezado = {str(c.value).strip().upper(): c.column for c in hoja[1] if c.value}
    modelo = [c.value for c in hoja[2]]
    for f in faltantes:
        nueva = list(modelo)
        nueva[encabezado["FACTURA"] - 1] = f["factura"]
        nueva[encabezado["COD_PROCED"] - 1] = f["codigo"]
        nueva[encabezado["DOCUMENTO"] - 1] = f["identificacion"]
        hoja.append(nueva)
    completa = os.path.join(carpeta_tmp, "entrada_completa.xlsx")
    libro.save(completa)

    salida = os.path.join(carpeta_tmp, "salida.xlsx")
    resultado = process_excel(completa, salida, especialidad=esp)
    pre = abrir(salida)["PRE"]
    encabezado_pre = [c.value for c in pre[1]]
    col_rol = encabezado_pre.index("ROL HOSVI")
    col_cod = encabezado_pre.index("CODIGO PROCEDIMIENTO")
    col_fac = [i for i, h in enumerate(encabezado_pre) if str(h).strip().upper() == "NO FAC"][0]
    for f in faltantes:
        filas = [
            r for r in pre.iter_rows(min_row=2, values_only=True)
            if str(r[col_fac]).strip() == f["factura"] and str(r[col_cod]).strip() == f["codigo"]
        ]
        assert filas and all(r[col_rol] for r in filas), "El procedimiento debe quedar con rol de HOSVIREPORT"
    assert resultado.pre_rows > 0
