"""Robot del Facturador SRI (Playwright). Los ids vienen de docs/portal-selectores.md."""
import re
from decimal import Decimal
from pathlib import Path
from urllib.parse import urljoin

from playwright.sync_api import Page, sync_playwright
from playwright.sync_api import Error as PlaywrightError

from factbot.models import Invoice
from factbot.money import fmt_money, parse_portal_amount
from factbot.portal_api import PortalError, PostSignError
from factbot.result import parse_result, pdf_filename, session_ruc, unique_path
from factbot.settings import Settings, get_firma_password, get_password, pdf_dir
from factbot.validation import payment_amount

INICIO_URL = "https://facturadorsri.sri.gob.ec/portal-facturadorsri-internet/pages/inicio.html"
TIMEOUT_MS = 15000

# Ids JSF (el id "j_idt61" del establecimiento es autogenerado: si el portal cambia, se corrige aquí).
LOGIN_USER = "loginForm:nombreusuario"
LOGIN_PASS = "loginForm:passwordInput"
ESTABLECIMIENTO = "form:cabeceraComprobanteDlg:j_idt61"
PUNTO_EMISION = "form:identifiacionDelComprobante:selectsecuencial"
COMPRADOR_RUC = "form:busquedaCompradorComp:ruc"
COMPRADOR_TIPO = "form:busquedaCompradorComp:cmbTipoIdentificacion"
COMPRADOR_RAZON = "form:busquedaCompradorComp:compradorRazonSocial"
COMPRADOR_DIR = "form:busquedaCompradorComp:compradorDireccion"
COMPRADOR_TEL = "form:busquedaCompradorComp:compradorTelefono"
COMPRADOR_MAIL = "form:busquedaCompradorComp:compradorEmail"
PRODUCTO_BUSCAR = "form:productoBusquedaComposite:autoCompleteProducto_input"
FILA_CANTIDAD = "form:productos:0:cantidadInputText"
FILA_PRECIO = "form:productos:0:precioUnitarioOutputText"
FILA_DESCUENTO = "form:productos:0:descuentoInputText"
PAGO_ANADIR = "form:formaPagoComposite:cmbNuevoDetalleFormaPago"
PAGO_COMBO = "form:formaPagoComposite:selectFormaPago"
PAGO_VALOR = "form:formaPagoComposite:impValorPago"
PAGO_PLAZO = "form:formaPagoComposite:impPlazoFalse"
PAGO_TIPO_PLAZO = "form:formaPagoComposite:selectTipoPlazoFalse"
PAGO_GUARDAR = "form:formaPagoComposite:cmbGuardarFormaPago"
PAGO_FILA = "form:formaPagoComposite:dtFormaPago:0:eliminaPago"
CAMPO_ANADIR = "form:campoAdicionalComposite:cmbNuevoDetalleCampoAdicional"
CAMPO_NOMBRE = "form:campoAdicionalComposite:idNombreCampoAdcional"
CAMPO_DESC = "form:campoAdicionalComposite:idDescCampoAdicional"
CAMPO_GUARDAR = "form:campoAdicionalComposite:cmbGuardarCampoAdcional"
CAMPO_FILA = "form:campoAdicionalComposite:dtCampoAdicional:0:cmbEliminaCampoAdicional"
FIRMAR = "form:firmarButtonSinToken"
FIRMA_CLAVE = "form:appletComposite:txtClaveCertificado"
FIRMA_ENVIAR = "form:appletComposite:btnEnviarSinTokenn"
# El menú tiene enlaces ocultos con el mismo texto "Factura": hay que apuntar al visible.
FACTURA_LINK = 'a[href$="/factura/Factura.html"]:visible'


def _id(page: Page, element_id: str):
    return page.locator(f'[id="{element_id}"]')


class PlaywrightPortal:
    def __init__(self, s: Settings, data_dir: Path, headless: bool = False, record_video_dir: Path | None = None):
        self.s = s
        self.data_dir = Path(data_dir)
        self.headless = headless
        self.record_video_dir = record_video_dir
        self._pw = None
        self._ctx = None
        self.page: Page | None = None
        self._current: Invoice | None = None  # factura en curso (para nombrar el PDF)

    # ---------- sesión ----------
    def open(self) -> None:
        self._pw = sync_playwright().start()
        self._ctx = self._pw.chromium.launch_persistent_context(
            str(self.data_dir / "profiles" / (self.s.ruc or "sin-ruc")), channel="chrome", headless=self.headless,
            accept_downloads=True,
            **({"record_video_dir": str(self.record_video_dir)} if self.record_video_dir else {}),
        )
        self._ctx.set_default_timeout(TIMEOUT_MS)
        self.page = self._ctx.pages[0] if self._ctx.pages else self._ctx.new_page()

    def close(self) -> None:
        if self._ctx:
            self._ctx.close()
        if self._pw:
            self._pw.stop()
        self._ctx = self._pw = self.page = None

    def login(self) -> None:
        page = self.page
        try:
            page.goto(self.s.portal_url or INICIO_URL)
            if _id(page, LOGIN_USER).is_visible():
                password = get_password(self.s.ruc)
                if not password:
                    raise PortalError("falta la clave del portal en Ajustes")
                _id(page, LOGIN_USER).fill(self.s.ruc)
                _id(page, LOGIN_PASS).fill(password)
                page.get_by_role("button", name="Ingresar").click()
            page.locator(FACTURA_LINK).first.wait_for()
            abierto = session_ruc(page.locator("body").inner_text())
            if abierto != self.s.ruc:  # nunca facturar con otro RUC que el elegido
                raise PortalError(f"la sesión abierta en el portal es del RUC {abierto}, no del {self.s.ruc}")
        except PortalError:
            raise
        except PlaywrightError as e:
            self.screenshot("login_fallo")
            if _id(page, LOGIN_USER).is_visible():
                raise PortalError("el portal no aceptó el ingreso: revisa el RUC y la clave del portal en Ajustes") from e
            raise PortalError(f"no se pudo iniciar sesión: {str(e)[:200]}") from e

    # ---------- ayudas ----------
    def _pick(self, base_id: str, text: str, exact: bool = False) -> None:
        """Elige una opción de un selectOneMenu de PrimeFaces (el <select> real está oculto).

        Las opciones pueden cargarse por ajax tras otra elección y esa recarga cierra la lista:
        primero se espera a que la opción exista en el DOM, y recién entonces se abre y se elige.
        Las listas usan <li> o <tr>, ambos con la clase ui-selectonemenu-item.
        """
        page = self.page
        pattern = re.compile(rf"^\s*{re.escape(text)}\s*$" if exact else re.escape(text), re.I)
        item = page.locator(f'[id="{base_id}_panel"] .ui-selectonemenu-item').filter(has_text=pattern).first
        item.wait_for(state="attached")
        for intento in range(3):  # si la página aún inicia, el primer clic puede no abrir la lista
            _id(page, base_id).click()
            try:
                item.wait_for(state="visible", timeout=4000)
                break
            except PlaywrightError:
                if intento == 2:
                    raise
                page.keyboard.press("Escape")
        item.click()
        self._settle()

    def _settle(self) -> None:
        """Espera a que termine la recarga (ajax) que el portal lanza tras cada cambio; si no, borra lo siguiente."""
        try:
            self.page.wait_for_load_state("networkidle", timeout=5000)
        except PlaywrightError:
            pass

    def _fill(self, element_id: str, value: str) -> None:
        loc = _id(self.page, element_id)
        loc.fill(value)
        loc.press("Tab")
        self._settle()

    def _fill_checked(self, element_id: str, value: str) -> None:
        """Llena un campo y comprueba que el portal lo conservó; la recarga puede borrarlo. 3 intentos."""
        loc = _id(self.page, element_id)
        for _ in range(3):
            self._fill(element_id, value)
            if loc.input_value().strip() == value.strip():
                return
            self.page.wait_for_timeout(800)
        raise PortalError(f"el portal no conservó el dato del campo {element_id.split(':')[-1]}")

    def _read_total(self) -> Decimal:
        body = self.page.locator("body").inner_text()
        m = re.search(r"Valor a pagar:?\s*\$?\s*([\d.,]+)", body, re.I)
        if not m:
            raise PortalError("no se encontró 'Valor a pagar' en la pantalla")
        return parse_portal_amount(m.group(1))

    # ---------- Portal protocol ----------
    def fill_invoice(self, inv: Invoice, s: Settings) -> Decimal:
        page = self.page
        self._current = inv
        try:
            page.goto(INICIO_URL)  # siempre un formulario nuevo, nunca datos de la factura anterior
            page.locator(FACTURA_LINK).first.click()
            _id(page, COMPRADOR_RUC).wait_for()
            self._settle()

            self._pick(ESTABLECIMIENTO, s.establecimiento)
            self._pick(PUNTO_EMISION, s.punto_emision, exact=True)

            self._fill(COMPRADOR_RUC, inv.ruc)
            try:  # el portal completa la razón social de contribuyentes conocidos
                page.wait_for_function(
                    "id => document.getElementById(id) && document.getElementById(id).value.length > 0",
                    arg=COMPRADOR_RAZON, timeout=6000,
                )
            except PlaywrightError:
                self._pick(COMPRADOR_TIPO, "RUC" if len(inv.ruc) == 13 else "Cédula")
                self._fill(COMPRADOR_RAZON, inv.razon_social)
            self._settle()
            for element_id, value in ((COMPRADOR_DIR, inv.direccion), (COMPRADOR_TEL, inv.telefono),
                                      (COMPRADOR_MAIL, inv.correo)):
                if value:
                    self._fill_checked(element_id, value)

            code, _, name = s.producto.partition(" ")
            buscar = _id(page, PRODUCTO_BUSCAR)
            solo_codigo = re.compile(rf"^\s*{re.escape(code)}\s*$")
            fila = (page.locator(f'tr.ui-autocomplete-item[data-item-label="{name}"]')
                        .filter(has=page.locator("td").filter(has_text=solo_codigo)).first)
            self._settle()
            for intento in range(3):  # si el portal recargaba mientras se tecleaba, el texto se pierde: reintentar
                buscar.click()
                buscar.fill("")
                # Se busca por el código (único): por nombre el portal solo muestra 10 resultados y puede no salir.
                buscar.press_sequentially(code, delay=150)  # fill() no dispara el autocompletado
                try:
                    fila.wait_for(state="visible", timeout=6000)
                    break
                except PlaywrightError:
                    if intento == 2:
                        raise
            fila.click()
            _id(page, FILA_CANTIDAD).wait_for()
            self._fill(FILA_CANTIDAD, "1")
            self._fill(FILA_PRECIO, fmt_money(inv.subtotal))
            self._fill(FILA_DESCUENTO, "0")

            total = self._read_total()

            _id(page, PAGO_ANADIR).click()
            self._pick(PAGO_COMBO, s.forma_pago)
            self._fill(PAGO_VALOR, fmt_money(payment_amount(inv.subtotal, total, s.pago_sobre)))
            self._fill_checked(PAGO_PLAZO, str(s.plazo_dias))
            self._pick(PAGO_TIPO_PLAZO, "Dias")
            # La recarga que sigue a elegir la unidad puede vaciar el plazo: se repone si hace falta.
            if _id(page, PAGO_PLAZO).input_value().strip() != str(s.plazo_dias):
                self._fill_checked(PAGO_PLAZO, str(s.plazo_dias))
            _id(page, PAGO_GUARDAR).click()
            _id(page, PAGO_FILA).wait_for()
            celdas = [c.strip() for c in _id(page, PAGO_FILA).locator("xpath=ancestor::tr").locator("td").all_inner_texts()]
            if str(s.plazo_dias) not in celdas:  # celda exacta: no confundir con un monto que contenga "30"
                raise PortalError(f"el plazo del pago no quedó guardado (fila: {celdas})")

            _id(page, CAMPO_ANADIR).click()
            _id(page, CAMPO_NOMBRE).fill(s.campo_adicional_nombre)
            _id(page, CAMPO_DESC).fill(inv.descripcion)
            _id(page, CAMPO_GUARDAR).click()
            _id(page, CAMPO_FILA).wait_for()

            return self._read_total()
        except PortalError:
            raise
        except PlaywrightError as e:
            raise PortalError(f"el portal no respondió como se esperaba: {str(e)[:200]}") from e

    def sign_and_send(self) -> tuple[Path, str]:
        page = self.page
        try:
            clave = get_firma_password(self.s.ruc)
            if not clave:
                raise PortalError("falta la clave de la firma electrónica en Ajustes")
            _id(page, FIRMAR).click()
            _id(page, FIRMA_CLAVE).wait_for()
            _id(page, FIRMA_CLAVE).fill(clave)
        except PortalError:
            raise
        except PlaywrightError as e:
            raise PortalError(f"no se abrió la firma: {str(e)[:200]}") from e

        # Desde aquí la factura puede quedar emitida: cualquier fallo es "verificar", nunca se reintenta.
        try:
            _id(page, FIRMA_ENVIAR).click()
            ride = page.locator("a", has_text="Ver RIDE").first
            try:
                ride.wait_for(state="visible", timeout=90000)
            except PlaywrightError:
                avisos = " | ".join(a.strip() for a in page.locator(".ui-growl-message").all_inner_texts())
                raise PostSignError(f"no apareció la confirmación del envío"
                                    f"{f' (el portal dijo: {avisos[:200]})' if avisos else ''}; verificar en el portal")
            resultado = parse_result(page.locator("body").inner_text())
            if resultado is None:
                raise PostSignError("el envío no mostró el número de comprobante; verificar en el portal")
            numero, _autorizacion = resultado
        except PostSignError:
            raise
        except Exception as e:  # noqa: BLE001 - tras firmar, cualquier error = verificar
            raise PostSignError(f"fallo después de enviar: {str(e)[:200]}") from e

        # La factura ya está emitida. Si el PDF falla, igual se marca "verificar" y se avisa claro.
        try:
            return self._download_pdf(ride.get_attribute("href") or "", numero), numero
        except Exception as e:  # noqa: BLE001
            raise PostSignError(f"factura {numero} emitida, pero no se pudo guardar el PDF "
                                f"({str(e)[:120]}); descárgalo con 'Ver RIDE' en el portal") from e

    def _download_pdf(self, href: str, numero: str) -> Path:
        """Baja el RIDE (PDF) con la misma sesión del navegador y lo guarda como '<número> <cliente>.pdf'."""
        if not href:
            raise ValueError("el enlace 'Ver RIDE' no trae dirección")
        url = urljoin(INICIO_URL, href).replace("http://", "https://", 1)
        resp = self._ctx.request.get(url)
        body = resp.body()
        if resp.status != 200 or not body.startswith(b"%PDF"):
            raise ValueError(f"respuesta inesperada del portal (estado {resp.status})")
        out = pdf_dir(self.s)
        out.mkdir(parents=True, exist_ok=True)
        descripcion = self._current.descripcion if self._current else ""
        target = unique_path(out, pdf_filename(descripcion, numero))
        target.write_bytes(body)
        return target

    def abort_invoice(self) -> None:
        try:
            self.page.goto(INICIO_URL)
        except PlaywrightError:
            pass

    def screenshot(self, name: str) -> Path:
        out = self.data_dir / "screenshots"
        out.mkdir(parents=True, exist_ok=True)
        path = out / f"{name}.png"
        try:
            self.page.screenshot(path=str(path), full_page=True)
        except PlaywrightError:
            pass
        return path
