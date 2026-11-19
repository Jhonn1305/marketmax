@echo off
setlocal enabledelayedexpansion
title MarketMax - Actualizador

set "APP=%~dp0"
set "PY=D:\Python\python.exe"
if not exist "%PY%" set "PY=python"

echo ===================================================
echo    MARKETMAX - ACTUALIZACION Y REINICIO
echo ===================================================
echo.

if not exist "%APP%db\marketmax.db" (
    echo [ERROR] No encuentro la base: %APP%db\marketmax.db
    pause
    exit /b 1
)

echo [1/3] Cerrando servidor anterior...
for /f "tokens=5" %%P in ('netstat -ano ^| findstr /r /c:":3000 .*LISTENING"') do taskkill /F /PID %%P >nul 2>&1
echo    OK.

echo.
echo [2/3] Recargando la base desde los catalogos...
"%PY%" -u "%APP%db\load.py"
if errorlevel 1 (
    echo    [ERROR] Fallo load.py. Ver el mensaje de arriba.
    pause
    exit /b 1
)
echo.

echo [3/3] Iniciando servidor + tunel...
call "%APP%arrancar.bat"
