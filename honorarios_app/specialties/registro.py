"""Registro único de especialidades.

Agregar una especialidad nueva = un archivo en ``specialties/`` con su clase y una entrada
en ``ESPECIALIDADES``. El procesador, la ventana, la configuración y la fábrica leen de aquí;
no hay que tocar ningún ``if especialidad == ...``.
"""
from dataclasses import dataclass, field

from honorarios_app.specialties.cardiologia import CardiologiaRules
from honorarios_app.specialties.fonoaudiologia import FonoaudiologiaRules
from honorarios_app.specialties.ortopedia import OrtopediaRules
from honorarios_app.specialties.urologia import UrologiaRules

MODO_SIMPLE = "simple"  # un solo porcentaje de pago
MODO_DOBLE = "doble"    # un porcentaje para consultas/cuidados y otro para procedimientos


@dataclass(frozen=True)
class Especialidad:
    clave: str
    nombre: str
    clase: type
    exige_hosvireport: bool
    modo_porcentaje: str
    porcentajes_base: dict = field(default_factory=dict)

    @property
    def hojas_requeridas(self):
        if self.exige_hosvireport:
            return ("COOSALUD", "HOSVIREPORT")
        return ("COOSALUD",)

    @property
    def porcentaje_doble(self):
        return self.modo_porcentaje == MODO_DOBLE


ESPECIALIDADES = {
    e.clave: e
    for e in (
        Especialidad("ortopedia", "Ortopedia", OrtopediaRules, True, MODO_SIMPLE, {"payment_pct": 0.70}),
        Especialidad("urologia", "Urología", UrologiaRules, True, MODO_SIMPLE, {"payment_pct": 0.90}),
        Especialidad(
            "cardiologia", "Cardiología", CardiologiaRules, False, MODO_DOBLE,
            {"consulta_pct": 0.90, "procedimiento_pct": 0.36},
        ),
        Especialidad("fonoaudiologia", "Fonoaudiología", FonoaudiologiaRules, False, MODO_SIMPLE, {"payment_pct": 0.70}),
    )
}


def claves():
    return list(ESPECIALIDADES)


def obtener(clave):
    clave = (clave or "").strip().lower()
    if clave not in ESPECIALIDADES:
        raise ValueError(f"Especialidad no soportada: {clave}")
    return ESPECIALIDADES[clave]
