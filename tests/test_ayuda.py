from honorarios_app.ui import ayuda_texto


def test_buscar_sin_texto_devuelve_todos_los_temas():
    assert ayuda_texto.buscar("") == ayuda_texto.TEMAS


def test_buscar_ignora_mayusculas_y_tildes():
    titulos = [t for t, _ in ayuda_texto.buscar("liquidacion bloqueada")]
    assert any("HOSVIREPORT" in t for t in titulos)
    assert ayuda_texto.buscar("PORCENTAJES")


def test_buscar_sin_coincidencias():
    assert ayuda_texto.buscar("zzzz-no-existe") == []


def test_cada_tema_tiene_titulo_y_texto():
    assert all(t.strip() and c.strip() for t, c in ayuda_texto.TEMAS)


def test_analizar_distingue_subtitulos_vinetas_y_pasos():
    lineas = ayuda_texto.analizar("Texto\n\n## Sub\n- uno\n1. paso")
    assert lineas == [("p", "Texto"), ("h2", "Sub"), ("li", "uno"), ("num", "1. paso")]


def test_los_temas_dicen_algo_mas_que_una_frase():
    assert all(len(c) > 150 for t, c in ayuda_texto.TEMAS if t != "Modo claro y oscuro")
