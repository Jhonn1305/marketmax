@echo off
setlocal enabledelayedexpansion
title MiMama - MarketMax
color 0B

:: ---------------------------------------------------------------
::  Doble clic en este archivo para obtener la direccion de MarketMax.
::  No hace falta editar nada.
:: ---------------------------------------------------------------

:: ==== DATOS DE TU PC (los completa preparar_mama.bat) ====
set "IP_TU_PC=IP_TU_PC_PLACEHOLDER"
set "MAC=MAC_PLACEHOLDER"
set "PUERTO_PIDE=8765"
set "URL_SERVIDOR=http://%IP_TU_PC%:3000"
:: =========================================================

echo.
echo  =====================================================
echo    M A R K E T M A X
echo  =====================================================
echo.
echo  Buscando la PC de Juan...
echo.

:: Si curl no esta instalado, Windows no muestra nada util: avisamos.
where curl >nul 2>&1
if errorlevel 1 (
    echo  [X] Este Windows no tiene "curl".
    echo      Viene con Windows 10 version 1803 o mas nueva.
    echo      Avisale a Juan.
    echo.
    pause
    exit /b 1
)

:: ---- PRUEBA 1: el servidor ya esta corriendo? ----
curl -s -m 3 -o nul "%URL_SERVIDOR%/api/stats"
if not errorlevel 1 (
    echo  [OK] El servidor ya estaba encendido.
    goto :obtener_url
)

:: ---- PRUEBA 2: el guardian esta escuchando? (PC suspendida) ----
curl -s -m 3 -o nul "http://%IP_TU_PC%:%PUERTO_PIDE%/ping"
if not errorlevel 1 (
    echo  [OK] La PC esta suspendida. Despertandola...
    curl -s -m 5 -o nul "http://%IP_TU_PC%:%PUERTO_PIDE%/encender"
    goto :esperar_servidor
)

:: ---- PRUEBA 3: PC apagada del todo ----
echo  [...]
echo  La PC parece estar apagada.
echo.
echo  Voy a intentar despertarla por la red (Wake-on-LAN).
echo  Esto solo funciona si la PC esta SUSPENDIDA o si el router
echo  permite despertarla estando apagada.
echo.
call :wake_on_lan
goto :esperar_servidor


:obtener_url
echo.
set "URL="
for /f "delims=" %%U in ('powershell -NoProfile -Command "try { (Invoke-RestMethod -Uri '%URL_SERVIDOR%/api/ping' -TimeoutSec 5).url } catch { }"') do set "URL=%%U"
if defined URL goto :mostrar_url

:: El servidor corre pero el tunel no: se le pide que lo levante.
echo  El servidor esta encendido pero falta el tunel publico.
echo  Pidiendole a la PC de Juan que lo levante...
echo.
curl -s -m 5 -o nul "http://%IP_TU_PC%:%PUERTO_PIDE%/tunel"
set /a INTENTOS=0
:tunel_loop
set /a INTENTOS+=1
if !INTENTOS! gtr 30 goto :sin_tunel
timeout /t 2 /nobreak >nul
set "URL="
for /f "delims=" %%U in ('powershell -NoProfile -Command "try { (Invoke-RestMethod -Uri '%URL_SERVIDOR%/api/ping' -TimeoutSec 5).url } catch { }"') do set "URL=%%U"
if defined URL goto :mostrar_url
<nul set /p "=."
goto :tunel_loop

:sin_tunel
echo.
echo.
echo  No pude levantar el tunel publico.
echo  Probablemente haya que revisar el router o cloudflared.
echo.
echo  Mientras tanto podes usar en la red de casa:
echo    %URL_SERVIDOR%
echo.
pause
exit /b 1


:mostrar_url
echo.
echo  =====================================================
echo    URL DE HOY:
echo.
echo    !URL!
echo  =====================================================
echo.
start "" "!URL!"
pause
exit /b 0


:esperar_servidor
echo  Esperando que arranque (hasta 90 segundos)...
echo.
set /a INTENTOS=0
:esperar_loop
set /a INTENTOS+=1
if !INTENTOS! gtr 45 goto :no_arranco
timeout /t 2 /nobreak >nul
curl -s -m 3 -o nul "%URL_SERVIDOR%/api/stats"
if not errorlevel 1 goto :obtener_url
<nul set /p "=."
goto :esperar_loop


:no_arranco
echo.
echo.
echo  [X] No pude encender la PC automaticamente.
echo.
echo  Que hacer:
echo    1. Si la PC esta APAGADA, hay que ir a prenderla a mano.
echo       (Solo se puede despertar sola desde SUSPENSION, salvo
echo        que el router permita WoL desde internet).
echo    2. Si la PC esta encendida pero no responde, avisale a Juan:
echo       el servidor no esta corriendo.
echo.
pause
exit /b 1


:: =============================================================
::  Envia el paquete magico de Wake-on-LAN
:: =============================================================
:wake_on_lan
powershell -NoProfile -Command ^
  "$mac='%MAC%'; $b=$mac.Split(':') | ForEach-Object { [byte]('0x'+$_) };" ^
  "$p=[byte[]](1..6 | ForEach-Object { 255 }) + ($b * 16);" ^
  "foreach ($ip in @('%IP_TU_PC%','255.255.255.255')) {" ^
  "  try { $u=New-Object Net.Sockets.UdpClient; $u.EnableBroadcast=$true;" ^
  "    $u.Connect($ip,9); $u.Send($p,$p.Length) | Out-Null; $u.Close();" ^
  "    Write-Host ('   Enviado a ' + $ip) } catch { } }" 2>nul
exit /b 0
