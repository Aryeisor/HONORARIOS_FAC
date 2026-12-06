"""Porcentajes de pago en base de datos (SQLite), con "vigente desde" e historial.

Solo guarda los porcentajes de pago de cada especialidad. El tarifario COOSALUD no entra: se
sigue leyendo de la hoja COOSALUD de cada Excel, sin validaciones.

Tablas:
- porcentajes: cada cambio de valor, con la fecha desde la que rige.
- historial_porcentajes: auditoría de cada cambio (valor anterior, nuevo, fecha, usuario de Windows).
- liquidaciones: qué porcentajes se usaron en cada liquidación.
"""
import getpass
import json
import os
import sqlite3
from contextlib import closing
from datetime import date, datetime

FECHA_INICIAL = "2000-01-01"  # los valores migrados rigen desde siempre

_ESQUEMA = """
CREATE TABLE IF NOT EXISTS porcentajes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    especialidad TEXT NOT NULL,
    concepto TEXT NOT NULL,
    valor REAL NOT NULL,
    vigente_desde TEXT NOT NULL,
    UNIQUE (especialidad, concepto, vigente_desde)
);
CREATE TABLE IF NOT EXISTS historial_porcentajes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    especialidad TEXT NOT NULL,
    concepto TEXT NOT NULL,
    valor_anterior REAL,
    valor_nuevo REAL NOT NULL,
    vigente_desde TEXT NOT NULL,
    cambiado_en TEXT NOT NULL,
    usuario TEXT NOT NULL,
    origen TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS liquidaciones (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    creado_en TEXT NOT NULL,
    usuario TEXT NOT NULL,
    especialidad TEXT NOT NULL,
    archivo_entrada TEXT,
    archivo_salida TEXT,
    porcentajes TEXT NOT NULL,
    pre INTEGER, pedir INTEGER, amarillo INTEGER, anulados INTEGER, duplicados INTEGER
);
"""


def _hoy():
    return date.today().isoformat()


def _ahora():
    return datetime.now().isoformat(timespec="seconds")


def _usuario():
    try:
        return getpass.getuser()
    except Exception:
        return "desconocido"


class RepositorioPorcentajes:
    def __init__(self, ruta_db, porcentajes_iniciales=None, ruta_settings_json=None):
        """``porcentajes_iniciales``: {especialidad: {concepto: valor}} para lo que aún no exista.

        ``ruta_settings_json``: settings.json de versiones anteriores; sus valores tienen
        prioridad sobre los iniciales y se migran una sola vez.
        """
        self.ruta_db = str(ruta_db)
        carpeta = os.path.dirname(self.ruta_db)
        if carpeta:
            os.makedirs(carpeta, exist_ok=True)
        with closing(self._conectar()) as con, con:
            con.executescript(_ESQUEMA)
        self._sembrar(porcentajes_iniciales or {}, ruta_settings_json)

    def _conectar(self):
        con = sqlite3.connect(self.ruta_db)
        con.row_factory = sqlite3.Row
        return con

    def _sembrar(self, iniciales, ruta_settings_json):
        anteriores = {}
        if ruta_settings_json and os.path.exists(ruta_settings_json):
            try:
                with open(ruta_settings_json, "r", encoding="utf-8") as f:
                    anteriores = json.load(f)
            except Exception:
                anteriores = {}
        for especialidad, conceptos in iniciales.items():
            for concepto, valor_inicial in conceptos.items():
                if self.vigente(especialidad, concepto) is not None:
                    continue
                migrado = anteriores.get(especialidad, {}).get(concepto)
                if isinstance(migrado, (int, float)):
                    self._insertar(especialidad, concepto, float(migrado), FECHA_INICIAL,
                                   "migración de settings.json")
                else:
                    self._insertar(especialidad, concepto, float(valor_inicial), FECHA_INICIAL,
                                   "valor inicial")

    def _insertar(self, especialidad, concepto, valor, vigente_desde, origen):
        anterior = self.vigente(especialidad, concepto, vigente_desde)
        with closing(self._conectar()) as con, con:
            con.execute(
                "INSERT INTO porcentajes (especialidad, concepto, valor, vigente_desde) "
                "VALUES (?, ?, ?, ?) "
                "ON CONFLICT (especialidad, concepto, vigente_desde) DO UPDATE SET valor = excluded.valor",
                (especialidad, concepto, valor, vigente_desde),
            )
            con.execute(
                "INSERT INTO historial_porcentajes (especialidad, concepto, valor_anterior, valor_nuevo, "
                "vigente_desde, cambiado_en, usuario, origen) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (especialidad, concepto, anterior, valor, vigente_desde, _ahora(), _usuario(), origen),
            )

    # ---- lectura ----
    def vigente(self, especialidad, concepto, fecha=None):
        """Valor que rige en ``fecha`` (por defecto hoy), o None si no hay ninguno."""
        fecha = fecha or _hoy()
        with closing(self._conectar()) as con:
            fila = con.execute(
                "SELECT valor FROM porcentajes WHERE especialidad = ? AND concepto = ? "
                "AND vigente_desde <= ? ORDER BY vigente_desde DESC LIMIT 1",
                (especialidad, concepto, fecha),
            ).fetchone()
        return fila["valor"] if fila else None

    def vigentes(self, especialidad, fecha=None):
        """{concepto: valor} que rigen en ``fecha`` para la especialidad."""
        fecha = fecha or _hoy()
        with closing(self._conectar()) as con:
            conceptos = [r["concepto"] for r in con.execute(
                "SELECT DISTINCT concepto FROM porcentajes WHERE especialidad = ?", (especialidad,))]
        valores = {c: self.vigente(especialidad, c, fecha) for c in conceptos}
        return {c: v for c, v in valores.items() if v is not None}

    def historial(self, especialidad=None):
        sql = "SELECT * FROM historial_porcentajes"
        args = ()
        if especialidad:
            sql += " WHERE especialidad = ?"
            args = (especialidad,)
        with closing(self._conectar()) as con:
            return [dict(r) for r in con.execute(sql + " ORDER BY id", args)]

    # ---- escritura ----
    def cambiar(self, especialidad, concepto, valor, vigente_desde=None, origen="cambio manual"):
        """Registra un nuevo valor. Devuelve True si hubo cambio, False si ya era ese valor."""
        valor = float(valor)
        vigente_desde = vigente_desde or _hoy()
        actual = self.vigente(especialidad, concepto, vigente_desde)
        if actual is not None and abs(actual - valor) < 1e-9:
            return False
        self._insertar(especialidad, concepto, valor, vigente_desde, origen)
        return True

    def registrar_liquidacion(self, especialidad, porcentajes, archivo_entrada="", archivo_salida="",
                              pre=0, pedir=0, amarillo=0, anulados=0, duplicados=0):
        with closing(self._conectar()) as con, con:
            con.execute(
                "INSERT INTO liquidaciones (creado_en, usuario, especialidad, archivo_entrada, archivo_salida, "
                "porcentajes, pre, pedir, amarillo, anulados, duplicados) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (_ahora(), _usuario(), especialidad, str(archivo_entrada), str(archivo_salida),
                 json.dumps(porcentajes, sort_keys=True), pre, pedir, amarillo, anulados, duplicados),
            )

    def liquidaciones(self, especialidad=None):
        sql = "SELECT * FROM liquidaciones"
        args = ()
        if especialidad:
            sql += " WHERE especialidad = ?"
            args = (especialidad,)
        with closing(self._conectar()) as con:
            return [dict(r) for r in con.execute(sql + " ORDER BY id", args)]
