@echo off
setlocal
rem Genera dist\FactBot\FactBot.exe desde cero: crea el entorno, instala todo y empaqueta.
rem Doble clic para ejecutar. Solo necesita Python 3.12 o superior instalado.
cd /d "%~dp0"

where python >nul 2>&1
if errorlevel 1 (
    echo No se encontro Python. Instalalo desde https://www.python.org/downloads/ y marca "Add to PATH".
    pause
    exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
    echo [1/3] Creando entorno virtual...
    python -m venv .venv || goto :error
)

echo [2/3] Instalando dependencias...
".venv\Scripts\python.exe" -m pip install --upgrade pip --quiet || goto :error
".venv\Scripts\python.exe" -m pip install -e .[dev] --quiet || goto :error

echo [3/3] Empaquetando FactBot.exe...
".venv\Scripts\python.exe" -m PyInstaller --noconfirm --clean --noconsole --name FactBot ^
  --collect-all playwright --hidden-import keyring.backends.Windows main.py || goto :error

rem Quita la marca "descargado de Internet" de los archivos (si la carpeta vino en un zip o por correo),
rem para que Windows no bloquee el .exe ni sus archivos.
powershell -NoProfile -ExecutionPolicy Bypass -Command "Get-ChildItem -Recurse -File '.' | Unblock-File" >nul 2>&1

echo.
echo Listo: dist\FactBot\FactBot.exe
echo Abriendo FactBot...
call "Abrir FactBot.bat"
exit /b 0

:error
echo.
echo Algo fallo. Revisa el mensaje de arriba.
pause
exit /b 1
