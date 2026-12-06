"""Revisa que un paquete de HONORARIOS FACTURADOS salga "virgen": sin datos de pacientes ni historial.

Uso: python tools/verificar_paquete.py dist/HONORARIOS_FACTURADOS
     python tools/verificar_paquete.py dist/HONORARIOS_FACTURADOS_v1.0.zip
Sale con código 1 si encuentra algo que no debe ir.
"""
import os
import sys
import zipfile

NOMBRE_EXE = "HONORARIOS_FACTURADOS.exe"
# Archivos que solo pueden existir en el equipo de quien usa la aplicación.
PROHIBIDOS_POR_NOMBRE = {"porcentajes.db", "porcentajes.db-journal", "preferencias.json", "settings.json"}
PROHIBIDOS_POR_EXTENSION = (".xlsx", ".xls", ".log", ".db", ".sqlite", ".sqlite3")
PROHIBIDAS_CARPETAS = {"tests", "output", "logs", "respaldos", "datos"}


def _problemas_de_nombres(nombres):
    problemas = []
    for n in nombres:
        limpio = n.replace("\\", "/").strip("/")
        partes = [p.lower() for p in limpio.split("/") if p]
        if not partes:
            continue
        base = partes[-1]
        if base in PROHIBIDOS_POR_NOMBRE or base.endswith(PROHIBIDOS_POR_EXTENSION):
            problemas.append(f"No debe ir en el paquete: {limpio}")
        elif any(p in PROHIBIDAS_CARPETAS for p in partes[:-1]):
            problemas.append(f"Carpeta que no debe ir en el paquete: {limpio}")
    return problemas


def _nombres_en_carpeta(ruta):
    for raiz, _dirs, archivos in os.walk(ruta):
        for a in archivos:
            yield os.path.relpath(os.path.join(raiz, a), ruta)


def verificar(ruta):
    """Devuelve la lista de problemas (vacía si el paquete está bien)."""
    problemas = []
    if os.path.isdir(ruta):
        nombres = list(_nombres_en_carpeta(ruta))
    elif zipfile.is_zipfile(ruta):
        with zipfile.ZipFile(ruta) as z:
            nombres = z.namelist()
    else:
        return [f"No existe la carpeta o el zip: {ruta}"]
    bases = {n.replace("\\", "/").split("/")[-1] for n in nombres}
    if NOMBRE_EXE not in bases:
        problemas.append(f"Falta {NOMBRE_EXE}")
    if not any("_internal/" in n.replace("\\", "/") for n in nombres):
        problemas.append("Falta la carpeta _internal")
    problemas += _problemas_de_nombres(nombres)
    return problemas


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1:
        print(__doc__)
        return 2
    problemas = verificar(argv[0])
    if problemas:
        print("El paquete NO está listo:")
        for p in problemas:
            print(" -", p)
        return 1
    print("Paquete correcto: sin datos, sin historial y con el ejecutable.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
