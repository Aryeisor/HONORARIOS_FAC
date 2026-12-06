import tkinter as tk
from tkinter import ttk

from honorarios_app.core.observaciones import resumen
from honorarios_app.ui.componentes import centrar_ventana


class DialogoObservaciones(tk.Toplevel):
    """Filas de PRE con observación que conviene revisar antes de entregar la liquidación."""

    def __init__(self, parent, observaciones):
        super().__init__(parent)
        self.title("Filas para revisar")
        self.transient(parent.winfo_toplevel())
        marco = ttk.Frame(self, padding=16, style="White.TFrame")
        marco.pack(fill="both", expand=True)
        ttk.Label(marco, text=f"Para revisar: {resumen(observaciones)}", style="CardTitle.TLabel").pack(anchor="w")
        ttk.Label(
            marco,
            text="Estas filas quedaron con observación en la hoja PRE (columna OBS). "
                 "Corríjalas o confirme que están bien antes de entregar.",
            style="CardText.TLabel", wraplength=700, justify="left",
        ).pack(anchor="w", pady=(2, 10))
        contenedor = ttk.Frame(marco, style="White.TFrame")
        contenedor.pack(fill="both", expand=True)
        columnas = [("tipo", "Observación", 150), ("factura", "Factura", 90), ("paciente", "Paciente", 200),
                    ("codigo", "Código", 80), ("obs", "Detalle (OBS)", 300)]
        tabla = ttk.Treeview(contenedor, columns=[c[0] for c in columnas], show="headings", height=14)
        for ident, titulo, ancho in columnas:
            tabla.heading(ident, text=titulo, anchor="w")
            tabla.column(ident, width=ancho, anchor="w")
        barra = ttk.Scrollbar(contenedor, orient="vertical", command=tabla.yview)
        tabla.configure(yscrollcommand=barra.set)
        tabla.pack(side="left", fill="both", expand=True)
        barra.pack(side="right", fill="y")
        for o in observaciones:
            tabla.insert("", "end", values=(o["tipo"], o["factura"], o["paciente"], o["codigo"], o["obs"]))
        ttk.Button(marco, text="Cerrar", style="Secondary.TButton", command=self.destroy).pack(anchor="e", pady=(10, 0))
        self.bind("<Escape>", lambda e: self.destroy())
        centrar_ventana(self, parent)
