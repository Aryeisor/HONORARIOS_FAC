"""Pantallas del menú lateral: Porcentajes, Historial y Ayuda."""
import json
import os
import subprocess
import sys
import tkinter as tk
from datetime import date, datetime
from tkinter import messagebox, ttk

from honorarios_app.config.settings import get_gestor_liquidaciones, get_repositorio, set_specialty_settings
from honorarios_app.core.liquidaciones import ClaveIncorrecta, LiquidacionTerminada, formato_pesos, leer_pesos
from honorarios_app.specialties.registro import ESPECIALIDADES, claves
from honorarios_app.specialties.registro import obtener
from honorarios_app.ui import ayuda_texto
from honorarios_app.ui.componentes import MarcoDesplazable, Segmentado, ajustar_wrap, centrar_ventana

NOMBRES_CONCEPTO = {
    "payment_pct": "Porcentaje de pago",
    "consulta_pct": "Consultas y cuidados",
    "procedimiento_pct": "Procedimientos",
}


def _pct(valor):
    texto = f"{valor * 100:.2f}".rstrip("0").rstrip(".")
    return f"{texto}%"


def _tabla(parent, columnas, altura=8):
    """Treeview con barra de desplazamiento. ``columnas``: [(id, titulo, ancho)]."""
    marco = ttk.Frame(parent, style="White.TFrame")
    tree = ttk.Treeview(marco, columns=[c[0] for c in columnas], show="headings", height=altura)
    for ident, titulo, ancho in columnas:
        tree.heading(ident, text=titulo, anchor="w")
        tree.column(ident, width=ancho, anchor="w")
    barra = ttk.Scrollbar(marco, orient="vertical", command=tree.yview)
    tree.configure(yscrollcommand=barra.set)
    tree.pack(side="left", fill="both", expand=True)
    barra.pack(side="right", fill="y")
    return marco, tree


TODOS_LOS_MESES = "Todos los meses"
_MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre",
          "noviembre", "diciembre"]


def nombre_mes(aaaa_mm):
    """'2026-12' -> 'Diciembre 2026'."""
    try:
        anio, mes = aaaa_mm.split("-")
        return f"{_MESES[int(mes) - 1].capitalize()} {anio}"
    except Exception:
        return aaaa_mm


def _opciones_filtro():
    return [("Todas", "Todas")] + [(c, obtener(c).nombre) for c in claves()]


def _abrir(ruta):
    try:
        if sys.platform.startswith("win"):
            os.startfile(ruta)  # noqa: S606 - abre con el programa predeterminado de Windows
        elif sys.platform == "darwin":
            subprocess.Popen(["open", ruta])
        else:
            subprocess.Popen(["xdg-open", ruta])
    except Exception as e:
        messagebox.showerror("No se pudo abrir", f"No fue posible abrir:\n{ruta}\n\n{e}")


class PaginaPorcentajes(ttk.Frame):
    def __init__(self, parent, al_cambiar=None):
        super().__init__(parent, style="App.TFrame", padding=18)
        self.al_cambiar = al_cambiar

        ttk.Label(self, text="Porcentajes de pago", style="Title.TLabel").pack(anchor="w")
        ttk.Label(
            self,
            text="Valores vigentes por especialidad y desde qué fecha rigen. El tarifario COOSALUD no se edita aquí.",
            style="Subtitle.TLabel",
        ).pack(anchor="w", pady=(2, 12))

        tarjeta = ttk.Frame(self, style="White.TFrame", padding=16)
        tarjeta.pack(fill="x")
        ttk.Label(tarjeta, text="Vigentes hoy", style="CardTitle.TLabel").pack(anchor="w", pady=(0, 8))
        marco, self.tabla_vigentes = _tabla(
            tarjeta,
            [("esp", "Especialidad", 160), ("concepto", "Concepto", 220), ("valor", "Porcentaje", 100),
             ("desde", "Vigente desde", 140)],
            altura=5,
        )
        marco.pack(fill="x")
        self.programados_var = tk.StringVar(value="")
        ttk.Label(tarjeta, textvariable=self.programados_var, style="VerifAviso.TLabel", wraplength=900,
                  justify="left").pack(anchor="w", pady=(8, 0))
        ttk.Button(tarjeta, text="Cambiar porcentaje...", style="Primary.TButton",
                   command=self.abrir_dialogo).pack(anchor="w", pady=(10, 0))

        hist = ttk.Frame(self, style="White.TFrame", padding=16)
        hist.pack(fill="both", expand=True, pady=(12, 0))
        cab = ttk.Frame(hist, style="White.TFrame")
        cab.pack(fill="x", pady=(0, 8))
        ttk.Label(cab, text="Historial de cambios", style="CardTitle.TLabel").pack(side="left")
        self.filtro = tk.StringVar(value="Todas")
        Segmentado(cab, self.filtro, _opciones_filtro(), comando=self.refrescar).pack(side="right")
        marco, self.tabla_historial = _tabla(
            hist,
            [("fecha", "Fecha", 130), ("usuario", "Usuario", 90), ("esp", "Especialidad", 110),
             ("concepto", "Concepto", 150), ("anterior", "Anterior", 70), ("nuevo", "Nuevo", 70),
             ("desde", "Vigente desde", 100), ("origen", "Origen", 170)],
            altura=7,
        )
        marco.pack(fill="both", expand=True)
        self.refrescar()

    def refrescar(self):
        repo = get_repositorio()
        self.tabla_vigentes.delete(*self.tabla_vigentes.get_children())
        for f in repo.detalle_vigentes():
            self.tabla_vigentes.insert("", "end", values=(
                f["especialidad"], NOMBRES_CONCEPTO.get(f["concepto"], f["concepto"]),
                _pct(f["valor"]), f["vigente_desde"] if f["vigente_desde"] > "2000-01-01" else "Desde el inicio"))
        prog = repo.programados()
        self.programados_var.set(
            "Cambios programados: " + "; ".join(
                f"{p['especialidad']} {NOMBRES_CONCEPTO.get(p['concepto'], p['concepto'])} "
                f"→ {_pct(p['valor'])} desde {p['vigente_desde']}" for p in prog) if prog else "")
        esp = None if self.filtro.get() == "Todas" else self.filtro.get()
        self.tabla_historial.delete(*self.tabla_historial.get_children())
        for h in reversed(repo.historial(esp)):
            self.tabla_historial.insert("", "end", values=(
                h["cambiado_en"].replace("T", " "), h["usuario"], h["especialidad"],
                NOMBRES_CONCEPTO.get(h["concepto"], h["concepto"]),
                "—" if h["valor_anterior"] is None else _pct(h["valor_anterior"]), _pct(h["valor_nuevo"]),
                h["vigente_desde"], h["origen"]))

    def abrir_dialogo(self):
        seleccion = self.tabla_vigentes.selection()
        esp0 = None
        if seleccion:
            esp0 = self.tabla_vigentes.item(seleccion[0], "values")[0]
        DialogoCambioPorcentaje(self, esp0, self._guardar)

    def _guardar(self, especialidad, concepto, valor, vigente_desde):
        repo = get_repositorio()
        actual = repo.vigente(especialidad, concepto, vigente_desde)
        if actual is not None and abs(actual - valor) < 1e-9:
            messagebox.showinfo("Sin cambios", "Ese ya es el porcentaje vigente en esa fecha; no se guardó nada.")
            return False
        if not messagebox.askyesno(
            "Confirmar cambio",
            f"Especialidad: {especialidad}\n{NOMBRES_CONCEPTO.get(concepto, concepto)}\n\n"
            f"Antes: {'—' if actual is None else _pct(actual)}\nDespués: {_pct(valor)}\n"
            f"Rige desde: {vigente_desde}\n\nSe hará una copia de seguridad antes de guardar. ¿Continuar?",
        ):
            return False
        try:
            repo.respaldar()
            set_specialty_settings(especialidad, {concepto: valor}, vigente_desde=vigente_desde)
        except Exception as e:
            messagebox.showerror("No se pudo guardar", f"El cambio no se guardó.\n\n{e}")
            return False
        self.refrescar()
        if self.al_cambiar:
            self.al_cambiar()
        messagebox.showinfo("Cambio guardado", "El porcentaje quedó guardado y registrado en el historial.")
        return True


class DialogoCambioPorcentaje(tk.Toplevel):
    def __init__(self, parent, especialidad, al_guardar):
        super().__init__(parent)
        self.title("Cambiar porcentaje")
        self.resizable(False, False)
        self.transient(parent.winfo_toplevel())
        self.al_guardar = al_guardar
        self._parent = parent

        marco = ttk.Frame(self, padding=20, style="White.TFrame")
        marco.pack(fill="both", expand=True)
        self.esp = tk.StringVar(value=especialidad or claves()[0])
        self.concepto = tk.StringVar()
        self.valor = tk.StringVar()
        self.desde = tk.StringVar(value=date.today().isoformat())

        ttk.Label(marco, text="Especialidad", style="Field.TLabel").grid(row=0, column=0, sticky="w", pady=8, padx=(0, 14))
        Segmentado(marco, self.esp, [(c, obtener(c).nombre) for c in claves()],
                   comando=self._cargar_conceptos).grid(row=0, column=1, sticky="w", pady=8)
        ttk.Label(marco, text="Concepto", style="Field.TLabel").grid(row=1, column=0, sticky="w", pady=8, padx=(0, 14))
        self.marco_concepto = ttk.Frame(marco, style="White.TFrame")
        self.marco_concepto.grid(row=1, column=1, sticky="w", pady=8)
        ttk.Label(marco, text="Nuevo porcentaje (%)", style="Field.TLabel").grid(row=2, column=0, sticky="w", pady=8, padx=(0, 14))
        entrada = ttk.Entry(marco, textvariable=self.valor, width=12)
        entrada.grid(row=2, column=1, sticky="w", pady=8)
        ttk.Label(marco, text="Vigente desde (AAAA-MM-DD)", style="Field.TLabel").grid(row=3, column=0, sticky="w", pady=8, padx=(0, 14))
        ttk.Entry(marco, textvariable=self.desde, width=16).grid(row=3, column=1, sticky="w", pady=8)
        ttk.Label(marco, text="Si la fecha es futura, el cambio queda programado y empieza a regir ese día.",
                  style="CardText.TLabel", wraplength=460).grid(row=4, column=0, columnspan=2, sticky="w", pady=(4, 14))
        botones = ttk.Frame(marco, style="White.TFrame")
        botones.grid(row=5, column=0, columnspan=2, sticky="e")
        ttk.Button(botones, text="Cancelar", style="Secondary.TButton", command=self.destroy).pack(side="right")
        ttk.Button(botones, text="Guardar", style="Primary.TButton", command=self._aceptar).pack(side="right", padx=(0, 8))

        self._cargar_conceptos()
        centrar_ventana(self, parent)
        self.grab_set()
        entrada.focus_set()
        self.bind("<Escape>", lambda e: self.destroy())
        self.bind("<Return>", lambda e: self._aceptar())

    def _cargar_conceptos(self):
        for w in self.marco_concepto.winfo_children():
            w.destroy()
        self._conceptos = list(ESPECIALIDADES[self.esp.get()].porcentajes_base)
        self.concepto.set(self._conceptos[0])
        Segmentado(self.marco_concepto, self.concepto,
                   [(c, NOMBRES_CONCEPTO.get(c, c)) for c in self._conceptos]).pack(anchor="w")
        centrar_ventana(self, self._parent)

    def _aceptar(self):
        try:
            valor = float(self.valor.get().strip().replace(",", ".").replace("%", ""))
        except ValueError:
            messagebox.showwarning("Valor inválido", "Escriba el porcentaje como número, por ejemplo 70.", parent=self)
            return
        if not (0 < valor <= 100):
            messagebox.showwarning("Valor inválido", "El porcentaje debe estar entre 0 y 100.", parent=self)
            return
        try:
            desde = datetime.strptime(self.desde.get().strip(), "%Y-%m-%d").date().isoformat()
        except ValueError:
            messagebox.showwarning("Fecha inválida", "Escriba la fecha como AAAA-MM-DD, por ejemplo 2026-12-01.", parent=self)
            return
        if self.al_guardar(self.esp.get(), self.concepto.get(), round(valor / 100, 6), desde):
            self.destroy()


ACCIONES = {
    "editar_total": "Cambió el total pagado",
    "terminar": "Marcó como Terminado",
    "reabrir": "Reabrió con la clave",
    "reapertura_fallida": "Intento fallido de reapertura",
    "clave_creada": "Creó la clave",
    "clave_cambiada": "Cambió la clave",
    "cambio_clave_fallido": "Intento fallido de cambio de clave",
}


def pedir_valores(parent, titulo, texto, campos, boton="Aceptar"):
    """Ventana modal con uno o más campos (``campos``: [(etiqueta, oculto)]). Devuelve la lista de valores o None."""
    ventana = tk.Toplevel(parent)
    ventana.title(titulo)
    ventana.resizable(False, False)
    ventana.transient(parent.winfo_toplevel())
    marco = ttk.Frame(ventana, padding=20, style="White.TFrame")
    marco.pack(fill="both", expand=True)
    if texto:
        ttk.Label(marco, text=texto, style="CardText.TLabel", wraplength=420, justify="left").grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 12))
    variables, entradas = [], []
    for i, (etiqueta, oculto) in enumerate(campos, start=1):
        ttk.Label(marco, text=etiqueta, style="Field.TLabel").grid(row=i, column=0, sticky="w", pady=6, padx=(0, 14))
        v = tk.StringVar()
        e = ttk.Entry(marco, textvariable=v, width=26, show="•" if oculto else "")
        e.grid(row=i, column=1, sticky="w", pady=6)
        variables.append(v)
        entradas.append(e)
    resultado = {"valores": None}

    def aceptar(_=None):
        resultado["valores"] = [v.get() for v in variables]
        ventana.destroy()

    botones = ttk.Frame(marco, style="White.TFrame")
    botones.grid(row=len(campos) + 1, column=0, columnspan=2, sticky="e", pady=(14, 0))
    ttk.Button(botones, text="Cancelar", style="Secondary.TButton", command=ventana.destroy).pack(side="right")
    ttk.Button(botones, text=boton, style="Primary.TButton", command=aceptar).pack(side="right", padx=(0, 8))
    ventana.bind("<Return>", aceptar)
    ventana.bind("<Escape>", lambda e: ventana.destroy())
    centrar_ventana(ventana, parent)
    ventana.grab_set()
    if entradas:
        entradas[0].focus_set()
    ventana.wait_window()
    return resultado["valores"]


class DialogoAuditoria(tk.Toplevel):
    def __init__(self, parent, filas, titulo):
        super().__init__(parent)
        self.title(titulo)
        self.transient(parent.winfo_toplevel())
        marco = ttk.Frame(self, padding=16, style="White.TFrame")
        marco.pack(fill="both", expand=True)
        contenedor, tabla = _tabla(
            marco,
            [("fecha", "Fecha", 140), ("usuario", "Usuario", 90), ("accion", "Acción", 210),
             ("anterior", "Antes", 110), ("nuevo", "Después", 110), ("detalle", "Detalle", 190)],
            altura=12,
        )
        contenedor.pack(fill="both", expand=True)
        for f in filas:
            tabla.insert("", "end", values=(
                f["fecha"].replace("T", " "), f["usuario"], ACCIONES.get(f["accion"], f["accion"]),
                self._valor(f["valor_anterior"]), self._valor(f["valor_nuevo"]), f["detalle"] or ""))
        if not filas:
            ttk.Label(marco, text="Todavía no hay movimientos registrados.", style="CardText.TLabel").pack(pady=8)
        ttk.Button(marco, text="Cerrar", style="Secondary.TButton", command=self.destroy).pack(anchor="e", pady=(10, 0))
        self.bind("<Escape>", lambda e: self.destroy())
        centrar_ventana(self, parent)

    @staticmethod
    def _valor(texto):
        if texto is None:
            return ""
        try:
            return formato_pesos(float(texto))
        except ValueError:
            return texto


class PaginaHistorial(ttk.Frame):
    """Liquidaciones hechas en el equipo, con total pagado editable, Terminado, clave y auditoría."""

    def __init__(self, parent):
        super().__init__(parent, style="App.TFrame", padding=18)
        ttk.Label(self, text="Historial de liquidaciones", style="Title.TLabel").pack(anchor="w")
        ttk.Label(self, text="Liquidaciones hechas en este equipo, de la más reciente a la más antigua.",
                  style="Subtitle.TLabel").pack(anchor="w", pady=(2, 12))
        tarjeta = ttk.Frame(self, style="White.TFrame", padding=16)
        tarjeta.pack(fill="both", expand=True)

        filtros = ttk.Frame(tarjeta, style="White.TFrame")
        filtros.pack(fill="x", pady=(0, 8))
        grupo_esp = ttk.Frame(filtros, style="White.TFrame")
        grupo_esp.pack(side="left")
        ttk.Label(grupo_esp, text="Especialidad", style="CardText.TLabel").pack(anchor="w", pady=(0, 3))
        self.filtro = tk.StringVar(value="Todas")
        Segmentado(grupo_esp, self.filtro, _opciones_filtro(), comando=self.refrescar).pack(anchor="w")
        grupo_est = ttk.Frame(filtros, style="White.TFrame")
        grupo_est.pack(side="left", padx=(24, 0))
        ttk.Label(grupo_est, text="Estado", style="CardText.TLabel").pack(anchor="w", pady=(0, 3))
        self.estado = tk.StringVar(value="todas")
        Segmentado(grupo_est, self.estado, [("todas", "Todas"), ("edicion", "En edición"), ("terminado", "Terminadas")],
                   comando=self.refrescar).pack(anchor="w")
        grupo_mes = ttk.Frame(filtros, style="White.TFrame")
        grupo_mes.pack(side="left", padx=(24, 0))
        ttk.Label(grupo_mes, text="Mes en que se liquidó", style="CardText.TLabel").pack(anchor="w", pady=(0, 3))
        self.mes = tk.StringVar(value=TODOS_LOS_MESES)
        self.combo_mes = ttk.Combobox(grupo_mes, textvariable=self.mes, state="readonly", width=18,
                                      values=[TODOS_LOS_MESES])
        self.combo_mes.pack(anchor="w", ipady=3)
        self.combo_mes.bind("<<ComboboxSelected>>", lambda e: self.refrescar())

        self.resumen = tk.StringVar()
        ttk.Label(tarjeta, textvariable=self.resumen, style="CardTitle.TLabel").pack(anchor="w", pady=(4, 8))

        marco, self.tabla = _tabla(
            tarjeta,
            [("fecha", "Fecha", 130), ("esp", "Especialidad", 105), ("pre", "PRE", 50), ("pedir", "PEDIR FAC", 80),
             ("app", "Total de la app", 125), ("pagado", "Total pagado", 125), ("estado", "Estado", 95),
             ("salida", "Archivo generado", 260)],
            altura=9,
        )
        marco.pack(fill="both", expand=True)
        self.tabla.bind("<<TreeviewSelect>>", lambda e: self._seleccion_cambio())

        self.detalle = tk.StringVar(value="Elija una liquidación para ver su detalle.")
        det = ttk.Label(tarjeta, textvariable=self.detalle, style="CardText.TLabel", justify="left")
        det.pack(fill="x", pady=(10, 0))
        ajustar_wrap(det, margen=8)

        acciones = ttk.Frame(tarjeta, style="White.TFrame")
        acciones.pack(fill="x", pady=(12, 0))
        self.btn_editar = ttk.Button(acciones, text="Editar total pagado", style="Primary.TButton", command=self._editar)
        self.btn_editar.pack(side="left")
        self.btn_terminar = ttk.Button(acciones, text="Terminado", style="Secondary.TButton", command=self._terminar)
        self.btn_terminar.pack(side="left", padx=(8, 0))
        self.btn_reabrir = ttk.Button(acciones, text="Reabrir", style="Secondary.TButton", command=self._reabrir)
        self.btn_reabrir.pack(side="left", padx=(8, 0))
        ttk.Button(acciones, text="Abrir archivo", style="Secondary.TButton", command=self._abrir_archivo).pack(side="right")
        ttk.Button(acciones, text="Abrir carpeta", style="Secondary.TButton", command=self._abrir_carpeta).pack(side="right", padx=8)
        ttk.Button(acciones, text="Auditoría", style="Secondary.TButton", command=self._ver_auditoria).pack(side="right")
        ttk.Button(acciones, text="Clave…", style="Secondary.TButton", command=self._clave).pack(side="right", padx=8)

        self._filas = {}
        self.refrescar()

    # --- datos ---
    @staticmethod
    def _texto_porcentajes(texto_json):
        try:
            datos = json.loads(texto_json)
        except Exception:
            return texto_json
        return " | ".join(f"{NOMBRES_CONCEPTO.get(k, k)}: {_pct(v)}" for k, v in datos.items())

    def _cargar_meses(self, gestor):
        """Llena la lista de meses con los que ya tienen liquidaciones (crece sola con el tiempo)."""
        self._meses = {nombre_mes(m): m for m in gestor.meses()}
        valores = [TODOS_LOS_MESES] + list(self._meses)
        self.combo_mes.configure(values=valores)
        if self.mes.get() not in valores:
            self.mes.set(TODOS_LOS_MESES)

    def _mes_elegido(self):
        return self._meses.get(self.mes.get())

    def refrescar(self, conservar=None):
        gestor = get_gestor_liquidaciones()
        self._cargar_meses(gestor)
        esp = None if self.filtro.get() == "Todas" else self.filtro.get()
        estado = None if self.estado.get() == "todas" else self.estado.get()
        filas = gestor.listar(esp, estado, self._mes_elegido())
        self.tabla.delete(*self.tabla.get_children())
        self._filas = {}
        for f in filas:
            item = self.tabla.insert("", "end", values=(
                f["creado_en"].replace("T", " "), f["especialidad"], f["pre"], f["pedir"],
                formato_pesos(f["total_app"]), formato_pesos(f["total_pagado"]),
                "Terminado ✔" if f["terminado"] else "En edición", os.path.basename(f["archivo_salida"] or "")))
            self._filas[item] = f["id"]
            if conservar == f["id"]:
                self.tabla.selection_set(item)
        r = gestor.resumen(filas)
        self.resumen.set(
            f"{r['cantidad']} liquidación(es)   •   Total de la app: {formato_pesos(r['total_app'])}   •   "
            f"Total pagado: {formato_pesos(r['total_pagado'])}" if filas else "Todavía no hay liquidaciones con esos filtros.")
        self._seleccion_cambio()

    def _actual(self):
        sel = self.tabla.selection()
        if not sel:
            return None
        return get_gestor_liquidaciones().obtener(self._filas[sel[0]])

    def _seleccion_cambio(self):
        fila = self._actual() if self.tabla.selection() else None
        self.btn_editar.configure(state="normal" if fila and not fila["terminado"] else "disabled")
        self.btn_terminar.configure(state="normal" if fila and not fila["terminado"] else "disabled")
        self.btn_reabrir.configure(state="normal" if fila and fila["terminado"] else "disabled")
        if not fila:
            self.detalle.set("Elija una liquidación para ver su detalle.")
            return
        dif = (fila["total_pagado"] or 0) - (fila["total_app"] or 0)
        self.detalle.set(
            f"Usuario: {fila['usuario']}   |   Porcentajes: {self._texto_porcentajes(fila['porcentajes'])}\n"
            f"AMARILLO: {fila['amarillo']}   |   ANULADOS: {fila['anulados']}   |   DUPLICADOS: {fila['duplicados']}   |   "
            f"Diferencia pagado – app: {formato_pesos(dif) if fila['total_app'] is not None else '—'}\n"
            f"Archivo de entrada: {fila['archivo_entrada']}\nArchivo generado: {fila['archivo_salida']}"
        )

    # --- acciones sobre el total ---
    def _editar(self):
        fila = self._actual()
        if not fila:
            return
        valores = pedir_valores(
            self, "Editar total pagado",
            f"Total de la app (TOTAL PEDIR FACT): {formato_pesos(fila['total_app'])}\n"
            "Escriba el total realmente pagado. Puede usar puntos o comas, por ejemplo 1.250.000.",
            [("Total pagado", False)], boton="Guardar")
        if not valores:
            return
        try:
            nuevo = leer_pesos(valores[0])
        except ValueError as e:
            messagebox.showwarning("Valor inválido", str(e), parent=self)
            return
        try:
            cambio = get_gestor_liquidaciones().editar_total(fila["id"], nuevo)
        except LiquidacionTerminada as e:
            messagebox.showwarning("Liquidación terminada", str(e), parent=self)
            return
        self.refrescar(conservar=fila["id"])
        if not cambio:
            messagebox.showinfo("Sin cambios", "Ese ya era el total pagado.", parent=self)

    def _terminar(self):
        fila = self._actual()
        if not fila:
            return
        if not messagebox.askyesno(
            "Marcar como Terminado",
            f"Total pagado: {formato_pesos(fila['total_pagado'])}\n\nAl marcarla como Terminada, el total pagado "
            "queda bloqueado. Para volver a editarlo hará falta la clave.\n\n¿Continuar?", parent=self):
            return
        get_gestor_liquidaciones().terminar(fila["id"])
        self.refrescar(conservar=fila["id"])

    def _reabrir(self):
        fila = self._actual()
        if not fila:
            return
        gestor = get_gestor_liquidaciones()
        if not gestor.tiene_clave():
            messagebox.showinfo("Falta la clave", "Todavía no hay clave. Créela primero con el botón Clave…", parent=self)
            return
        valores = pedir_valores(self, "Reabrir liquidación", "Escriba la clave para volver a editar el total pagado.",
                                [("Clave", True)], boton="Reabrir")
        if not valores:
            return
        try:
            gestor.reabrir(fila["id"], valores[0])
        except ClaveIncorrecta:
            messagebox.showerror("Clave incorrecta", "La clave no es correcta. El intento quedó registrado.", parent=self)
            return
        self.refrescar(conservar=fila["id"])

    def _clave(self):
        gestor = get_gestor_liquidaciones()
        existe = gestor.tiene_clave()
        campos = ([("Clave actual", True)] if existe else []) + [("Clave nueva", True), ("Repita la clave nueva", True)]
        valores = pedir_valores(
            self, "Cambiar clave" if existe else "Crear clave",
            "La clave sirve para reabrir liquidaciones Terminadas. Mínimo 6 caracteres. "
            "No se puede recuperar: guárdela en un lugar seguro.", campos, boton="Guardar")
        if not valores:
            return
        actual = valores[0] if existe else None
        nueva, repetida = valores[-2], valores[-1]
        if nueva != repetida:
            messagebox.showwarning("No coinciden", "La clave nueva y su repetición no son iguales.", parent=self)
            return
        try:
            gestor.crear_o_cambiar_clave(nueva, actual)
        except (ValueError, ClaveIncorrecta) as e:
            messagebox.showwarning("No se guardó la clave", str(e), parent=self)
            return
        messagebox.showinfo("Clave guardada", "La clave quedó guardada.", parent=self)

    def _ver_auditoria(self):
        fila = self._actual() if self.tabla.selection() else None
        gestor = get_gestor_liquidaciones()
        if fila:
            DialogoAuditoria(self, gestor.auditoria(fila["id"]), f"Auditoría de la liquidación del {fila['creado_en'][:10]}")
        else:
            DialogoAuditoria(self, gestor.auditoria(), "Auditoría de todas las liquidaciones")

    # --- archivos ---
    def _ruta_seleccionada(self):
        fila = self._actual()
        if not fila:
            messagebox.showinfo("Seleccione una fila", "Elija primero una liquidación de la lista.")
            return None
        return fila["archivo_salida"]

    def _abrir_archivo(self):
        ruta = self._ruta_seleccionada()
        if ruta:
            if os.path.exists(ruta):
                _abrir(ruta)
            else:
                messagebox.showwarning("Archivo no encontrado", f"Ya no existe el archivo:\n{ruta}")

    def _abrir_carpeta(self):
        ruta = self._ruta_seleccionada()
        if ruta:
            carpeta = os.path.dirname(ruta)
            if os.path.isdir(carpeta):
                _abrir(carpeta)
            else:
                messagebox.showwarning("Carpeta no encontrada", f"Ya no existe la carpeta:\n{carpeta}")


PLACEHOLDER_BUSQUEDA = "Buscar en la ayuda…"


class PaginaAyuda(ttk.Frame):
    """Temas como botones a la izquierda, texto con títulos y viñetas a la derecha, buscador con lupa."""

    def __init__(self, parent):
        super().__init__(parent, style="App.TFrame", padding=18)
        self.paleta = None
        ttk.Label(self, text="Ayuda", style="Title.TLabel").pack(anchor="w")
        ttk.Label(self, text="Elija un tema de la lista o búsquelo por palabra.", style="Subtitle.TLabel").pack(
            anchor="w", pady=(2, 12))
        tarjeta = ttk.Frame(self, style="White.TFrame", padding=16)
        tarjeta.pack(fill="both", expand=True)
        tarjeta.columnconfigure(1, weight=1)
        tarjeta.rowconfigure(1, weight=1)

        # Buscador: caja con lupa y texto de ayuda
        self.caja = tk.Frame(tarjeta, highlightthickness=1, bd=0)
        self.caja.grid(row=0, column=0, sticky="ew", pady=(0, 10), padx=(0, 16))
        self.lupa = tk.Label(self.caja, text="🔍", font=("Segoe UI", 11), bd=0)
        self.lupa.pack(side="left", padx=(10, 4), pady=8)
        self.entrada = tk.Entry(self.caja, relief="flat", bd=0, font=("Segoe UI", 10), width=26)
        self.entrada.pack(side="left", fill="x", expand=True, padx=(0, 10), pady=8)
        self._placeholder_activo = False
        self.entrada.bind("<FocusIn>", self._al_entrar)
        self.entrada.bind("<FocusOut>", self._al_salir)
        self.entrada.bind("<KeyRelease>", lambda e: self._filtrar())

        self.lista = MarcoDesplazable(tarjeta)
        self.lista.grid(row=1, column=0, sticky="nsew", padx=(0, 16))
        self.tema = tk.StringVar()
        self.texto = tk.Text(tarjeta, wrap="word", relief="flat", padx=22, pady=18, cursor="arrow",
                             spacing1=2, spacing3=6)
        self.texto.grid(row=0, column=1, rowspan=2, sticky="nsew")
        self.texto.tag_configure("h1", font=("Segoe UI", 16, "bold"), spacing3=14)
        self.texto.tag_configure("h2", font=("Segoe UI", 11, "bold"), spacing1=10, spacing3=4)
        self.texto.tag_configure("p", font=("Segoe UI", 11), spacing3=8)
        self.texto.tag_configure("li", font=("Segoe UI", 11), lmargin1=18, lmargin2=34, spacing3=4)
        self._visibles = []
        self._poner_placeholder()
        self._filtrar()

    # --- buscador ---
    def _consulta(self):
        return "" if self._placeholder_activo else self.entrada.get()

    def _poner_placeholder(self):
        self._placeholder_activo = True
        self.entrada.delete(0, "end")
        self.entrada.insert(0, PLACEHOLDER_BUSQUEDA)
        self._colorear_entrada()

    def _al_entrar(self, _):
        if self._placeholder_activo:
            self._placeholder_activo = False
            self.entrada.delete(0, "end")
            self._colorear_entrada()

    def _al_salir(self, _):
        if not self.entrada.get().strip():
            self._poner_placeholder()

    def _colorear_entrada(self):
        if not self.paleta:
            return
        p = self.paleta
        self.entrada.configure(fg=p["texto_suave"] if self._placeholder_activo else p["titulo"])

    def aplicar_colores(self, p):
        self.paleta = p
        self.caja.configure(bg=p["campo_bg"], highlightbackground=p["campo_borde"], highlightcolor=p["primario"])
        self.lupa.configure(bg=p["campo_bg"], fg=p["texto_suave"])
        self.entrada.configure(bg=p["campo_bg"], insertbackground=p["titulo"])
        self._colorear_entrada()
        self.lista.pintar(p["tarjeta"])
        self.texto.configure(bg=p["panel"], fg=p["titulo"], insertbackground=p["titulo"])
        self.texto.tag_configure("h1", foreground=p["titulo"])
        self.texto.tag_configure("h2", foreground=p["hint"])

    # --- lista y texto ---
    def _filtrar(self):
        self._visibles = ayuda_texto.buscar(self._consulta())
        for w in self.lista.interior.winfo_children():
            w.destroy()
        for i, (titulo, _) in enumerate(self._visibles):
            ttk.Radiobutton(self.lista.interior, text=titulo, value=titulo, variable=self.tema,
                            style="Topic.Toolbutton", command=self._mostrar).pack(fill="x", pady=3)
        if self._visibles:
            titulos = [t for t, _ in self._visibles]
            if self.tema.get() not in titulos:
                self.tema.set(titulos[0])
        else:
            self.tema.set("")
        self._mostrar()

    def _mostrar(self):
        self.texto.configure(state="normal")
        self.texto.delete("1.0", "end")
        elegido = next(((t, c) for t, c in self._visibles if t == self.tema.get()), None)
        if elegido is None:
            self.texto.insert("end", "No hay temas que coincidan con la búsqueda.", "p")
        else:
            titulo, cuerpo = elegido
            self.texto.insert("end", titulo + "\n", "h1")
            for tipo, linea in ayuda_texto.analizar(cuerpo):
                etiqueta = "li" if tipo in ("li", "num") else tipo
                self.texto.insert("end", ("•  " + linea if tipo == "li" else linea) + "\n", etiqueta)
        self.texto.configure(state="disabled")
