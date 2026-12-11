"""Ventana de FactBot (Tkinter). La lógica de presentación vive en funciones puras (status_info, cells, summary)."""
import os
import re
import queue
import threading
import tkinter as tk
from decimal import Decimal
from pathlib import Path
from tkinter import messagebox, ttk

from factbot import settings as st
from factbot import theme
from factbot.models import Invoice, Status
from factbot.money import fmt_es, parse_money
from factbot.parser import parse_messages
from factbot.validation import expected_total, validate

PLACEHOLDER = "Pegue aquí los mensajes. Cada factura debe incluir la línea “A nombre de:”."


# ---------- lógica de presentación (probada en tests/test_ui_state.py) ----------
def status_info(inv: Invoice) -> tuple[str, str]:
    """Texto del estado y su tono (ok, warn, bad, busy, done)."""
    if inv.status == Status.VERIFICAR:
        return "Verificar en el SRI antes de volver a emitir", "bad"
    if inv.status == Status.ERROR:
        return (f"Error: {inv.error}" if inv.error else "Error"), "bad"
    if inv.status == Status.EMITIENDO:
        return "Emitiendo…", "busy"
    if inv.status == Status.EMITIDA:
        return (f"Emitida · {inv.numero}" if inv.numero else "Emitida"), "done"
    if inv.issues:
        text = "; ".join(i[:1].upper() + i[1:] for i in inv.issues)
        return text, "warn"
    return "Lista", "ok"


def cells(inv: Invoice) -> tuple[str, str, str, str, str, str]:
    """Columnas de la tabla: cliente, RUC, subtotal, total, descripción, estado."""
    return (inv.razon_social or "—", inv.ruc or "—", fmt_es(inv.subtotal),
            fmt_es(inv.total) if inv.total is not None else "—", inv.descripcion or "—",
            status_info(inv)[0])


def _ready(inv: Invoice) -> bool:
    return inv.status == Status.PENDIENTE and not inv.issues


def _total_of(inv: Invoice, iva_percent: int) -> Decimal:
    return inv.total if inv.total is not None else expected_total(inv.subtotal, iva_percent)


def _plural(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


def summary(invs: list[Invoice], iva_percent: int) -> str:
    if not invs:
        return "Sin facturas"
    ready = [i for i in invs if _ready(i)]
    todo = [i for i in invs if i.status == Status.PENDIENTE and i.issues]
    done = [i for i in invs if i.status == Status.EMITIDA]
    review = [i for i in invs if i.status in (Status.ERROR, Status.VERIFICAR)]
    parts = []
    if ready:
        parts.append(_plural(len(ready), "lista", "listas"))
    if todo:
        parts.append(f"{len(todo)} por completar")
    if review:
        parts.append(f"{len(review)} por revisar")
    if done:
        parts.append(_plural(len(done), "emitida", "emitidas"))
    text = " · ".join(parts)
    if ready:
        text += f"  —  Total a emitir {fmt_es(sum((_total_of(i, iva_percent) for i in ready), Decimal('0')))}"
    return text


EDIT_FIELDS = [("razon_social", "Razón social"), ("ruc", "RUC o cédula"), ("correo", "Correo del cliente"),
               ("telefono", "Teléfono"), ("direccion", "Dirección"), ("subtotal", "Subtotal (sin IVA)"),
               ("descripcion", "Descripción (ej. Dpto 201)")]


class App(tk.Tk):
    def __init__(self, data_dir: Path):
        theme.enable_dpi_awareness()
        super().__init__()
        from factbot.store import Store

        self.title("FactBot")
        self.geometry("1100x720")
        self.minsize(900, 600)
        theme.apply(self)
        self.data_dir = Path(data_dir)
        self.settings_path = self.data_dir / "settings.json"
        self.settings = st.load(self.settings_path)
        self.store = Store(self.data_dir / "factbot.db")
        for inv in self.store.list_invoices(Status.PENDIENTE):  # RUC de emisor mal escrito en versiones anteriores
            if inv.emisor_ruc and not re.fullmatch(r"\d{13}", inv.emisor_ruc):
                inv.emisor_ruc = ""
                self.store.update(inv)
        self.events: queue.Queue = queue.Queue()
        self.stop_flag = threading.Event()
        self.worker: threading.Thread | None = None
        self.run_total = self.run_done = 0
        self.run_dry = False
        self._build()
        self.refresh()
        self.after(300, self._poll)

    # ---------- construcción ----------
    def _build(self) -> None:
        root = ttk.Frame(self, padding=(24, 20, 24, 16))
        root.pack(fill="both", expand=True)
        root.columnconfigure(0, weight=1)
        root.rowconfigure(3, weight=1)

        head = ttk.Frame(root)
        head.grid(row=0, column=0, sticky="ew")
        head.columnconfigure(0, weight=1)
        ttk.Label(head, text="FactBot", style="H1.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(head, text="Emisión de facturas electrónicas en el portal del SRI", style="Muted.TLabel").grid(
            row=1, column=0, sticky="w")
        ttk.Button(head, text="Ajustes", style="Ghost.TButton", command=self.open_settings).grid(
            row=0, column=1, rowspan=2, sticky="e")

        # Entrada de mensajes
        inp = ttk.Frame(root)
        inp.grid(row=1, column=0, sticky="ew", pady=(20, 0))
        inp.columnconfigure(0, weight=1)
        ttk.Label(inp, text="Mensajes recibidos", style="H2.TLabel").grid(row=0, column=0, sticky="w")
        self.txt = tk.Text(inp, height=6, wrap="word", relief="flat", bg=theme.SURFACE, fg=theme.TEXT,
                           insertbackground=theme.ACCENT, selectbackground=theme.ACCENT_SOFT,
                           selectforeground=theme.TEXT, padx=12, pady=10, font=(theme.FAMILY, 11),
                           highlightthickness=1, highlightbackground=theme.BORDER, highlightcolor=theme.ACCENT,
                           undo=True)
        self.txt.grid(row=1, column=0, sticky="ew", pady=(8, 0))
        self._ph_on = False
        self._show_placeholder()
        self.txt.bind("<FocusIn>", lambda e: self._hide_placeholder())
        self.txt.bind("<FocusOut>", lambda e: self._show_placeholder())
        self.txt.bind("<Control-Return>", lambda e: (self.read_messages(), "break")[1])
        self.btn_read = ttk.Button(inp, text="Leer mensajes", style="Primary.TButton", command=self.read_messages)
        self.btn_read.grid(row=2, column=0, sticky="e", pady=(10, 0))

        # Tabla de facturas
        bar = ttk.Frame(root)
        bar.grid(row=2, column=0, sticky="ew", pady=(20, 8))
        bar.columnconfigure(0, weight=1)
        ttk.Label(bar, text="Facturas", style="H2.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(bar, text="Doble clic: editar factura pendiente o abrir PDF de factura emitida", style="Muted.TLabel").grid(
            row=0, column=1, sticky="e", padx=(0, 12))
        self.btn_clear = ttk.Button(bar, text="Quitar emitidas", style="Ghost.TButton", command=self.clear_done)
        self.btn_clear.grid(row=0, column=2, sticky="e")

        box = tk.Frame(root, bg=theme.SURFACE, highlightthickness=1, highlightbackground=theme.BORDER)
        box.grid(row=3, column=0, sticky="nsew")
        box.columnconfigure(0, weight=1)
        box.rowconfigure(0, weight=1)
        cols = (("lead", "", 12, "w"), ("cliente", "Cliente", 230, "w"), ("ruc", "RUC cliente", 115, "w"), ("subtotal", "Subtotal", 95, "e"),
                ("total", "Total", 95, "e"), ("gap", "", 18, "w"), ("desc", "Descripción", 140, "w"),
                ("emisor", "Emisor", 115, "w"), ("estado", "Estado", 300, "w"))
        self.tree = ttk.Treeview(box, columns=[c[0] for c in cols], show="headings", selectmode="browse")
        for key, title, width, anchor in cols:
            self.tree.heading(key, text=title, anchor=anchor)
            self.tree.column(key, width=width, anchor=anchor, stretch=key in ("cliente", "estado"))
        sb = ttk.Scrollbar(box, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        sb.grid(row=0, column=1, sticky="ns")
        for tone, color in theme.TONE_FG.items():
            self.tree.tag_configure(tone, foreground=color)
        self.tree.tag_configure("stripe", background="#F8F9FB")
        self.tree.bind("<Double-1>", lambda e: self.edit_selected())
        self.tree.bind("<Return>", lambda e: self.edit_selected())

        self.empty = ttk.Frame(box, style="Panel.TFrame")
        ttk.Label(self.empty, text="Sin facturas", style="EmptyTitle.TLabel").pack()
        ttk.Label(self.empty, text="Pegue los mensajes en el cuadro superior y presione “Leer mensajes”.", style="Empty.TLabel").pack(
            pady=(4, 0))

        # Barra de acción
        foot = ttk.Frame(root)
        foot.grid(row=4, column=0, sticky="ew", pady=(16, 0))
        foot.columnconfigure(0, weight=1)
        self.summary_var = tk.StringVar()
        ttk.Label(foot, textvariable=self.summary_var, font=(theme.FAMILY, 10, "bold")).grid(
            row=0, column=0, sticky="w")
        btns = ttk.Frame(foot)
        btns.grid(row=0, column=1, sticky="e")
        self.btn_stop = ttk.Button(btns, text="Detener", style="Secondary.TButton", command=self._stop)
        self.btn_dry = ttk.Button(btns, text="Probar sin firmar", style="Secondary.TButton",
                                  command=lambda: self.start(dry=True))
        self.btn_dry.grid(row=0, column=1, padx=(0, 10))
        self.btn_go = ttk.Button(btns, text="Emitir", style="Primary.TButton", command=lambda: self.start(dry=False))
        self.btn_go.grid(row=0, column=2)

        self.prog_row = ttk.Frame(root)
        self.prog_row.grid(row=5, column=0, sticky="ew", pady=(12, 0))
        self.prog_row.columnconfigure(0, weight=1)
        self.prog = ttk.Progressbar(self.prog_row, mode="determinate")
        self.prog.grid(row=0, column=0, sticky="ew")
        self.prog_lbl = tk.StringVar()
        ttk.Label(self.prog_row, textvariable=self.prog_lbl, style="Muted.TLabel").grid(
            row=1, column=0, sticky="w", pady=(4, 0))
        self.prog_row.grid_remove()

    # ---------- marcador de posición del cuadro de texto ----------
    def _show_placeholder(self) -> None:
        if not self._ph_on and not self.txt.get("1.0", "end").strip():
            self._ph_on = True
            self.txt.insert("1.0", PLACEHOLDER)
            self.txt.configure(fg=theme.MUTED)

    def _hide_placeholder(self) -> None:
        if self._ph_on:
            self._ph_on = False
            self.txt.delete("1.0", "end")
            self.txt.configure(fg=theme.TEXT)

    def _text_value(self) -> str:
        return "" if self._ph_on else self.txt.get("1.0", "end")

    # ---------- lista ----------
    def refresh(self) -> None:
        invs = self.store.list_invoices()
        sel = self.tree.selection()
        self.tree.delete(*self.tree.get_children())
        for n, inv in enumerate(invs):
            tags = [status_info(inv)[1]] + (["stripe"] if n % 2 else [])
            c = cells(inv)
            self.tree.insert("", "end", iid=str(inv.id), values=("",) + c[:4] + ("",) + c[4:5] + (inv.emisor_ruc or self.settings.ruc,) + c[5:], tags=tags)
        if sel and self.tree.exists(sel[0]):
            self.tree.selection_set(sel[0])
        if invs:
            self.empty.place_forget()
        else:
            self.empty.place(relx=0.5, rely=0.5, anchor="center")
        self.summary_var.set(summary(invs, self.settings.iva_percent))
        ready = [i for i in invs if _ready(i)]
        running = bool(self.worker and self.worker.is_alive())
        self.btn_go.configure(text="Emitir" if not ready else f"Emitir {_plural(len(ready), 'factura', 'facturas')}")
        can_run = bool(ready) and not running
        for b in (self.btn_go, self.btn_dry):
            b.state(["!disabled"] if can_run else ["disabled"])
        self.btn_read.state(["disabled"] if running else ["!disabled"])

    def read_messages(self) -> None:
        invs = parse_messages(self._text_value())
        if not invs:
            messagebox.showinfo("FactBot", "No se encontraron facturas en el texto.\n"
                                           "Cada factura debe incluir la línea “A nombre de:”.")
            return
        for inv in invs:
            cli = self.store.find_client(inv.ruc)
            if cli:  # completa lo que falte con el cliente ya conocido
                inv.correo = inv.correo or cli["correo"]
                inv.telefono = inv.telefono or cli["telefono"]
                inv.direccion = inv.direccion or cli["direccion"]
            inv.issues = validate(inv, self.settings.iva_percent)
        self.store.add_invoices(invs)
        self._ph_on = False
        self.txt.delete("1.0", "end")
        self.focus_set()
        self._show_placeholder()
        self.refresh()

    def selected(self) -> Invoice | None:
        sel = self.tree.selection()
        if not sel:
            return None
        return next((i for i in self.store.list_invoices() if str(i.id) == sel[0]), None)

    # ---------- diálogos ----------
    def _dialog(self, title: str, width: int) -> tk.Toplevel:
        win = tk.Toplevel(self, bg=theme.BG)
        win.title(title)
        win.transient(self)
        win.resizable(False, False)
        self.update_idletasks()
        x = self.winfo_rootx() + (self.winfo_width() - width) // 2
        win.geometry(f"+{max(x, 0)}+{self.winfo_rooty() + 70}")
        win.minsize(width, 0)
        win.bind("<Escape>", lambda e: win.destroy())
        return win

    def _field(self, parent: ttk.Frame, row: int, label: str, var: tk.StringVar, show: str = "",
               choices: tuple[str, ...] | None = None) -> ttk.Entry:
        ttk.Label(parent, text=label, style="Field.TLabel").grid(
            row=row * 2, column=0, sticky="w", pady=(12 if row else 0, 3))
        if choices:
            e = ttk.Combobox(parent, textvariable=var, values=choices, state="readonly")
            e.grid(row=row * 2 + 1, column=0, sticky="ew")
            return e
        e = ttk.Entry(parent, textvariable=var, show=show)
        e.grid(row=row * 2 + 1, column=0, sticky="ew")
        return e

    def edit_selected(self) -> None:
        inv = self.selected()
        if inv is None or inv.status == Status.EMITIENDO:
            return
        if inv.status == Status.EMITIDA:  # ya emitida: abrir el PDF para imprimirlo
            if inv.pdf_path and Path(inv.pdf_path).exists():
                os.startfile(inv.pdf_path)
            else:
                messagebox.showinfo("FactBot", "No se encontró el PDF de esta factura. Puede descargarlo en el portal del SRI con “Ver RIDE”.")
            return
        win = self._dialog("Corregir factura", 600)
        body = ttk.Frame(win, padding=24)
        body.pack(fill="both", expand=True)
        body.columnconfigure(0, weight=1)
        ttk.Label(body, text="Corregir factura", style="H2.TLabel").grid(row=0, column=0, sticky="w")
        problems = list(inv.issues) + ([inv.error] if inv.error else [])
        r = 1
        if problems:
            tone = "Bad.TLabel" if inv.status in (Status.ERROR, Status.VERIFICAR) else "Warn.TLabel"
            ttk.Label(body, text="; ".join(p[:1].upper() + p[1:] for p in problems), style=tone, wraplength=550,
                      justify="left").grid(row=r, column=0, sticky="ew", pady=(10, 0))
            r += 1
        form = ttk.Frame(body)
        form.grid(row=r, column=0, sticky="ew", pady=(16, 0))
        form.columnconfigure((0, 1), weight=1, uniform="e")
        vars_: dict[str, tk.StringVar] = {}
        entries: dict[str, ttk.Entry] = {}
        # (campo, fila, columna, ancho en columnas)
        layout = {"razon_social": (0, 0, 2), "ruc": (1, 0, 1), "correo": (1, 1, 1), "telefono": (2, 0, 1),
                  "subtotal": (2, 1, 1), "direccion": (3, 0, 2), "descripcion": (4, 0, 2)}
        for key, label in EDIT_FIELDS:
            row, col, span = layout[key]
            cell = ttk.Frame(form)
            cell.grid(row=row, column=col, columnspan=span, sticky="ew", padx=(0, 12) if (col == 0 and span == 1) else 0,
                      pady=(0 if row == 0 else 12, 0))
            cell.columnconfigure(0, weight=1)
            vars_[key] = tk.StringVar(value=str(getattr(inv, key)))
            entries[key] = self._field(cell, 0, label, vars_[key])
        first = next((entries[k] for k, _l in EDIT_FIELDS if not vars_[k].get().strip()), entries["razon_social"])
        first.focus_set()

        def save(_=None) -> None:
            try:
                inv.subtotal = parse_money(vars_["subtotal"].get())
            except ValueError:
                messagebox.showerror("FactBot", "El subtotal no es un monto válido. Ejemplo: 976,07", parent=win)
                return
            for key, _l in EDIT_FIELDS:
                if key != "subtotal":
                    setattr(inv, key, vars_[key].get().strip())
            inv.total = None  # se recalcula con el IVA de Ajustes
            inv.issues = validate(inv, self.settings.iva_percent)
            if inv.status in (Status.ERROR, Status.VERIFICAR):
                inv.status, inv.error = Status.PENDIENTE, ""
            self.store.update(inv)
            win.destroy()
            self.refresh()

        win.bind("<Return>", save)
        actions = ttk.Frame(body)
        actions.grid(row=r + 1, column=0, sticky="e", pady=(20, 0))
        ttk.Button(actions, text="Cancelar", style="Ghost.TButton", command=win.destroy).grid(
            row=0, column=0, padx=(0, 8))
        ttk.Button(actions, text="Guardar", style="Primary.TButton", command=save).grid(row=0, column=1)
        win.grab_set()

    def clear_done(self) -> None:
        self.store.db.execute("DELETE FROM invoices WHERE status=?", (Status.EMITIDA.value,))
        self.store.db.commit()
        self.refresh()

    def open_settings(self) -> None:
        s = self.settings
        win = self._dialog("Ajustes", 700)
        body = ttk.Frame(win, padding=24)
        body.pack(fill="both", expand=True)
        body.columnconfigure(0, weight=1)
        vars_: dict[str, tk.StringVar] = {}

        def section(row: int, title: str, hint: str) -> int:
            ttk.Label(body, text=title, style="H2.TLabel").grid(
                row=row, column=0, sticky="w", pady=(0 if row == 0 else 20, 0))
            ttk.Label(body, text=hint, style="Muted.TLabel", wraplength=650, justify="left").grid(
                row=row + 1, column=0, sticky="w", pady=(2, 10))
            return row + 2

        def grid_of(row: int, items: list[tuple]) -> int:
            """Cuadrícula de 3 columnas con campos (variable, etiqueta, 'show', ancho en columnas)."""
            frame = ttk.Frame(body)
            frame.grid(row=row, column=0, sticky="ew")
            frame.columnconfigure((0, 1, 2), weight=1, uniform="c")
            pos = 0
            for var, label, show, span, *extra in items:
                r_, c_ = divmod(pos, 3)
                cell = ttk.Frame(frame)
                cell.grid(row=r_, column=c_, columnspan=span, sticky="ew",
                          padx=(0, 12) if c_ + span < 3 else 0, pady=(0, 10))
                cell.columnconfigure(0, weight=1)
                self._field(cell, 0, label, var, show, extra[0] if extra else None)
                pos += span
            return row + 1

        def setting_var(key: str) -> tk.StringVar:
            vars_[key] = tk.StringVar(value=str(getattr(s, key)))
            return vars_[key]

        ruc_antes = s.ruc
        pw, fw = tk.StringVar(), tk.StringVar()
        r = section(0, "Emisor y claves", "Las claves se guardan en el Administrador de credenciales de Windows de este "
                                          "equipo. Deje los campos vacíos para conservar las claves actuales.")
        r = grid_of(r, [(setting_var("ruc"), "RUC del emisor", "", 1), (pw, "Clave del portal del SRI", "•", 1),
                        (fw, "Clave de la firma electrónica", "•", 1)])
        r = section(r, "Valores fijos", "Se aplican a todas las facturas.")
        r = grid_of(r, [(setting_var("establecimiento"), "Establecimiento", "", 1),
                        (setting_var("punto_emision"), "Punto de emisión", "", 1),
                        (setting_var("iva_percent"), "IVA (%)", "", 1),
                        (setting_var("plazo_dias"), "Plazo (días)", "", 1),
                        (setting_var("pago_sobre"), "El pago se registra sobre el", "", 1, ("subtotal", "total")),
                        (setting_var("campo_adicional_nombre"), "Nombre del campo adicional", "", 1),
                        (setting_var("producto"), "Producto", "", 3),
                        (setting_var("forma_pago"), "Forma de pago", "", 3)])

        def save(_=None) -> None:
            try:
                for key, v in vars_.items():
                    val = v.get().strip()
                    setattr(s, key, int(val) if key in ("iva_percent", "plazo_dias") else val)
            except ValueError:
                messagebox.showerror("FactBot", "El IVA y el plazo deben ser números.", parent=win)
                return
            if not re.fullmatch(r"\d{13}", s.ruc):
                messagebox.showerror("FactBot", "El RUC del emisor debe tener 13 dígitos (cédula + 001).",
                                     parent=win)
                s.ruc = ruc_antes
                return
            st.save(s, self.settings_path)
            if s.ruc != ruc_antes:  # las facturas pendientes del RUC anterior pasan a seguir al de Ajustes
                for inv in self.store.list_invoices(Status.PENDIENTE):
                    if inv.emisor_ruc == ruc_antes or not re.fullmatch(r"\d{13}", inv.emisor_ruc or "0" * 13):
                        inv.emisor_ruc = ""
                        inv.issues = validate(inv, s.iva_percent)
                        self.store.update(inv)
            if pw.get():
                st.set_password(s.ruc, pw.get())
            if fw.get():
                st.set_firma_password(s.ruc, fw.get())
            win.destroy()
            self.refresh()

        win.bind("<Return>", save)
        actions = ttk.Frame(body)
        actions.grid(row=r, column=0, sticky="e", pady=(20, 0))
        ttk.Button(actions, text="Cancelar", style="Ghost.TButton", command=win.destroy).grid(
            row=0, column=0, padx=(0, 8))
        ttk.Button(actions, text="Guardar", style="Primary.TButton", command=save).grid(row=0, column=1)
        win.grab_set()

    # ---------- ejecución ----------
    def start(self, dry: bool) -> None:
        if self.worker and self.worker.is_alive():
            return
        pending = [i for i in self.store.list_invoices(Status.PENDIENTE) if not i.issues]
        if not pending:
            return
        emisores = sorted({i.emisor_ruc or self.settings.ruc for i in pending})
        for ruc in emisores:
            if not ruc or not st.get_password(ruc):
                messagebox.showwarning("FactBot", f"Falta la clave del portal del SRI para el RUC {ruc or '(sin RUC)'}. "
                                                  "Regístrela en Ajustes.")
                return
            if not dry and not st.get_firma_password(ruc):
                messagebox.showwarning("FactBot", f"Falta la clave de la firma electrónica para el RUC {ruc}.")
                return
        if not dry:
            total = sum((_total_of(i, self.settings.iva_percent) for i in pending), Decimal("0"))
            quien = f" con {_plural(len(emisores), 'emisor', 'emisores')} ({', '.join(emisores)})" if len(emisores) > 1 else ""
            if not messagebox.askyesno(
                    "Emitir facturas",
                    f"Se emitirán y firmarán {_plural(len(pending), 'factura', 'facturas')} en el SRI{quien}.\n\n"
                    f"Total: {fmt_es(total)}\n\nEsta operación no se puede deshacer. ¿Desea continuar?", icon="warning"):
                return
        self.stop_flag.clear()
        self.run_total, self.run_done, self.run_dry = len(pending), 0, dry
        self.prog.configure(maximum=self.run_total, value=0)
        self._progress_text()
        self.prog_row.grid()
        self.btn_stop.grid(row=0, column=0, padx=(0, 10))
        self.worker = threading.Thread(target=self._work, args=(dry,), daemon=True)
        self.worker.start()
        self.refresh()

    def _stop(self) -> None:
        self.stop_flag.set()
        self.prog_lbl.set("Deteniendo después de la factura actual…")

    def _progress_text(self) -> None:
        what = "Probando sin firmar" if self.run_dry else "Emitiendo"
        self.prog_lbl.set(f"{what} {min(self.run_done + 1, self.run_total)} de {self.run_total}. No cierre Chrome hasta que termine.")

    def _work(self, dry: bool) -> None:
        from factbot.portal import PlaywrightPortal
        from factbot.runner import run_batch
        from factbot.store import Store

        store = Store(self.data_dir / "factbot.db")  # conexión propia del hilo
        try:
            pendientes = [i for i in store.list_invoices(Status.PENDIENTE) if not i.issues]
            # Cada emisor (RUC) tiene su propia sesión de Chrome, sus claves y sus valores (p. ej. su producto).
            for ruc in sorted({i.emisor_ruc or self.settings.ruc for i in pendientes}):
                if self.stop_flag.is_set():
                    break
                s_ruc = self.settings.for_ruc(ruc)
                portal = PlaywrightPortal(s_ruc, self.data_dir)
                try:
                    portal.open()
                    portal.login()
                    run_batch(store, portal, s_ruc, dry, lambda i: self.events.put(("p", i.status)),
                              should_stop=self.stop_flag.is_set)
                finally:
                    portal.close()
            self.events.put(("done", None))
        except Exception as e:  # noqa: BLE001
            self.events.put(("done", f"Proceso detenido: {e}"))

    def _finish(self, problem: str | None) -> None:
        if self.worker:
            self.worker.join(timeout=3)  # que refresh() vea el hilo terminado y reactive los botones
        self.prog_row.grid_remove()
        self.btn_stop.grid_remove()
        self.refresh()
        if problem:
            messagebox.showwarning("FactBot", problem)
        elif self.run_dry:
            messagebox.showinfo("FactBot", "Prueba finalizada. No se firmó ni emitió ninguna factura.")

    def _poll(self) -> None:
        try:
            while True:
                kind, val = self.events.get_nowait()
                if kind == "p":
                    if val != Status.EMITIENDO:
                        self.run_done += 1
                        self.prog.configure(value=self.run_done)
                    self._progress_text()
                    self.refresh()
                else:
                    self._finish(val)
        except queue.Empty:
            pass
        self.after(300, self._poll)
