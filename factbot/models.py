from dataclasses import dataclass, field
from decimal import Decimal
from enum import Enum


class Status(str, Enum):
    PENDIENTE = "pendiente"
    EMITIENDO = "emitiendo"
    EMITIDA = "emitida"
    ERROR = "error"
    VERIFICAR = "verificar"


@dataclass
class Invoice:
    razon_social: str = ""
    ruc: str = ""
    telefono: str = ""
    direccion: str = ""
    correo: str = ""
    subtotal: Decimal = Decimal("0")
    iva: Decimal | None = None
    total: Decimal | None = None
    descripcion: str = ""
    status: Status = Status.PENDIENTE
    error: str = ""
    pdf_path: str = ""
    numero: str = ""  # número de comprobante, ej. 001-100-000000079
    emisor_ruc: str = ""  # RUC de quien emite (de "Mi Ruc:" en el mensaje); vacío = el de Ajustes
    issues: list[str] = field(default_factory=list)
    id: int | None = None
