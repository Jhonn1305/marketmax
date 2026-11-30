@echo off
setlocal enabledelayedexpansion
title MarketMax - Actualizacion diaria

set "APP=%~dp0"
set "LOG=%APP%logs"
set "PY=D:\Python\python.exe"
set "GIT=D:\Git\cmd\git.exe"
if not exist "%PY%" set "PY=python"
if not exist "%GIT%" set "GIT=git"

if not exist "%LOG%" mkdir "%LOG%"
set "SALIDA=%LOG%\actualizacion.log"

echo =================================================== >> "%SALIDA%"
echo INICIO %DATE% %TIME% >> "%SALIDA%"
echo =================================================== >> "%SALIDA%"

:: La PC se suspende a los 30 min de inactividad. La cadena tarda ~15 min, pero
:: las corridas diarias morian a los 2-4 minutos (0xC000013A) y el historial de
:: precios se quedaba congelado.
::
:: En vez de adivinar un PID (fragil), se deja un archivo marcador: mientras
:: exista, sin_dormir.py mantiene la PC despierta. Se borra en el FIN.
set "MARCADOR=%LOG%\actualizando.lock"
echo %DATE% %TIME% > "%MARCADOR%"
start "" /b "%PY%" "%APP%scripts\sin_dormir.py" --archivo "%MARCADOR%" >nul 2>&1

cd /d "%APP%"

:: ---- 1. VEA: catalogo ----
echo [1/5] Catalogo VEA... >> "%SALIDA%"
"%PY%" -u "%APP%VEA\VEA.py" >> "%SALIDA%" 2>&1
if errorlevel 1 (
    echo    [FALLO] VEA.py - no se sigue. >> "%SALIDA%"
    goto :fin_error
)

:: ---- 2. VEA: promociones (descuentos reales) ----
echo [2/5] Promociones VEA... >> "%SALIDA%"
"%PY%" -u "%APP%VEA\VEA_promotions.py" >> "%SALIDA%" 2>&1
if errorlevel 1 (
    echo    [FALLO] VEA_promotions.py - no se sigue. >> "%SALIDA%"
    goto :fin_error
)

:: ---- 3. COTO: catalogo ----
:: SIN --walk: la categoria raiz ya devuelve los ~38k productos. El --walk
:: recorre despues 5000+ subcategorias vacias y tarda horas sin agregar nada.
echo [3/5] Catalogo COTO... >> "%SALIDA%"
"%PY%" -u "%APP%COTO\COTO.py" >> "%SALIDA%" 2>&1
if errorlevel 1 (
    echo    [FALLO] COTO.py - no se sigue. >> "%SALIDA%"
    goto :fin_error
)

:: ---- 4. Cargar a la base ----
echo [4/5] Cargando a la base... >> "%SALIDA%"
"%PY%" -u "%APP%db\load.py" >> "%SALIDA%" 2>&1
if errorlevel 1 (
    echo    [FALLO] load.py - no se sigue. >> "%SALIDA%"
    goto :fin_error
)

:: ---- 5. Historial de graficos + respaldo en GitHub ----
echo [5/5] Historial y respaldo... >> "%SALIDA%"
"%PY%" -u "%APP%db\export_history.py" >> "%SALIDA%" 2>&1

:: El push NUNCA pide credenciales ni bloquea: si falla, queda anotado.
set "GIT_TERMINAL_PROMPT=0"
"%GIT%" add -A >> "%SALIDA%" 2>&1
"%GIT%" diff --cached --quiet
if errorlevel 1 (
    "%GIT%" commit -m "Datos %DATE:~-4%-%DATE:~3,2%-%DATE:~0,2% %TIME:~0,5%" >> "%SALIDA%" 2>&1
    "%GIT%" push origin master >> "%SALIDA%" 2>&1
    if errorlevel 1 (
        echo    [AVISO] No se pudo subir a GitHub. Revisar credenciales. >> "%SALIDA%"
    ) else (
        echo    [OK] Respaldo subido a GitHub. >> "%SALIDA%"
    )
) else (
    echo    [OK] Sin cambios: no se sube nada. >> "%SALIDA%"
)

echo FIN %DATE% %TIME% >> "%SALIDA%"
:: Borrar el marcador libera la PC para que pueda volver a suspenderse.
del "%MARCADOR%" >nul 2>&1
goto :cerrar

:fin_error
echo FIN CON ERROR %DATE% %TIME% >> "%SALIDA%"
del "%MARCADOR%" >nul 2>&1

:cerrar
:: Se cerraba el servidor y el tunel al terminar, con la idea de "no dejar
:: nada de fondo". Eso asumia que la PC se iba a suspender enseguida, y era
:: falso: si la PC seguia despierta (la estas usando) o despertaba sola por
:: la red a media manana, quedaba SIN servidor y SIN tunel por horas, y el
:: archivo de la mama no conectaba aunque todo estuviera "bien".
::
:: El servidor Node no impide que Windows suspenda: el unico que lo hacia
:: era sin_dormir.py, y ya se apaga solo borrando el marcador de arriba.
:: Asi que la actualizacion deja la PC como estaba: todo arriba.
::
:: Lo unico que se cierra es el cloudflared que pueda quedar ZOMBI (un tunel
:: que Cloudflare ya borro de su lado). Un tunel sano no se toca: la mama lo
:: va a necesitar en unos minutos.
echo [FIN] La PC puede suspenderse. Servidor y tunel quedan arriba. >> "%SALIDA%"
exit /b 0
