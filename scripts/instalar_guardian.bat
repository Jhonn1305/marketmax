@echo off
setlocal
title MarketMax - Guardian de encendido

set "APP=%~dp0.."
set "TAREA=MarketMax - Guardian"

echo  Instalando el guardian que escucha peticiones de encendido...

schtasks /Delete /TN "%TAREA%" /F >nul 2>&1
schtasks /Create /TN "%TAREA%" ^
  /TR "\"D:\Python\python.exe\" \"%APP%\scripts\encender.py\"" ^
  /SC ONSTART ^
  /RL HIGHEST /F >nul

if errorlevel 1 (
    echo  [ERROR] No se pudo crear la tarea. Ejecutar como administrador.
    exit /b 1
)

:: Ademas permitir que la red despierte la placa de red
powershell -NoProfile -Command ^
  "powercfg /SETACVALUEINDEX SCHEME_CURRENT 238C9FA8-0AAD-41ED-83F4-97BE242C8F20 BD3B718A-0680-4D9D-8AB2-E1D2B4AC806D 1" 2>nul
powershell -NoProfile -Command "powercfg /SETACTIVE SCHEME_CURRENT" 2>nul

echo  [OK] Guardian instalado. Arranca solo con Windows.
echo       Escucha en el puerto 8765.
echo.
echo  ATENCION: para que la PC despierte estando suspendida, en el panel
echo  de energia debe estar permitido el "wake on magic packet" y la placa
echo  de red con "Descarga ARP" activada (ya lo esta).
exit /b 0
