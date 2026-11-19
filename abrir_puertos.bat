@echo off
setlocal
title MarketMax - Abrir puertos en el firewall

:: Este script necesita permisos de administrador. Se auto-eleva.

net session >nul 2>&1
if errorlevel 1 (
    echo Pidiendo permisos de administrador...
    powershell -NoProfile -Command ^
      "Start-Process -FilePath '%~f0' -Verb RunAs"
    exit /b 0
)

echo ===================================================
echo    MARKETMAX - PERMISOS DE RED
echo ===================================================
echo.
echo Permite que la PC de mama (y cualquier equipo de la
echo red de casa) hable con el servidor y el guardian.
echo.

for %%P in (3000 8765) do (
    netsh advfirewall firewall delete rule name="MarketMax %%P" >nul 2>&1
    netsh advfirewall firewall add rule name="MarketMax %%P" ^
        dir=in action=allow protocol=TCP localport=%%P profile=private,domain ^
        description="MarketMax - acceso desde la red local" >nul
    if errorlevel 1 (
        echo    [ERROR] No se pudo crear la regla del puerto %%P
    ) else (
        echo    [OK] Puerto %%P abierto en la red local
    )
)

echo.
echo ===================================================
echo    LISTO
echo ===================================================
echo.
echo Solo abre los puertos en la red de casa (perfil privado).
echo Desde internet sigue todo cerrado: usa el tunel de Cloudflare.
echo.
pause
