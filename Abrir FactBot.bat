@echo off
rem Abre FactBot con el Python del entorno (sirve aunque Windows bloquee el .exe).
rem Si es la primera vez, ejecuta antes build.bat para crear el entorno.
cd /d "%~dp0"
if not exist ".venv\Scripts\pythonw.exe" (
    echo Falta el entorno. Ejecuta primero build.bat.
    pause
    exit /b 1
)
start "" ".venv\Scripts\pythonw.exe" main.py
