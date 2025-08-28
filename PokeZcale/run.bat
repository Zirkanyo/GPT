@echo off
setlocal
set "ROOT=%~dp0"
set "VENV=%ROOT%\.venv"
if not exist "%VENV%\Scripts\python.exe" (
  echo Falta el entorno .venv. Ejecuta primero: instalar.bat
  pause & exit /b 1
)
"%VENV%\Scripts\python.exe" "%ROOT%\PokeScale.py"
