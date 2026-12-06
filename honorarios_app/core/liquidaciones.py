"""Historial de liquidaciones: total pagado editable, estado Terminado y auditoría.

Reglas:
- Al liquidar se guarda el total de la app (TOTAL PEDIR FACT) y el "total pagado" arranca igual.
- Mientras la liquidación no esté Terminada, la contadora puede cambiar el total pagado.
- Terminado bloquea el valor. Para reabrirla hace falta la clave, que se crea desde la propia aplicación;
  nunca se guarda la clave, solo una huella (PBKDF2).
- Cada cambio, cierre, reapertura (también los intentos fallidos) y cambio de clave queda en la auditoría.
"""
import hashlib
import hmac
import os
import re
from contextlib import closing
from datetime import datetime

from honorarios_app.core.porcentajes import _ahora, _usuario

ITERACIONES = 200_000
LARGO_MINIMO_CLAVE = 6


class LiquidacionTerminada(RuntimeError):
    """La liquidación está Terminada: su total no se puede editar."""


class ClaveNoConfigurada(RuntimeError):
    """Todavía no se creó la clave para reabrir liquidaciones."""


class ClaveIncorrecta(RuntimeError):
    """La clave escrita no coincide."""


def formato_pesos(valor):
    if valor is None:
        return "—"
    texto = f"{valor:,.2f}" if abs(valor - round(valor)) > 0.004 else f"{round(valor):,}"
    return "$ " + texto.replace(",", "X").replace(".", ",").replace("X", ".")


def leer_pesos(texto):
    """Convierte lo que escribe la contadora (1.234.567 / 1234567,50 / $ 1,234,567.5) en número."""
    t = re.sub(r"[^\d.,\-]", "", str(texto or ""))
    if not re.search(r"\d", t):
        raise ValueError("Escriba un valor numérico.")
    if "." in t and "," in t:
        decimal = "," if t.rfind(",") > t.rfind(".") else "."
        miles = "." if decimal == "," else ","
        t = t.replace(miles, "").replace(decimal, ".")
    elif "," in t:
        t = t.replace(",", ".") if re.search(r",\d{1,2}$", t) else t.replace(",", "")
    elif "." in t and re.fullmatch(r"-?\d{1,3}(\.\d{3})+", t):
        t = t.replace(".", "")
    try:
        return float(t)
    except ValueError:
        raise ValueError("Escriba un valor numérico.") from None


def _huella(clave, sal, iteraciones=ITERACIONES):
    return hashlib.pbkdf2_hmac("sha256", clave.encode("utf-8"), sal, iteraciones).hex()


class GestorLiquidaciones:
    def __init__(self, repo):
        self.repo = repo

    def _con(self):
        return closing(self.repo._conectar())

    # ---- lectura ----
    def meses(self):
        """Meses (AAAA-MM) en los que se hizo alguna liquidación, del más reciente al más antiguo."""
        with self._con() as con:
            filas = con.execute(
                "SELECT DISTINCT substr(creado_en, 1, 7) AS mes FROM liquidaciones "
                "WHERE creado_en IS NOT NULL ORDER BY mes DESC").fetchall()
        return [f["mes"] for f in filas if f["mes"]]

    def listar(self, especialidad=None, estado=None, mes=None):
        """Más recientes primero. ``estado``: None, 'edicion' o 'terminado'. ``mes``: 'AAAA-MM' en que se liquidó."""
        cond, args = [], []
        if mes:
            cond.append("substr(creado_en, 1, 7) = ?")
            args.append(mes)
        if especialidad:
            cond.append("especialidad = ?")
            args.append(especialidad)
        if estado == "terminado":
            cond.append("terminado = 1")
        elif estado == "edicion":
            cond.append("terminado = 0")
        sql = "SELECT * FROM liquidaciones" + (" WHERE " + " AND ".join(cond) if cond else "") + " ORDER BY id DESC"
        with self._con() as con:
            return [dict(r) for r in con.execute(sql, args)]

    def obtener(self, liquidacion_id):
        with self._con() as con:
            fila = con.execute("SELECT * FROM liquidaciones WHERE id = ?", (liquidacion_id,)).fetchone()
        if fila is None:
            raise KeyError(f"No existe la liquidación {liquidacion_id}")
        return dict(fila)

    @staticmethod
    def resumen(filas):
        return {
            "cantidad": len(filas),
            "total_app": sum(f["total_app"] or 0 for f in filas),
            "total_pagado": sum(f["total_pagado"] or 0 for f in filas),
        }

    # ---- auditoría ----
    def _auditar(self, con, liquidacion_id, accion, anterior=None, nuevo=None, detalle=None):
        con.execute(
            "INSERT INTO auditoria_liquidaciones (liquidacion_id, accion, valor_anterior, valor_nuevo, detalle, fecha, usuario) "
            "VALUES (?,?,?,?,?,?,?)",
            (liquidacion_id, accion, None if anterior is None else str(anterior),
             None if nuevo is None else str(nuevo), detalle, _ahora(), _usuario()),
        )

    def auditoria(self, liquidacion_id=None):
        sql, args = "SELECT * FROM auditoria_liquidaciones", ()
        if liquidacion_id is not None:
            sql, args = sql + " WHERE liquidacion_id = ?", (liquidacion_id,)
        with self._con() as con:
            return [dict(r) for r in con.execute(sql + " ORDER BY id", args)]

    # ---- edición ----
    def editar_total(self, liquidacion_id, nuevo_total):
        fila = self.obtener(liquidacion_id)
        if fila["terminado"]:
            raise LiquidacionTerminada("La liquidación está Terminada. Reábrala con la clave para editar el total.")
        nuevo_total = float(nuevo_total)
        if abs((fila["total_pagado"] or 0) - nuevo_total) < 1e-9 and fila["total_pagado"] is not None:
            return False
        with self._con() as con, con:
            con.execute("UPDATE liquidaciones SET total_pagado = ? WHERE id = ?", (nuevo_total, liquidacion_id))
            self._auditar(con, liquidacion_id, "editar_total", fila["total_pagado"], nuevo_total)
        return True

    def terminar(self, liquidacion_id):
        fila = self.obtener(liquidacion_id)
        if fila["terminado"]:
            return False
        with self._con() as con, con:
            con.execute("UPDATE liquidaciones SET terminado = 1, terminado_en = ? WHERE id = ?",
                        (_ahora(), liquidacion_id))
            self._auditar(con, liquidacion_id, "terminar", fila["total_pagado"], fila["total_pagado"],
                          "Se marcó como Terminado")
        return True

    def reabrir(self, liquidacion_id, clave):
        fila = self.obtener(liquidacion_id)
        if not fila["terminado"]:
            return False
        if not self.tiene_clave():
            raise ClaveNoConfigurada("Primero cree la clave con el botón Clave.")
        if not self._clave_correcta(clave):
            with self._con() as con, con:
                self._auditar(con, liquidacion_id, "reapertura_fallida", detalle="Clave incorrecta")
            raise ClaveIncorrecta("La clave no es correcta.")
        with self._con() as con, con:
            con.execute("UPDATE liquidaciones SET terminado = 0, terminado_en = NULL WHERE id = ?", (liquidacion_id,))
            self._auditar(con, liquidacion_id, "reabrir", detalle="Se reabrió con la clave")
        return True

    # ---- clave ----
    def tiene_clave(self):
        with self._con() as con:
            return con.execute("SELECT 1 FROM clave_historial WHERE id = 1").fetchone() is not None

    def _clave_correcta(self, clave):
        with self._con() as con:
            fila = con.execute("SELECT sal, huella, iteraciones FROM clave_historial WHERE id = 1").fetchone()
        if fila is None:
            return False
        calculada = _huella(clave or "", bytes.fromhex(fila["sal"]), fila["iteraciones"])
        return hmac.compare_digest(calculada, fila["huella"])

    def crear_o_cambiar_clave(self, nueva, actual=None):
        if len(nueva or "") < LARGO_MINIMO_CLAVE:
            raise ValueError(f"La clave debe tener al menos {LARGO_MINIMO_CLAVE} caracteres.")
        existia = self.tiene_clave()
        if existia and not self._clave_correcta(actual):
            with self._con() as con, con:
                self._auditar(con, None, "cambio_clave_fallido", detalle="Clave actual incorrecta")
            raise ClaveIncorrecta("La clave actual no es correcta.")
        sal = os.urandom(16)
        with self._con() as con, con:
            con.execute(
                "INSERT INTO clave_historial (id, sal, huella, iteraciones, cambiada_en) VALUES (1, ?, ?, ?, ?) "
                "ON CONFLICT (id) DO UPDATE SET sal = excluded.sal, huella = excluded.huella, "
                "iteraciones = excluded.iteraciones, cambiada_en = excluded.cambiada_en",
                (sal.hex(), _huella(nueva, sal), ITERACIONES, _ahora()),
            )
            self._auditar(con, None, "clave_cambiada" if existia else "clave_creada")
