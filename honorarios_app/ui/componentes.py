"""Piezas de interfaz reutilizables: selector segmentado, aviso con color, centrado de ventanas."""
import tkinter as tk
from tkinter import ttk

ESTADOS = ("info", "ok", "aviso", "error")
ICONOS = {"info": "ℹ", "ok": "✔", "aviso": "⚠", "error": "✖"}


def centrar_ventana(ventana, referencia=None):
    """Centra ``ventana`` sobre la ventana principal (o sobre la pantalla si no hay referencia)."""
    ventana.update_idletasks()
    ancho, alto = ventana.winfo_reqwidth(), ventana.winfo_reqheight()
    if referencia is not None:
        top = referencia.winfo_toplevel()
        x = top.winfo_rootx() + (top.winfo_width() - ancho) // 2
        y = top.winfo_rooty() + (top.winfo_height() - alto) // 2
    else:
        x = (ventana.winfo_screenwidth() - ancho) // 2
        y = (ventana.winfo_screenheight() - alto) // 2
    ventana.geometry(f"+{max(0, x)}+{max(0, y)}")


def ajustar_wrap(etiqueta, margen=24):
    """Hace que el texto de una etiqueta se ajuste al ancho disponible."""
    etiqueta.bind(
        "<Configure>",
        lambda e: etiqueta.configure(wraplength=max(120, e.width - margen)),
        add="+",
    )


class Segmentado(ttk.Frame):
    """Selector de una opción entre pocas, con botones juntos (más claro que una lista desplegable)."""

    def __init__(self, parent, variable, opciones, comando=None, estilo_marco="White.TFrame"):
        super().__init__(parent, style=estilo_marco)
        self.variable = variable
        self.comando = comando
        self.botones = []
        self.opciones = list(opciones)
        for i, (valor, texto) in enumerate(self.opciones):
            b = ttk.Radiobutton(self, text=texto, value=valor, variable=variable,
                                style="Segment.Toolbutton", command=self._cambio)
            b.grid(row=0, column=i, padx=(0 if i == 0 else 10, 0), sticky="nsew")
            self.botones.append(b)

    def _cambio(self):
        if self.comando:
            self.comando()

    def configure(self, cnf=None, **kw):
        if "state" in kw:
            estado = "disabled" if kw.pop("state") == "disabled" else "normal"
            for b in self.botones:
                b.configure(state=estado)
        if kw or cnf:
            super().configure(cnf or {}, **kw)

    config = configure


class Banner(tk.Frame):
    """Aviso con barra de color a la izquierda, fondo suave y texto legible (claro u oscuro)."""

    def __init__(self, parent, paleta, maximo_lineas=6):
        super().__init__(parent, bd=0, highlightthickness=0)
        self.paleta = paleta
        self.maximo_lineas = maximo_lineas
        self.estado = "info"
        self._titulo = ""
        self._detalle = ""
        self.barra = tk.Frame(self, width=6, bd=0, highlightthickness=0)
        self.barra.pack(side="left", fill="y")
        self.cuerpo = tk.Frame(self, bd=0, highlightthickness=0)
        self.cuerpo.pack(side="left", fill="both", expand=True)
        self.lbl_titulo = tk.Label(self.cuerpo, anchor="w", justify="left", font=("Segoe UI", 10, "bold"))
        self.lbl_titulo.pack(fill="x", padx=12, pady=(8, 0))
        self.lbl_detalle = tk.Label(self.cuerpo, anchor="w", justify="left", font=("Segoe UI", 9))
        self.lbl_detalle.pack(fill="x", padx=12, pady=(2, 8))
        for lbl in (self.lbl_titulo, self.lbl_detalle):
            ajustar_wrap(lbl, margen=28)
        self._pintar()

    def mostrar(self, estado, titulo, detalle=""):
        self.estado = estado if estado in ESTADOS else "info"
        self._titulo = titulo
        lineas = [l for l in (detalle or "").splitlines() if l.strip()]
        if len(lineas) > self.maximo_lineas:
            resto = len(lineas) - self.maximo_lineas
            lineas = lineas[: self.maximo_lineas] + [f"… y {resto} línea(s) más (vea la bitácora)"]
        self._detalle = "\n".join(lineas)
        self._pintar()

    def aplicar_paleta(self, paleta):
        self.paleta = paleta
        self._pintar()

    def _pintar(self):
        p, e = self.paleta, self.estado
        fondo, borde, texto = p[f"{e}_bg"], p[f"{e}_borde"], p[f"{e}_texto"]
        self.configure(bg=fondo)
        self.cuerpo.configure(bg=fondo)
        self.barra.configure(bg=borde)
        self.lbl_titulo.configure(bg=fondo, fg=texto, text=f"{ICONOS[e]}  {self._titulo}")
        self.lbl_detalle.configure(bg=fondo, fg=texto, text=self._detalle)
        if self._detalle:
            self.lbl_detalle.pack(fill="x", padx=12, pady=(2, 8))
        else:
            self.lbl_detalle.pack_forget()
            self.lbl_titulo.pack_configure(pady=(8, 8))


class MarcoDesplazable(ttk.Frame):
    """Marco vertical con barra de desplazamiento; los hijos se agregan a ``self.interior``."""

    def __init__(self, parent, estilo_marco="White.TFrame", fondo="#FFFFFF"):
        super().__init__(parent, style=estilo_marco)
        self.canvas = tk.Canvas(self, highlightthickness=0, bd=0, bg=fondo)
        self.barra = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=self.barra.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.barra.pack(side="right", fill="y")
        self.interior = ttk.Frame(self.canvas, style=estilo_marco)
        self._ventana = self.canvas.create_window((0, 0), window=self.interior, anchor="nw")
        self.interior.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfig(self._ventana, width=e.width))
        self.canvas.bind("<Enter>", lambda e: self.canvas.bind_all("<MouseWheel>", self._rueda))
        self.canvas.bind("<Leave>", lambda e: self.canvas.unbind_all("<MouseWheel>"))

    def _rueda(self, evento):
        self.canvas.yview_scroll(int(-1 * (evento.delta / 120)), "units")

    def pintar(self, fondo):
        self.canvas.configure(bg=fondo)
