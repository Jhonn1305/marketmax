@echo off
setlocal
title MarketMax - Ventana de Atomo

:: ABRE LA VENTANA DE ATOMO Y LA CIERRA CUANDO TODO TERMINO.
::
:: Que hace, en orden:
::   1. Despierta/utiliza la PC (la tarea que llama a este .bat tiene WakeToRun).
::   2. Abre la ventana: la PC NO se suspende mientras dure.
::   3. Levanta el proxy y el tunel, y publica la URL nueva en GitHub.
::   4. Consulta GitHub hasta ver la corrida del dia TERMINADA.
::   5. Recien ahi libera la PC para que se pueda suspender.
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
call :di "      (la PC no se suspende mientras tanto; tope 150 min)"
"%PY%" -X utf8 -u "%APP%scripts\ventana_atomo.py" >> "%LOG%\ventana_atomo.log" 2>&1

call :di "=== FIN VENTANA %DATE% %TIME% ==="
endlocal & exit /b 0

:: ---- :di = mostrar en la ventana Y guardar en el log ----
:di
echo %~1
echo %~1>>"%LOG%\ventana_atomo.log"
goto :eof
