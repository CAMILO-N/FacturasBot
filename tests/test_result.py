from factbot.result import parse_result, pdf_filename

# Texto real de la pantalla que muestra el Facturador tras "Enviar".
BODY = ("Pendientes Nueva factura Número de autorización: 1012202601170000000000120011000000000781889214618 "
        "Número de comprobante: 001-100-000000078 Correo enviado a: facturacion@ejemplo.com Ver RIDE "
        "Factura Administración")


def test_lee_numero_de_comprobante_y_autorizacion():
    assert parse_result(BODY) == ("001-100-000000078", "1012202601170000000000120011000000000781889214618")


def test_sin_confirmacion_devuelve_none():
    assert parse_result("Firma digital Clave del certificado: Enviar Cancelar") is None


def test_nombre_del_pdf_es_reporte_mas_la_descripcion():
    assert pdf_filename("Dpto 302 A.B.C", "001-100-000000079") == "Reporte Dpto 302 A.B.C.pdf"


def test_nombre_del_pdf_sin_descripcion_usa_el_numero():
    assert pdf_filename("", "001-100-000000079") == "Reporte 001-100-000000079.pdf"


PROHIBIDOS = "/" + chr(92) + ':*?"<>|'


def test_nombre_del_pdf_sin_caracteres_prohibidos_ni_largo_excesivo():
    n = pdf_filename('A/B:C*D?"E<F>G|' + "x" * 120, "001-100-000000079")
    assert not any(c in n for c in PROHIBIDOS) and len(n) <= 80 and n.endswith(".pdf")


def test_nombre_unico_si_ya_existe(tmp_path):
    from factbot.result import unique_path
    assert unique_path(tmp_path, "Reporte Dpto 1.pdf") == tmp_path / "Reporte Dpto 1.pdf"
    (tmp_path / "Reporte Dpto 1.pdf").write_bytes(b"x")
    assert unique_path(tmp_path, "Reporte Dpto 1.pdf") == tmp_path / "Reporte Dpto 1 (2).pdf"
    (tmp_path / "Reporte Dpto 1 (2).pdf").write_bytes(b"x")
    assert unique_path(tmp_path, "Reporte Dpto 1.pdf") == tmp_path / "Reporte Dpto 1 (3).pdf"


def test_ruc_de_la_sesion_abierta():
    from factbot.result import session_ruc
    body = "1700000000001 NOMBRE DEL EMISOR Emisión - Factura Configuración Emisión Comprobantes Ayuda Factura"
    assert session_ruc(body) == "1700000000001"


def test_ruc_de_la_sesion_sin_ruc():
    from factbot.result import session_ruc
    assert session_ruc("RUC: Clave: Ingresar") is None
