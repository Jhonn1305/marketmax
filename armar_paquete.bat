@echo off
setlocal
title MarketMax - Armar el paquete para mama
cd /d "%~dp0"

:: Arma dist\MarketMax-para-mama.zip con la version ACTUAL del proyecto.
:: Doble clic y esperar: al final dice si sirve para mandar o no.

set "PY=D:\Python\python.exe"
if not exist "%PY%" set "PY=python"

echo ===================================================
echo    MARKETMAX - ARMAR EL PAQUETE PARA MAMA
echo ===================================================
echo.

"%PY%" -X utf8 -u "%~dp0armar_paquete.py" %*
set "RC=%ERRORLEVEL%"

echo.
if "%RC%"=="0" (
    echo    LISTO. El archivo para mandar esta en:
    echo      dist\MarketMax-para-mama.zip
) else (
    echo    FALLO. Revisa los mensajes de arriba.
)
echo.
pause
endlocal & exit /b %RC%
