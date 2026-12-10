"""Tema visual de FactBot: paleta, tipografía y estilos ttk. Herramienta de trabajo: sobria, clara, de un solo acento."""
import ctypes
import sys
from tkinter import font as tkfont
from tkinter import ttk

# Neutros con un matiz frío; el azul solo marca acciones y selección.
BG = "#F4F5F7"
SURFACE = "#FFFFFF"
SURFACE2 = "#ECEEF2"
BORDER = "#D5D9E0"
TEXT = "#1B2230"
MUTED = "#5A6475"
ACCENT = "#2347A0"
ACCENT_HOVER = "#1B3A86"
ACCENT_PRESS = "#152E6C"
ACCENT_SOFT = "#DCE4F7"
OK = "#1C7A46"
WARN = "#8F5400"
WARN_BG = "#FFF1D6"
BAD = "#B3261E"
BAD_BG = "#FDE8E6"
DISABLED_BG = "#DDE1E9"
DISABLED_FG = "#6F7889"

FAMILY = "Segoe UI"
TONE_FG = {"ok": TEXT, "warn": WARN, "bad": BAD, "busy": ACCENT, "done": MUTED}


def enable_dpi_awareness() -> None:
    """Sin esto, Windows escala la ventana como imagen y el texto sale borroso."""
    if sys.platform == "win32":
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:  # noqa: BLE001 - Windows antiguo: se sigue sin nitidez extra
            pass


def apply(root) -> None:
    root.configure(bg=BG)
    for name, size in (("TkDefaultFont", 10), ("TkTextFont", 11), ("TkMenuFont", 10), ("TkHeadingFont", 9)):
        tkfont.nametofont(name).configure(family=FAMILY, size=size)

    s = ttk.Style(root)
    s.theme_use("clam")
    s.configure(".", background=BG, foreground=TEXT, font=(FAMILY, 10), bordercolor=BORDER,
                lightcolor=BORDER, darkcolor=BORDER, focuscolor=ACCENT, troughcolor=SURFACE2)

    s.configure("TFrame", background=BG)
    s.configure("Panel.TFrame", background=SURFACE)
    s.configure("TLabel", background=BG, foreground=TEXT)
    s.configure("Muted.TLabel", foreground=MUTED)
    s.configure("H1.TLabel", font=(FAMILY, 18, "bold"))
    s.configure("H2.TLabel", font=(FAMILY, 12, "bold"))
    s.configure("Field.TLabel", font=(FAMILY, 9, "bold"), foreground=MUTED)
    s.configure("Warn.TLabel", background=WARN_BG, foreground=WARN, padding=(12, 8))
    s.configure("Bad.TLabel", background=BAD_BG, foreground=BAD, padding=(12, 8))
    s.configure("Empty.TLabel", background=SURFACE, foreground=MUTED)
    s.configure("EmptyTitle.TLabel", background=SURFACE, foreground=TEXT, font=(FAMILY, 12, "bold"))
    s.configure("TSeparator", background=BORDER)

    base = dict(font=(FAMILY, 10, "bold"), padding=(18, 9), relief="flat", borderwidth=1)
    s.configure("Primary.TButton", background=ACCENT, foreground="#FFFFFF", bordercolor=ACCENT,
                focuscolor="#FFFFFF", **base)
    s.map("Primary.TButton",
          background=[("disabled", DISABLED_BG), ("pressed", ACCENT_PRESS), ("active", ACCENT_HOVER)],
          foreground=[("disabled", DISABLED_FG)], bordercolor=[("disabled", DISABLED_BG)])
    s.configure("Secondary.TButton", background=SURFACE, foreground=ACCENT, bordercolor=ACCENT, **base)
    s.map("Secondary.TButton",
          background=[("disabled", BG), ("pressed", ACCENT_SOFT), ("active", ACCENT_SOFT)],
          foreground=[("disabled", DISABLED_FG)], bordercolor=[("disabled", BORDER)])
    s.configure("Ghost.TButton", background=BG, foreground=MUTED, bordercolor=BG, **base)
    s.map("Ghost.TButton", background=[("pressed", SURFACE2), ("active", SURFACE2)],
          foreground=[("active", TEXT), ("disabled", DISABLED_FG)])

    s.configure("TEntry", fieldbackground=SURFACE, foreground=TEXT, bordercolor=BORDER, padding=7,
                insertcolor=ACCENT, selectbackground=ACCENT_SOFT, selectforeground=TEXT)
    s.map("TEntry", bordercolor=[("focus", ACCENT)], lightcolor=[("focus", ACCENT)], darkcolor=[("focus", ACCENT)])

    s.configure("TCombobox", fieldbackground=SURFACE, background=SURFACE, foreground=TEXT, bordercolor=BORDER,
                arrowcolor=MUTED, padding=7, selectbackground=SURFACE, selectforeground=TEXT)
    s.map("TCombobox", fieldbackground=[("readonly", SURFACE)], background=[("readonly", SURFACE), ("active", SURFACE2)],
          bordercolor=[("focus", ACCENT)], lightcolor=[("focus", ACCENT)], darkcolor=[("focus", ACCENT)],
          foreground=[("readonly", TEXT)])

    s.configure("Treeview", background=SURFACE, fieldbackground=SURFACE, foreground=TEXT, rowheight=38,
                borderwidth=0, font=(FAMILY, 10))
    s.map("Treeview", background=[("selected", ACCENT_SOFT)], foreground=[("selected", TEXT)])
    s.configure("Treeview.Heading", background=SURFACE2, foreground=MUTED, font=(FAMILY, 9, "bold"),
                relief="flat", padding=(5, 8), borderwidth=0)
    s.map("Treeview.Heading", background=[("active", SURFACE2)])
    s.layout("Treeview", [("Treeview.treearea", {"sticky": "nswe"})])

    s.configure("Vertical.TScrollbar", background=BORDER, troughcolor=SURFACE2, bordercolor=SURFACE2,
                arrowcolor=MUTED, relief="flat")
    s.map("Vertical.TScrollbar", background=[("active", MUTED)])
    s.configure("Horizontal.TProgressbar", troughcolor=SURFACE2, background=ACCENT, bordercolor=SURFACE2,
                lightcolor=ACCENT, darkcolor=ACCENT, thickness=6)
