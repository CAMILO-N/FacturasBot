import json
import sqlite3
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from factbot.models import Invoice, Status

_SCHEMA = """
CREATE TABLE IF NOT EXISTS invoices (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  razon_social TEXT, ruc TEXT, telefono TEXT, direccion TEXT, correo TEXT,
  subtotal TEXT, iva TEXT, total TEXT, descripcion TEXT,
  status TEXT, error TEXT, pdf_path TEXT, issues TEXT, numero TEXT DEFAULT '', emisor_ruc TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS clients (
  ruc TEXT PRIMARY KEY, razon_social TEXT, telefono TEXT, direccion TEXT, correo TEXT
);
CREATE TABLE IF NOT EXISTS history (
  invoice_id INTEGER, day TEXT, ts TEXT, ruc TEXT, total TEXT, descripcion TEXT, status TEXT
);
"""


def _d(v: str | None) -> Decimal | None:
    return None if v is None else Decimal(v)


def _s(v: Decimal | None) -> str | None:
    return None if v is None else str(v)


class Store:
    def __init__(self, db_path: Path):
        db_path = Path(db_path)
        db_path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(str(db_path), check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(_SCHEMA)
        cols = {r["name"] for r in self.db.execute("PRAGMA table_info(invoices)")}
        for col in ("numero", "emisor_ruc"):  # bases creadas antes de estas columnas
            if col not in cols:
                self.db.execute(f"ALTER TABLE invoices ADD COLUMN {col} TEXT DEFAULT ''")
        self.db.commit()

    def _row_to_inv(self, r: sqlite3.Row) -> Invoice:
        return Invoice(
            id=r["id"], razon_social=r["razon_social"], ruc=r["ruc"], telefono=r["telefono"],
            direccion=r["direccion"], correo=r["correo"], subtotal=_d(r["subtotal"]) or Decimal("0"),
            iva=_d(r["iva"]), total=_d(r["total"]), descripcion=r["descripcion"],
            status=Status(r["status"]), error=r["error"] or "", pdf_path=r["pdf_path"] or "",
            issues=json.loads(r["issues"] or "[]"), numero=r["numero"] or "", emisor_ruc=r["emisor_ruc"] or "",
        )

    def add_invoices(self, invs: list[Invoice]) -> list[Invoice]:
        for i in invs:
            cur = self.db.execute(
                "INSERT INTO invoices (razon_social,ruc,telefono,direccion,correo,subtotal,iva,total,"
                "descripcion,status,error,pdf_path,issues,numero,emisor_ruc) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (i.razon_social, i.ruc, i.telefono, i.direccion, i.correo, _s(i.subtotal), _s(i.iva),
                 _s(i.total), i.descripcion, i.status.value, i.error, i.pdf_path, json.dumps(i.issues), i.numero, i.emisor_ruc),
            )
            i.id = cur.lastrowid
        self.db.commit()
        return invs

    def list_invoices(self, status: Status | None = None) -> list[Invoice]:
        if status is None:
            rows = self.db.execute("SELECT * FROM invoices ORDER BY id").fetchall()
        else:
            rows = self.db.execute(
                "SELECT * FROM invoices WHERE status=? ORDER BY id", (status.value,)
            ).fetchall()
        return [self._row_to_inv(r) for r in rows]

    def update(self, i: Invoice) -> None:
        self.db.execute(
            "UPDATE invoices SET razon_social=?,ruc=?,telefono=?,direccion=?,correo=?,subtotal=?,iva=?,"
            "total=?,descripcion=?,status=?,error=?,pdf_path=?,issues=?,numero=?,emisor_ruc=? WHERE id=?",
            (i.razon_social, i.ruc, i.telefono, i.direccion, i.correo, _s(i.subtotal), _s(i.iva),
             _s(i.total), i.descripcion, i.status.value, i.error, i.pdf_path, json.dumps(i.issues), i.numero, i.emisor_ruc, i.id),
        )
        self.db.commit()

    def upsert_client(self, i: Invoice) -> None:
        self.db.execute(
            "INSERT INTO clients (ruc,razon_social,telefono,direccion,correo) VALUES (?,?,?,?,?) "
            "ON CONFLICT(ruc) DO UPDATE SET razon_social=excluded.razon_social, "
            "telefono=excluded.telefono, direccion=excluded.direccion, correo=excluded.correo",
            (i.ruc, i.razon_social, i.telefono, i.direccion, i.correo),
        )
        self.db.commit()

    def find_client(self, ruc: str) -> dict | None:
        r = self.db.execute("SELECT * FROM clients WHERE ruc=?", (ruc,)).fetchone()
        return dict(r) if r else None

    def mark_history(self, i: Invoice, when: datetime) -> None:
        self.db.execute(
            "INSERT INTO history (invoice_id,day,ts,ruc,total,descripcion,status) VALUES (?,?,?,?,?,?,?)",
            (i.id, when.date().isoformat(), when.isoformat(), i.ruc, _s(i.total), i.descripcion,
             i.status.value),
        )
        self.db.commit()

    def is_duplicate(self, i: Invoice, day: date) -> bool:
        r = self.db.execute(
            "SELECT 1 FROM history WHERE day=? AND ruc=? AND total=? AND descripcion=? "
            "AND status IN (?,?) LIMIT 1",
            (day.isoformat(), i.ruc, _s(i.total), i.descripcion, Status.EMITIDA.value,
             Status.VERIFICAR.value),
        ).fetchone()
        return r is not None
