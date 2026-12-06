"""Verificación automática del archivo de entrada, antes de liquidar."""
import os
from dataclasses import dataclass, field
from typing import List

from honorarios_app.core.errors import HosvireportIncompletoError, _linea
from honorarios_app.core.processor import process_excel
from honorarios_app.specialties.registro import obtener


@dataclass
class Verificacion:
    problemas: List[str] = field(default_factory=list)  # impiden liquidar
    avisos: List[str] = field(default_factory=list)     # no impiden liquidar
    detalle: List[str] = field(default_factory=list)    # líneas de apoyo (p. ej. procedimientos faltantes)

    @property
    def ok(self):
        return not self.problemas

    @property
    def estado(self):
        if not self.ok:
            return "error"
        return "aviso" if self.avisos else "ok"

    @property
    def titulo(self):
        return {
            "ok": "Archivo verificado: se puede liquidar.",
            "aviso": "Se puede liquidar, pero hay avisos para revisar.",
            "error": "No se puede liquidar.",
        }[self.estado]

    def cuerpo(self):
        """Líneas de apoyo para mostrar bajo el título."""
        lineas = [f"• {p}" for p in self.problemas]
        lineas += [f"    {d}" for d in self.detalle]
        lineas += [f"• {a}" for a in self.avisos]
        return "\n".join(lineas)

    def resumen(self):
        if self.ok and not self.avisos:
            return "Archivo verificado: todo en orden."
        partes = []
        if self.problemas:
            partes.append("No se puede liquidar:\n" + "\n".join(f"- {p}" for p in self.problemas))
        if self.detalle:
            partes.append("Detalle:\n" + "\n".join(f"- {d}" for d in self.detalle))
        if self.avisos:
            partes.append("Avisos (no impiden liquidar):\n" + "\n".join(f"- {a}" for a in self.avisos))
        if self.ok:
            partes.insert(0, "Archivo verificado. Se puede liquidar.")
        return "\n\n".join(partes)


def verificar_archivo(ruta, especialidad):
    """Revisa hojas obligatorias y, recorriendo el archivo sin guardar nada, que se pueda liquidar."""
    v = Verificacion()
    if not ruta or not os.path.exists(ruta):
        v.problemas.append("El archivo no existe o no está disponible en esa ruta.")
        return v
    try:
        info = obtener(especialidad)
    except ValueError as e:
        v.problemas.append(str(e))
        return v

    try:
        from openpyxl import load_workbook

        wb = load_workbook(ruta, read_only=True, data_only=True)
        hojas = list(wb.sheetnames)
        wb.close()
    except Exception as e:
        v.problemas.append(f"No se pudo abrir el archivo como Excel: {e}")
        return v

    for hoja in info.hojas_requeridas:
        if hoja not in hojas:
            v.problemas.append(f"Falta la hoja {hoja}.")
    if v.problemas:
        return v

    try:
        resultado = process_excel(ruta, "", especialidad=info.clave, solo_validar=True)
    except HosvireportIncompletoError as e:
        v.problemas.append(
            f"HOSVIREPORT está incompleta: faltan {len(e.faltantes)} procedimiento(s) que se liquidarían."
        )
        v.detalle.extend(_linea(f) for f in e.faltantes[:15])
        if len(e.faltantes) > 15:
            v.detalle.append(f"... y {len(e.faltantes) - 15} más")
    except Exception as e:
        v.problemas.append(f"No se pudo revisar el contenido del archivo: {e}")
    else:
        v.avisos.extend(resultado.avisos)
    return v
