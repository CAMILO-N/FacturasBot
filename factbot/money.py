import re
from decimal import Decimal, ROUND_HALF_UP, InvalidOperation

_CENT = Decimal("0.01")


def parse_money(text: str) -> Decimal:
    """Convierte '$1.122,48' (miles con punto, decimales con coma) a Decimal."""
    s = re.sub(r"[\s$]", "", text or "")
    if not re.fullmatch(r"\d{1,3}(\.\d{3})*(,\d+)?|\d+(,\d+)?", s):
        raise ValueError(f"monto inválido: {text!r}")
    try:
        return Decimal(s.replace(".", "").replace(",", ".")).quantize(_CENT, ROUND_HALF_UP)
    except InvalidOperation as e:
        raise ValueError(f"monto inválido: {text!r}") from e


def fmt_money(value: Decimal) -> str:
    return str(value.quantize(_CENT, ROUND_HALF_UP))


def parse_portal_amount(text: str) -> Decimal:
    """Lee un monto como lo muestra el portal. El último separador (. o ,) es el decimal
    si lo siguen 1 o 2 dígitos; si no, todos los separadores son de miles."""
    s = re.sub(r"[\s$]", "", text or "")
    if not re.fullmatch(r"\d[\d.,]*", s):
        raise ValueError(f"monto inválido: {text!r}")
    m = re.fullmatch(r"(.*)[.,](\d{1,2})", s)
    if m:
        digits, frac = re.sub(r"[.,]", "", m.group(1)), m.group(2)
    else:
        digits, frac = re.sub(r"[.,]", "", s), "0"
    return Decimal(f"{digits}.{frac}").quantize(_CENT, ROUND_HALF_UP)


def fmt_es(value: Decimal) -> str:
    """Formato como llegan los mensajes: $1.122,48 (miles con punto, decimales con coma)."""
    whole, _, frac = fmt_money(value).partition(".")
    return f"${int(whole):,}".replace(",", ".") + f",{frac}"
