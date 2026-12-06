import os
import sys
import zipfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))

from verificar_paquete import verificar  # noqa: E402

from honorarios_app.config.version import APP_VERSION  # noqa: E402


def _paquete(base, extras=()):
    carpeta = base / "HONORARIOS_FACTURADOS"
    (carpeta / "_internal").mkdir(parents=True)
    (carpeta / "HONORARIOS_FACTURADOS.exe").write_bytes(b"x")
    (carpeta / "_internal" / "base_library.zip").write_bytes(b"x")
    (carpeta / "_internal" / "tema.json").write_text("{}")  # los json de librerías sí pueden ir
    for e in extras:
        destino = carpeta / e
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text("x")
    return carpeta


def test_un_paquete_limpio_pasa(tmp_path):
    assert verificar(str(_paquete(tmp_path))) == []


def test_detecta_datos_historial_y_excel(tmp_path):
    carpeta = _paquete(tmp_path, ["porcentajes.db", "preferencias.json", "PEDIR FAC_x.xlsx", "logs/app.log",
                                  "tests/datos/a.txt"])
    problemas = "\n".join(verificar(str(carpeta)))
    for esperado in ("porcentajes.db", "preferencias.json", "PEDIR FAC_x.xlsx", "app.log", "tests"):
        assert esperado in problemas


def test_detecta_que_falta_el_exe(tmp_path):
    carpeta = _paquete(tmp_path)
    os.remove(carpeta / "HONORARIOS_FACTURADOS.exe")
    assert any("Falta HONORARIOS_FACTURADOS.exe" in p for p in verificar(str(carpeta)))


def test_revisa_tambien_dentro_del_zip(tmp_path):
    destino = tmp_path / "p.zip"
    with zipfile.ZipFile(destino, "w") as z:
        z.writestr("v/HONORARIOS_FACTURADOS.exe", "x")
        z.writestr("v/_internal/lib.pyd", "x")
        z.writestr("v/porcentajes.db", "x")
    problemas = verificar(str(destino))
    assert len(problemas) == 1 and "porcentajes.db" in problemas[0]


def test_la_version_tiene_formato_valido():
    assert APP_VERSION and all(p.isdigit() for p in APP_VERSION.split("."))
