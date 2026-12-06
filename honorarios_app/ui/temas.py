"""Paletas de la ventana (claro / oscuro) y preferencia guardada por usuario."""
import json
import os

MODO_CLARO = "claro"
MODO_OSCURO = "oscuro"

# Tema base de ttkbootstrap para cada modo.
TEMA_BOOTSTRAP = {MODO_CLARO: "flatly", MODO_OSCURO: "darkly"}

PALETAS = {
    MODO_CLARO: {
        "fondo": "#EEF7F5", "tarjeta": "#FFFFFF", "panel": "#F4FBF9",
        "titulo": "#0F172A", "subtitulo": "#4B5563", "texto": "#475569", "campo": "#334155",
        "metrica_valor": "#111827", "metrica_etiqueta": "#64748B",
        "primario": "#7BC4B8", "primario_texto": "#083344", "primario_hover": "#6BB7AA", "primario_press": "#5FA99D",
        "secundario": "#DDF3EF", "secundario_hover": "#C9ECE6", "secundario_press": "#B8E5DE",
        "hint": "#0F766E", "ok": "#166534", "error": "#B91C1C", "aviso": "#92400E",
        "menu": "#0F766E", "menu_texto": "#FFFFFF", "menu_activo": "#115E59",
        "info_bg": "#EAF1F8", "info_borde": "#5B84B1", "info_texto": "#1E3A5F",
        "ok_bg": "#E6F5EC", "ok_borde": "#2F855A", "ok_texto": "#1B4D33",
        "aviso_bg": "#FFF4D6", "aviso_borde": "#D69E2E", "aviso_texto": "#5C4100",
        "error_bg": "#FDE8E8", "error_borde": "#C53030", "error_texto": "#7A1B1B",
        "campo_bg": "#FFFFFF", "campo_borde": "#CBD5E1", "texto_suave": "#94A3B8",
    },
    MODO_OSCURO: {
        "fondo": "#121A1C", "tarjeta": "#1C272B", "panel": "#243238",
        "titulo": "#E6F1EF", "subtitulo": "#9AB0AD", "texto": "#B7C7C5", "campo": "#CBD8D6",
        "metrica_valor": "#F1F7F6", "metrica_etiqueta": "#8FA6A3",
        "primario": "#3F9E90", "primario_texto": "#FFFFFF", "primario_hover": "#4DB0A1", "primario_press": "#35877B",
        "secundario": "#3B5159", "secundario_hover": "#486570", "secundario_press": "#557683",
        "hint": "#6FD3C3", "ok": "#6EE7B7", "error": "#FCA5A5", "aviso": "#FCD34D",
        "menu": "#0B1214", "menu_texto": "#E6F1EF", "menu_activo": "#1C272B",
        "info_bg": "#1B2B3C", "info_borde": "#6A9BD1", "info_texto": "#CFE2F6",
        "ok_bg": "#17302A", "ok_borde": "#34D399", "ok_texto": "#C8F2DD",
        "aviso_bg": "#3A2F14", "aviso_borde": "#F5C242", "aviso_texto": "#FBE7A8",
        "error_bg": "#3B1F22", "error_borde": "#F87171", "error_texto": "#FAD0D0",
        "campo_bg": "#243238", "campo_borde": "#3A4A50", "texto_suave": "#7C9390",
    },
}


def _ruta_preferencias():
    from honorarios_app.config.settings import CONFIG_DIR

    return os.environ.get("HONORARIOS_PREFERENCIAS") or os.path.join(CONFIG_DIR, "preferencias.json")


def cargar_modo(ruta=None):
    try:
        with open(ruta or _ruta_preferencias(), "r", encoding="utf-8") as f:
            modo = json.load(f).get("modo")
        return modo if modo in PALETAS else MODO_CLARO
    except Exception:
        return MODO_CLARO


def guardar_modo(modo, ruta=None):
    if modo not in PALETAS:
        raise ValueError(f"Modo desconocido: {modo}")
    ruta = ruta or _ruta_preferencias()
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    with open(ruta, "w", encoding="utf-8") as f:
        json.dump({"modo": modo}, f)


def alternar(modo):
    return MODO_OSCURO if modo == MODO_CLARO else MODO_CLARO
