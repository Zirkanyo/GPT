@echo off
chcp 65001 >nul
title PokeScale: instalando deps, fuente y compilando el .exe
echo ============================================================
echo  PokeScale: preparando entorno y ejecutable .exe
echo ============================================================

:: 1) Python
where python >nul 2>&1
if errorlevel 1 (
    echo [Python] No se encontro Python en PATH. Intentando instalar via winget...
    where winget >nul 2>&1
    if errorlevel 1 (
        echo [winget] No esta disponible. Abre la pagina para instalar App Installer.
        start "" "ms-windows-store://pdp/?ProductId=9NBLGGH4NNS1"
        echo Cuando finalices la instalacion, vuelve a ejecutar este instalador.
        pause
        exit /b 1
    )
    winget install -e --id Python.Python.3.10
)

:: 2) Crear venv
if not exist ".venv" (
    python -m venv .venv
)
call .venv\Scripts\activate.bat

:: 3) Upgrade pip y deps
python -m pip install --upgrade pip wheel setuptools
python -m pip install -r requirements.txt

:: 4) Compilar EXE
set NAME=PokeScale
set ICON=icon.ico
pyinstaller --noconfirm --onefile --windowed --name %NAME% --icon %ICON% ^
 --exclude-module torch --exclude-module torchvision --exclude-module tensorflow ^
 --add-data "fonts;fonts" pokescale.py

if exist dist\%NAME%.exe copy /y "dist\%NAME%.exe" "%NAME%.exe" >nul

echo.
echo ============================================================
echo  Listo. Abriendo PokeScale.exe
echo ============================================================
start "" "%CD%\PokeScale.exe"
exit /b 0
