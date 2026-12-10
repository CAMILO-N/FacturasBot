"""Prueba en vivo SIN FIRMAR: llena la primera factura del archivo de mensajes y se detiene.

Uso:  python scripts/live_dry_run.py [archivo_con_mensajes.txt]
Pide el RUC y las claves la primera vez y las guarda en el Administrador de credenciales de Windows.
"""
import getpass
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from factbot import settings as st  # noqa: E402
from factbot.parser import parse_messages  # noqa: E402
from factbot.portal import PlaywrightPortal  # noqa: E402
from factbot.runner import run_batch  # noqa: E402
from factbot.store import Store  # noqa: E402

DATA = ROOT / "data"


def main() -> None:
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "tests" / "fixtures" / "lote_ejemplo.txt"
    s = st.load(DATA / "settings.json")
    if not s.ruc:
        s.ruc = input("RUC del emisor: ").strip()
        st.save(s, DATA / "settings.json")
    if not st.get_password(s.ruc):
        st.set_password(s.ruc, getpass.getpass("Clave del portal (no se muestra): "))
    if not st.get_firma_password(s.ruc):
        st.set_firma_password(s.ruc, getpass.getpass("Clave de la firma electrónica (no se muestra): "))

    invs = parse_messages(path.read_text(encoding="utf-8"))[:1]
    print(f"Factura de prueba: {invs[0].razon_social} subtotal {invs[0].subtotal} | problemas: {invs[0].issues}")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        store = Store(Path(tmp) / "dry.db")
        store.add_invoices(invs)
        portal = PlaywrightPortal(s, DATA)
        portal.open()
        try:
            portal.login()
            run_batch(store, portal, s, dry_run=True, on_progress=lambda i: print(" ", i.status.value, i.error))
            input("Revisa el formulario en Chrome. Enter para cerrar (NO se firmó nada)...")
        finally:
            portal.close()
        print("Resultado:", [(i.status.value, i.error) for i in store.list_invoices()])


if __name__ == "__main__":
    main()
