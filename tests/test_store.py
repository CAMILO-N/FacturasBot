from datetime import date, datetime
from decimal import Decimal
from factbot.models import Invoice, Status
from factbot.store import Store


def mk(**kw):
    base = dict(razon_social="X", ruc="1790000000001", correo="a@b.com",
                subtotal=Decimal("976.07"), total=Decimal("1122.48"), descripcion="Dpto 201")
    base.update(kw)
    return Invoice(**base)


def test_roundtrip_decimal_exacto(tmp_path):
    s = Store(tmp_path / "d.db")
    [i] = s.add_invoices([mk()])
    assert i.id is not None
    got = s.list_invoices()[0]
    assert got.subtotal == Decimal("976.07") and got.total == Decimal("1122.48")


def test_estados_persisten(tmp_path):
    s = Store(tmp_path / "d.db")
    [i] = s.add_invoices([mk()])
    i.status, i.error = Status.ERROR, "boom"
    s.update(i)
    assert s.list_invoices(Status.ERROR)[0].error == "boom"
    assert s.list_invoices(Status.PENDIENTE) == []


def test_find_client_tras_upsert(tmp_path):
    s = Store(tmp_path / "d.db")
    s.upsert_client(mk(telefono="099", direccion="Calle 1"))
    c = s.find_client("1790000000001")
    assert c["razon_social"] == "X" and c["telefono"] == "099"
    assert s.find_client("000") is None


def test_is_duplicate_mismo_dia(tmp_path):
    s = Store(tmp_path / "d.db")
    [i] = s.add_invoices([mk()])
    i.status = Status.EMITIDA
    s.update(i)
    s.mark_history(i, datetime(2026, 12, 10, 15, 0))
    assert s.is_duplicate(mk(), date(2026, 12, 10)) is True
    assert s.is_duplicate(mk(), date(2026, 12, 11)) is False
    assert s.is_duplicate(mk(descripcion="otro"), date(2026, 12, 10)) is False


def test_duplicado_ignora_facturas_en_error(tmp_path):
    s = Store(tmp_path / "d.db")
    [i] = s.add_invoices([mk()])
    i.status = Status.ERROR
    s.update(i)
    s.mark_history(i, datetime(2026, 12, 10, 15, 0))
    assert s.is_duplicate(mk(), date(2026, 12, 10)) is False


def test_numero_del_comprobante_persiste(tmp_path):
    s = Store(tmp_path / "d.db")
    [i] = s.add_invoices([mk()])
    i.numero = "001-100-000000079"
    s.update(i)
    assert s.list_invoices()[0].numero == "001-100-000000079"


def test_emisor_persiste(tmp_path):
    s = Store(tmp_path / "d.db")
    [i] = s.add_invoices([mk(emisor_ruc="1700000000002")])
    assert s.list_invoices()[0].emisor_ruc == "1700000000002"


def test_base_antigua_sin_columnas_nuevas_se_migra(tmp_path):
    import sqlite3
    db = sqlite3.connect(tmp_path / "old.db")
    db.executescript("""CREATE TABLE invoices (id INTEGER PRIMARY KEY AUTOINCREMENT, razon_social TEXT, ruc TEXT,
      telefono TEXT, direccion TEXT, correo TEXT, subtotal TEXT, iva TEXT, total TEXT, descripcion TEXT,
      status TEXT, error TEXT, pdf_path TEXT, issues TEXT);""")
    db.commit(); db.close()
    s = Store(tmp_path / "old.db")           # no debe fallar
    [i] = s.add_invoices([mk(emisor_ruc="1700000000002")])
    assert s.list_invoices()[0].emisor_ruc == "1700000000002"
