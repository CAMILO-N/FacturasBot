import re
from decimal import Decimal, ROUND_HALF_UP

from factbot.models import Invoice

_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def expected_total(subtotal: Decimal, iva_percent: int) -> Decimal:
    iva = (subtotal * iva_percent / 100).quantize(Decimal("0.01"), ROUND_HALF_UP)
    return subtotal + iva


def validate(inv: Invoice, iva_percent: int = 15) -> list[str]:
    """Devuelve los problemas que impiden emitir; lista vacía = emitible."""
    issues: list[str] = []
    if not inv.razon_social.strip():
        issues.append("falta razón social")
    if not re.fullmatch(r"\d{10}|\d{13}", inv.ruc.strip()):
        issues.append("RUC o cédula del cliente inválido")
    if inv.emisor_ruc and not re.fullmatch(r"\d{13}", inv.emisor_ruc.strip()):
        issues.append("RUC del emisor inválido")
    if not inv.correo.strip():
        issues.append("falta correo")
    elif not _EMAIL.match(inv.correo.strip()):
        issues.append("correo inválido")
    if inv.subtotal <= 0:
        issues.append("subtotal inválido")
    elif inv.total is not None and inv.total != expected_total(inv.subtotal, iva_percent):
        issues.append("el total no coincide con subtotal + IVA")
    if not inv.descripcion.strip():
        issues.append("falta descripción")
    return issues


def payment_amount(subtotal: Decimal, total: Decimal, sobre: str) -> Decimal:
    """Monto de la forma de pago: el subtotal (sin IVA) o el total (con IVA), según Ajustes."""
    if sobre == "subtotal":
        return subtotal
    if sobre == "total":
        return total
    raise ValueError(f"pago_sobre inválido: {sobre!r} (use 'subtotal' o 'total')")
