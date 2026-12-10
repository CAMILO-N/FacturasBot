# FactBot

Emite en el Facturador del SRI las facturas que te llegan por WhatsApp. Todo funciona en esta PC:
el RUC, la clave y la firma no salen de aquí.

## Requisitos
- Windows con **Google Chrome** instalado.
- Para usar el programa ya empaquetado: la carpeta `dist\FactBot` (no necesita Python).

## Primera vez
1. Abre FactBot → **Ajustes**: escribe el RUC, la **clave del portal** y la **clave de la firma electrónica**
   (son dos claves distintas). Quedan en el Administrador de credenciales de Windows, no en archivos.
2. Revisa los valores fijos (establecimiento 001, punto de emisión 100, producto, IVA 15 %, forma de pago, plazo 30 días).

## Cada vez
1. Pega todos los mensajes de WhatsApp en la caja de arriba → **Leer mensajes**.
2. Revisa la lista. ✔ = lista. ⚠ = falta algo (por ejemplo el correo): doble clic para completarlo.
3. La primera vez usa **Probar sin firmar**: llena la factura en Chrome y se detiene, para que revises.
4. **Emitir todas**: confirma y el robot emite una por una. No cierres Chrome mientras trabaja.

## Estados
- **pendiente**: aún no se emite. **emitida**: lista, con su número (ej. 001-100-000000078). El PDF se guarda en tu
  carpeta **Descargas** como `Reporte <descripción>.pdf` (ej. `Reporte Dpto 302.pdf`; si ya existe, agrega `(2)`).
  Doble clic en la fila lo abre para imprimirlo. Para guardarlo en otra carpeta, cambia `carpeta_pdf` en `data\settings.json`.
- **error**: no se emitió; corrige y vuelve a intentar.
- **verificar**: el robot pulsó firmar pero no pudo confirmar el resultado. **Revisa en el portal del SRI antes de
  volver a emitir**, para no duplicar la factura. FactBot nunca la reintenta solo.

## Si el SRI cambia el portal
Los identificadores de los campos están al inicio de `factbot/portal.py`. Para volver a mapearlos:
`python scripts/probe_portal.py`.

## Desarrollo
`pip install -e .[dev]`, `python -m pytest`, `python main.py`, y `.\build.ps1` para el .exe.
