from openpyxl import Workbook

from honorarios_app.core.verificacion import verificar_archivo
from honorarios_app.core.porcentajes import RepositorioPorcentajes


def _libro(ruta, hosvi=True, coosalud=True, procedimiento_en_hosvi=True):
    wb = Workbook()
    ws = wb.active
    ws.title = "FACTURADOS"
    ws.append(["CONTRATO", "NO FAC", "CODIGO PROCEDIMIENTO", "PROCEDIMIENTO", "SALDO",
               "IDENTIFICACION PACIENTE", "NOMBRE PACIENTE", "FECHA DEL SERVICIO", "ESTADO",
               "VLR. A AUTORIZAR", "TIPO FAC"])
    ws.append(["COOSALUD00225", "300001", "573201", "CISTOSCOPIA", 100000, "777", "PACIENTE", "2026-06-02", "", 0, ""])
    if hosvi:
        h = wb.create_sheet("HOSVIREPORT")
        h.append(["FACTURA", "COD_PROCED", "DES_HONORARIO", "PORCENTAJE"])
        if procedimiento_en_hosvi:
            h.append(["300001", "573201", "CIRUJANO", 1])
    if coosalud:
        c = wb.create_sheet("COOSALUD")
        c.append(["CUPS", "CIRUJANO", "AYUDANTE 2"])
        c.append(["573201", 100000, 0])
    wb.save(ruta)


def test_archivo_inexistente(tmp_path):
    v = verificar_archivo(str(tmp_path / "no.xlsx"), "urologia")
    assert not v.ok


def test_falta_hoja_obligatoria(tmp_path):
    _libro(tmp_path / "a.xlsx", hosvi=False)
    v = verificar_archivo(str(tmp_path / "a.xlsx"), "urologia")
    assert not v.ok and any("HOSVIREPORT" in p for p in v.problemas)


def test_cardiologia_no_exige_hosvireport(tmp_path):
    _libro(tmp_path / "a.xlsx", hosvi=False)
    assert verificar_archivo(str(tmp_path / "a.xlsx"), "cardiologia").ok


def test_hosvireport_incompleta_es_un_problema_con_detalle(tmp_path):
    _libro(tmp_path / "a.xlsx", procedimiento_en_hosvi=False)
    v = verificar_archivo(str(tmp_path / "a.xlsx"), "urologia")
    assert not v.ok
    assert any("incompleta" in p for p in v.problemas)
    assert any("573201" in d for d in v.detalle)
    assert "No se puede liquidar" in v.resumen()


def test_archivo_completo_pasa(tmp_path):
    _libro(tmp_path / "a.xlsx")
    v = verificar_archivo(str(tmp_path / "a.xlsx"), "urologia")
    assert v.ok
    assert not (tmp_path / "salida.xlsx").exists()


def test_no_es_un_excel(tmp_path):
    (tmp_path / "x.xlsx").write_text("no soy excel")
    assert not verificar_archivo(str(tmp_path / "x.xlsx"), "ortopedia").ok


def test_detalle_vigentes_y_programados(tmp_path):
    repo = RepositorioPorcentajes(tmp_path / "p.db", porcentajes_iniciales={"ortopedia": {"payment_pct": 0.7}})
    repo.cambiar("ortopedia", "payment_pct", 0.8, vigente_desde="2999-01-01")
    fila = repo.detalle_vigentes()[0]
    assert fila["valor"] == 0.7
    assert repo.programados()[0]["valor"] == 0.8


def test_estado_titulo_y_cuerpo_para_el_aviso_de_la_pantalla(tmp_path):
    _libro(tmp_path / "a.xlsx")
    ok = verificar_archivo(str(tmp_path / "a.xlsx"), "urologia")
    assert ok.estado in ("ok", "aviso") and "se puede liquidar" in ok.titulo.lower()

    _libro(tmp_path / "b.xlsx", procedimiento_en_hosvi=False)
    mal = verificar_archivo(str(tmp_path / "b.xlsx"), "urologia")
    assert mal.estado == "error"
    assert "573201" in mal.cuerpo()
