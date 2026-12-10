@echo off
setlocal
title MarketMax - Tunel de Atomo

:: LEVANTA EL TUNEL PUBLICO HACIA EL PROXY DE ATOMO, SOLO.
::
:: Por que existe: Atomo le bloquea la IP a GitHub Actions (corta el puerto 443
:: por 3 a 19 minutos). Con este tunel, el pedido sale por esta PC, que tiene
:: IP de casa, y Atomo lo deja pasar.
::
:: El quick tunnel de Cloudflare da una URL NUEVA cada vez que arranca. Por eso
:: este script, ademas de levantarlo, sube la URL nueva a GitHub como secreto:
:: asi el workflow siempre apunta donde esta el tunel hoy. Sin esto la URL
:: vieja queda en GitHub y el proxy "deja de andar" sin motivo aparente.
::
:: Se puede programar al inicio de Windows (ver utils\TUNEL_ATOMO.md).

set "APP=%~dp0"
set "LOG=%APP%logs"
set "PY=D:\Python\python.exe"
if not exist "%PY%" set "PY=python"

if not exist "%LOG%" mkdir "%LOG%"

cd /d "%APP%"
"%PY%" -X utf8 -u "%APP%utils\tunel_atomo.py" >> "%LOG%\tunel_atomo.log" 2>&1
set "CODIGO=%ERRORLEVEL%"

echo [tunel atomo] %DATE% %TIME% codigo=%CODIGO%>> "%LOG%\actualizacion.log"
endlocal & exit /b %CODIGO%
