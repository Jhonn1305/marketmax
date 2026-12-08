@echo off
REM ===================================================================
REM  MarketMax para la PC de mama.
REM  Doble clic y listo: baja los datos nuevos y abre la pagina.
REM ===================================================================
title MarketMax
setlocal

set "PY=D:\Python\python.exe"
if not exist "%PY%" set "PY=python"

cd /d "%~dp0"

echo.
echo  Abriendo MarketMax...
echo.

"%PY%" -X utf8 "%~dp0marketmax.py"
if errorlevel 1 (
    echo.
    echo  Algo salio mal. Revisa el mensaje de arriba.
    pause
)
