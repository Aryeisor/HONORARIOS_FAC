"""Observaciones (columna OBS de PRE) que la contadora debe revisar antes de entregar la liquidación."""

TIPOS = ("Sin tarifa", "Sin porcentaje", "Porcentaje no esperado")


def clasificar(texto):
    """Devuelve los tipos de observación que contiene el texto de OBS (puede ser más de uno)."""
    t = str(texto or "").strip().lower()
    if not t:
        return []
    encontrados = []
    if "sin tarifa" in t:
        encontrados.append("Sin tarifa")
    if "sin porcentaje" in t:
        encontrados.append("Sin porcentaje")
    if "porcentaje no esperado" in t:
        encontrados.append("Porcentaje no esperado")
    return encontrados


def extraer(filas_pre, idx_obs, idx_factura=None, idx_paciente=None, idx_codigo=None):
    """Una entrada por cada fila y tipo. Los índices son posiciones base 0 dentro de la fila de PRE."""

    def celda(fila, idx):
        if idx is None or idx >= len(fila) or fila[idx] is None:
            return ""
        return str(fila[idx]).strip()

    salida = []
    for fila in filas_pre:
        obs = celda(fila, idx_obs)
        for tipo in clasificar(obs):
            salida.append({
                "tipo": tipo,
                "factura": celda(fila, idx_factura),
                "paciente": celda(fila, idx_paciente),
                "codigo": celda(fila, idx_codigo),
                "obs": obs,
            })
    return salida


def contar(observaciones):
    cuenta = {t: 0 for t in TIPOS}
    for o in observaciones:
        cuenta[o["tipo"]] = cuenta.get(o["tipo"], 0) + 1
    return {t: n for t, n in cuenta.items() if n}


def resumen(observaciones):
    """Texto corto: '3 sin tarifa, 1 sin porcentaje'."""
    return ", ".join(f"{n} {t.lower()}" for t, n in contar(observaciones).items())
