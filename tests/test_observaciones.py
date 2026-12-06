from honorarios_app.core.observaciones import clasificar, contar, extraer, resumen


def test_clasifica_las_observaciones_que_se_revisan():
    assert clasificar("") == []
    assert clasificar("NO APLICA ORTOPEDIA") == []
    assert clasificar("ORTOPEDIA (consulta/cuidados) - sin cálculo") == []
    assert clasificar("Sin tarifa COOSALUD") == ["Sin tarifa"]
    assert clasificar("Sin tarifa (COOSALUD) o rol no reconocido | Sin porcentaje (HOSVI / override)") == [
        "Sin tarifa", "Sin porcentaje"]
    assert clasificar("Porcentaje no esperado: 0.8") == ["Porcentaje no esperado"]


def test_extrae_filas_y_resume():
    filas = [
        ["F1", "Ana", "111", "x", "Sin tarifa COOSALUD"],
        ["F2", "Luis", "222", "x", ""],
        ["F3", None, "333", "x", "Sin tarifa (COOSALUD) o rol no reconocido | Sin porcentaje (HOSVI / override)"],
    ]
    obs = extraer(filas, idx_obs=4, idx_factura=0, idx_paciente=1, idx_codigo=2)
    assert [(o["tipo"], o["factura"]) for o in obs] == [("Sin tarifa", "F1"), ("Sin tarifa", "F3"), ("Sin porcentaje", "F3")]
    assert obs[1]["paciente"] == ""
    assert contar(obs) == {"Sin tarifa": 2, "Sin porcentaje": 1}
    assert resumen(obs) == "2 sin tarifa, 1 sin porcentaje"
    assert resumen([]) == ""
