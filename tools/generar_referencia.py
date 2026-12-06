"""Guarda la salida actual de la app como referencia de las pruebas doradas.

Uso (desde la carpeta del proyecto):
    python tools/generar_referencia.py                 # las 4 especialidades
    python tools/generar_referencia.py urologia        # solo una

Escribe:
    tests/datos/<Especialidad>/referencia/salida_<especialidad>.xlsx   (datos de pacientes, ignorado por Git)
    tests/metricas_referencia.json                                      (solo conteos y sumas, se versiona)

Ejecútalo solo cuando hayas validado que la salida es la correcta: reemplaza la referencia.
"""
import json
import os
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)

from tests.utilidades_dorado import (  # noqa: E402
    ESPECIALIDADES,
    RUTA_METRICAS,
    abrir,
    buscar_entrada,
    generar_salida,
    metricas_de,
    ruta_referencia,
)


def main(argumentos):
    elegidas = argumentos or list(ESPECIALIDADES)
    desconocidas = [e for e in elegidas if e not in ESPECIALIDADES]
    if desconocidas:
        print("Especialidad desconocida:", ", ".join(desconocidas))
        print("Opciones:", ", ".join(ESPECIALIDADES))
        return 1

    metricas = {}
    if os.path.exists(RUTA_METRICAS):
        with open(RUTA_METRICAS, encoding="utf-8") as f:
            metricas = json.load(f)

    for esp in elegidas:
        if not buscar_entrada(esp):
            print(f"- {esp}: no hay Excel de entrada en tests/datos, se omite")
            continue
        destino = ruta_referencia(esp)
        os.makedirs(os.path.dirname(destino), exist_ok=True)
        generar_salida(esp, destino, bloquear=False)
        libro = abrir(destino)
        metricas[esp] = {nombre: metricas_de(libro[nombre]) for nombre in libro.sheetnames}
        print(f"- {esp}: referencia guardada ({', '.join(libro.sheetnames)})")

    with open(RUTA_METRICAS, "w", encoding="utf-8") as f:
        json.dump(metricas, f, indent=2, ensure_ascii=False, sort_keys=True)
        f.write("\n")
    print("Métricas guardadas en tests/metricas_referencia.json")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
