import re

from honorarios_app.core.common import (
    norm,
    normalize_fac,
    to_number,
)
from honorarios_app.core.reglas_comunes import (
    CruceHosvireportMixin,
    detectar_anulados,
    filtrar_duplicados_consulta,
)
from honorarios_app.specialties.base import SpecialtyBase


class UrologiaRules(CruceHosvireportMixin, SpecialtyBase):
    contratos_aplican = {"COOSALUD00225", "COOSALUD00125"}
    consulta_re = re.compile(
        r"\b(CONSULTA|INTERCONSULTA|JUNTA\s+MEDICA|EQUIPO\s+INTERDISCIPLINARIO)\b",
        re.I,
    )
    cuidados_re = re.compile(r"\bCUIDAD(?:O|OS)?\b", re.I)
    default_payment_pct = 0.90

    def get_calc_headers(self, payment_pct=None):
        p = payment_pct if payment_pct is not None else self.default_payment_pct
        pct_txt = f"{int(round(p * 100))}% CLINICA"

        return [
            "ROL HOSVI",
            "% HOSVI",
            "VALOR CIRUJANO COOSALUD",
            "VALOR AYUDANTE 2 COOSALUD",
            "100% COOPSA",
            "75% COOPSA",
            "70% COOPSA",
            "60% COOPSA",
            "50% COOPSA",
            "TOTAL COOSALUD",
            pct_txt,
            "DIF SALDO-COOSALUD",
            "OBS",
        ]

    def get_extra_sheets(self):
        return {
            "DUPLICADOS": "RAZON DUPLICADO",
        }

    def detect_anulable_rows(self, ws_original, header_row, col_map):
        # Variante de Urología: la clave incluye el código y la excepción exige saldos de signo opuesto.
        return detectar_anulados(
            ws_original,
            header_row,
            col_map,
            alias_factura=("NO FAC", "NUM FAC", "NÂ° FAC", "FACTURA"),
            usar_codigo=True,
            exigir_clave_completa=True,
            exigir_signos_opuestos=True,
        )

    def filter_duplicate_consult_rows(
        self, pre_rows_coo, pre_rows_other, pedir_rows_coo, pedir_rows_other, base_headers
    ):
        # Misma regla que Ortopedia (decisión de Miguel, 2026-12-06). Usa los patrones de
        # Consulta/Cuidado de Ortopedia, no los de Urología, que siguen sirviendo para calcular.
        return filtrar_duplicados_consulta(
            pre_rows_coo,
            pre_rows_other,
            pedir_rows_coo,
            pedir_rows_other,
            base_headers,
        )

    def _is_urologia_procedure(self, contrato, proc_text):
        is_aplica = contrato in self.contratos_aplican
        is_consulta = bool(self.consulta_re.search(proc_text))
        is_cuidados = bool(self.cuidados_re.search(proc_text))
        return is_aplica and (not is_consulta) and (not is_cuidados), is_consulta, is_cuidados

    def _calculate_distribution(self, base_val, pct):
        b100 = b75 = b70 = b60 = b50 = 0.0
        obs = ""

        if base_val != 0.0 and pct is not None:
            if abs(pct - 1.75) < 1e-9:
                b100 = base_val
                b75 = base_val * 0.75
            elif abs(pct - 1.05) < 1e-9:
                b100 = base_val
                b50 = base_val * 0.50
            else:
                fact = base_val * pct

                if abs(pct - 1.0) < 1e-9:
                    b100 = fact
                elif abs(pct - 0.75) < 1e-9:
                    b75 = fact
                elif abs(pct - 0.70) < 1e-9:
                    b70 = fact
                elif abs(pct - 0.60) < 1e-9:
                    b60 = fact
                elif abs(pct - 0.50) < 1e-9:
                    b50 = fact
                else:
                    obs = f"Porcentaje no esperado: {pct}"

        total = b100 + b75 + b70 + b60 + b50
        return b100, b75, b70, b60, b50, total, obs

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
        payment_pct=None,
        hosvi_usados=None,
    ):
        payment_pct = payment_pct if payment_pct is not None else self.default_payment_pct

        contrato = norm(contrato_value)
        proc_text = norm(procedimiento_value)
        saldo_val = to_number(saldo_value)

        is_uro_proced, is_consulta, is_cuidados = self._is_urologia_procedure(contrato, proc_text)

        rol = ""
        pct = None
        v_cir = 0.0
        v_ayd2 = 0.0
        b100 = b75 = b70 = b60 = b50 = 0.0
        total = 0.0
        valor_clinica = 0.0
        diff = 0.0

        hosvi_info = None
        obs = "NO APLICA UROLOGIA"
        if contrato in self.contratos_aplican and (is_consulta or is_cuidados):
            obs = "UROLOGIA (consulta/cuidados) - sin cálculo"

        if is_uro_proced:
            rol, pct, encontrado = self._get_hosvi_match(
                no_fac_value=no_fac_value,
                cod_proc_value=cod_proc_value,
                ws_original=ws_original,
                row_number=row_number,
                col_map=col_map,
                hosvi_by_fact=hosvi_by_fact,
                hosvi_by_alt=hosvi_by_alt,
                hosvi_cursor_fact=hosvi_cursor_fact,
                hosvi_cursor_alt=hosvi_cursor_alt,
                hosvi_usados=hosvi_usados,
            )

            cod = normalize_fac(cod_proc_value)
            tarifa = tarifario.get(cod, {"cir": 0.0, "ayd2": 0.0})
            v_cir = tarifa["cir"]
            v_ayd2 = tarifa["ayd2"]

            base_val = self._get_base_value(cod_proc_value, rol, tarifario)

            # Datos para el bloqueo y los avisos (no cambian ningún valor calculado).
            rol_norm = norm(rol)
            hosvi_info = {
                "faltante": not encontrado,
                "rol_no_reconocido": (
                    rol if encontrado and not (
                        "CIR" in rol_norm or ("AYUD" in rol_norm and "2" in rol_norm)
                    ) else ""
                ),
                "pct_inesperado": None,
            }

            obs = ""
            if base_val == 0.0:
                obs = "Sin tarifa (COOSALUD) o rol no reconocido"
            if pct is None:
                obs = (obs + " | " if obs else "") + "Sin porcentaje (HOSVI / override)"

            if base_val != 0.0 and pct is not None:
                b100, b75, b70, b60, b50, total, obs_pct = self._calculate_distribution(base_val, pct)
                if obs_pct:
                    obs = (obs + " | " if obs else "") + obs_pct
                    hosvi_info["pct_inesperado"] = pct

            valor_clinica = self._calculate_clinic_value(total, payment_pct)
            diff = saldo_val - valor_clinica

        calc_values = [
            rol,
            pct if pct is not None else "",
            v_cir,
            v_ayd2,
            b100,
            b75,
            b70,
            b60,
            b50,
            total,
            valor_clinica,
            diff,
            obs,
        ]

        nuevo_vlr_aut = None
        if is_uro_proced and idx_vlr_aut is not None:
            nuevo_vlr_aut = valor_clinica

        return {
            "destino": "pre",
            "calc_values": calc_values,
            "nuevo_vlr_aut": nuevo_vlr_aut,
            "is_coo_proced": is_uro_proced,
            "hosvi": hosvi_info,
        }
