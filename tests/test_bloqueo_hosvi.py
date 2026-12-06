"""Pruebas del bloqueo por HOSVIREPORT incompleta, avisos, Sheet0 y orden de hojas.

Usan libros armados en el momento (sin datos de pacientes).
"""
import pytest
from openpyxl import Workbook, load_workbook

from honorarios_app.core.errors import HosvireportIncompletoError
from honorarios_app.core.processor import process_excel

ENCABEZADO = [
    "TIPO FAC", "NO FAC", "CONTRATO", "CODIGO PROCEDIMIENTO", "PROCEDIMIENTO",
    "SALDO", "IDENTIFICACION PACIENTE", "NOMBRE PACIENTE",
    "FECHA DEL SERVICIO", "VLR. A AUTORIZAR",
]


def _fila(factura, codigo, procedimiento="CISTOSCOPIA", saldo=1000):
    return [1, factura, "COOSALUD00225", codigo, procedimiento, saldo, "123", "JUAN PEREZ", "2026-05-08", 0]


def _libro(filas, hosvi, tarifas=None):
    wb = Workbook()
    ws = wb.active
    ws.title = "Sheet0"
    ws.append(ENCABEZADO)
    for fila in filas:
        ws.append(fila)
    h = wb.create_sheet("HOSVIREPORT")
    h.append(["DOCUMENTO", "FACTURA", "COD_PROCED", "FECHA_PROCED", "DES_HONORARIO", "%_FACTURADO"])
    for fila in hosvi:
        h.append(fila)
    c = wb.create_sheet("COOSALUD")
    c.append(["CUPS", "CIRUJANO", "AYUDANTE 2"])
    for fila in (tarifas or [["P1", 100000, 50000], ["P2", 80000, 40000]]):
        c.append(fila)
    return wb


def _procesar(tmp_path, wb, especialidad="urologia", **kwargs):
    entrada = tmp_path / "entrada.xlsx"
    salida = tmp_path / "salida.xlsx"
    wb.save(entrada)
    resultado = process_excel(str(entrada), str(salida), especialidad=especialidad, **kwargs)
    return resultado, salida


@pytest.mark.parametrize("esp", ["urologia", "ortopedia"])
def test_bloquea_si_un_procedimiento_no_esta_en_hosvireport(tmp_path, esp):
    wb = _libro(
        [_fila("F1", "P1"), _fila("F1", "P2")],
        [["123", "F1", "P1", "2026-05-08", "CIRUJANO", 1]],  # falta P2
    )
    with pytest.raises(HosvireportIncompletoError) as error:
        _procesar(tmp_path, wb, esp)
    assert [(f["factura"], f["codigo"]) for f in error.value.faltantes] == [("F1", "P2")]
    assert "P2" in str(error.value) and "HOSVIREPORT" in str(error.value)
    assert not (tmp_path / "salida.xlsx").exists()


def test_no_bloquea_cuando_hosvireport_esta_completa(tmp_path):
    wb = _libro(
        [_fila("F1", "P1"), _fila("F1", "P2")],
        [["123", "F1", "P1", "2026-05-08", "CIRUJANO", 1], ["123", "F1", "P2", "2026-05-08", "CIRUJANO", 1]],
    )
    resultado, salida = _procesar(tmp_path, wb)
    assert salida.exists()
    assert resultado.avisos == []
    assert resultado.pre_rows == 2 and resultado.pedir_rows == 2


def test_solo_validar_bloquea_y_no_escribe_archivo(tmp_path):
    wb = _libro([_fila("F1", "P1")], [])
    with pytest.raises(HosvireportIncompletoError):
        _procesar(tmp_path, wb, solo_validar=True)
    assert not (tmp_path / "salida.xlsx").exists()


def test_solo_validar_sin_problemas_no_guarda_archivo(tmp_path):
    wb = _libro([_fila("F1", "P1")], [["123", "F1", "P1", "2026-05-08", "CIRUJANO", 1]])
    resultado, salida = _procesar(tmp_path, wb, solo_validar=True)
    assert not salida.exists()
    assert resultado.output_path == ""
    assert resultado.pre_rows == 1


def test_consultas_y_otros_contratos_no_cuentan_como_faltantes(tmp_path):
    otro = _fila("F2", "P2")
    otro[2] = "SANITAS00325"
    wb = _libro(
        [_fila("F1", "C1", "CONSULTA DE CONTROL"), otro, _fila("F3", "P1")],
        [["123", "F3", "P1", "2026-05-08", "CIRUJANO", 1]],
    )
    resultado, _ = _procesar(tmp_path, wb)
    assert resultado.pre_rows == 3


def test_avisos_no_bloquean_registros_sobrantes_rol_y_porcentaje(tmp_path):
    wb = _libro(
        [_fila("F1", "P1"), _fila("F1", "P2")],
        [
            ["123", "F1", "P1", "2026-05-08", "AYUDANTE 1", 1],      # rol distinto
            ["123", "F1", "P2", "2026-05-08", "CIRUJANO", 0.8],      # porcentaje no esperado
            ["999", "F9", "P9", "2026-05-09", "CIRUJANO", 1],        # sobrante
        ],
    )
    resultado, salida = _procesar(tmp_path, wb)
    assert salida.exists()
    texto = "\n".join(resultado.avisos)
    assert "no se usaron" in texto and "P9" in texto
    assert "rol distinto" in texto and "AYUDANTE 1" in texto
    assert "porcentaje no esperado" in texto
    assert len(resultado.avisos) == 3


def test_cardiologia_y_fonoaudiologia_no_exigen_ni_avisan_por_hosvireport(tmp_path):
    wb = Workbook()
    ws = wb.active
    ws.title = "Sheet0"
    ws.append(ENCABEZADO)
    ws.append(_fila("F1", "937001", "TERAPIA FONOAUDIOLOGICA"))
    c = wb.create_sheet("COOSALUD")
    c.append(["CUPS", "CIRUJANO", "AYUDANTE 2"])
    c.append(["937001", 10000, 0])
    for esp in ("cardiologia", "fonoaudiologia"):
        resultado, _ = _procesar(tmp_path, wb, esp)
        assert resultado.avisos == []


@pytest.mark.parametrize("esp", ["ortopedia", "urologia", "cardiologia", "fonoaudiologia"])
def test_sheet0_primera_y_orden_fijo_de_hojas(tmp_path, esp):
    wb = _libro([_fila("F1", "P1")], [["123", "F1", "P1", "2026-05-08", "CIRUJANO", 1]])
    _, salida = _procesar(tmp_path, wb, esp)
    libro = load_workbook(salida)
    assert libro.sheetnames == ["Sheet0", "ANULADOS", "AMARILLO", "DUPLICADOS", "PRE", "PEDIR FAC"]
    assert libro.active.title == "Sheet0"
    assert [ws.sheet_view.tabSelected for ws in libro.worksheets] == [True, False, False, False, False, False]
    original = [list(r) for r in wb["Sheet0"].iter_rows(values_only=True)]
    copia = [list(r) for r in libro["Sheet0"].iter_rows(values_only=True)]
    assert copia == original


def test_conteos_reales_sin_cuadros_de_totales(tmp_path):
    wb = _libro(
        [_fila("F1", "P1"), _fila("F2", "P2")],
        [["123", "F1", "P1", "2026-05-08", "CIRUJANO", 1], ["123", "F2", "P2", "2026-05-08", "CIRUJANO", 1]],
    )
    resultado, salida = _procesar(tmp_path, wb)
    assert (resultado.pre_rows, resultado.pedir_rows) == (2, 2)
    assert (resultado.amarillo_rows, resultado.anulados_rows, resultado.duplicados_rows) == (0, 0, 0)
    assert load_workbook(salida)["PRE"].max_row > 3  # la hoja sí trae el cuadro de totales



def test_total_pedir_es_la_suma_de_vlr_a_autorizar_de_pedir_fac(tmp_path):
    wb = _libro(
        [_fila("F1", "P1"), _fila("F2", "P2")],
        [["123", "F1", "P1", "2026-05-08", "CIRUJANO", 1], ["123", "F2", "P2", "2026-05-08", "CIRUJANO", 1]],
    )
    resultado, salida = _procesar(tmp_path, wb)
    hoja = load_workbook(salida)["PEDIR FAC"]
    columna = [c.value for c in hoja[1]].index("VLR. A AUTORIZAR") + 1
    suma = sum(
        hoja.cell(r, columna).value for r in range(2, 2 + resultado.pedir_rows)
        if isinstance(hoja.cell(r, columna).value, (int, float))
    )
    assert resultado.total_pedir == suma
    assert resultado.total_pedir > 0
