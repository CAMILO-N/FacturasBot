# FactBot

Emite facturas electrónicas en el Facturador del SRI a partir de mensajes de texto con los datos de cada factura.
Todo funciona en esta PC: el RUC, la clave y la firma no salen de aquí.

## Requisitos
- Windows con **Google Chrome** instalado.
- Para usar el programa ya empaquetado: la carpeta `dist\FactBot` (no necesita Python).
- Para generarlo o abrirlo sin el .exe: **Python 3.12 o superior** (marca "Add to PATH" al instalarlo).

## Instalar y abrir
**`FactBot.bat`** (doble clic) es lo único que hay que usar:
- **La primera vez** crea el entorno `.venv`, instala las dependencias, genera `dist\FactBot\FactBot.exe` con
  PyInstaller, quita la marca de "descargado de Internet" y abre FactBot. Tarda unos minutos.
- **Las siguientes veces** solo abre FactBot.
- **Para reinstalar** (por ejemplo, después de actualizar el código), en una terminal: `FactBot.bat actualizar`.

FactBot se abre con el Python del entorno, así que funciona aunque Windows bloquee el .exe con *"Una directiva de
Control de aplicaciones bloqueó este archivo"* (Smart App Control bloquea programas sin firma digital, como los que
genera PyInstaller). El .exe sirve para llevarlo a otra PC sin Python: copia la carpeta `dist\FactBot` completa.

## Primera vez
1. Abre FactBot → **Ajustes**: escribe el RUC, la **clave del portal** y la **clave de la firma electrónica**
   (son dos claves distintas). Quedan en el Administrador de credenciales de Windows, no en archivos.
2. Revisa los valores fijos (establecimiento 001, punto de emisión 100, producto, IVA 15 %, forma de pago, plazo 30 días).

## Cada vez
1. Pega los mensajes en el cuadro superior → **Leer mensajes**. Cada factura debe incluir la línea `A nombre de:`.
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

## Varios emisores (varios RUC)
Si el mensaje trae un bloque como

```
Mi Ruc:
Nombre Apellido
1700000000002
```

FactBot emite esa factura con **ese RUC**: usa su propia sesión de Chrome (`data\profiles\<RUC>`), sus propias claves y
sus propios valores. Si el mensaje no trae "Mi Ruc", usa el RUC de Ajustes. La tabla muestra el emisor de cada factura.

- **Claves de cada emisor:** se guardan en el Administrador de credenciales, una por RUC. Desde la terminal
  (reemplaza `1700000000002` por el RUC real; no uses el texto `RUC_NUEVO`):
  ```
  python -c "import getpass,keyring; keyring.set_password('FactBot','1700000000002', getpass.getpass('Clave del PORTAL: '))"
  python -c "import getpass,keyring; keyring.set_password('FactBot','firma:1700000000002', getpass.getpass('Clave de la FIRMA: '))"
  ```
- **Valores propios de un emisor** (cada RUC tiene su propio catálogo de productos). En `data\settings.json`:
  ```json
  "emisores": { "1700000000002": { "producto": "010101 SERVICIOS PRESTADOS" } }
  ```
  El producto se busca por su **código** (el número antes del nombre). Lo que no se indique se hereda de Ajustes.
- **Seguridad:** tras entrar, el robot comprueba que el RUC de la sesión del portal sea el esperado; si no, se detiene.

## Si el SRI cambia el portal
Los identificadores de los campos están al inicio de `factbot/portal.py`. Para volver a mapearlos:
`python scripts/probe_portal.py`.

## Desarrollo
`pip install -e .[dev]`, `python -m pytest`, `python main.py`, y `FactBot.bat actualizar` (o `.\build.ps1`) para el .exe.
