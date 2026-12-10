from datetime import datetime
from decimal import Decimal
from pathlib import Path

from factbot.models import Invoice, Status
from factbot.portal_api import PortalError, PostSignError
from factbot.runner import run_batch
from factbot.settings import Settings
from factbot.store import Store


class FakePortal:
    def __init__(self, totals=None, fill_error_at=None, sign_error_at=None):
        self.totals = totals or {}
        self.fill_error_at = fill_error_at
        self.sign_error_at = sign_error_at
        self.filled, self.signed, self.aborted = [], 0, 0

    def fill_invoice(self, inv, s):
        if self.fill_error_at == len(self.filled):
            raise PortalError("no cargó")
        self.filled.append(inv.ruc)
        return self.totals.get(inv.ruc, inv.total)

    def sign_and_send(self):
        self.signed += 1
        if self.sign_error_at == self.signed:
            raise PostSignError("se cayó")
        return Path(f"pdfs/{self.signed}.pdf"), f"001-100-00000000{self.signed}"

    def abort_invoice(self):
        self.aborted += 1

    def screenshot(self, name):
        return Path(f"screenshots/{name}.png")


def mk(ruc="1790000000001", sub="976.07", total="1122.48", desc="Dpto 201"):
    return Invoice(razon_social="X", ruc=ruc, correo="a@b.com", subtotal=Decimal(sub),
                   total=Decimal(total), descripcion=desc)


def setup(tmp_path, invs):
    store = Store(tmp_path / "d.db")
    store.add_invoices(invs)
    return store, Settings()


def test_emite_dos_en_orden(tmp_path):
    store, s = setup(tmp_path, [mk("1790000000001"), mk("1790012345001", "100.00", "115.00", "b")])
    p = FakePortal()
    run_batch(store, p, s, dry_run=False, on_progress=lambda i: None)
    assert p.filled == ["1790000000001", "1790012345001"]
    assert [i.status for i in store.list_invoices()] == [Status.EMITIDA, Status.EMITIDA]
    assert store.list_invoices()[0].pdf_path.endswith("1.pdf")
    assert store.list_invoices()[0].numero == "001-100-000000001"
    assert store.find_client("1790000000001") is not None


def test_total_difiere_marca_error_y_sigue(tmp_path):
    store, s = setup(tmp_path, [mk("1790000000001"), mk("1790012345001", "100.00", "115.00", "b")])
    p = FakePortal(totals={"1790000000001": Decimal("999.99")})
    run_batch(store, p, s, False, lambda i: None)
    a, b = store.list_invoices()
    assert a.status == Status.ERROR and "difiere" in a.error
    assert b.status == Status.EMITIDA
    assert p.signed == 1 and p.aborted == 1


def test_dry_run_no_firma(tmp_path):
    store, s = setup(tmp_path, [mk()])
    p = FakePortal()
    run_batch(store, p, s, True, lambda i: None)
    assert p.signed == 0 and p.aborted == 1
    assert store.list_invoices()[0].status == Status.PENDIENTE


def test_error_antes_de_firmar_detiene_lote(tmp_path):
    store, s = setup(tmp_path, [mk("1790000000001"), mk("1790012345001", "100.00", "115.00", "b")])
    p = FakePortal(fill_error_at=0)
    run_batch(store, p, s, False, lambda i: None)
    a, b = store.list_invoices()
    assert a.status == Status.ERROR and b.status == Status.PENDIENTE


def test_error_despues_de_firmar_verificar_sin_reintento(tmp_path):
    store, s = setup(tmp_path, [mk("1790000000001"), mk("1790012345001", "100.00", "115.00", "b")])
    p = FakePortal(sign_error_at=1)
    run_batch(store, p, s, False, lambda i: None)
    a, b = store.list_invoices()
    assert a.status == Status.VERIFICAR and b.status == Status.PENDIENTE
    assert p.signed == 1


def test_invalida_no_llega_al_portal(tmp_path):
    bad = mk()
    bad.correo = "malo"
    store, s = setup(tmp_path, [bad])
    p = FakePortal()
    run_batch(store, p, s, False, lambda i: None)
    assert p.filled == [] and store.list_invoices()[0].status == Status.ERROR


def test_duplicado_no_se_emite(tmp_path):
    store, s = setup(tmp_path, [mk()])
    prev = mk()
    prev.status = Status.EMITIDA
    store.mark_history(prev, datetime.now())
    p = FakePortal()
    run_batch(store, p, s, False, lambda i: None)
    i = store.list_invoices()[0]
    assert i.status == Status.ERROR and "duplicada" in i.error and p.filled == []


def test_portal_error_al_abrir_firma_es_error_y_detiene_sin_marcar_verificar(tmp_path):
    store, s = setup(tmp_path, [mk("1790000000001"), mk("1790012345001", "100.00", "115.00", "b")])

    class P(FakePortal):
        def sign_and_send(self):
            raise PortalError("no abrió el diálogo de firma")

    p = P()
    run_batch(store, p, s, False, lambda i: None)
    a, b = store.list_invoices()
    assert a.status == Status.ERROR and b.status == Status.PENDIENTE


def test_error_inesperado_no_deja_la_factura_en_emitiendo(tmp_path):
    store, s = setup(tmp_path, [mk("1790000000001"), mk("1790012345001", "100.00", "115.00", "b")])

    class P(FakePortal):
        def fill_invoice(self, inv, s):
            raise RuntimeError("bug inesperado")

    run_batch(store, P(), s, False, lambda i: None)
    a, b = store.list_invoices()
    assert a.status == Status.ERROR and "bug inesperado" in a.error and b.status == Status.PENDIENTE


def test_solo_emite_las_facturas_del_emisor_actual(tmp_path):
    a, b = mk("1790000000001"), mk("1790012345001", "100.00", "115.00", "b")
    a.emisor_ruc, b.emisor_ruc = "1700000000002", "1700000000003"
    store, s = setup(tmp_path, [a, b])
    s.ruc = "1700000000002"
    p = FakePortal()
    run_batch(store, p, s, False, lambda i: None)
    x, y = store.list_invoices()
    assert x.status == Status.EMITIDA and y.status == Status.PENDIENTE and p.filled == ["1790000000001"]
