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
goto :apagar_todo

:fin_error
echo FIN CON ERROR %DATE% %TIME% >> "%SALIDA%"
del "%MARCADOR%" >nul 2>&1

:apagar_todo
:: La actualizacion no debe dejar NADA corriendo: ni servidor, ni tunel, ni
:: el bloqueo de suspension. El guardian lo levanta todo cuando tu mama abre
:: su archivo. Asi la PC puede volver a dormirse y no queda nada de fondo.
::
:: Solo se mata el node que corre server.js de MarketMax: un taskkill /IM
:: node.exe se llevaria por delante cualquier otro proyecto Node de la maquina.
echo [FIN] Cerrando servidor y tunel... >> "%SALIDA%"
powershell -NoProfile -Command "Get-CimInstance Win32_Process -Filter \"Name='node.exe'\" | Where-Object { $_.CommandLine -match 'server\.js' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }" >> "%SALIDA%" 2>&1
taskkill /F /IM cloudflared.exe >nul 2>&1
if exist "%APP%logs\url_publica.txt" del "%APP%logs\url_publica.txt" >nul 2>&1
echo [FIN] Todo cerrado. La PC ya puede suspenderse. >> "%SALIDA%"
exit /b 0
