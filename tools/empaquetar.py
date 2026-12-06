"""Genera el paquete para entregar: pruebas, PyInstaller, revisión y zip.

Uso (en Windows, desde la carpeta del proyecto):
    python tools/empaquetar.py              # pruebas + exe + revisión + zip
    python tools/empaquetar.py --sin-pruebas

El paquete sale "virgen": sin historial, sin clave, sin Excel ni logs. Los porcentajes y el historial
se crean en %LOCALAPPDATA%\\HONORARIOS la primera vez que se abre la aplicación.
"""
import argparse
import os
import shutil
import subprocess
import sys
import zipfile

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
sys.path.insert(0, os.path.join(RAIZ, "tools"))

from honorarios_app.config.version import APP_VERSION  # noqa: E402
from verificar_paquete import verificar  # noqa: E402

SPEC = os.path.join(RAIZ, "HONORARIOS_FACTURADOS.spec")
DIST = os.path.join(RAIZ, "dist")
CARPETA = os.path.join(DIST, "HONORARIOS_FACTURADOS")
LEEME = os.path.join(RAIZ, "tools", "LEEME_INSTALACION.txt")


def _correr(cmd, descripcion):
    print(f"\n== {descripcion}")
    resultado = subprocess.run(cmd, cwd=RAIZ)
    if resultado.returncode != 0:
        sys.exit(f"Falló: {descripcion}. No se generó el paquete.")


def _zip(destino):
    if os.path.exists(destino):
        os.remove(destino)
    raiz_zip = f"HONORARIOS_FACTURADOS_v{APP_VERSION}"
    with zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED) as z:
        for carpeta, _dirs, archivos in os.walk(CARPETA):
            for a in archivos:
                ruta = os.path.join(carpeta, a)
                z.write(ruta, os.path.join(raiz_zip, os.path.relpath(ruta, CARPETA)))
        z.write(LEEME, os.path.join(raiz_zip, "LEEME_INSTALACION.txt"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sin-pruebas", action="store_true", help="omite pytest (no recomendado)")
    args = ap.parse_args()

    if not args.sin_pruebas:
        _correr([sys.executable, "-m", "pytest", "-q"], "Pruebas")
    shutil.rmtree(os.path.join(RAIZ, "build"), ignore_errors=True)
    shutil.rmtree(CARPETA, ignore_errors=True)
    _correr([sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", SPEC], "PyInstaller")

    problemas = verificar(CARPETA)
    if problemas:
        sys.exit("El paquete no pasó la revisión:\n - " + "\n - ".join(problemas))
    destino = os.path.join(DIST, f"HONORARIOS_FACTURADOS_v{APP_VERSION}.zip")
    _zip(destino)
    problemas = verificar(destino)
    if problemas:
        sys.exit("El zip no pasó la revisión:\n - " + "\n - ".join(problemas))
    print(f"\nListo: {destino}")


if __name__ == "__main__":
    main()
