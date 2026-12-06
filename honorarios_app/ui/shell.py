"""Ventana principal con menú lateral: Liquidar / Porcentajes / Historial / Ayuda."""
import tkinter as tk
from tkinter import ttk

from honorarios_app.ui.main_window import APP_TITLE, MainWindow
from honorarios_app.ui.paginas import PaginaAyuda, PaginaHistorial, PaginaPorcentajes
from honorarios_app.ui.temas import (
    MODO_OSCURO,
    PALETAS,
    TEMA_BOOTSTRAP,
    alternar,
    cargar_modo,
    guardar_modo,
)

try:  # ttkbootstrap da los temas claro/oscuro; si no está, la app sigue con el tema básico
    import ttkbootstrap as tb
except Exception:  # pragma: no cover - depende del equipo
    tb = None


def crear_raiz(modo):
    if tb is not None:
        return tb.Window(themename=TEMA_BOOTSTRAP[modo])
    return tk.Tk()


class AppShell:
    PAGINAS = (
        ("liquidar", "Liquidar"),
        ("porcentajes", "Porcentajes"),
        ("historial", "Historial"),
        ("ayuda", "Ayuda"),
    )

    def __init__(self, root, modo=None):
        self.root = root
        self.modo = modo or cargar_modo()
        root.title(APP_TITLE)
        root.geometry("1360x810")
        root.minsize(900, 560)
        try:
            root.state("zoomed")
        except Exception:
            pass

        root.columnconfigure(1, weight=1)
        root.rowconfigure(0, weight=1)

        # Menú más angosto en pantallas pequeñas para dejar espacio al contenido.
        ancho_menu = 210 if root.winfo_screenwidth() >= 1500 else 176
        self.menu = tk.Frame(root, width=ancho_menu)
        self.menu.grid(row=0, column=0, sticky="ns")
        self.menu.grid_propagate(False)
        self.area = ttk.Frame(root, style="App.TFrame")
        self.area.grid(row=0, column=1, sticky="nsew")
        self.area.columnconfigure(0, weight=1)
        self.area.rowconfigure(0, weight=1)

        self.titulo_menu = tk.Label(self.menu, text="Honorarios\nPor Facturado", font=("Segoe UI", 14, "bold"),
                                    justify="left", anchor="w", padx=18, pady=22)
        self.titulo_menu.pack(fill="x")
        self.botones = {}
        for clave, texto in self.PAGINAS:
            b = tk.Button(self.menu, text=texto, anchor="w", relief="flat", bd=0, padx=18, pady=10,
                          font=("Segoe UI", 11), cursor="hand2", command=lambda c=clave: self.mostrar(c))
            b.pack(fill="x")
            self.botones[clave] = b
        self.boton_modo = tk.Button(self.menu, anchor="w", relief="flat", bd=0, padx=18, pady=10,
                                    font=("Segoe UI", 10), cursor="hand2", command=self.alternar_modo)
        self.boton_modo.pack(fill="x", pady=(14, 0))

        marcos = {c: ttk.Frame(self.area, style="App.TFrame") for c, _ in self.PAGINAS}
        for m in marcos.values():
            m.grid(row=0, column=0, sticky="nsew")
        self.liquidar = MainWindow(root, parent=marcos["liquidar"], modo=self.modo)
        self.paginas = {
            "liquidar": marcos["liquidar"],
            "porcentajes": PaginaPorcentajes(marcos["porcentajes"], al_cambiar=self._porcentajes_cambiaron),
            "historial": PaginaHistorial(marcos["historial"]),
            "ayuda": PaginaAyuda(marcos["ayuda"]),
        }
        self.marcos = marcos
        for clave in ("porcentajes", "historial", "ayuda"):
            self.paginas[clave].pack(fill="both", expand=True)

        self.aplicar_modo(self.modo, guardar=False)
        self.mostrar("liquidar")

    def mostrar(self, clave):
        self.marcos[clave].tkraise()
        if clave == "liquidar":
            self.liquidar._load_specialty_percentage()
        elif hasattr(self.paginas[clave], "refrescar"):
            self.paginas[clave].refrescar()
        p = PALETAS[self.modo]
        for c, b in self.botones.items():
            b.configure(bg=p["menu_activo"] if c == clave else p["menu"])
        self.actual = clave

    def _porcentajes_cambiaron(self):
        self.liquidar._load_specialty_percentage()

    def alternar_modo(self):
        """Cubre la pantalla con un aviso mientras se redibuja, para que el usuario no vea el cambio a pedazos."""
        nuevo = alternar(self.modo)
        p = PALETAS[nuevo]
        texto = "Cambiando a modo oscuro…" if nuevo == MODO_OSCURO else "Cambiando a modo claro…"
        velo = tk.Frame(self.root, bg=p["fondo"])
        velo.place(x=0, y=0, relwidth=1, relheight=1)
        tk.Label(velo, text=texto, bg=p["fondo"], fg=p["titulo"], font=("Segoe UI", 16, "bold")).place(
            relx=0.5, rely=0.5, anchor="center")
        velo.lift()
        self.root.update()
        try:
            self.aplicar_modo(nuevo)
            self.root.update_idletasks()
        finally:
            self.root.after(350, velo.destroy)

    def aplicar_modo(self, modo, guardar=True):
        self.modo = modo
        p = PALETAS[modo]
        style = tb.Style() if tb is not None else ttk.Style()
        try:
            style.theme_use(TEMA_BOOTSTRAP[modo] if tb is not None else "clam")
        except Exception:
            pass
        self.liquidar.aplicar_paleta(modo)  # redefine los estilos propios con los colores del modo
        style.configure("Treeview", background=p["tarjeta"], fieldbackground=p["tarjeta"], foreground=p["titulo"],
                        rowheight=24)
        style.configure("Treeview.Heading", background=p["secundario"], foreground=p["titulo"],
                        font=("Segoe UI", 10, "bold"))
        style.map("Treeview", background=[("selected", p["primario"])], foreground=[("selected", p["primario_texto"])])
        self.root.configure(bg=p["fondo"])
        self.menu.configure(bg=p["menu"])
        self.titulo_menu.configure(bg=p["menu"], fg=p["menu_texto"])
        for b in self.botones.values():
            b.configure(bg=p["menu"], fg=p["menu_texto"], activebackground=p["menu_activo"],
                        activeforeground=p["menu_texto"])
        self.boton_modo.configure(
            text="☀  Modo claro" if modo == MODO_OSCURO else "☾  Modo oscuro",
            bg=p["menu"], fg=p["menu_texto"], activebackground=p["menu_activo"], activeforeground=p["menu_texto"])
        self.paginas["ayuda"].aplicar_colores(p)
        if hasattr(self, "actual"):
            self.mostrar(self.actual)
        if guardar:
            try:
                guardar_modo(modo)
            except Exception:
                pass
