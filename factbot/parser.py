"""Convierte mensajes pegados de WhatsApp en facturas (una por bloque)."""
import re
from decimal import Decimal

from factbot.models import Invoice
from factbot.money import parse_money

_PREFIX = re.compile(r"^\[\d{1,2}:\d{2}[^\]]*\]\s*[^:]*:\s*")
_HEADER = re.compile(r"^facturas?\s+de\b", re.I)
_A_NOMBRE = re.compile(r"^a\s+nombre\s+de\s*:?\s*(.*)$", re.I)
_FIELD = re.compile(
    r"^(subtotal|iva|total|ruc|tel[eé]fono|direcci[oó]n|correo)[^:]*:\s*(.*)$", re.I
)
_DESC_COLON = re.compile(r"^descripci[oó]n\s*:\s*(.+)$", re.I)
_POR_FAVOR = re.compile(r"por\s+favor\s+(.+)$", re.I)
_MI_RUC = re.compile(r"^mi\s+ruc\b", re.I)
_RUC13 = re.compile(r"\b(\d{13})\b")


def _clean_lines(text: str) -> list[str]:
    out = []
    for raw in text.splitlines():
        line = _PREFIX.sub("", raw).strip()
        if line:
            out.append(line)
    return out


def _split_blocks(lines: list[str]) -> list[list[str]]:
    starter = _HEADER if any(_HEADER.match(l) for l in lines) else _A_NOMBRE
    blocks: list[list[str]] = []
    for line in lines:
        if starter.match(line):
            blocks.append([])
        if blocks:
            blocks[-1].append(line)
    return blocks


def _money(value: str, issues: list[str], label: str) -> Decimal | None:
    try:
        return parse_money(value)
    except ValueError:
        issues.append(f"{label} inválido")
        return None


def _parse_block(lines: list[str]) -> Invoice:
    inv = Invoice()
    issues: list[str] = []
    fields: dict[str, str] = {}
    for i, line in enumerate(lines):
        m = _A_NOMBRE.match(line)
        if m:
            name = m.group(1).strip()
            if not name and i + 1 < len(lines) and not _FIELD.match(lines[i + 1]):
                name = lines[i + 1].strip()
            inv.razon_social = name
            continue
        m = _FIELD.match(line)
        if m:
            key = m.group(1).lower().replace("é", "e").replace("ó", "o")
            fields[key] = m.group(2).strip()
            continue
        m = _POR_FAVOR.search(line) if "descripci" in line.lower() else None
        if m:
            inv.descripcion = m.group(1).strip()
            continue
        m = _DESC_COLON.match(line)
        if m:
            inv.descripcion = m.group(1).strip()

    for i, line in enumerate(lines):  # "Mi Ruc:" + nombre + número de 13 dígitos (en esa o las siguientes líneas)
        if _MI_RUC.match(line):
            for cand in lines[i:i + 4]:
                m = _RUC13.search(cand)
                if m:
                    inv.emisor_ruc = m.group(1)
                    break
            break

    inv.ruc = fields.get("ruc", "")
    inv.telefono = fields.get("telefono", "")
    inv.direccion = fields.get("direccion", "")
    inv.correo = fields.get("correo", "")
    if "subtotal" in fields:
        sub = _money(fields["subtotal"], issues, "subtotal")
        inv.subtotal = sub if sub is not None else Decimal("0")
    if "iva" in fields:
        inv.iva = _money(fields["iva"], issues, "iva")
    if "total" in fields:
        inv.total = _money(fields["total"], issues, "total")

    for cond, msg in (
        (not inv.razon_social, "falta razón social"),
        (not inv.ruc, "falta ruc"),
        (not inv.correo, "falta correo"),
        ("subtotal" not in fields, "falta subtotal"),
        (not inv.descripcion, "falta descripción"),
    ):
        if cond:
            issues.append(msg)
    inv.issues = issues
    return inv


def parse_messages(text: str) -> list[Invoice]:
    return [_parse_block(b) for b in _split_blocks(_clean_lines(text))]
