@echo off
setlocal
title MarketMax - Cola de Atomo (cada hora)

:: PASO 5 (ver ESTADO_DEL_PROYECTO.md, seccion 40).
::
:: Atomo es el unico super que se bloquea por IP: el sitio corta el puerto 443
:: por 3 a 19 minutos. Este script lo reintenta CADA HORA hasta que trae datos
:: del dia. Las 8 reglas de corte las aplica utils\cola_atomo.py:
::
::   1. COMPLETO      ya hay datos de hoy           -> no hace nada
::   2. 24 HORAS      el intento salio bien         -> no hace nada
::   3. 12 INTENTOS   se agoto el dia               -> no hace nada
::   4. 3 BLOQUEOS    espera 3 horas, no 1          -> no hace nada
::   5. CONCURRENCIA  ya hay otro intento corriendo -> se descarta
::   6. PC ENCENDIDA  la PC manda: usa el proxy si hay
::   7. PROXY OK      corrio por el proxy y trajo   -> se da por bueno
::   8. FECHA AJENA   los datos no son de hoy       -> se descartan
::
:: Si la actualizacion diaria ya dejo los datos de hoy, este script termina en
:: menos de un segundo: no vuelve a pedir nada.
::
:: Para programarlo en Windows: ver utils\PROGRAMAR_TAREAS.md

set "APP=%~dp0"
set "LOG=%APP%logs"
set "PY=D:\Python\python.exe"
if not exist "%PY%" set "PY=python"

if not exist "%LOG%" mkdir "%LOG%"

cd /d "%APP%"
"%PY%" -u "%APP%utils\cola_atomo.py" --correr-ahora >> "%LOG%\cola_atomo.log" 2>&1
set "CODIGO=%ERRORLEVEL%"

:: Se replica al log grande para que todo quede en el mismo lado, como hace
:: actualizar.bat con la cadena.
if exist "%LOG%\actualizacion.log" (
    echo [cola atomo] %DATE% %TIME% codigo=%CODIGO%>> "%LOG%\actualizacion.log"
)

endlocal & exit /b %CODIGO%
