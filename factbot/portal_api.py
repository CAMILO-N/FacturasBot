from decimal import Decimal
from pathlib import Path
from typing import Protocol

from factbot.models import Invoice
from factbot.settings import Settings


class PortalError(Exception):
    """Fallo antes de firmar: la factura no se emitió y se puede reintentar."""


class PostSignError(Exception):
    """Fallo después de pulsar 'Firmar y enviar': puede estar emitida; verificar a mano."""


class Portal(Protocol):
    def fill_invoice(self, inv: Invoice, s: Settings) -> Decimal: ...
    def sign_and_send(self) -> tuple[Path, str]: ...  # (ruta del PDF, número de comprobante)
    def abort_invoice(self) -> None: ...
    def screenshot(self, name: str) -> Path: ...
