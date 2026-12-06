import pytest

from honorarios_app.core.liquidaciones import (
    ClaveIncorrecta,
    ClaveNoConfigurada,
    GestorLiquidaciones,
    LiquidacionTerminada,
    formato_pesos,
    leer_pesos,
)
from honorarios_app.core.porcentajes import RepositorioPorcentajes


def _gestor(tmp_path):
    repo = RepositorioPorcentajes(tmp_path / "p.db", porcentajes_iniciales={"ortopedia": {"payment_pct": 0.7}})
    repo.registrar_liquidacion("ortopedia", {"payment_pct": 0.7}, archivo_salida="s.xlsx", pre=3, pedir=3,
                               total_app=1500000.0)
    repo.registrar_liquidacion("urologia", {"payment_pct": 0.9}, archivo_salida="t.xlsx", total_app=200.5)
    return GestorLiquidaciones(repo)


def test_formato_y_lectura_de_pesos():
    assert formato_pesos(1234567) == "$ 1.234.567"
    assert formato_pesos(200.5) == "$ 200,50"
    assert formato_pesos(None) == "—"
    assert leer_pesos("$ 1.234.567") == 1234567
    assert leer_pesos("1234567,50") == 1234567.5
    assert leer_pesos("1,234,567.5") == 1234567.5
    assert leer_pesos("1234567") == 1234567
    assert leer_pesos("12.5") == 12.5
    with pytest.raises(ValueError):
        leer_pesos("abc")


def test_el_total_pagado_arranca_igual_al_de_la_app(tmp_path):
    g = _gestor(tmp_path)
    fila = g.listar()[-1]
    assert fila["total_app"] == fila["total_pagado"] == 1500000.0
    assert fila["terminado"] == 0


def test_editar_registra_auditoria_y_no_repite_el_mismo_valor(tmp_path):
    g = _gestor(tmp_path)
    ident = g.listar("ortopedia")[0]["id"]
    assert g.editar_total(ident, 1400000) is True
    assert g.editar_total(ident, 1400000) is False
    aud = g.auditoria(ident)
    assert len(aud) == 1 and aud[0]["valor_anterior"] == "1500000.0" and aud[0]["valor_nuevo"] == "1400000.0"
    assert aud[0]["usuario"] and aud[0]["fecha"]


def test_terminado_bloquea_y_reabrir_pide_clave(tmp_path):
    g = _gestor(tmp_path)
    ident = g.listar("ortopedia")[0]["id"]
    g.terminar(ident)
    with pytest.raises(LiquidacionTerminada):
        g.editar_total(ident, 1)
    with pytest.raises(ClaveNoConfigurada):
        g.reabrir(ident, "x")
    g.crear_o_cambiar_clave("secreta1")
    with pytest.raises(ClaveIncorrecta):
        g.reabrir(ident, "mala")
    assert g.reabrir(ident, "secreta1") is True
    assert g.editar_total(ident, 1450000) is True
    acciones = [a["accion"] for a in g.auditoria(ident)]
    assert acciones == ["terminar", "reapertura_fallida", "reabrir", "editar_total"]


def test_la_clave_no_se_guarda_en_claro_y_cambiarla_exige_la_actual(tmp_path):
    g = _gestor(tmp_path)
    g.crear_o_cambiar_clave("secreta1")
    with g._con() as con:
        fila = dict(con.execute("SELECT * FROM clave_historial").fetchone())
    assert "secreta1" not in " ".join(str(v) for v in fila.values())
    with pytest.raises(ClaveIncorrecta):
        g.crear_o_cambiar_clave("nueva123", actual="otra")
    g.crear_o_cambiar_clave("nueva123", actual="secreta1")
    with pytest.raises(ValueError):
        g.crear_o_cambiar_clave("abc")
    assert [a["accion"] for a in g.auditoria() if a["liquidacion_id"] is None] == [
        "clave_creada", "cambio_clave_fallido", "clave_cambiada"]


def test_filtros_y_resumen(tmp_path):
    g = _gestor(tmp_path)
    g.terminar(g.listar("ortopedia")[0]["id"])
    assert len(g.listar(estado="terminado")) == 1 and len(g.listar(estado="edicion")) == 1
    assert g.resumen(g.listar())["total_app"] == 1500200.5


def test_base_antigua_sin_columnas_se_migra(tmp_path):
    import sqlite3

    ruta = tmp_path / "vieja.db"
    con = sqlite3.connect(ruta)
    con.execute("CREATE TABLE liquidaciones (id INTEGER PRIMARY KEY AUTOINCREMENT, creado_en TEXT NOT NULL, "
                "usuario TEXT NOT NULL, especialidad TEXT NOT NULL, archivo_entrada TEXT, archivo_salida TEXT, "
                "porcentajes TEXT NOT NULL, pre INTEGER, pedir INTEGER, amarillo INTEGER, anulados INTEGER, duplicados INTEGER)")
    con.execute("INSERT INTO liquidaciones (creado_en, usuario, especialidad, porcentajes) VALUES ('2026-12-06T13:00:00','U','ortopedia','{}')")
    con.commit(); con.close()
    g = GestorLiquidaciones(RepositorioPorcentajes(ruta, porcentajes_iniciales={}))
    fila = g.listar()[0]
    assert fila["total_app"] is None and fila["terminado"] == 0
    assert g.editar_total(fila["id"], 10) is True


def test_la_clave_exige_minimo_6_caracteres(tmp_path):
    g = _gestor(tmp_path)
    with pytest.raises(ValueError):
        g.crear_o_cambiar_clave("12345")
    g.crear_o_cambiar_clave("123456")
    assert g.tiene_clave()


def test_filtro_por_mes(tmp_path):
    g = _gestor(tmp_path)
    with g._con() as con:
        con.execute("UPDATE liquidaciones SET creado_en = '2026-11-20T10:00:00' WHERE especialidad = 'urologia'")
        con.execute("UPDATE liquidaciones SET creado_en = '2026-12-02T10:00:00' WHERE especialidad = 'ortopedia'")
        con.commit()
    assert g.meses() == ["2026-12", "2026-11"]
    assert [f["especialidad"] for f in g.listar(mes="2026-11")] == ["urologia"]
    assert [f["especialidad"] for f in g.listar("ortopedia", mes="2026-12")] == ["ortopedia"]
    assert g.listar("ortopedia", mes="2026-11") == []
