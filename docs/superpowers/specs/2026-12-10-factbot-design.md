# FactBot — diseño

Fecha: 2026-12-10

## Intención
La mamá del usuario emite facturas electrónicas en el portal del SRI (Ecuador), a veces 4 o más seguidas. Cada una repite el mismo proceso manual. FactBot es una app local de escritorio donde se cargan los datos de varias facturas y un robot las emite una por una en el portal, con el mismo flujo que ella sigue hoy. El objetivo es ahorrar tiempo y cansancio.

## Objetivos
- Cargar N facturas (cliente, producto/s, valor, forma de pago) y emitirlas en lote.
- Flujo idéntico al manual: login con RUC y clave → nueva factura → datos de emisión, cliente, producto, valor, forma de pago → firmar → descargar PDF.
- Usable por una persona no técnica (ella u otra persona); instalable en otra PC.
- Todo local: RUC, clave y firma nunca salen del equipo.

## No objetivos
- No usar los servicios web del SRI ni generar XML propio (enfoque B descartado).
- No cambiar la configuración de emisión de ella en el SRI.
- No servidor, nube ni multiusuario.
- No contabilidad, reportes ni notas de crédito (por ahora).

## Anti-objetivos (fallar aunque "funcione")
- Emitir una factura duplicada o equivocada. Una factura firmada es un documento tributario real.
- Guardar claves en texto plano o en el repositorio.
- Seguir adelante a ciegas cuando el portal cambia o falla.

## Restricciones
- Windows, Python. Usa el Chrome ya instalado de ella (Playwright con `channel="chrome"`), no un navegador aparte.
- El login puede tener captcha: se resuelve a mano y el robot continúa.
- El flujo real del portal debe mapearse en vivo con ella logueada antes de escribir selectores.

## Approaches considerados
- **A. Automatizar el portal con Playwright (elegido).** Mismo flujo de hoy, sin trámites con el SRI. Costo: depende de la pantalla del portal.
- **B. Servicios web del SRI con XML firmado.** Más estable y rápido, pero hay que implementar la firma XAdES y puede exigir cambiar su modo de emisión. Descartado por ahora.
- Variante de A con login asistido (ella entra a mano y el robot sigue): adoptada como respaldo si hay captcha.

## Diseño (decidido por el usuario: enfoque A)
1. **Cola de facturas.** El usuario agrega facturas en una ventana: cliente, producto(s), cantidad/valor, forma de pago. Cada factura tiene estado: pendiente, emitida, error, o "verificar" (ver abajo).
2. **Robot.** Abre Chrome con un perfil propio de FactBot (la sesión se conserva), entra al portal, y por cada factura pendiente recorre el flujo hasta firmar y guardar el PDF.
3. **Firma.** Se hace con el mecanismo que el portal ya usa para ella (el mapeo en vivo dirá si pide clave del .p12 en cada firma).

## Entrada de datos (definido con el usuario)
Las facturas llegan por WhatsApp (de "Contacto") en bloques de 3 mensajes por factura, p. ej.:
```
Facturas de María Pérez (1)  /  Subtotal: $976,07  IVA: $146,41  Total: $1.122,48
A nombre de: <razón social> / Ruc / Teléfono / Dirección / Correo
En otros pagos del sistema financiero / Concepto: servicios prestados / Descripción: Dpto 201 A.B.C
```
- La persona **pega todos los mensajes juntos**; un parser separa una factura por cada bloque "A nombre de:" y asocia subtotal/total/descripción.
- **Pantalla de revisión editable** antes de emitir; campos faltantes (p. ej. correo) quedan marcados y bloquean esa factura.
- **Ajustes fijos** (una sola vez): forma de pago "Otros con utilización del sistema financiero", plazo 30 días (del manual; a confirmar), producto "0002 SERVICIOS PRESTADOS", IVA 15 %, establecimiento 001, punto de emisión 100.
- Subtotal del mensaje = precio unitario × 1. IVA y total del mensaje no se escriben: se **comparan** con el total que calcula el portal; si difieren, el robot se detiene antes de firmar.
- Validaciones previas: correo con formato válido; monto de pago no mayor al total (el manual muestra ambos errores en el portal).
- Flujo del portal documentado en `manual.docx` (login RUC+clave sin captcha, 32 pasos con capturas). La firma parece automática al pulsar "Firmar y enviar" (a confirmar).

## Mis decisiones (tómalas como propuestas)
- **Interfaz: ventana de escritorio con Tkinter**, empaquetada como .exe con PyInstaller, para que no necesite instalar Python. Es sencilla de usar y de copiar a otra PC.
- **Catálogo local de clientes y productos** (SQLite o JSON), para no reescribir los datos cada vez.
- **Secretos en el Administrador de credenciales de Windows** (librería keyring); nunca en archivos ni en git.
- **Modo prueba:** llena todo y se detiene antes de firmar, para que ella revise la primera vez.
- **Seguridad ante errores:** si algo falla antes de firmar, la factura vuelve a "error" y se puede reintentar. Si falla *después* de firmar o pulsar emitir, se marca "verificar", se guarda captura de pantalla y **no se reintenta automáticamente**, para evitar duplicados.
- **Registro:** cada emisión guarda fecha, cliente, valor y ruta del PDF en un historial local.

## Lo que queda al constructor
- Selectores y espera de elementos, tras mapear el portal en vivo.
- Estructura de módulos, nombres de archivos, y tests (el robot se prueba contra el portal real en modo prueba; la lógica de cola y estados, con tests unitarios).
- Empaquetado y script de instalación.

## Riesgos abiertos
- Captcha o doble factor en el login.
- Cambios futuros en el portal del SRI (mantenimiento necesario).
- Que el portal permita IVA/tarifas o campos que este diseño aún no contempla; se descubren en el mapeo.
