"""Reglas que comparten las especialidades.

Cada especialidad llama a estas funciones con sus diferencias como parámetros, para que la
regla viva en un solo lugar. Los valores por defecto reproducen el comportamiento de
Cardiología, Fonoaudiología y Ortopedia; Urología pasa los suyos explícitamente.
"""
import re
from datetime import date, datetime

from honorarios_app.core.common import (
    get_col,
    norm,
    normalize_datetime_key,
    normalize_fac,
    to_number,
)

CONSULTA_RE = re.compile(r"\b(CONSULTA|INTERCONSULTA)\b", re.IGNORECASE)
CUIDADOS_RE = re.compile(r"\bCUIDAD(O|OS)?\b", re.IGNORECASE)

ALIAS_FACTURA = ("NO FAC", "NUM FAC", "N° FAC", "FACTURA")
ALIAS_CODIGO = ("CODIGO PROCEDIMIENTO", "COD PROCEDIMIENTO", "CODIGO PROC", "COD_PROCED", "COD")
ALIAS_PACIENTE = (
    "IDENTIFICACION PACIENTE",
    "IDENTIFICACION_PACIENTE",
    "ID PACIENTE",
    "DOC PACIENTE",
    "DOCUMENTO PACIENTE",
    "IDENTIFICACION",
)


def detectar_anulados(
    ws_original,
    header_row,
    col_map,
    *,
    alias_factura=ALIAS_FACTURA,
    usar_codigo=False,
    exigir_clave_completa=False,
    exigir_signos_opuestos=False,
):
    """Filas anuladas: grupos cuyo SALDO suma 0.

    Regla principal: misma factura + paciente + procedimiento (y código si ``usar_codigo``).
    Excepción: la anulación pudo registrarse con otra factura; se agrupa por paciente +
    procedimiento solo con las filas que la regla principal no anuló.

    - ``usar_codigo``: agrega el código del procedimiento a la clave (Urología).
    - ``exigir_clave_completa``: la regla principal ignora filas con la factura, el paciente o
      el procedimiento vacíos (Urología). Por defecto basta con que la clave tenga algo.
    - ``exigir_signos_opuestos``: en la excepción pide al menos un saldo positivo y uno
      negativo además de la suma 0 (Urología).
    """
    col_no_fac = get_col(col_map, *alias_factura)
    col_cod_proc = get_col(col_map, *ALIAS_CODIGO) if usar_codigo else None
    col_proc = get_col(col_map, "PROCEDIMIENTO")
    col_saldo = get_col(col_map, "SALDO")
    col_id_pac = get_col(col_map, *ALIAS_PACIENTE)

    anulables = set()
    if any(c is None for c in (col_no_fac, col_proc, col_saldo, col_id_pac)):
        return anulables

    def celda(fila, col):
        return ws_original.cell(fila, col).value

    def codigo(fila):
        return (normalize_fac(celda(fila, col_cod_proc)),) if col_cod_proc else ()

    filas = range(header_row + 1, ws_original.max_row + 1)

    grupos = {}
    for r in filas:
        clave = (
            normalize_fac(celda(r, col_no_fac)),
            normalize_fac(celda(r, col_id_pac)),
            norm(celda(r, col_proc)),
        ) + codigo(r)
        if not (all(clave[:3]) if exigir_clave_completa else any(clave)):
            continue
        grupos.setdefault(clave, []).append({"row": r, "saldo": to_number(celda(r, col_saldo))})

    for items in grupos.values():
        if len(items) >= 2 and abs(sum(it["saldo"] for it in items)) < 0.01:
            anulables.update(it["row"] for it in items)

    sin_factura = {}
    for r in filas:
        if r in anulables:
            continue
        clave = (normalize_fac(celda(r, col_id_pac)), norm(celda(r, col_proc))) + codigo(r)
        if not all(clave[:2]):
            continue
        sin_factura.setdefault(clave, []).append({"row": r, "saldo": to_number(celda(r, col_saldo))})

    for items in sin_factura.values():
        if len(items) < 2:
            continue
        saldos = [it["saldo"] for it in items]
        if exigir_signos_opuestos and not (any(s > 0 for s in saldos) and any(s < 0 for s in saldos)):
            continue
        if abs(sum(saldos)) < 0.01:
            anulables.update(it["row"] for it in items)

    return anulables


def filtrar_duplicados_consulta(
    pre_rows_coo,
    pre_rows_other,
    pedir_rows_coo,
    pedir_rows_other,
    base_headers,
    consulta_re=CONSULTA_RE,
    cuidados_re=CUIDADOS_RE,
):
    """Consulta/Interconsulta/Cuidado repetidos el mismo día para el mismo paciente: se paga una.

    Trabaja sobre las filas ya calculadas de PRE (después de las exclusiones), conserva la de
    mayor SALDO y manda las demás a DUPLICADOS. Mantiene sincronizadas las filas de PEDIR FAC.
    """
    pre_col_map = {
        norm(header): column
        for column, header in enumerate(base_headers, start=1)
        if norm(header)
    }
    col_id_pac = get_col(
        pre_col_map,
        "IDENTIFICACION PACIENTE",
        "IDENTIFICACION_PACIENTE",
        "ID PACIENTE",
        "DOC PACIENTE",
        "DOCUMENTO PACIENTE",
        "IDENTIFICACION",
    )
    col_fecha = get_col(
        pre_col_map,
        "FECHA DEL SERVICIO",
        "FECHA SERVICIO",
        "FECHA_PROCED",
        "FECHA PROCED",
        "FECHA",
    )
    col_proc = get_col(pre_col_map, "PROCEDIMIENTO")
    col_saldo = get_col(pre_col_map, "SALDO")

    if any(c is None for c in [col_id_pac, col_fecha, col_proc, col_saldo]):
        return (
            list(pre_rows_coo) + list(pre_rows_other),
            list(pedir_rows_coo) + list(pedir_rows_other),
            [],
        )

    idx_id_pac = col_id_pac - 1
    idx_fecha = col_fecha - 1
    idx_proc = col_proc - 1
    idx_saldo = col_saldo - 1

    def date_key(value):
        if isinstance(value, datetime):
            return value.date().isoformat()
        if isinstance(value, date):
            return value.isoformat()
        if value is None:
            return ""
        return str(value).strip().split("T", 1)[0].split(" ", 1)[0]

    pre_rows = list(pre_rows_coo) + list(pre_rows_other)
    pedir_rows = list(pedir_rows_coo) + list(pedir_rows_other)
    if len(pre_rows) != len(pedir_rows):
        raise ValueError("Las filas PRE y PEDIR FACT no estan sincronizadas")

    groups = {}
    for row_index, row in enumerate(pre_rows):
        procedimiento = norm(row[idx_proc])
        if not (
            consulta_re.search(procedimiento)
            or cuidados_re.search(procedimiento)
        ):
            continue

        paciente = normalize_fac(row[idx_id_pac])
        fecha = date_key(row[idx_fecha])
        if not paciente or not fecha:
            continue

        groups.setdefault((paciente, fecha), []).append(row_index)

    duplicate_indexes = set()
    for row_indexes in groups.values():
        if len(row_indexes) < 2:
            continue
        row_to_keep = max(
            row_indexes,
            key=lambda row_index: to_number(pre_rows[row_index][idx_saldo]),
        )
        duplicate_indexes.update(
            row_index for row_index in row_indexes if row_index != row_to_keep
        )

    reason = "CONSULTA DUPLICADA MISMO PACIENTE Y FECHA"
    final_rows = [
        row for row_index, row in enumerate(pre_rows)
        if row_index not in duplicate_indexes
    ]
    final_pedir_rows = [
        row for row_index, row in enumerate(pedir_rows)
        if row_index not in duplicate_indexes
    ]
    duplicate_rows = [
        pre_rows[row_index][:len(base_headers)] + [reason]
        for row_index in range(len(pre_rows))
        if row_index in duplicate_indexes
    ]
    return final_rows, final_pedir_rows, duplicate_rows


class CruceHosvireportMixin:
    """Cruce de Sheet0 con HOSVIREPORT y valores base, igual en Ortopedia y Urología.

    Primero busca por (factura, código) y, si no hay, por (documento, código, fecha); cada
    registro de HOSVIREPORT se consume una sola vez. La distribución por porcentajes
    (``_calculate_distribution``) sí es distinta en cada especialidad y se queda en ella.
    """

    def _get_hosvi_match(
        self,
        no_fac_value,
        cod_proc_value,
        ws_original,
        row_number,
        col_map,
        hosvi_by_fact,
        hosvi_by_alt,
        hosvi_cursor_fact,
        hosvi_cursor_alt,
        hosvi_usados=None,
    ):
        col_id_pac = get_col(
            col_map,
            "IDENTIFICACION PACIENTE",
            "IDENTIFICACION_PACIENTE",
            "ID PACIENTE",
            "DOC PACIENTE",
            "DOCUMENTO PACIENTE",
            "IDENTIFICACION",
        )
        col_fecha_serv = get_col(
            col_map,
            "FECHA DEL SERVICIO",
            "FECHA SERVICIO",
            "FECHA_PROCED",
            "FECHA PROCED",
            "FECHA",
        )

        factura = normalize_fac(no_fac_value)
        cod = normalize_fac(cod_proc_value)
        doc_pac = normalize_fac(ws_original.cell(row_number, col_id_pac).value) if col_id_pac else ""
        fecha_proc = (
            normalize_datetime_key(ws_original.cell(row_number, col_fecha_serv).value)
            if col_fecha_serv
            else ""
        )

        rol = ""
        pct = None
        encontrado = False

        key_fact = (factura, cod)
        hos_list = hosvi_by_fact.get(key_fact, [])
        pos = hosvi_cursor_fact.get(key_fact, 0)

        if pos < len(hos_list):
            hos = hos_list[pos]
            hosvi_cursor_fact[key_fact] = pos + 1
            rol = hos.get("rol", "")
            pct = hos.get("pct", None)
            encontrado = True
            if hosvi_usados is not None:
                hosvi_usados.add(hos.get("_id"))
        else:
            key_alt = (doc_pac, cod, fecha_proc)
            hos_list_alt = hosvi_by_alt.get(key_alt, [])
            pos_alt = hosvi_cursor_alt.get(key_alt, 0)

            if pos_alt < len(hos_list_alt):
                hos = hos_list_alt[pos_alt]
                hosvi_cursor_alt[key_alt] = pos_alt + 1
                rol = hos.get("rol", "")
                pct = hos.get("pct", None)
                encontrado = True
                if hosvi_usados is not None:
                    hosvi_usados.add(hos.get("_id"))

        return rol, pct, encontrado

    def _get_base_value(self, cod_proc_value, rol, tarifario):
        cod = normalize_fac(cod_proc_value)
        tarifa = tarifario.get(cod, {"cir": 0.0, "ayd2": 0.0})

        if "CIR" in norm(rol):
            return tarifa["cir"]
        if "AYUD" in norm(rol) and "2" in norm(rol):
            return tarifa["ayd2"]

        return 0.0

    def _calculate_clinic_value(self, total, payment_pct):
        return total * payment_pct
