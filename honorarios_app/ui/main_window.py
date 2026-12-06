import os
import sys
import subprocess
import queue
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from datetime import datetime

from honorarios_app.config.settings import (
    get_specialty_settings,
    registrar_liquidacion,
    set_specialty_settings,
)
from honorarios_app.config.version import APP_VERSION
from honorarios_app.core.errors import HosvireportIncompletoError
from honorarios_app.core.observaciones import resumen as resumen_observaciones
from honorarios_app.core.processor import process_excel
from honorarios_app.core.verificacion import verificar_archivo
from honorarios_app.specialties.registro import claves, obtener
from honorarios_app.ui.componentes import Banner, Segmentado
from honorarios_app.ui.dialogo_observaciones import DialogoObservaciones
from honorarios_app.ui.temas import MODO_CLARO, PALETAS


APP_TITLE = f"Honorarios Médicos Por Facturado  v{APP_VERSION}"
APP_SUBTITLE = "Automatización de liquidación de honorarios por especialidad"


class MainWindow:
    def __init__(self, root, parent=None, modo=MODO_CLARO):
        """``parent``: marco donde se dibuja la pantalla de liquidar (lo da el menú lateral).

        Sin ``parent`` la pantalla ocupa toda la ventana, como antes.
        """
        self.root = root
        self.parent = parent if parent is not None else root
        self.paleta = PALETAS[modo]
        if parent is None:
            self.root.title(APP_TITLE)
            self.root.geometry("1360x810")
            self.root.minsize(1000, 620)
            try:
                self.root.state("zoomed")
            except Exception:
                pass

        self._cola_proceso = queue.Queue()
        self._cola_verificacion = queue.Queue()
        self._verificacion_actual = None
        self._verificando = False
        self.input_var = tk.StringVar()
        self.output_var = tk.StringVar()
        self.specialty_var = tk.StringVar(value="ortopedia")
        self.status_var = tk.StringVar(value="Listo para procesar.")
        self.progress_var = tk.DoubleVar(value=0)

        # Ortopedia / Urología / Fonoaudiología
        self.base_pct_var = tk.StringVar(value="70")
        self.update_pct_var = tk.StringVar(value="70")

        # Cardiología
        self.base_consulta_pct_var = tk.StringVar(value="90")
        self.update_consulta_pct_var = tk.StringVar(value="90")
        self.base_proced_pct_var = tk.StringVar(value="36")
        self.update_proced_pct_var = tk.StringVar(value="36")

        self.output_auto = True
        self.is_processing = False
        self.last_result = None


        self._configure_styles()
        self._build_ui()
        self._bind_events()
        self._load_specialty_percentage()
        self._toggle_percentage_mode()

    def _configure_styles(self):
        style = ttk.Style()
        p = self.paleta

        if self.parent is self.root:
            try:
                style.theme_use("clam")
            except Exception:
                pass

        style.configure("App.TFrame", background=p["fondo"])
        style.configure("White.TFrame", background=p["tarjeta"])
        style.configure("Panel.TFrame", background=p["panel"])

        style.configure(
            "Title.TLabel",
            background=p["fondo"],
            foreground=p["titulo"],
            font=("Segoe UI", 18, "bold"),
        )
        style.configure(
            "Subtitle.TLabel",
            background=p["fondo"],
            foreground=p["subtitulo"],
            font=("Segoe UI", 10),
        )
        style.configure(
            "CardTitle.TLabel",
            background=p["tarjeta"],
            foreground=p["titulo"],
            font=("Segoe UI", 11, "bold"),
        )
        style.configure(
            "CardText.TLabel",
            background=p["tarjeta"],
            foreground=p["texto"],
            font=("Segoe UI", 10),
        )
        style.configure(
            "Field.TLabel",
            background=p["tarjeta"],
            foreground=p["campo"],
            font=("Segoe UI", 10),
        )
        style.configure(
            "MetricValue.TLabel",
            background=p["tarjeta"],
            foreground=p["metrica_valor"],
            font=("Segoe UI", 15, "bold"),
        )
        style.configure(
            "MetricLabel.TLabel",
            background=p["tarjeta"],
            foreground=p["metrica_etiqueta"],
            font=("Segoe UI", 9),
        )
        style.configure(
            "Primary.TButton",
            font=("Segoe UI", 10, "bold"),
            padding=10,
            background=p["primario"],
            foreground=p["primario_texto"],
        )
        style.map(
            "Primary.TButton",
            background=[("active", p["primario_hover"]), ("pressed", p["primario_press"])],
            foreground=[("active", p["primario_texto"])],
        )

        style.configure(
            "Secondary.TButton",
            font=("Segoe UI", 10),
            padding=8,
            background=p["secundario"],
            foreground=p["titulo"],
        )
        style.map(
            "Secondary.TButton",
            background=[("active", p["secundario_hover"]), ("pressed", p["secundario_press"])],
            foreground=[("active", p["titulo"])],
        )

        style.configure(
            "Status.TLabel",
            background=p["tarjeta"],
            foreground=p["campo"],
            font=("Segoe UI", 10),
        )
        style.configure(
            "Hint.TLabel",
            background=p["panel"],
            foreground=p["hint"],
            font=("Segoe UI", 9),
            padding=10,
        )
        style.configure("TEntry", padding=7)
        style.configure("TCombobox", padding=5)
        style.configure("Horizontal.TProgressbar", thickness=16)

        style.configure(
            "Segment.Toolbutton",
            font=("Segoe UI", 10),
            padding=(16, 7),
            background=p["secundario"],
            foreground=p["titulo"],
            borderwidth=0,
            relief="flat",
            anchor="center",
        )
        style.map(
            "Segment.Toolbutton",
            background=[("selected", p["primario"]), ("active", p["secundario_hover"])],
            foreground=[("selected", p["primario_texto"])],
        )
        style.configure(
            "Topic.Toolbutton",
            font=("Segoe UI", 10),
            padding=(14, 9),
            background=p["tarjeta"],
            foreground=p["titulo"],
            borderwidth=0,
            relief="flat",
            anchor="w",
        )
        style.map(
            "Topic.Toolbutton",
            background=[("selected", p["primario"]), ("active", p["secundario_hover"])],
            foreground=[("selected", p["primario_texto"])],
        )

        style.configure("VerifOk.TLabel", background=p["tarjeta"], foreground=p["ok"], font=("Segoe UI", 10))
        style.configure("VerifError.TLabel", background=p["tarjeta"], foreground=p["error"], font=("Segoe UI", 10))
        style.configure("VerifAviso.TLabel", background=p["tarjeta"], foreground=p["aviso"], font=("Segoe UI", 10))
        style.configure("VerifInfo.TLabel", background=p["tarjeta"], foreground=p["texto"], font=("Segoe UI", 10))

    def aplicar_paleta(self, modo):
        """Cambia entre modo claro y oscuro sin reconstruir la pantalla."""
        self.paleta = PALETAS[modo]
        self._configure_styles()
        if getattr(self, "banner", None) is not None:
            self.banner.aplicar_paleta(self.paleta)
        if getattr(self, "log_text", None) is not None:
            self.log_text.configure(bg=self.paleta["panel"], fg=self.paleta["titulo"],
                                    insertbackground=self.paleta["titulo"])

    def _build_ui(self):
        """Una sola columna sin desplazamiento: encabezado, métricas, formulario y bitácora (que ocupa el resto)."""
        outer = ttk.Frame(self.parent, style="App.TFrame", padding=(20, 14, 20, 14))
        outer.pack(fill="both", expand=True)
        outer.columnconfigure(0, weight=1)
        outer.rowconfigure(3, weight=1)

        self._build_header(outer)
        self._build_metrics(outer)
        self._build_form_card(outer)
        self._build_log_card(outer)

    def _build_header(self, parent):
        header = ttk.Frame(parent, style="App.TFrame")
        header.grid(row=0, column=0, sticky="ew")
        ttk.Label(header, text="Liquidar honorarios facturados", style="Title.TLabel").pack(anchor="w")
        ttk.Label(header, text=APP_SUBTITLE, style="Subtitle.TLabel").pack(anchor="w", pady=(1, 0))

    def _build_metrics(self, parent):
        metrics = ttk.Frame(parent, style="App.TFrame")
        metrics.grid(row=1, column=0, sticky="ew", pady=(12, 0))
        metrics.columnconfigure((0, 1, 2, 3), weight=1, uniform="metrica")

        self.metric_specialty = self._create_metric_card(metrics, 0, "Especialidad", "ORTOPEDIA")
        self.metric_pre = self._create_metric_card(metrics, 1, "Registros PRE", "0")
        self.metric_pedir = self._create_metric_card(metrics, 2, "Registros PEDIR FAC", "0")
        self.metric_estado = self._create_metric_card(metrics, 3, "Estado del módulo", "LISTO")

    def _create_metric_card(self, parent, column, label, value):
        card = ttk.Frame(parent, style="White.TFrame", padding=(14, 8))
        card.grid(row=0, column=column, sticky="nsew", padx=(0 if column == 0 else 8, 0))
        value_lbl = ttk.Label(card, text=value, style="MetricValue.TLabel")
        value_lbl.pack(anchor="w")
        ttk.Label(card, text=label, style="MetricLabel.TLabel").pack(anchor="w", pady=(1, 0))
        return value_lbl

    def _build_form_card(self, parent):
        self.form_card = ttk.Frame(parent, style="White.TFrame", padding=(18, 14))
        self.form_card.grid(row=2, column=0, sticky="ew", pady=(12, 0))
        card = self.form_card
        card.columnconfigure(1, weight=1)

        ttk.Label(card, text="Especialidad", style="Field.TLabel").grid(row=0, column=0, sticky="w", pady=(0, 6), padx=(0, 12))
        self.combo_specialty = Segmentado(
            card,
            self.specialty_var,
            [(c, obtener(c).nombre) for c in claves()],
            comando=self.on_specialty_change,
        )
        self.combo_specialty.grid(row=0, column=1, columnspan=2, sticky="w", pady=(0, 6))

        # Fila de porcentajes: misma cuadrícula para todas las especialidades
        # (concepto | base | para esta liquidación), alineada con la columna de los campos de archivo.
        ttk.Label(card, text="Porcentajes", style="Field.TLabel").grid(
            row=1, column=0, sticky="nw", pady=(10, 4), padx=(0, 12))
        top_row_frame = ttk.Frame(card, style="White.TFrame")
        top_row_frame.grid(row=1, column=1, columnspan=2, sticky="w", pady=(6, 4))

        def fila_pct(marco, fila, concepto, var_base, var_nueva):
            ttk.Label(marco, text=concepto, style="Field.TLabel", width=20).grid(
                row=fila, column=0, sticky="w", padx=(0, 12), pady=3)
            ttk.Label(marco, text="Base", style="Field.TLabel").grid(row=fila, column=1, sticky="w", padx=(0, 6))
            base = ttk.Entry(marco, textvariable=var_base, width=6, state="readonly")
            base.grid(row=fila, column=2, sticky="w", padx=(0, 24))
            ttk.Label(marco, text="Para esta liquidación", style="Field.TLabel").grid(
                row=fila, column=3, sticky="w", padx=(0, 6))
            nueva = ttk.Entry(marco, textvariable=var_nueva, width=6)
            nueva.grid(row=fila, column=4, sticky="w")
            return base, nueva

        self.simple_pct_frame = ttk.Frame(top_row_frame, style="White.TFrame")
        self.simple_pct_frame.grid(row=0, column=0, sticky="w")
        self.entry_base_pct, self.entry_update_pct = fila_pct(
            self.simple_pct_frame, 0, "Porcentaje de pago", self.base_pct_var, self.update_pct_var)

        self.cardio_pct_frame = ttk.Frame(top_row_frame, style="White.TFrame")
        self.cardio_pct_frame.grid(row=0, column=0, sticky="w")
        self.entry_base_consulta_pct, self.entry_update_consulta_pct = fila_pct(
            self.cardio_pct_frame, 0, "Consultas y cuidados", self.base_consulta_pct_var, self.update_consulta_pct_var)
        self.entry_base_proced_pct, self.entry_update_proced_pct = fila_pct(
            self.cardio_pct_frame, 1, "Procedimientos", self.base_proced_pct_var, self.update_proced_pct_var)

        ttk.Label(card, text="Archivo de entrada", style="Field.TLabel").grid(row=2, column=0, sticky="w", pady=5, padx=(0, 12))
        self.entry_input = ttk.Entry(card, textvariable=self.input_var)
        self.entry_input.grid(row=2, column=1, sticky="ew", pady=5)
        self.btn_input = ttk.Button(card, text="Buscar archivo", style="Secondary.TButton", command=self.select_input)
        self.btn_input.grid(row=2, column=2, padx=(8, 0), pady=5)

        ttk.Label(card, text="Archivo de salida", style="Field.TLabel").grid(row=3, column=0, sticky="w", pady=5, padx=(0, 12))
        self.entry_output = ttk.Entry(card, textvariable=self.output_var)
        self.entry_output.grid(row=3, column=1, sticky="ew", pady=5)
        self.btn_output = ttk.Button(card, text="Guardar como", style="Secondary.TButton", command=self.select_output)
        self.btn_output.grid(row=3, column=2, padx=(8, 0), pady=5)

        self.banner = Banner(card, self.paleta)
        self.banner.mostrar("info", "Seleccione un archivo para verificarlo automáticamente.")
        self.banner.grid(row=4, column=0, columnspan=3, sticky="ew", pady=(8, 8))

        buttons = ttk.Frame(card, style="White.TFrame")
        buttons.grid(row=5, column=0, columnspan=3, sticky="ew")
        buttons.columnconfigure(0, weight=2, uniform="acciones")
        buttons.columnconfigure((1, 2, 3, 4, 5), weight=1, uniform="acciones")

        self.btn_process = ttk.Button(buttons, text="Procesar archivo", style="Primary.TButton", command=self.process)
        self.btn_process.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        self.btn_clear = ttk.Button(buttons, text="Limpiar", style="Secondary.TButton", command=self.clear_fields)
        self.btn_clear.grid(row=0, column=1, sticky="ew", padx=4)
        self.btn_open_folder = ttk.Button(buttons, text="Abrir carpeta", style="Secondary.TButton", command=self.open_output_folder)
        self.btn_open_folder.grid(row=0, column=2, sticky="ew", padx=4)
        self.btn_open_last = ttk.Button(buttons, text="Abrir último", style="Secondary.TButton", command=self.open_last_generated)
        self.btn_open_last.grid(row=0, column=3, sticky="ew", padx=4)
        self.btn_copy_summary = ttk.Button(buttons, text="Copiar resumen", style="Secondary.TButton", command=self.copy_summary)
        self.btn_copy_summary.grid(row=0, column=4, sticky="ew", padx=4)
        self.btn_observaciones = ttk.Button(buttons, text="Ver observaciones", style="Secondary.TButton",
                                            command=self.ver_observaciones, state="disabled")
        self.btn_observaciones.grid(row=0, column=5, sticky="ew", padx=(4, 0))

        progress_frame = ttk.Frame(card, style="White.TFrame")
        progress_frame.grid(row=6, column=0, columnspan=3, sticky="ew", pady=(12, 0))
        progress_frame.columnconfigure(0, weight=1)
        self.progress = ttk.Progressbar(progress_frame, style="Horizontal.TProgressbar", variable=self.progress_var, maximum=100)
        self.progress.grid(row=0, column=0, sticky="ew")
        ttk.Label(progress_frame, textvariable=self.status_var, style="Status.TLabel").grid(row=1, column=0, sticky="w", pady=(6, 0))

    def _build_log_card(self, parent):
        self.log_card = ttk.Frame(parent, style="White.TFrame", padding=(18, 12))
        self.log_card.grid(row=3, column=0, sticky="nsew", pady=(12, 0))
        card = self.log_card

        card.rowconfigure(1, weight=1)
        card.columnconfigure(0, weight=1)

        ttk.Label(card, text="Bitácora del sistema", style="CardTitle.TLabel").grid(
            row=0, column=0, sticky="w", pady=(0, 6)
        )

        text_frame = ttk.Frame(card, style="White.TFrame")
        text_frame.grid(row=1, column=0, sticky="nsew")

        text_frame.rowconfigure(0, weight=1)
        text_frame.columnconfigure(0, weight=1)

        self.log_text = tk.Text(
            text_frame,
            wrap="word",
            font=("Consolas", 10),
            bg=self.paleta["panel"],
            fg=self.paleta["titulo"],
            insertbackground=self.paleta["titulo"],
            relief="solid",
            borderwidth=1,
            height=5,
        )
        self.log_text.grid(row=0, column=0, sticky="nsew")

        scroll = ttk.Scrollbar(text_frame, orient="vertical", command=self.log_text.yview)
        scroll.grid(row=0, column=1, sticky="ns")
        self.log_text.configure(yscrollcommand=scroll.set)

        self.log("Sistema iniciado correctamente.")
        self.log("Módulo de facturados disponible para procesamiento.")
        self._refresh_metrics()

    def _bind_events(self):
        self.output_var.trace_add("write", self.on_output_change)

    def _toggle_percentage_mode(self):
        specialty = self.specialty_var.get().strip().lower()

        if obtener(specialty).porcentaje_doble:
            self.simple_pct_frame.grid_remove()
            self.cardio_pct_frame.grid()
        else:
            self.cardio_pct_frame.grid_remove()
            self.simple_pct_frame.grid()

    def _load_specialty_percentage(self):
        specialty = self.specialty_var.get().strip().lower()
        settings = get_specialty_settings(specialty)

        if obtener(specialty).porcentaje_doble:
            consulta_pct = settings.get("consulta_pct", 0.90)
            proced_pct = settings.get("procedimiento_pct", 0.36)

            self.base_consulta_pct_var.set(str(int(round(consulta_pct * 100))))
            self.update_consulta_pct_var.set(str(int(round(consulta_pct * 100))))
            self.base_proced_pct_var.set(str(int(round(proced_pct * 100))))
            self.update_proced_pct_var.set(str(int(round(proced_pct * 100))))
        else:
            payment_pct = settings.get("payment_pct", 0.70)
            pct_display = str(int(round(payment_pct * 100)))
            self.base_pct_var.set(pct_display)
            self.update_pct_var.set(pct_display)

    def _get_required_sheets_for_specialty(self, specialty: str):
        specialty = (specialty or "").strip().lower()

        try:
            return list(obtener(specialty).hojas_requeridas)
        except ValueError:
            return []

    def on_specialty_change(self, event=None):
        self._refresh_metrics()
        self._load_specialty_percentage()
        self._toggle_percentage_mode()

        if self.input_var.get().strip() and self.output_auto:
            self.output_var.set(self._suggest_output_path(self.input_var.get().strip()))
            self.log("Nombre de salida actualizado automáticamente por cambio de especialidad.")

        if self.input_var.get().strip():
            self.verificar_automaticamente()

    def on_output_change(self, *args):
        current = self.output_var.get().strip()
        if not current:
            self.output_auto = True

    def _refresh_metrics(self):
        self.metric_specialty.config(text=self.specialty_var.get().strip().upper())
        if self.is_processing:
            self.metric_estado.config(text="PROCESANDO")
        else:
            self.metric_estado.config(text="LISTO")

    def _get_percent_value(self, raw_value, field_name):
        raw = raw_value.strip().replace("%", "").replace(",", ".")
        if not raw:
            raise ValueError(f"Debes ingresar {field_name}.")

        value = float(raw)
        if value <= 0 or value > 100:
            raise ValueError(f"{field_name} debe estar entre 1 y 100.")

        return value / 100.0

    def _build_payment_payload(self):
        specialty = self.specialty_var.get().strip().lower()

        if obtener(specialty).porcentaje_doble:
            consulta_pct = self._get_percent_value(
                self.update_consulta_pct_var.get(),
                "el porcentaje de consultas/cuidados",
            )
            procedimiento_pct = self._get_percent_value(
                self.update_proced_pct_var.get(),
                "el porcentaje de procedimientos",
            )

            return {
                "mode": "cardio",
                "payment_cfg": {
                    "consulta_pct": consulta_pct,
                    "procedimiento_pct": procedimiento_pct,
                }
            }

        payment_pct = self._get_percent_value(
            self.update_pct_var.get(),
            "el porcentaje a actualizar",
        )
        return {
            "mode": "simple",
            "payment_pct": payment_pct,
        }

    def log(self, message):
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.log_text.insert("end", f"[{timestamp}] {message}\n")
        self.log_text.see("end")
        self.root.update_idletasks()

    def set_status(self, message, percent=None):
        self.status_var.set(message)
        if percent is not None:
            self.progress_var.set(percent)
        self.root.update_idletasks()

    def select_input(self):
        path = filedialog.askopenfilename(
            title="Seleccionar archivo Excel de entrada",
            filetypes=[("Archivos Excel", "*.xlsx *.xlsm *.xltx *.xltm")],
        )
        if path:
            self.input_var.set(path)
            self.log(f"Archivo de entrada seleccionado: {path}")

            if self.output_auto or not self.output_var.get().strip():
                self.output_var.set(self._suggest_output_path(path))
                self.output_auto = True
                self.log("Se generó automáticamente la ruta de salida sugerida.")

            self.verificar_automaticamente()

    def verificar_automaticamente(self):
        """Revisa el archivo en segundo plano y muestra el resultado debajo de los campos de archivo."""
        ruta = self.input_var.get().strip()
        especialidad = self.specialty_var.get().strip().lower()
        if not ruta:
            self._verificacion_actual = None
            self.banner.mostrar("info", "Seleccione un archivo para verificarlo automáticamente.")
            return

        clave = (ruta, especialidad)
        self._verificacion_actual = clave
        self._verificando = True
        self.banner.mostrar("info", "Verificando el archivo...")

        def trabajo():
            try:
                self._cola_verificacion.put((clave, verificar_archivo(ruta, especialidad)))
            except Exception as e:
                self._cola_verificacion.put((clave, e))

        threading.Thread(target=trabajo, daemon=True).start()
        self.root.after(150, self._sondear_verificacion)

    def _sondear_verificacion(self):
        try:
            while True:
                clave, resultado = self._cola_verificacion.get_nowait()
                if clave != self._verificacion_actual:
                    continue  # el usuario cambió de archivo o de especialidad
                self._verificando = False
                if isinstance(resultado, Exception):
                    self.banner.mostrar("error", "No se pudo verificar el archivo.", str(resultado))
                else:
                    self.banner.mostrar(resultado.estado, resultado.titulo, resultado.cuerpo())
                    self.log("Verificación automática: " + resultado.titulo)
                    for linea in resultado.cuerpo().splitlines():
                        self.log("  " + linea.strip())
                return
        except queue.Empty:
            pass
        if self._verificacion_actual is not None and getattr(self, "_verificando", False):
            self.root.after(150, self._sondear_verificacion)

    def select_output(self):
        path = filedialog.asksaveasfilename(
            title="Definir archivo de salida",
            defaultextension=".xlsx",
            filetypes=[("Archivos Excel", "*.xlsx")],
        )
        if path:
            self.output_var.set(path)
            self.output_auto = False
            self.log(f"Archivo de salida definido manualmente: {path}")

    def _suggest_output_path(self, input_path):
        folder = os.path.dirname(input_path)
        specialty = self.specialty_var.get().strip().upper()
        base_name = os.path.basename(input_path)
        name_without_ext, _ = os.path.splitext(base_name)
        filename = f"PEDIR FAC_{specialty}_{name_without_ext}.xlsx"
        return os.path.join(folder, filename)

    def ver_observaciones(self):
        if self.last_result and self.last_result.observaciones:
            DialogoObservaciones(self.parent, self.last_result.observaciones)

    def _mostrar_resultado(self, result):
        """Deja a la vista lo que la contadora debe revisar antes de entregar."""
        obs = result.observaciones
        self.btn_observaciones.configure(state="normal" if obs else "disabled")
        if obs:
            self.banner.mostrar("aviso", f"Liquidación lista, con filas para revisar ({len(obs)})",
                                f"{resumen_observaciones(obs)}. Pulse «Ver observaciones» para ver cuáles son.")
        else:
            self.banner.mostrar("ok", "Liquidación lista, sin observaciones pendientes.")

    def clear_fields(self):
        self.input_var.set("")
        self.output_var.set("")
        self.specialty_var.set("ortopedia")
        self.progress_var.set(0)
        self.status_var.set("Listo para procesar.")
        self.output_auto = True
        self.last_result = None
        self.btn_observaciones.configure(state="disabled")
        self.metric_pre.config(text="0")
        self.metric_pedir.config(text="0")
        self.metric_estado.config(text="LISTO")
        self.metric_specialty.config(text="ORTOPEDIA")
        self._load_specialty_percentage()
        self._toggle_percentage_mode()
        self.verificar_automaticamente()
        self.log("El formulario fue restablecido correctamente.")

    def open_output_folder(self):
        output_path = self.last_result.output_path if self.last_result and getattr(self.last_result, "output_path", None) else self.output_var.get().strip()

        if not output_path:
            messagebox.showwarning(
                "Ubicación no disponible",
                "Todavía no se ha definido una ruta de salida válida.\n\nSeleccione un archivo de salida o procese un archivo primero."
            )
            return

        output_path = os.path.normpath(output_path)
        folder = os.path.dirname(output_path)

        if not folder or not os.path.exists(folder):
            messagebox.showwarning(
                "Ubicación no encontrada",
                "La carpeta asociada al archivo de salida no existe o no está disponible en este momento."
            )
            return

        try:
            if os.path.exists(output_path):
                self.log(f"Abriendo explorador y seleccionando archivo: {output_path}")
                subprocess.Popen(["explorer", "/select,", output_path])
            else:
                os.startfile(folder)
                messagebox.showinfo(
                    "Archivo aún no generado",
                    "Se abrió la carpeta de salida, pero el archivo final todavía no existe.\n\nProcese el archivo para generar el resultado."
                )
        except Exception as e:
            messagebox.showerror(
                "No fue posible abrir la ubicación",
                f"Ocurrió un inconveniente al intentar abrir la carpeta o seleccionar el archivo.\n\nDetalle técnico:\n{e}"
            )

    def open_last_generated(self):
        if not self.last_result or not getattr(self.last_result, "output_path", None):
            messagebox.showinfo(
                "Archivo no disponible",
                "Todavía no existe un archivo generado en esta sesión.\n\nProcese un archivo y luego utilice esta opción para abrir el resultado directamente."
            )
            return

        output_path = os.path.normpath(self.last_result.output_path)

        if not os.path.exists(output_path):
            messagebox.showwarning(
                "Archivo no encontrado",
                "El último archivo registrado no se encuentra disponible en la ubicación esperada."
            )
            return

        try:
            os.startfile(output_path)
            self.log(f"Se abrió el último archivo generado: {output_path}")
        except Exception as e:
            messagebox.showerror(
                "No fue posible abrir el archivo",
                f"Ocurrió un inconveniente al intentar abrir el último archivo generado.\n\nDetalle técnico:\n{e}"
            )

    def update_progress(self, msg, frac):
        percent = int(max(0.0, min(1.0, frac)) * 100)
        self.set_status(f"{msg} ({percent}%)", percent)
        self.log(msg)
        self.metric_estado.config(text="PROCESANDO")

    def set_processing_state(self, processing: bool):
        self.is_processing = processing
        state = "disabled" if processing else "normal"

        self.combo_specialty.configure(state="disabled" if processing else "normal")
        self.entry_input.configure(state=state)
        self.entry_output.configure(state=state)

        self.entry_update_pct.configure(state=state)
        self.entry_base_pct.configure(state="readonly")

        self.entry_update_consulta_pct.configure(state=state)
        self.entry_base_consulta_pct.configure(state="readonly")
        self.entry_update_proced_pct.configure(state=state)
        self.entry_base_proced_pct.configure(state="readonly")

        for btn in (
            self.btn_input,
            self.btn_output,
            self.btn_process,
            self.btn_clear,
            self.btn_open_folder,
            self.btn_open_last,
            self.btn_copy_summary,
        ):
            btn.configure(state=state)

        self.metric_estado.config(text="PROCESANDO" if processing else "LISTO")
        self.root.update_idletasks()

    def _build_summary_text(self):
        if not self.last_result:
            return None

        specialty = self.specialty_var.get().strip().lower()

        if obtener(specialty).porcentaje_doble:
            pct_info = (
                f"Consultas/Cuidados: {self.update_consulta_pct_var.get()}%\n"
                f"Procedimientos: {self.update_proced_pct_var.get()}%"
            )
        else:
            pct_info = f"Porcentaje aplicado: {self.update_pct_var.get()}%"

        return (
            "Resumen del último proceso\n\n"
            f"Archivo generado: {self.last_result.output_path}\n"
            f"Especialidad: {self.specialty_var.get().strip().upper()}\n"
            f"PRE: {self.last_result.pre_rows}\n"
            f"PEDIR FAC: {self.last_result.pedir_rows}\n"
            f"AMARILLO: {self.last_result.amarillo_rows}\n"
            f"ANULADOS: {self.last_result.anulados_rows}\n"
            f"DUPLICADOS: {self.last_result.duplicados_rows}\n"
            f"{pct_info}"
        )

    def copy_summary(self):
        summary = self._build_summary_text()
        if not summary:
            messagebox.showinfo(
                "Resumen no disponible",
                "Todavía no existe un proceso finalizado para copiar."
            )
            return

        self.root.clipboard_clear()
        self.root.clipboard_append(summary)
        self.root.update()

        self.log("El resumen del último proceso fue copiado al portapapeles.")
        messagebox.showinfo(
            "Resumen copiado",
            "El resumen del último proceso fue copiado al portapapeles correctamente.\n\nAhora puede pegarlo en un correo, informe o mensaje interno."
        )

    def process(self):
        input_path = self.input_var.get().strip()
        output_path = self.output_var.get().strip()
        especialidad = self.specialty_var.get().strip().lower()

        if not input_path:
            messagebox.showwarning(
                "Archivo de entrada requerido",
                "Seleccione un archivo Excel de entrada antes de iniciar el procesamiento."
            )
            return

        if not output_path:
            messagebox.showwarning(
                "Archivo de salida requerido",
                "Defina una ruta de salida válida antes de iniciar el procesamiento."
            )
            return

        try:
            payment_data = self._build_payment_payload()
        except Exception as e:
            messagebox.showwarning("Parámetros inválidos", str(e))
            return

        self.log(f"Inicio de procesamiento para especialidad: {especialidad}")

        if payment_data["mode"] == "cardio":
            self.log(
                "Porcentajes aplicados -> "
                f"Consultas/Cuidados: {int(round(payment_data['payment_cfg']['consulta_pct'] * 100))}% | "
                f"Procedimientos: {int(round(payment_data['payment_cfg']['procedimiento_pct'] * 100))}%"
            )
        else:
            self.log(
                f"Porcentaje aplicado al proceso: {int(round(payment_data['payment_pct'] * 100))}%"
            )

        self.progress_var.set(0)
        self.set_status("Iniciando proceso...", 0)
        self.set_processing_state(True)

        process_kwargs = dict(
            input_path=input_path,
            output_path=output_path,
            especialidad=especialidad,
            progress_cb=lambda msg, frac: self._cola_proceso.put(("progreso", (msg, frac))),
        )

        if payment_data["mode"] == "cardio":
            process_kwargs["payment_cfg"] = payment_data["payment_cfg"]
        else:
            process_kwargs["payment_pct"] = payment_data["payment_pct"]

        self._ejecutar_en_hilo(process_kwargs, payment_data, especialidad)

    def _ejecutar_en_hilo(self, process_kwargs, payment_data, especialidad):
        """Procesa en un hilo aparte para que la ventana no se congele."""
        def trabajo():
            try:
                self._cola_proceso.put(("ok", process_excel(**process_kwargs)))
            except Exception as e:  # se informa en la ventana principal
                self._cola_proceso.put(("error", e))

        threading.Thread(target=trabajo, daemon=True).start()
        self._sondear_cola(payment_data, especialidad)

    def _sondear_cola(self, payment_data, especialidad):
        try:
            while True:
                tipo, dato = self._cola_proceso.get_nowait()
                if tipo == "progreso":
                    self.update_progress(*dato)
                elif tipo == "ok":
                    self._finalizar_proceso(dato, payment_data, especialidad)
                    return
                else:
                    self._error_proceso(dato)
                    return
        except queue.Empty:
            pass
        self.root.after(100, lambda: self._sondear_cola(payment_data, especialidad))

    def _registrar_liquidacion(self, result, payment_data, especialidad):
        """Deja constancia de los porcentajes usados. Si falla, no afecta la liquidación."""
        try:
            porcentajes = (
                dict(payment_data["payment_cfg"])
                if payment_data["mode"] == "cardio"
                else {"payment_pct": payment_data["payment_pct"]}
            )
            registrar_liquidacion(
                especialidad,
                porcentajes,
                archivo_entrada=self.input_var.get().strip(),
                archivo_salida=result.output_path,
                pre=result.pre_rows,
                pedir=result.pedir_rows,
                amarillo=result.amarillo_rows,
                anulados=result.anulados_rows,
                duplicados=result.duplicados_rows,
                total_app=result.total_pedir,
            )
        except Exception as e:
            self.log(f"No se pudo guardar el registro de la liquidación: {e}")

    def _error_proceso(self, e):
        self.metric_estado.config(text="ERROR")
        if isinstance(e, HosvireportIncompletoError):
            self.status_var.set("Liquidación bloqueada: HOSVIREPORT incompleta.")
            self.log("LIQUIDACIÓN BLOQUEADA: faltan procedimientos en HOSVIREPORT. No se generó archivo.")
            for f in e.faltantes:
                self.log(f"  Falta en HOSVIREPORT -> {f}")
            self.set_processing_state(False)
            self.metric_estado.config(text="BLOQUEADO")
            messagebox.showerror("Liquidación bloqueada", str(e))
            return
        self.status_var.set("Ocurrió un error durante el proceso.")
        self.log(f"ERROR: {str(e)}")
        self.set_processing_state(False)
        messagebox.showerror(
            "Procesamiento interrumpido",
            f"Ocurrió un inconveniente durante la ejecución del módulo.\n\nDetalle técnico:\n{e}"
        )

    def _texto_avisos(self, avisos):
        if not avisos:
            return ""
        return "Avisos (no impiden la liquidación):\n" + "\n".join(f"- {a}" for a in avisos)

    def _finalizar_proceso(self, result, payment_data, especialidad):
        try:
            self.last_result = result
            self._mostrar_resultado(result)
            self._registrar_liquidacion(result, payment_data, especialidad)
            current_settings = get_specialty_settings(especialidad)

            if payment_data["mode"] == "cardio":
                current_consulta = current_settings.get("consulta_pct", 0.90)
                current_proced = current_settings.get("procedimiento_pct", 0.36)

                new_consulta = payment_data["payment_cfg"]["consulta_pct"]
                new_proced = payment_data["payment_cfg"]["procedimiento_pct"]

                changed = (
                    abs(new_consulta - current_consulta) > 1e-9
                    or abs(new_proced - current_proced) > 1e-9
                )

                if changed:
                    keep_as_base = messagebox.askyesno(
                        "Actualizar porcentajes base",
                        (
                            "Se detectó una diferencia entre los porcentajes base de cardiología y los utilizados en este proceso.\n\n"
                            f"Valores base actuales:\n"
                            f"- Consultas/Cuidados: {int(round(current_consulta * 100))}%\n"
                            f"- Procedimientos: {int(round(current_proced * 100))}%\n\n"
                            f"Valores usados en este proceso:\n"
                            f"- Consultas/Cuidados: {int(round(new_consulta * 100))}%\n"
                            f"- Procedimientos: {int(round(new_proced * 100))}%\n\n"
                            "¿Desea conservar estos nuevos porcentajes como base para futuros procesos?"
                        ),
                    )

                    if keep_as_base:
                        set_specialty_settings(
                            especialidad,
                            {
                                "consulta_pct": new_consulta,
                                "procedimiento_pct": new_proced,
                            },
                        )
                        self._load_specialty_percentage()
                        self.log(
                            "Se actualizaron los porcentajes base de cardiología a "
                            f"{int(round(new_consulta * 100))}% y {int(round(new_proced * 100))}%."
                        )
                    else:
                        self._load_specialty_percentage()
                        self.log("Los porcentajes nuevos se aplicaron únicamente a este proceso.")

            else:
                current_base = current_settings.get("payment_pct", 0.70)
                new_payment = payment_data["payment_pct"]

                if abs(new_payment - current_base) > 1e-9:
                    keep_as_base = messagebox.askyesno(
                        "Actualizar porcentaje base",
                        (
                            "Se detectó una diferencia entre el porcentaje base actual y el utilizado en este proceso.\n\n"
                            f"Porcentaje base actual para {especialidad.upper()}: {int(round(current_base * 100))}%\n"
                            f"Porcentaje usado en este proceso: {int(round(new_payment * 100))}%\n\n"
                            "¿Desea conservar este nuevo porcentaje como base para futuros procesos?"
                        ),
                    )

                    if keep_as_base:
                        set_specialty_settings(
                            especialidad,
                            {
                                "payment_pct": new_payment,
                            },
                        )
                        self._load_specialty_percentage()
                        self.log(
                            f"Se actualizó el porcentaje base de {especialidad} a {int(round(new_payment * 100))}%."
                        )
                    else:
                        self._load_specialty_percentage()
                        self.log("El cambio de porcentaje se aplicó únicamente a este proceso.")

            self.progress_var.set(100)
            self.status_var.set("Proceso finalizado correctamente.")
            self.log("Proceso finalizado con éxito.")
            self.log(f"Archivo generado: {result.output_path}")
            self.log(
                f"Resumen -> PRE: {result.pre_rows} | PEDIR FAC: {result.pedir_rows} | "
                f"AMARILLO: {result.amarillo_rows} | ANULADOS: {result.anulados_rows} | "
                f"DUPLICADOS: {result.duplicados_rows}"
            )
            for aviso in result.avisos:
                self.log(f"AVISO: {aviso}")

            self.metric_pre.config(text=str(result.pre_rows))
            self.metric_pedir.config(text=str(result.pedir_rows))
            self.metric_estado.config(text="FINALIZADO")

            if payment_data["mode"] == "cardio":
                pct_info = (
                    f"Consultas/Cuidados: {int(round(payment_data['payment_cfg']['consulta_pct'] * 100))}%\n"
                    f"Procedimientos: {int(round(payment_data['payment_cfg']['procedimiento_pct'] * 100))}%"
                )
            else:
                pct_info = f"Porcentaje aplicado: {int(round(payment_data['payment_pct'] * 100))}%"

            messagebox.showinfo(
                "Procesamiento completado",
                (
                    "El procesamiento finalizó correctamente.\n\n"
                    "Resultado general del proceso:\n"
                    f"- Archivo generado: {result.output_path}\n"
                    f"- Registros en PRE: {result.pre_rows}\n"
                    f"- Registros en PEDIR FAC: {result.pedir_rows}\n"
                    f"- Registros en AMARILLO: {result.amarillo_rows}\n"
                    f"- Registros en ANULADOS: {result.anulados_rows}\n"
                    f"- Registros en DUPLICADOS: {result.duplicados_rows}\n"
                    f"- Parámetros usados:\n{pct_info}\n\n"
                    + (self._texto_avisos(result.avisos) + "\n\n" if result.avisos else "")
                    +
                    "Puede revisar el resultado desde “Abrir ubicación del archivo” o desde “Abrir último generado”."
                ),
            )

        except Exception as e:
            self._error_proceso(e)

        finally:
            self.set_processing_state(False)


def run_app():
    from honorarios_app.ui.shell import AppShell, crear_raiz
    from honorarios_app.ui.temas import cargar_modo

    modo = cargar_modo()
    root = crear_raiz(modo)
    AppShell(root, modo)
    root.mainloop()
