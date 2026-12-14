@echo off
setlocal
title MarketMax - Ventana de Atomo

:: ============================================================================
:: OBSOLETO (sección 61). NO CORRER.
::
:: Ya no hace falta: Átomo baja desde GitHub Actions por el túnel en 2 minutos
:: (medido), así que la PC no tiene que quedarse despierta esperando la corrida.
:: La tarea programada "MarketMax - Ventana Atomo" quedó DESHABILITADA.
::
:: Se deja el archivo sólo como referencia. Si alguien lo corre, no hace nada.
:: ============================================================================
echo Este script quedo OBSOLETO: Atomo ya se actualiza desde GitHub Actions.
echo La tarea programada esta deshabilitada. No hace falta correrlo.
pause
exit /b 0

:: ---- de aca para abajo, lo viejo (nunca se ejecuta) ----
::
:: POR QUE ASI Y NO CON UN HORARIO FIJO
:: Si se suspendiera por reloj, se puede suspender EN MEDIO de la corrida (una
:: corrida tarda ~25 min y varia). Y si se despierta tarde, el tunel no esta
:: vivo cuando cron-job.org dispara. La ventana se cierra por HECHO CONSUMADO
:: (corrida terminada), no por hora.
::
:: Tope duro: 150 minutos, para no dejar la PC prendida si GitHub no responde.

set "APP=%~dp0"
set "LOG=%APP%logs"
set "PY=D:\Python\python.exe"
if not exist "%PY%" set "PY=python"

if not exist "%LOG%" mkdir "%LOG%"

cd /d "%APP%"

call :di "=== VENTANA DE ATOMO %DATE% %TIME% ==="

:: 1. El tunel primero: es lo que necesita GitHub Actions.
call :di "[1/2] Tunel y proxy de Atomo..."
"%PY%" -X utf8 -u "%APP%utils\tunel_atomo.py" >> "%LOG%\ventana_atomo.log" 2>&1
if errorlevel 1 (
    call :di "   [AVISO] el tunel no se pudo levantar. Atomo ira directo."
) else (
    call :di "   [OK] tunel arriba y URL publicada en GitHub."
)

:: 2. La ventana: mantiene despierta hasta que la corrida termine.
call :di "[2/2] Esperando a que la corrida de Actions termine..."
call :di "      (la PC no se suspende mientras tanto)"
"%PY%" -X utf8 -u "%APP%scripts\ventana_atomo.py" >> "%LOG%\ventana_atomo.log" 2>&1

call :di "=== FIN VENTANA %DATE% %TIME% ==="
endlocal & exit /b 0

:: ---- :di = mostrar en la ventana Y guardar en el log ----
:di
echo %~1
echo %~1>>"%LOG%\ventana_atomo.log"
goto :eof
