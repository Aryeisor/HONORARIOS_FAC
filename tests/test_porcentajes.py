import json
import sqlite3

import pytest

from honorarios_app.config import settings
from honorarios_app.core.porcentajes import FECHA_INICIAL, RepositorioPorcentajes

INICIALES = {
    "ortopedia": {"payment_pct": 0.70},
    "cardiologia": {"consulta_pct": 0.90, "procedimiento_pct": 0.36},
}


def _repo(tmp_path, **kw):
    return RepositorioPorcentajes(tmp_path / "p.db", porcentajes_iniciales=INICIALES, **kw)


def test_valores_iniciales_rigen_desde_siempre(tmp_path):
    repo = _repo(tmp_path)
    assert repo.vigente("ortopedia", "payment_pct") == 0.70
    assert repo.vigente("ortopedia", "payment_pct", "2001-01-01") == 0.70
    assert repo.vigentes("cardiologia") == {"consulta_pct": 0.90, "procedimiento_pct": 0.36}
    assert repo.historial("ortopedia")[0]["vigente_desde"] == FECHA_INICIAL


def test_migra_los_valores_de_settings_json_una_sola_vez(tmp_path):
    viejo = tmp_path / "settings.json"
    viejo.write_text(json.dumps({"ortopedia": {"payment_pct": 0.65}}), encoding="utf-8")
    repo = _repo(tmp_path, ruta_settings_json=str(viejo))
    assert repo.vigente("ortopedia", "payment_pct") == 0.65
    assert repo.vigente("cardiologia", "consulta_pct") == 0.90
    # reabrir no duplica ni pisa
    repo2 = _repo(tmp_path, ruta_settings_json=str(viejo))
    assert len(repo2.historial("ortopedia")) == 1
    assert "migración" in repo2.historial("ortopedia")[0]["origen"]


def test_cambio_con_vigente_desde_respeta_las_fechas(tmp_path):
    repo = _repo(tmp_path)
    assert repo.cambiar("ortopedia", "payment_pct", 0.80, vigente_desde="2026-07-01") is True
    assert repo.vigente("ortopedia", "payment_pct", "2026-06-30") == 0.70
    assert repo.vigente("ortopedia", "payment_pct", "2026-07-01") == 0.80
    assert repo.vigente("ortopedia", "payment_pct", "2027-01-01") == 0.80


def test_mismo_valor_no_genera_cambio_ni_historial(tmp_path):
    repo = _repo(tmp_path)
    antes = len(repo.historial())
    assert repo.cambiar("ortopedia", "payment_pct", 0.70) is False
    assert len(repo.historial()) == antes


def test_historial_guarda_valor_anterior_nuevo_fecha_y_usuario(tmp_path):
    repo = _repo(tmp_path)
    repo.cambiar("ortopedia", "payment_pct", 0.75, vigente_desde="2026-08-01")
    ultimo = repo.historial("ortopedia")[-1]
    assert ultimo["valor_anterior"] == 0.70
    assert ultimo["valor_nuevo"] == 0.75
    assert ultimo["vigente_desde"] == "2026-08-01"
    assert ultimo["usuario"] and ultimo["cambiado_en"]


def test_registro_de_liquidacion_guarda_los_porcentajes_usados(tmp_path):
    repo = _repo(tmp_path)
    repo.registrar_liquidacion("cardiologia", {"consulta_pct": 0.9, "procedimiento_pct": 0.4},
                               archivo_entrada="e.xlsx", archivo_salida="s.xlsx", pre=3, pedir=2)
    fila = repo.liquidaciones("cardiologia")[0]
    assert json.loads(fila["porcentajes"]) == {"consulta_pct": 0.9, "procedimiento_pct": 0.4}
    assert (fila["pre"], fila["pedir"], fila["archivo_salida"]) == (3, 2, "s.xlsx")


def test_fachada_de_settings_usa_la_base(tmp_path):
    import os
    anterior = os.environ.get("HONORARIOS_DB")
    os.environ["HONORARIOS_DB"] = str(tmp_path / "fachada.db")
    try:
        assert settings.get_specialty_settings("urologia") == {"payment_pct": 0.90}
        assert settings.get_specialty_settings("cardiologia") == {"consulta_pct": 0.90, "procedimiento_pct": 0.36}
        settings.set_specialty_settings("urologia", {"payment_pct": 0.85})
        assert settings.get_specialty_settings("urologia") == {"payment_pct": 0.85}
        assert settings.get_specialty_base_pct("urologia") == 0.85
        settings.set_specialty_base_pct("cardiologia", 0.95)
        assert settings.get_specialty_settings("cardiologia") == {"consulta_pct": 0.95, "procedimiento_pct": 0.36}
    finally:
        if anterior is None:
            os.environ.pop("HONORARIOS_DB", None)
        else:
            os.environ["HONORARIOS_DB"] = anterior
        settings._repositorio = None


def test_respaldo_copia_la_base_y_conserva_solo_los_ultimos(tmp_path):
    repo = _repo(tmp_path)
    carpeta = tmp_path / "resp"
    rutas = [repo.respaldar(str(carpeta), conservar=2) for _ in range(4)]
    archivos = sorted(p.name for p in carpeta.iterdir())
    assert len(archivos) == 2
    copia = RepositorioPorcentajes(rutas[-1], porcentajes_iniciales={})
    assert copia.vigente("ortopedia", "payment_pct") == 0.70
