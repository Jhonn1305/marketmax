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

:: Se abren los TRES perfiles a proposito. Windows puede reclasificar la red
:: de casa como "Publica" al cambiar de router o al reinstalar, y si la regla
:: no cubre Publico el .exe deja de encontrar la PC sin ningun aviso.
:: Los puertos apuntan solo a la red local: internet sigue cerrado (tunel).
for %%P in (3000 8765) do (
    netsh advfirewall firewall delete rule name="MarketMax %%P" >nul 2>&1
    netsh advfirewall firewall add rule name="MarketMax %%P" ^
        dir=in action=allow protocol=TCP localport=%%P profile=any ^
        description="MarketMax - acceso desde la red local" >nul
    if errorlevel 1 (
        echo    [ERROR] No se pudo crear la regla del puerto %%P
    ) else (
        echo    [OK] Puerto %%P abierto (todos los perfiles)
    )
)

echo.
echo ===================================================
echo    LISTO
echo ===================================================
echo.
echo Los puertos quedan abiertos en los perfiles Dominio,
echo Privada y Publica, para que el .exe siga encontrando
echo la PC aunque Windows reclasifique la red.
echo.
echo Desde internet sigue todo cerrado: usa el tunel de
echo Cloudflare.
echo.
pause
