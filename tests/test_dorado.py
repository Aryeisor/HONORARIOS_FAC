"""Pruebas doradas: la salida de la app no debe cambiar al refactorizar.

Si faltan los Excel de ``tests/datos/<Especialidad>/`` (datos de pacientes, fuera de Git),
las pruebas de esa especialidad se saltan.
"""
import json
import os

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


@pytest.mark.xfail(reason="Fase 1: las hojas aún no se reordenan ni incluyen Sheet0", strict=True)
@pytest.mark.parametrize("esp", ESPS)
def test_orden_final_de_hojas(esp):
    _requiere_entrada(esp)
    salida = abrir(salida_cacheada(esp))
    assert salida.sheetnames == ORDEN_HOJAS_FINAL
