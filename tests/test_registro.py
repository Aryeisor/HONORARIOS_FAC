import pathlib
import re

import pytest

from honorarios_app.config.settings import DEFAULT_SETTINGS
from honorarios_app.services.specialty_factory import get_specialty
from honorarios_app.specialties.registro import ESPECIALIDADES, claves, obtener


def test_claves_en_el_orden_de_la_ventana():
    assert claves() == ["ortopedia", "urologia", "cardiologia", "fonoaudiologia"]


def test_hojas_requeridas_y_hosvireport():
    assert obtener("ortopedia").hojas_requeridas == ("COOSALUD", "HOSVIREPORT")
    assert obtener("urologia").hojas_requeridas == ("COOSALUD", "HOSVIREPORT")
    assert obtener("cardiologia").hojas_requeridas == ("COOSALUD",)
    assert obtener("fonoaudiologia").hojas_requeridas == ("COOSALUD",)


def test_modo_de_porcentaje():
    assert [obtener(c).porcentaje_doble for c in claves()] == [False, False, True, False]


def test_porcentajes_base_iguales_a_los_de_siempre():
    assert DEFAULT_SETTINGS == {
        "ortopedia": {"payment_pct": 0.70},
        "urologia": {"payment_pct": 0.90},
        "cardiologia": {"consulta_pct": 0.90, "procedimiento_pct": 0.36},
        "fonoaudiologia": {"payment_pct": 0.70},
    }


def test_fabrica_devuelve_la_clase_del_registro():
    for clave, info in ESPECIALIDADES.items():
        assert type(get_specialty(clave)) is info.clase


def test_especialidad_desconocida_falla_con_mensaje_claro():
    with pytest.raises(ValueError):
        obtener("gastroenterologia")


def test_el_codigo_no_pregunta_por_una_especialidad_concreta():
    """Las reglas por especialidad viven en el registro, no en ramas del procesador, la ventana o la configuración."""
    raiz = pathlib.Path(__file__).resolve().parents[1] / "honorarios_app"
    patron = re.compile(r"(==|in)\s*[\(\[]?\s*[\"'](ortopedia|urologia|cardiologia|fonoaudiologia)[\"']")
    for archivo in ("core/processor.py", "ui/main_window.py", "config/settings.py"):
        texto = (raiz / archivo).read_text(encoding="utf-8")
        assert not patron.search(texto), archivo
