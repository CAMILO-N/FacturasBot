# Genera dist\FactBot\FactBot.exe (no incluye data\, claves ni firmas).
python -m PyInstaller --noconfirm --clean --noconsole --name FactBot `
  --collect-all playwright --hidden-import keyring.backends.Windows main.py
Write-Host "Listo: dist\FactBot\FactBot.exe  (copia la carpeta dist\FactBot completa a la otra PC)"
