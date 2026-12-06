import os

from honorarios_app.core.liquidaciones import GestorLiquidaciones
from honorarios_app.core.porcentajes import RepositorioPorcentajes
from honorarios_app.specialties.registro import ESPECIALIDADES, obtener

DEFAULT_SETTINGS = {clave: dict(e.porcentajes_base) for clave, e in ESPECIALIDADES.items()}


def get_app_config_dir():
    """
    Devuelve una carpeta persistente de configuración para la aplicación.
    En Windows usará:
    C:\\Users\\USUARIO\\AppData\\Local\\HONORARIOS
    """
    local_appdata = os.environ.get("LOCALAPPDATA")

    if local_appdata:
        return os.path.join(local_appdata, "HONORARIOS")

    return os.path.join(os.path.expanduser("~"), ".honorarios")


CONFIG_DIR = get_app_config_dir()
SETTINGS_FILE = os.path.join(CONFIG_DIR, "settings.json")  # solo se lee, para migrar a la base
DB_FILE = os.path.join(CONFIG_DIR, "porcentajes.db")

_repositorio = None


def get_repositorio() -> RepositorioPorcentajes:
    """Repositorio de porcentajes. La ruta se puede cambiar con HONORARIOS_DB (pruebas)."""
    global _repositorio
    ruta = os.environ.get("HONORARIOS_DB") or DB_FILE
    if _repositorio is None or _repositorio.ruta_db != ruta:
        _repositorio = RepositorioPorcentajes(
            ruta,
            porcentajes_iniciales=DEFAULT_SETTINGS,
            ruta_settings_json=SETTINGS_FILE,
        )
    return _repositorio


def get_specialty_settings(specialty_name: str) -> dict:
    """Porcentajes que rigen hoy para la especialidad."""
    valores = dict(DEFAULT_SETTINGS.get(specialty_name, {}))
    valores.update(get_repositorio().vigentes(specialty_name))
    return valores


def set_specialty_settings(specialty_name: str, settings_dict: dict, vigente_desde=None):
    """Guarda nuevos porcentajes base (rigen desde hoy salvo que se indique otra fecha)."""
    repo = get_repositorio()
    for concepto, valor in settings_dict.items():
        repo.cambiar(specialty_name, concepto, valor, vigente_desde=vigente_desde)


def get_gestor_liquidaciones() -> GestorLiquidaciones:
    return GestorLiquidaciones(get_repositorio())


def registrar_liquidacion(especialidad, porcentajes, **datos):
    get_repositorio().registrar_liquidacion(especialidad, porcentajes, **datos)


def get_specialty_base_pct(specialty_name: str) -> float:
    settings = get_specialty_settings(specialty_name)

    if obtener(specialty_name).porcentaje_doble:
        return settings.get("consulta_pct", 0.90)

    return settings.get("payment_pct", 0.70)


def set_specialty_base_pct(specialty_name: str, pct: float):
    if obtener(specialty_name).porcentaje_doble:
        current = get_specialty_settings(specialty_name)
        set_specialty_settings(
            specialty_name,
            {
                "consulta_pct": pct,
                "procedimiento_pct": current.get("procedimiento_pct", 0.36)
            }
        )
    else:
        set_specialty_settings(
            specialty_name,
            {"payment_pct": pct}
        )
