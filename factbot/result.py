"""Lectura de la pantalla que muestra el Facturador tras firmar y enviar."""
import re
from pathlib import Path

_NUM = re.compile(r"N[úu]mero de comprobante:\s*(\d{3}-\d{3}-\d{9})", re.I)
_AUT = re.compile(r"N[úu]mero de autorizaci[óo]n:\s*(\d{10,49})", re.I)


def parse_result(body: str) -> tuple[str, str] | None:
    """(número de comprobante, número de autorización) si la pantalla confirma el envío; si no, None."""
    num, aut = _NUM.search(body), _AUT.search(body)
    if not num or not aut:
        return None
    return num.group(1), aut.group(1)


def pdf_filename(descripcion: str, numero: str) -> str:
    """'Reporte <descripción>.pdf' (ej. 'Reporte Dpto 302 A.B.C.pdf'); sin descripción usa el número."""
    base = re.sub(r'[\\/:*?"<>|]+', " ", descripcion)
    base = re.sub(r"\s+", " ", base).strip()[:60].strip()
    return f"Reporte {base or numero}.pdf"


def unique_path(folder: Path, name: str) -> Path:
    """Si ya existe un archivo con ese nombre, agrega ' (2)', ' (3)'… para no pisarlo."""
    target = folder / name
    n = 2
    while target.exists():
        target = folder / f"{Path(name).stem} ({n}){Path(name).suffix}"
        n += 1
    return target


def session_ruc(body: str) -> str | None:
    """RUC con el que está abierta la sesión: el primer número de 13 dígitos del encabezado del portal."""
    m = re.search(r"\b(\d{13})\b", body[:400])
    return m.group(1) if m else None
