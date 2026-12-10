"""Registra los campos de cada pantalla del Facturador SRI en docs/portal-selectores.md.

Uso:  python scripts/probe_portal.py
1. Se abre Chrome. Inicia sesión y navega a la pantalla que quieras registrar.
2. En esta terminal escribe un nombre para la pantalla (p. ej. "login", "factura nueva",
   "forma de pago") y pulsa Enter: se guardan todos sus campos y botones.
3. Repite por cada pantalla/ventana del flujo. Deja el nombre vacío para terminar.
No guarda claves ni valores escritos, solo la estructura (ids, nombres, textos).
"""
from datetime import datetime
from pathlib import Path

from playwright.sync_api import sync_playwright

OUT = Path(__file__).resolve().parent.parent / "docs" / "portal-selectores.md"
PROFILE = Path(__file__).resolve().parent.parent / "data" / "chrome-profile"

JS = r"""
() => {
  const label = el => {
    if (el.id) { const l = document.querySelector('label[for="' + el.id + '"]'); if (l) return l.innerText.trim(); }
    const p = el.closest('tr,div,td'); return p ? p.innerText.trim().slice(0, 60) : '';
  };
  const vis = el => !!(el.offsetWidth || el.offsetHeight || el.getClientRects().length);
  const rows = [];
  document.querySelectorAll('input,select,textarea,button,a.ui-commandlink,a[onclick]').forEach(el => {
    if (!vis(el)) return;
    rows.push({tag: el.tagName.toLowerCase(), type: el.type || '', id: el.id || '', name: el.name || '',
      placeholder: el.placeholder || '', text: (el.tagName === 'INPUT' && !['button','submit'].includes(el.type) ? '' : (el.innerText || el.value || '')).trim().slice(0, 60),
      label: label(el).replace(/\s+/g, ' ')});
  });
  return rows;
}
"""


def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(str(PROFILE), channel="chrome", headless=False)
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        page.goto("https://facturadorsri.sri.gob.ec/portal-facturadorsri-internet/pages/inicio.html")
        with OUT.open("a", encoding="utf-8") as f:
            f.write(f"\n# Mapeo {datetime.now():%Y-%m-%d %H:%M}\n")
            while True:
                name = input("Nombre de esta pantalla (vacío = terminar): ").strip()
                if not name:
                    break
                page = ctx.pages[-1]  # la pestaña más reciente (el login puede abrir otra)
                rows = None
                for _ in range(5):
                    try:
                        page.wait_for_load_state("networkidle", timeout=8000)
                    except Exception:
                        pass
                    try:
                        rows = page.evaluate(JS)
                        break
                    except Exception as e:  # navegación en curso: esperar y reintentar
                        print(f"  la página cambió, reintentando... ({str(e)[:50]})")
                        page.wait_for_timeout(1500)
                if rows is None:
                    print("  no se pudo leer esta pantalla; inténtalo de nuevo cuando termine de cargar.")
                    continue
                f.write(f"\n## {name}\nURL: {page.url}\n\n| tag | type | id | name | placeholder | texto | etiqueta |\n|---|---|---|---|---|---|---|\n")
                for r in rows:
                    f.write("| {tag} | {type} | {id} | {name} | {placeholder} | {text} | {label} |\n".format(**r))
                f.flush()
                print("  guardado.")
        ctx.close()


if __name__ == "__main__":
    main()
