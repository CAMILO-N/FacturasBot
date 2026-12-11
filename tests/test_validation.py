from decimal import Decimal
from factbot.models import Invoice
from factbot.validation import validate, expected_total


def inv(**kw):
    base = dict(razon_social="X S.A.", ruc="1790000000001", correo="a@b.com",
                subtotal=Decimal("976.07"), total=Decimal("1122.48"), descripcion="Dpto 201")
    base.update(kw)
    return Invoice(**base)


def test_ejemplo_real_valido():
    assert expected_total(Decimal("976.07"), 15) == Decimal("1122.48")
    assert validate(inv()) == []


def test_correo_invalido():
    assert "correo inválido" in validate(inv(correo="sin-arroba"))


def test_ruc_largo_incorrecto():
    assert "RUC o cédula del cliente inválido" in validate(inv(ruc="12345"))


def test_cedula_10_ok():
    assert validate(inv(ruc="1700000000")) == []


def test_total_no_coincide():
    assert "el total no coincide con subtotal + IVA" in validate(inv(total=Decimal("1000.00")))


def test_subtotal_cero():
    assert "subtotal inválido" in validate(inv(subtotal=Decimal("0"), total=None))


def test_sin_total_en_mensaje_es_valido():
    assert validate(inv(total=None)) == []


def test_redondeo_half_up():
    assert expected_total(Decimal("0.10"), 15) == Decimal("0.12")


def test_monto_del_pago_sobre_subtotal_o_total():
    from factbot.validation import payment_amount
    sub, tot = Decimal("908.42"), Decimal("1044.68")
    assert payment_amount(sub, tot, "subtotal") == Decimal("908.42")
    assert payment_amount(sub, tot, "total") == Decimal("1044.68")


def test_monto_del_pago_opcion_invalida():
    import pytest
    from factbot.validation import payment_amount
    with pytest.raises(ValueError):
        payment_amount(Decimal("1"), Decimal("1.15"), "otra")
