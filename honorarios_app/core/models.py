from dataclasses import dataclass, field
from typing import List


@dataclass
class ProcessResult:
    output_path: str
    pre_rows: int
    pedir_rows: int
    amarillo_rows: int
    anulados_rows: int
    duplicados_rows: int = 0
    sheet0_name: str = ""
    # Suma de VLR. A AUTORIZAR en PEDIR FAC (lo que muestra TOTAL PEDIR FACT en el Excel).
    total_pedir: float = 0.0
    # Avisos que no bloquean la liquidación pero la contadora debe ver.
    avisos: List[str] = field(default_factory=list)
    # Filas de PRE con observación (Sin tarifa, Sin porcentaje, Porcentaje no esperado); ver core/observaciones.py.
    observaciones: List[dict] = field(default_factory=list)
