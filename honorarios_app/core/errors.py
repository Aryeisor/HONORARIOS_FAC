"""Errores propios de la liquidación, con mensajes pensados para la contadora."""


def _linea(f):
    partes = [f"Factura {f['factura']}"]
    if f.get("identificacion"):
        partes.append(f"Paciente {f['identificacion']}")
    if f.get("paciente"):
        partes.append(f["paciente"])
    partes.append(f"Código {f['codigo']}")
    if f.get("procedimiento"):
        partes.append(f["procedimiento"])
    return " | ".join(partes)


def mensaje_faltantes(faltantes, maximo=15):
    """Texto del bloqueo: lista de procedimientos que están en Sheet0 y faltan en HOSVIREPORT."""
    lineas = [_linea(f) for f in faltantes[:maximo]]
    if len(faltantes) > maximo:
        lineas.append(f"... y {len(faltantes) - maximo} más")
    return (
        "No se generó el archivo de salida porque HOSVIREPORT está incompleta.\n\n"
        f"Hay {len(faltantes)} procedimiento(s) en Sheet0 que se liquidarían y no aparecen "
        "en la hoja HOSVIREPORT:\n\n"
        + "\n".join(f"- {linea}" for linea in lineas)
        + "\n\nAgregue esos procedimientos a HOSVIREPORT y vuelva a ejecutar la liquidación."
    )


class HosvireportIncompletoError(RuntimeError):
    """Un procedimiento de Sheet0 que se va a liquidar no está en HOSVIREPORT."""

    def __init__(self, faltantes):
        self.faltantes = list(faltantes)
        super().__init__(mensaje_faltantes(self.faltantes))
