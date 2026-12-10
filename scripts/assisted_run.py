"""Llena la primera factura de un archivo de mensajes y deja Chrome abierto para que la persona la firme a mano.

NO firma ni envía nada. Mientras la persona sigue en Chrome, anota cada pantalla nueva (diálogos, 'Ver reporte',
PDF, menús) en data/post_firma_snapshots.md para mapear el final del flujo. No guarda lo que se escribe en campos.
Uso:  python scripts/assisted_run.py [archivo_mensajes.txt]
"""
import hashlib
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from factbot import settings as st  # noqa: E402
from factbot.parser import parse_messages  # noqa: E402
from factbot.portal import PlaywrightPortal  # noqa: E402
from factbot.validation import validate  # noqa: E402

DATA = ROOT / "data"
OUT = DATA / "post_firma_snapshots.md"
MAX_MINUTES = 30

JS = r"""
() => {
  const vis = el => !!(el.offsetWidth || el.offsetHeight || el.getClientRects().length);
  const rows = [];
  document.querySelectorAll('input,select,textarea,button,a,[role=button],[onclick]').forEach(el => {
    if (!vis(el)) return;
    rows.push({tag: el.tagName.toLowerCase(), type: el.type || '', id: el.id || '', href: el.getAttribute('href') || '',
      text: (el.tagName === 'INPUT' && !['button','submit'].includes(el.type) ? '' : (el.innerText || el.value || '')).replace(/\s+/g, ' ').trim().slice(0, 70)});
  });
  return {rows, body: document.body.innerText.replace(/\s+/g, ' ').slice(0, 1200)};
}
"""


def main() -> None:
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "tests" / "fixtures" / "lote_real_2.txt"
    s = st.load(DATA / "settings.json")
    inv = parse_messages(path.read_text(encoding="utf-8"))[0]
    print("factura:", inv.razon_social, inv.subtotal, "problemas:", validate(inv, s.iva_percent), flush=True)

    portal = PlaywrightPortal(s, DATA, record_video_dir=DATA / "video")  # video local de toda la sesión
    portal.open()
    ctx = portal._ctx
    ctx.on("page", lambda pg: print("  [nueva pestaña]", pg.url, flush=True))
    try:
        portal.login()
        total = portal.fill_invoice(inv, s)
        print(f"LISTO: formulario lleno, total del portal {total}. Continúa tú desde 'Firmar y enviar'.", flush=True)
    except Exception as e:  # noqa: BLE001 - igual se deja el navegador para que la persona termine a mano
        print("No se pudo llenar todo:", str(e)[:300], "\nLlénalo tú a mano; igual voy anotando las pantallas.", flush=True)

    seen, n, start = None, 0, time.time()
    with OUT.open("a", encoding="utf-8") as f:
        f.write(f"\n# Sesión asistida {datetime.now():%Y-%m-%d %H:%M}\n")
        while time.time() - start < MAX_MINUTES * 60:
            try:
                pages = [p for p in ctx.pages if not p.is_closed()]
                if not pages:
                    break
                page = pages[-1]
                snap = page.evaluate(JS)
                sig = hashlib.md5((page.url + "|".join(f"{r['id']}{r['text']}" for r in snap["rows"]) + snap["body"][:400]).encode()).hexdigest()
            except Exception:  # navegación en curso o ventana cerrada
                time.sleep(1.0)
                continue
            if sig != seen:
                seen = sig
                n += 1
                f.write(f"\n## Pantalla {n} — {datetime.now():%H:%M:%S}\nURL: {page.url}\nTexto: {snap['body']}\n\n"
                        "| tag | type | id | href | texto |\n|---|---|---|---|---|\n")
                for r in snap["rows"]:
                    f.write("| {tag} | {type} | {id} | {href} | {text} |\n".format(**r))
                f.flush()
                try:
                    page.screenshot(path=str(DATA / "screenshots" / f"post_{n:02d}.png"))
                except Exception:
                    pass
                print(f"  anotada pantalla {n}: {page.url[-60:]}", flush=True)
            time.sleep(1.5)
    print("FIN: Chrome cerrado o pasó el tiempo.", flush=True)
    try:
        portal.close()
    except Exception:
        pass


if __name__ == "__main__":
    main()
