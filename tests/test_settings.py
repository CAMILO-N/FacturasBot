import keyring
from keyring.backend import KeyringBackend
import pytest
from factbot import settings as st


class MemKeyring(KeyringBackend):
    priority = 1

    def __init__(self):
        self.d = {}

    def set_password(self, service, user, pw):
        self.d[(service, user)] = pw

    def get_password(self, service, user):
        return self.d.get((service, user))

    def delete_password(self, service, user):
        self.d.pop((service, user), None)


@pytest.fixture(autouse=True)
def mem_keyring():
    old = keyring.get_keyring()
    keyring.set_keyring(MemKeyring())
    yield
    keyring.set_keyring(old)


def test_defaults_si_no_existe(tmp_path):
    s = st.load(tmp_path / "s.json")
    assert (s.establecimiento, s.punto_emision) == ("001", "100")
    assert s.producto == "0002 SERVICIOS PRESTADOS"
    assert s.iva_percent == 15 and s.plazo_dias == 30
    assert s.forma_pago == "OTROS CON UTILIZACION DEL SISTEMA FINANCIERO"
    assert s.campo_adicional_nombre == "detalle"


def test_roundtrip(tmp_path):
    p = tmp_path / "s.json"
    s = st.load(p)
    s.ruc = "1700000000001"
    s.plazo_dias = 45
    st.save(s, p)
    assert st.load(p).plazo_dias == 45 and st.load(p).ruc == "1700000000001"


def test_password_nunca_en_json(tmp_path):
    p = tmp_path / "s.json"
    st.set_password("1700000000001", "secreta123")
    st.save(st.load(p), p)
    assert "secreta123" not in p.read_text(encoding="utf-8")


def test_password_roundtrip():
    st.set_password("1700000000001", "abc")
    assert st.get_password("1700000000001") == "abc"
    assert st.get_password("999") is None


def test_clave_firma_separada_de_la_del_portal():
    st.set_password("1700000000001", "portal")
    st.set_firma_password("1700000000001", "firma")
    assert st.get_password("1700000000001") == "portal"
    assert st.get_firma_password("1700000000001") == "firma"


def test_pago_por_defecto_es_sobre_el_subtotal(tmp_path):
    assert st.load(tmp_path / "s.json").pago_sobre == "subtotal"


def test_for_ruc_aplica_los_valores_propios_del_emisor(tmp_path):
    s = st.Settings(ruc="1790000000001", producto="0002 SERVICIOS PRESTADOS",
                    emisores={"1700000000002": {"producto": "010101 SERVICIOS PRESTADOS"}})
    otro = s.for_ruc("1700000000002")
    assert otro.ruc == "1700000000002" and otro.producto == "010101 SERVICIOS PRESTADOS"
    assert otro.establecimiento == s.establecimiento          # lo que no se sobrescribe se hereda
    assert s.for_ruc("1790000000001").producto == "0002 SERVICIOS PRESTADOS"
    assert s.ruc == "1790000000001" and s.producto == "0002 SERVICIOS PRESTADOS"   # el original no cambia


def test_emisores_sobreviven_a_guardar_y_cargar(tmp_path):
    p = tmp_path / "s.json"
    st.save(st.Settings(emisores={"1700000000002": {"producto": "010101 SERVICIOS PRESTADOS"}}), p)
    assert st.load(p).emisores["1700000000002"]["producto"] == "010101 SERVICIOS PRESTADOS"
