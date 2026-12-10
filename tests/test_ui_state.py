from decimal import Decimal
from factbot.models import Invoice, Status
from factbot.ui import status_info, summary, cells


def inv(**kw):
    base = dict(razon_social="Empresa Ejemplo Cia.Ltda.", ruc="1790000000001", correo="a@b.com",
                subtotal=Decimal("976.07"), total=Decimal("1122.48"), descripcion="Dpto 201 A.B.C")
    base.update(kw)
    return Invoice(**base)


def test_estado_lista():
    assert status_info(inv()) == ("Lista", "ok")


def test_estado_con_problemas_dice_que_falta():
    label, tone = status_info(inv(issues=["falta correo"]))
    assert tone == "warn" and label == "Falta correo"


def test_estado_error_muestra_motivo():
    label, tone = status_info(inv(status=Status.ERROR, error="total del portal difiere"))
    assert tone == "bad" and "total del portal difiere" in label


def test_estado_verificar_es_claro():
    label, tone = status_info(inv(status=Status.VERIFICAR, error="x"))
    assert tone == "bad" and "SRI" in label


def test_estado_emitida_muestra_el_numero_del_comprobante():
    i = inv(status=Status.EMITIDA, numero="001-100-000000078")
    assert status_info(i) == ("Emitida · 001-100-000000078", "done")


def test_estado_emitida_y_emitiendo():
    assert status_info(inv(status=Status.EMITIDA)) == ("Emitida", "done")
    assert status_info(inv(status=Status.EMITIENDO)) == ("Emitiendo…", "busy")


def test_cells_en_formato_espanol():
    c = cells(inv())
    assert c[:5] == ("Empresa Ejemplo Cia.Ltda.", "1790000000001", "$976,07", "$1.122,48", "Dpto 201 A.B.C")


def test_cells_sin_descripcion_ni_total():
    c = cells(inv(descripcion="", total=None))
    assert c[3] == "—" and c[4] == "—"


def test_summary_vacio():
    assert summary([], 15) == "Sin facturas todavía"


def test_summary_cuenta_y_suma_las_listas():
    a = inv()
    b = inv(issues=["falta correo"])
    c = inv(status=Status.EMITIDA)
    s = summary([a, b, c], 15)
    assert "1 lista" in s and "1 por completar" in s and "1 emitida" in s and "$1.122,48" in s


def test_summary_plurales():
    s = summary([inv(), inv(subtotal=Decimal("100.00"), total=None)], 15)
    assert "2 listas" in s and "$1.237,48" in s
