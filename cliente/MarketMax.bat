@echo off
setlocal enabledelayedexpansion
title MarketMax
color 0B

:: ---------------------------------------------------------------
::  Doble clic en este archivo para abrir MarketMax.
::
::  Cada persona tiene su propia copia de esta carpeta, con su
::  usuario y clave ya puestos en el archivo config.txt.
:: ---------------------------------------------------------------

set "CFG=%~dp0config.txt"
if not exist "%CFG%" (
    echo.
    echo  [X] Falta el archivo config.txt en esta carpeta.
    echo      Pedile a Juan la carpeta completa, no solo este archivo.
    echo.
    pause
    exit /b 1
)

:: Leemos los datos de conexion
set "IP_TU_PC="
set "PUERTO_PIDE="
set "ACCESO="
for /f "usebackq tokens=1,* delims==" %%a in ("%CFG%") do (
    set "k=%%a"
    set "v=%%b"
    if /i "!k!"=="IP" set "IP_TU_PC=!v!"
    if /i "!k!"=="PUERTO" set "PUERTO_PIDE=!v!"
    if /i "!k!"=="ACCESO" set "ACCESO=!v!"
)
set "URL_SERVIDOR=http://%IP_TU_PC%:3000"

if not defined IP_TU_PC (
    echo  [X] config.txt esta incompleto: falta la linea IP=
    echo.
    pause
    exit /b 1
)

echo.
echo  =====================================================
echo    M A R K E T M A X
echo  =====================================================
echo.
echo  Conectando...
echo.

where curl >nul 2>&1
if errorlevel 1 (
    echo  [X] Este Windows no tiene "curl".
    echo      Viene con Windows 10 version 1803 o mas nueva.
    echo      Avisale a Juan.
    echo.
    pause
    exit /b 1
)

:: ---- 1: servidor arriba? ----
curl -s -m 3 -o nul "%URL_SERVIDOR%/api/stats"
if not errorlevel 1 goto :listo

:: ---- 2: guardian responde? (PC suspendida) ----
curl -s -m 3 -o nul "http://%IP_TU_PC%:%PUERTO_PIDE%/ping"
if not errorlevel 1 (
    echo  [OK] La PC estaba suspendida. Despertandola...
    curl -s -m 5 -o nul "http://%IP_TU_PC%:%PUERTO_PIDE%/encender"
    goto :esperar
)

:: ---- 3: la PC contesta al ping? ----
ping -n 2 -w 1000 %IP_TU_PC% >nul 2>&1
if not errorlevel 1 goto :encendida_sin_servidor

:: ---- 4: no contesta: mandamos Wake-on-LAN ----
echo  [...]
echo  La PC no responde. Intentando despertarla...
echo.
call :wake_on_lan
goto :esperar


:listo
echo  [OK] Servidor encendido.
goto :obtener_url


:esperar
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


:obtener_url
echo.
set "URL="
for /f "delims=" %%U in ('powershell -NoProfile -Command "try { (Invoke-RestMethod -Uri '%URL_SERVIDOR%/api/ping' -TimeoutSec 5).url } catch { }"') do set "URL=%%U"

:: Una URL guardada no sirve si cloudflared no esta corriendo: responde 530.
:: Hay que comprobarla antes de abrirla.
::
:: Pero un fallo de DNS NO significa que el tunel este caido: Cloudflare
:: tarda hasta ~30 s en publicar el nombre de un tunel recien creado. Si es
:: la URL de un tunel que acaba de nacer, hay que darle tiempo, no rendirse.
set /a INTENTOS=0
:probar_url_guardada
set /a INTENTOS+=1
if !INTENTOS! gtr 16 goto :url_guardada_muerta
curl -s -m 10 -o nul "!URL!/api/stats"
if not errorlevel 1 goto :mostrar_url
echo  Publicando la direccion hasta que responda (!INTENTOS!/16)...
timeout /t 2 /nobreak >nul
goto :probar_url_guardada

:url_guardada_muerta
set "URL="
if defined URL goto :mostrar_url

echo  Falta el tunel publico. Pidiendoselo a la PC de Juan...
echo.
curl -s -m 120 -o nul "http://%IP_TU_PC%:%PUERTO_PIDE%/tunel"
set /a INTENTOS=0
:tunel_loop
set /a INTENTOS+=1
if !INTENTOS! gtr 30 goto :sin_tunel
timeout /t 2 /nobreak >nul
set "URL="
for /f "delims=" %%U in ('powershell -NoProfile -Command "try { (Invoke-RestMethod -Uri '%URL_SERVIDOR%/api/ping' -TimeoutSec 5).url } catch { }"') do set "URL=%%U"
if defined URL (
    curl -s -m 10 -o nul "!URL!/api/stats"
    if errorlevel 1 set "URL="
)
if defined URL goto :mostrar_url
<nul set /p "=."
goto :tunel_loop


:mostrar_url
echo.
echo  =====================================================
echo    URL DE HOY:
echo.
echo    !URL!
echo  =====================================================
echo.
echo  Abriendo la pagina...
if defined ACCESO (
    :: El codigo entra como sesion: no hay que escribir la clave.
    start "" "!URL!/?acceso=!ACCESO!"
) else (
    echo     (Va a pedir usuario y clave)
    start "" "!URL!"
)
timeout /t 8 /nobreak >nul
exit /b 0


:sin_tunel
echo.
echo.
echo  No pude levantar el tunel publico.
echo  Probablemente haya que revisar el router o cloudflared.
echo.
echo  Mientras tanto, en la red de casa:
echo    %URL_SERVIDOR%
echo.
pause
exit /b 1


:encendida_sin_servidor
echo.
echo  [X] La PC de Juan esta ENCENDIDA pero el servidor no responde.
echo.
echo  Probable causas:
echo    1. En la PC de Juan nunca se ejecuto "abrir_puertos.bat"
echo       (Windows bloquea las conexiones de la red de casa).
echo    2. El servidor se cayo.
echo.
echo  Avisale a Juan.
echo.
pause
exit /b 1


:no_arranco
echo.
echo.
echo  [X] No pude encender la PC automaticamente.
echo.
echo  Si la PC esta APAGADA del todo, hay que ir a prenderla a mano.
echo  Si esta encendida y no responde, avisale a Juan.
echo.
pause
exit /b 1


:: =============================================================
::  Paquete magico de Wake-on-LAN
:: =============================================================
:wake_on_lan
set "MAC="
for /f "usebackq tokens=1,* delims==" %%a in ("%CFG%") do (
    if /i "%%a"=="MAC" set "MAC=%%b"
)
if not defined MAC exit /b 0

powershell -NoProfile -Command ^
  "$mac='%MAC%'; $b=$mac.Split(':') | ForEach-Object { [byte]('0x'+$_) };" ^
  "$p=[byte[]](1..6 | ForEach-Object { 255 }) + ($b * 16);" ^
  "foreach ($ip in @('%IP_TU_PC%','255.255.255.255')) {" ^
  "  try { $u=New-Object Net.Sockets.UdpClient; $u.EnableBroadcast=$true;" ^
  "    $u.Connect($ip,9); $u.Send($p,$p.Length) | Out-Null; $u.Close();" ^
  "    Write-Host ('   Enviado a ' + $ip) } catch { } }" 2>nul
exit /b 0
