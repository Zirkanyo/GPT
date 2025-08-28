@echo off
chcp 65001 >nul
title PokeScale — reset
echo Borrando entorno y artefactos...
setlocal
if exist .venv rmdir /s /q .venv
if exist build rmdir /s /q build
if exist dist rmdir /s /q dist
if exist __pycache__ rmdir /s /q __pycache__
if exist PokeScale.spec del /q PokeScale.spec
if exist config.json del /q config.json
echo Listo. Vuelve a ejecutar instalar.bat
pause
