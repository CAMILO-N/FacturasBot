from factbot.settings import Settings, pdf_dir


def test_carpeta_elegida_manda(tmp_path):
    assert pdf_dir(Settings(carpeta_pdf=str(tmp_path))) == tmp_path


def test_por_defecto_es_descargas():
    d = pdf_dir(Settings())
    assert d.name.lower() in ("downloads", "descargas") and d.parent.exists()
