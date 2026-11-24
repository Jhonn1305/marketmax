@echo off
setlocal
title MarketMax - Volver a IP automatica (DHCP)

:: Este script necesita permisos de administrador. Se auto-eleva.

net session >nul 2>&1
if errorlevel 1 (
    echo Pidiendo permisos de administrador...
    powershell -NoProfile -Command ^
      "Start-Process -FilePath '%~f0' -Verb RunAs"
    exit /b 0
)

echo ===================================================
echo    MARKETMAX - VOLVER A DHCP
echo ===================================================
echo.
echo La PC tiene la IP fija 192.168.1.46 puesta a mano
echo para que el .exe de MarketMax siempre la encuentre.
echo.
echo Este script borra esa IP fija y vuelve a pedirle
echo la direccion al router automaticamente (DHCP).
echo.
echo ATENCION: si despues la IP cambia, el .exe deja
echo de encontrar la PC y hay que recompilarlo.
echo.
echo Usalo solo si:
echo   - Aparece un conflicto de IP en la red
echo   - Cambiaste de router o de red
echo   - Queres dejar la PC como estaba antes
echo.
pause
echo.

powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0revertir_ip.ps1"

echo ===================================================
echo    LISTO
echo ===================================================
echo.
echo Si la IP nueva dice 192.168.1.46, el router te
echo devolvio la misma y el .exe sigue funcionando.
echo.
echo Si dice otra direccion, avisale a Juan para
echo recompilar el .exe con la IP nueva.
echo.
pause
