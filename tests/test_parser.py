from decimal import Decimal
from pathlib import Path
from factbot.parser import parse_messages

TXT = (Path(__file__).parent / "fixtures" / "lote_ejemplo.txt").read_text(encoding="utf-8")


def test_parse_ejemplo_real():
    inv = parse_messages(TXT)[0]
    assert inv.razon_social == "Empresa Ejemplo Cia.Ltda."
    assert inv.ruc == "1790000000001"
    assert inv.telefono == "0990000000"
    assert inv.direccion == "Calle Ejemplo S/N y Calle Otra"
    assert inv.correo == "facturacion@ejemplo.com"
    assert inv.subtotal == Decimal("976.07")
    assert inv.iva == Decimal("146.41")
    assert inv.total == Decimal("1122.48")
    assert inv.descripcion == "Dpto 201 A.B.C"
    assert inv.issues == []


def test_dos_facturas_se_separan():
    assert len(parse_messages(TXT)) == 2


def test_falta_correo_marca_issue():
    a, b = parse_messages(TXT)
    assert "falta correo" in b.issues
    assert b.descripcion == "Dpto 305"
    assert a.issues == []


def test_prefijo_whatsapp_y_emojis():
    inv = parse_messages(TXT)[0]
    assert "Contacto" not in inv.razon_social and "🚶" not in inv.descripcion


def test_sin_encabezados_separa_por_a_nombre_de():
    txt = "Subtotal: $10,00\nA nombre de:\nUno S.A.\nRuc: 1790000000001\nCorreo: a@b.com\nDescripción: x\n" \
          "A nombre de:\nDos S.A.\nRuc: 1790000000002\nCorreo: c@d.com\nDescripción: y\n"
    invs = parse_messages(txt)
    assert [i.razon_social for i in invs] == ["Uno S.A.", "Dos S.A."]


def test_texto_vacio():
    assert parse_messages("") == []
    assert parse_messages("  \n \n") == []


def test_mensaje_real_descripcion_en_otra_redaccion():
    """'En descripción en esa parte que poníamos ponle por favor Dpto 202 A.B.C' (no empieza con 'Descripción')."""
    txt = (Path(__file__).parent / "fixtures" / "lote_real_2.txt").read_text(encoding="utf-8")
    [inv] = parse_messages(txt)
    assert inv.descripcion == "Dpto 202 A.B.C"
    assert inv.subtotal == Decimal("908.42") and inv.iva == Decimal("136.26") and inv.total == Decimal("1044.68")
    assert inv.ruc == "1790000000001" and inv.correo == "facturacion@ejemplo.com"
    assert inv.issues == []


def test_linea_ruc_de_tu_mama_no_pisa_el_ruc():
    txt = (Path(__file__).parent / "fixtures" / "lote_real_2.txt").read_text(encoding="utf-8")
    assert parse_messages(txt)[0].ruc == "1790000000001"


def test_mi_ruc_identifica_al_emisor_y_montos_sin_decimales():
    txt = (Path(__file__).parent / "fixtures" / "lote_otro_emisor.txt").read_text(encoding="utf-8")
    [inv] = parse_messages(txt)
    assert inv.emisor_ruc == "1700000000002"
    assert inv.ruc == "1790000000001"  # el RUC del cliente no se confunde con el del emisor
    assert inv.subtotal == Decimal("830.00") and inv.iva == Decimal("124.50") and inv.total == Decimal("954.50")
    assert inv.descripcion == "Dpto 101 A.B" and inv.issues == []


def test_sin_mi_ruc_el_emisor_queda_vacio():
    txt = (Path(__file__).parent / "fixtures" / "lote_real_2.txt").read_text(encoding="utf-8")
    assert parse_messages(txt)[0].emisor_ruc == ""
