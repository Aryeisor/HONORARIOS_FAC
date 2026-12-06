import pytest

from honorarios_app.ui.temas import MODO_CLARO, MODO_OSCURO, PALETAS, alternar, cargar_modo, guardar_modo


def test_las_dos_paletas_tienen_las_mismas_claves():
    assert set(PALETAS[MODO_CLARO]) == set(PALETAS[MODO_OSCURO])


def test_preferencia_se_guarda_y_se_lee(tmp_path):
    ruta = str(tmp_path / "carpeta" / "prefs.json")
    assert cargar_modo(ruta) == MODO_CLARO
    guardar_modo(MODO_OSCURO, ruta)
    assert cargar_modo(ruta) == MODO_OSCURO
    assert alternar(MODO_OSCURO) == MODO_CLARO


def test_archivo_dañado_vuelve_a_claro(tmp_path):
    ruta = tmp_path / "prefs.json"
    ruta.write_text("{no es json")
    assert cargar_modo(str(ruta)) == MODO_CLARO
