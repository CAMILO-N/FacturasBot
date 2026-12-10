from decimal import Decimal
import pytest
from factbot.money import parse_money, fmt_money


def test_parse_miles_y_coma():
    assert parse_money("$1.122,48") == Decimal("1122.48")


def test_parse_sin_simbolo():
    assert parse_money("976,07") == Decimal("976.07")


def test_parse_un_decimal_con_espacio():
    assert parse_money("$ 0,5") == Decimal("0.50")


def test_parse_invalido():
    with pytest.raises(ValueError):
        parse_money("abc")


def test_fmt():
    assert fmt_money(Decimal("976.1")) == "976.10"


def test_portal_amount_formatos():
    from factbot.money import parse_portal_amount
    assert parse_portal_amount("684.25") == Decimal("684.25")
    assert parse_portal_amount("1,122.48") == Decimal("1122.48")
    assert parse_portal_amount("1.122,48") == Decimal("1122.48")
    assert parse_portal_amount("$ 1122.48") == Decimal("1122.48")
    with pytest.raises(ValueError):
        parse_portal_amount("n/a")


def test_fmt_es():
    from factbot.money import fmt_es
    assert fmt_es(Decimal("1122.48")) == "$1.122,48"
    assert fmt_es(Decimal("976.07")) == "$976,07"
    assert fmt_es(Decimal("1234567.5")) == "$1.234.567,50"
    assert fmt_es(Decimal("0")) == "$0,00"
