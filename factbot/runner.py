from datetime import datetime
from typing import Callable

from factbot.models import Invoice, Status
from factbot.portal_api import Portal, PortalError, PostSignError
from factbot.settings import Settings
from factbot.store import Store
from factbot.validation import expected_total, validate


def _fail(store: Store, inv: Invoice, status: Status, msg: str, on_progress) -> None:
    inv.status, inv.error = status, msg
    store.update(inv)
    on_progress(inv)


def run_batch(store: Store, portal: Portal, s: Settings, dry_run: bool,
              on_progress: Callable[[Invoice], None], should_stop: Callable[[], bool] = lambda: False) -> None:
    """Emite las facturas pendientes en orden. Nunca reintenta tras pulsar firmar."""
    for inv in store.list_invoices(Status.PENDIENTE):
        if inv.emisor_ruc and inv.emisor_ruc != s.ruc:  # es de otro emisor: se emite en su propia sesión
            continue
        if should_stop():
            return
        issues = validate(inv, s.iva_percent)
        if issues:
            _fail(store, inv, Status.ERROR, "; ".join(issues), on_progress)
            continue
        want = inv.total if inv.total is not None else expected_total(inv.subtotal, s.iva_percent)
        inv.total = want
        if not dry_run and store.is_duplicate(inv, datetime.now().date()):
            _fail(store, inv, Status.ERROR, "posible duplicada: ya emitida hoy", on_progress)
            continue

        inv.status, inv.error = Status.EMITIENDO, ""
        store.update(inv)
        on_progress(inv)
        try:
            got = portal.fill_invoice(inv, s)
        except Exception as e:  # PortalError u error inesperado: no se firmó nada
            portal.screenshot(f"error_{inv.id}")
            _fail(store, inv, Status.ERROR, str(e), on_progress)
            return
        if got != want:
            portal.abort_invoice()
            _fail(store, inv, Status.ERROR, f"total del portal difiere: {got} vs {want}", on_progress)
            continue
        if dry_run:
            portal.abort_invoice()
            inv.status = Status.PENDIENTE
            store.update(inv)
            on_progress(inv)
            continue
        try:
            pdf, numero = portal.sign_and_send()
        except PortalError as e:  # falló antes de enviar la firma: no se emitió
            portal.screenshot(f"error_{inv.id}")
            _fail(store, inv, Status.ERROR, str(e), on_progress)
            return
        except PostSignError as e:
            portal.screenshot(f"verificar_{inv.id}")
            _fail(store, inv, Status.VERIFICAR, str(e), on_progress)
            store.mark_history(inv, datetime.now())
            return
        inv.status, inv.pdf_path, inv.numero = Status.EMITIDA, str(pdf), numero
        store.update(inv)
        store.upsert_client(inv)
        store.mark_history(inv, datetime.now())
        on_progress(inv)
