@echo off
setlocal enabledelayedexpansion
title MarketMax - Servidor + Tunel

set "APP=%~dp0"
set "LOG=%APP%logs"
set "URLFILE=%APP%logs\url_publica.txt"
set "RUNSERVER=%APP%logs\run_server.cmd"
set "RUNTUNNEL=%APP%logs\run_tunel.cmd"

echo ===================================================
echo    MARKETMAX - ARRANQUE
echo ===================================================
echo.

if not exist "%APP%app\server.js" (
    echo [ERROR] Este script tiene que estar en la raiz de MARKETMAX.
    echo         No encuentro:  %APP%app\server.js
    echo         Ubicacion actual: %APP%
    pause
    exit /b 1
)
if not exist "%APP%db\marketmax.db" (
    echo [ERROR] No encuentro la base: %APP%db\marketmax.db
    pause
    exit /b 1
)

set "CF="
if exist "C:\Program Files (x86)\cloudflared\cloudflared.exe" set "CF=C:\Program Files (x86)\cloudflared\cloudflared.exe"
if not defined CF if exist "C:\Program Files\cloudflared\cloudflared.exe" set "CF=C:\Program Files\cloudflared\cloudflared.exe"
if not defined CF (
    echo [ERROR] No encuentro cloudflared.
    echo         winget install --id Cloudflare.cloudflared
    pause
    exit /b 1
)

if not exist "%LOG%" mkdir "%LOG%"

echo [1/3] Liberando puerto 3000 y limpiando logs...
for /f "tokens=5" %%P in ('netstat -ano ^| findstr /r /c:":3000 .*LISTENING"') do taskkill /F /PID %%P >nul 2>&1
taskkill /F /IM cloudflared.exe >nul 2>&1
if exist "%LOG%\cloudflared.log" del "%LOG%\cloudflared.log" >nul 2>&1
if exist "%URLFILE%" del "%URLFILE%" >nul 2>&1
echo        OK

:: Generamos dos .cmd auxiliares para no pelear con comillas anidadas.
(
    echo @echo off
    echo cd /d "%APP%app"
    echo node server.js ^> "%LOG%\server.log" 2^>^&1
) > "%RUNSERVER%"

(
    echo @echo off
    echo "%CF%" tunnel --url http://127.0.0.1:3000 --no-autoupdate --metrics 127.0.0.1:20241 --logfile "%LOG%\cloudflared.log"
) > "%RUNTUNNEL%"

echo [2/3] Iniciando servidor Node...
start "MarketMax Server" /min cmd /c "%RUNSERVER%"

call :esperar
for /l %%i in (1,1,20) do (
    curl -fsS -m 2 http://127.0.0.1:3000/api/stats >nul 2>&1
    if not errorlevel 1 goto :srv_ok
    call :esperar
)
echo        [AVISO] No respondio en 20s. Ver: %LOG%\server.log
goto :tunel

:srv_ok
echo        OK - http://localhost:3000

:tunel
echo [3/3] Levantando tunel...
start "MarketMax Tunel" /min cmd /c "%RUNTUNNEL%"

set "PUBLIC="
:: cloudflared publica la URL en su endpoint de metricas (JSON). Es mas
:: confiable que leer el log, que cambia de formato entre versiones.
:: El catch vacio no imprime nada: si aun no esta lista, PUBLIC sigue vacio.
for /l %%i in (1,1,30) do (
    if not defined PUBLIC (
        call :esperar
        for /f "delims=" %%U in ('powershell -NoProfile -Command "try { $h=(Invoke-RestMethod -Uri 'http://127.0.0.1:20241/quicktunnel' -TimeoutSec 2).hostname; if ($h) { $h } } catch { }"') do (
            if not "%%U"=="" set "PUBLIC=https://%%U"
        )
    )
)

echo.
echo ===================================================
echo    LOCAL:    http://localhost:3000
if defined PUBLIC (
    echo !PUBLIC!> "%URLFILE%"
    echo    INTERNET: !PUBLIC!
) else (
    echo    INTERNET: no detectada - ver %LOG%\cloudflared.log
)
echo ===================================================
echo.
echo Esta ventana puede quedar abierta en segundo plano.
goto :eof

:esperar
ping -n 2 127.0.0.1 >nul 2>&1
goto :eof
