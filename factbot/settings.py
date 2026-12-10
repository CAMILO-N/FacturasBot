import json
from dataclasses import dataclass, asdict, field, fields, replace
from pathlib import Path

import keyring

SERVICE = "FactBot"


@dataclass
class Settings:
    ruc: str = ""
    establecimiento: str = "001"
    punto_emision: str = "100"
    producto: str = "0002 SERVICIOS PRESTADOS"
    iva_percent: int = 15
    forma_pago: str = "OTROS CON UTILIZACION DEL SISTEMA FINANCIERO"
    plazo_dias: int = 30
    # El pago se registra por el subtotal (sin IVA) o por el total (con IVA).
    pago_sobre: str = "subtotal"
    campo_adicional_nombre: str = "detalle"
    carpeta_pdf: str = ""  # vacío = la carpeta Descargas de Windows
    # Valores propios de cada emisor, por RUC (p. ej. su producto del catálogo): {"RUC": {"producto": "..."}}
    emisores: dict = field(default_factory=dict)
    portal_url: str = "https://facturadorsri.sri.gob.ec/portal-facturadorsri-internet/pages/inicio.html"


def _for_ruc(self: Settings, ruc: str) -> Settings:
    """Copia de los ajustes para emitir con otro RUC, con los valores propios de ese emisor."""
    return replace(self, ruc=ruc, **{k: v for k, v in self.emisores.get(ruc, {}).items()
                                     if k in {f.name for f in fields(Settings)} - {"ruc", "emisores"}})


Settings.for_ruc = _for_ruc  # type: ignore[attr-defined]


def load(path: Path) -> Settings:
    path = Path(path)
    if not path.exists():
        return Settings()
    data = json.loads(path.read_text(encoding="utf-8"))
    known = {f.name for f in fields(Settings)}
    return Settings(**{k: v for k, v in data.items() if k in known})


def save(s: Settings, path: Path) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(asdict(s), indent=2, ensure_ascii=False), encoding="utf-8")


def get_password(ruc: str) -> str | None:
    return keyring.get_password(SERVICE, ruc)


def set_password(ruc: str, password: str) -> None:
    keyring.set_password(SERVICE, ruc, password)


def get_firma_password(ruc: str) -> str | None:
    """Clave del certificado de firma electrónica (distinta de la clave del portal)."""
    return keyring.get_password(SERVICE, f"firma:{ruc}")


def set_firma_password(ruc: str, password: str) -> None:
    keyring.set_password(SERVICE, f"firma:{ruc}", password)


def downloads_dir() -> Path:
    """Carpeta Descargas del usuario (respeta si Windows la movió a otra ubicación)."""
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Explorer\Shell Folders") as k:
            return Path(winreg.QueryValueEx(k, "{374DE290-123F-4565-9164-ACA4D4B5D3E2}")[0])
    except Exception:  # noqa: BLE001 - sin registro (otro sistema) o clave ausente
        return Path.home() / "Downloads"


def pdf_dir(s: "Settings") -> Path:
    return Path(s.carpeta_pdf) if s.carpeta_pdf.strip() else downloads_dir()
