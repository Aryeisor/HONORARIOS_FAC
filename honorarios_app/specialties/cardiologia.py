import re
from datetime import date, datetime

from honorarios_app.core.common import (
    norm,
    normalize_fac,
    to_number,
)
from honorarios_app.core.reglas_comunes import detectar_anulados, filtrar_duplicados_consulta
from honorarios_app.specialties.base import SpecialtyBase


class CardiologiaRules(SpecialtyBase):
    name = "cardiologia"

    default_consulta_pct = 0.90
    default_procedimiento_pct = 0.36

    contratos_aplican = {"COOSALUD00225", "COOSALUD00125"}

    consulta_re = re.compile(r"\b(CONSULTA|INTERCONSULTA)\b", re.IGNORECASE)
    cuidados_re = re.compile(r"\bCUIDAD(O|OS)?\b", re.IGNORECASE)
    junta_medica_re = re.compile(
        r"\bPARTICIPACION EN JUNTA MEDICA O EQUIPO INTERDISCIPLINARIO\b",
        re.IGNORECASE,
    )

    def get_calc_headers(self, payment_cfg=None):
        payment_cfg = payment_cfg or {}
        consulta_pct = payment_cfg.get("consulta_pct", self.default_consulta_pct)
        proc_pct = payment_cfg.get("procedimiento_pct", self.default_procedimiento_pct)

        consulta_label = int(round(consulta_pct * 100))
        proc_label = int(round(proc_pct * 100))

        return [
            "100% COOSALUD FORMULADO",
            f"{consulta_label}% DE COOSALUD",
            f"{proc_label}% PROCED.COOSALUD",
            "TOTAL COOSALUD",
            "DIFE. HOSV Y COOSALUD",
            "OBS",
        ]

    def get_extra_sheets(self):
        return {
            "DUPLICADOS": "RAZON DUPLICADO",
        }

    def filter_duplicate_consult_rows(
        self, pre_rows_coo, pre_rows_other, pedir_rows_coo, pedir_rows_other, base_headers
    ):
        return filtrar_duplicados_consulta(
            pre_rows_coo,
            pre_rows_other,
            pedir_rows_coo,
            pedir_rows_other,
            base_headers,
            consulta_re=self.consulta_re,
            cuidados_re=self.cuidados_re,
        )

    def detect_anulable_rows(self, ws_original, header_row, col_map):
        return detectar_anulados(ws_original, header_row, col_map)

    def _is_consulta_or_cuidados(self, proc_text):
        return (
            bool(self.consulta_re.search(proc_text))
            or bool(self.cuidados_re.search(proc_text))
            or bool(self.junta_medica_re.search(proc_text))
        )

    def _is_cardiologia_valid(self, contrato):
        return contrato in self.contratos_aplican

    def _get_tarifa_base(self, cod_proc_value, tarifario):
        cod = normalize_fac(cod_proc_value)
        tarifa = tarifario.get(cod, {"cir": 0.0, "ayd2": 0.0})
        return tarifa["cir"]

    def process_row(
        self,
        row_values,
        contrato_value,
        procedimiento_value,
        cod_proc_value,
        no_fac_value,
        saldo_value,
        tarifario,
        hosvi_by_fact,
        hosvi_by_alt,
        ws_original,
        row_number,
        col_map,
        idx_vlr_aut,
        hosvi_cursor_fact,
        hosvi_cursor_alt,
        payment_cfg=None,
        hosvi_usados=None,
    ):
        payment_cfg = payment_cfg or {}
        consulta_pct = payment_cfg.get("consulta_pct", self.default_consulta_pct)
        procedimiento_pct = payment_cfg.get("procedimiento_pct", self.default_procedimiento_pct)

        contrato = norm(contrato_value)
        proc_text = norm(procedimiento_value)
        saldo_val = to_number(saldo_value)

        aplica = self._is_cardiologia_valid(contrato)
        es_consulta_cuidado = self._is_consulta_or_cuidados(proc_text)

        base_coosalud = 0.0
        valor_90 = 0.0
        valor_36 = 0.0
        total = 0.0
        diff = 0.0
        obs = "NO APLICA CARDIOLOGIA"

        if aplica:
            base_coosalud = self._get_tarifa_base(cod_proc_value, tarifario)

            if base_coosalud == 0.0:
                obs = "Sin tarifa COOSALUD"
            else:
                obs = ""
                if es_consulta_cuidado:
                    valor_90 = base_coosalud * consulta_pct
                else:
                    valor_36 = base_coosalud * procedimiento_pct

                total = valor_90 + valor_36
                diff = saldo_val - total

        calc_values = [
            base_coosalud,
            valor_90,
            valor_36,
            total,
            diff,
            obs,
        ]

        nuevo_vlr_aut = None
        if aplica and idx_vlr_aut is not None:
            nuevo_vlr_aut = total

        return {
            "destino": "pre",
            "calc_values": calc_values,
            "nuevo_vlr_aut": nuevo_vlr_aut,
            "is_coo_proced": aplica,
        }
