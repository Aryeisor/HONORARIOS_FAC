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
    # Avisos que no bloquean la liquidación pero la contadora debe ver.
    avisos: List[str] = field(default_factory=list)
