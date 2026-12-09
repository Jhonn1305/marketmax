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

:: A la ventana y al log a la vez. Antes cada linea iba SOLO al archivo, asi
:: que la consola quedaba en blanco mientras la actualizacion trabajaba y no
:: habia forma de saber si seguia viva.
call :di "==================================================="
call :di "INICIO %DATE% %TIME%"
call :di "==================================================="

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

:: ---- 1. SCRAPING: todo en una sola cadena con reintentos ----
:: Antes esto eran 5 bloques sueltos: si VEA fallaba, la cadena MORIA y no se
:: actualizaba NADA. Y si una fuente fallaba a la mitad, se guardaba medio
:: catalogo y load.py marcaba miles de productos como "sin stock".
::
:: Ahora utils\cadena.py se encarga:
::   - un fallo NO corta la cadena: sigue con la etapa siguiente
::   - la etapa fallida se reintenta AL FINAL de la fila (2 intentos extra)
::   - cada scraper escribe a un temporal y solo lo consolida si termino bien,
::     asi un catalogo a medias nunca reemplaza al bueno
::   - COTO ademas reanuda: la proxima corrida pide solo las paginas que faltan
::   - si una etapa falla, sus dependientes se saltean (sin catalogo nuevo no
::     tiene sentido pedir promociones)
::   - deja el diagnostico en logs\cadena_<fecha>.log y .json
::   - la ultima etapa (informe) imprime el changelog del dia y el control de
::     integridad. Se ve ACa Y queda en el log.
call :di "[1/5] Scraping (VEA, COTO, Jumbo, Carrefour, Atomo) + carga..."
"%PY%" -u "%APP%utils\cadena.py" 2>&1 | "%PY%" -u "%APP%utils\duplicar.py" "%SALIDA%"
set "CADENA_CODIGO=%ERRORLEVEL%"
if not "%CADENA_CODIGO%"=="0" (
    call :di "   [AVISO] alguna etapa de la cadena fallo (codigo %CADENA_CODIGO%)."
    call :di "           Ver logs\cadena_*.log para el detalle. Se sigue con SEPA."
) else (
    call :di "   [OK] scraping y carga completos."
)

:: ---- 2. Certificacion SEPA (1/7 de los productos cada dia) ----
:: Es opcional: si SEPA no responde, la actualizacion sigue igual.
:: El ZIP de 320 MB se borra al terminar; no se guarda en el repo.
call :di "[2/5] Certificacion SEPA..."
"%PY%" -u "%APP%db\sepa.py" --verificar >> "%SALIDA%" 2>&1
if errorlevel 1 (
    call :di "   [AVISO] SEPA fallo: los precios quedan sin certificar hoy."
)

:: ---- 3. Historial de graficos + respaldo en GitHub ----
call :di "[3/5] Historial y respaldo..."
"%PY%" -u "%APP%db\export_history.py" >> "%SALIDA%" 2>&1

:: ---- 4. Paquete de datos para la PC de mama ----
:: Arma dist\marketmax-paquete.zip (datos.json + index.html + modo-local.js) y
:: lo publica como asset del GitHub Release del dia. La PC de mama lo baja sola
:: al abrir MarketMax.bat.
::
:: OJO: no se puede poner "%PY% build_paquete.py | duplicar.py" y despues mirar
:: errorlevel. En cmd, un pipe devuelve el codigo del ULTIMO comando
:: (duplicar.py), no el de Python: la falla se perdia y nunca salia el [AVISO].
:: Por eso primero corre y guarda el codigo, y recien despues duplica la salida.
call :di "[4/5] Paquete de datos..."
"%PY%" -u "%APP%utils\build_paquete.py" --publicar >> "%SALIDA%" 2>&1
set "PAQUETE_CODIGO=%ERRORLEVEL%"
"%PY%" -u "%APP%utils\duplicar.py" "%SALIDA%" < nul > nul 2>&1
if not "%PAQUETE_CODIGO%"=="0" (
    call :di "   [AVISO] no se pudo generar o publicar el paquete (codigo %PAQUETE_CODIGO%)."
    call :di "           Ver el final de logs\actualizacion.log."
) else (
    call :di "   [OK] paquete publicado en GitHub Releases."
)

:: ---- 5. Avisos de la campanita (Nivel 2) ----
:: Registra en la base que ofertas/bajas de hoy corresponden avisar.
:: Si el servidor no esta arriba, el script falla solo y anota el aviso:
:: no corta la actualizacion.
call :di "[5/5] Avisos de la campanita..."
"%PY%" -u "%APP%utils\avisos_diarios.py" >> "%SALIDA%" 2>&1
set "AVISOS_CODIGO=%ERRORLEVEL%"
if not "%AVISOS_CODIGO%"=="0" (
    call :di "   [AVISO] no se pudieron registrar los avisos."
)

:: ---- 5b. Telegram: mandar los avisos al grupo ----
:: Un mensaje por chat con lo del dia. Si no hay nada, no manda nada (un
:: mensaje vacio todos los dias hace que silencien el bot).
:: Va DESPUES de registrar: usa lo que quedo en alertas_enviadas.
:: El token y el chat_id salen de config.txt, que NO va al repo.
call :di "[5b] Avisos por Telegram..."
"%PY%" -u "%APP%utils\enviar_telegram.py" >> "%SALIDA%" 2>&1
if not "%ERRORLEVEL%"=="0" (
    call :di "   [AVISO] no se pudo mandar el mensaje de Telegram."
)
if errorlevel 1 (
    call :di "   [AVISO] no se pudieron registrar los avisos (el servidor esta arriba?)."
)

:: ---- 5c. Aviso si algo se ROMPIO o trajo menos que ayer ----
:: El 9/12 se descubrio que VEA perdia el 71% de la verduleria y nadie se
:: entero: el scraper salia con 0, traia 23k filas (numero que parecia sano) y
:: el filtro de EAN descartaba frutas y verduras en silencio. Esta etapa compara
:: contra la corrida anterior y avisa por Telegram. Nunca corta la actualizacion.
call :di "[5c] Control de roturas..."
"%PY%" -u "%APP%utils\avisar_roturas.py" >> "%SALIDA%" 2>&1
if not "%ERRORLEVEL%"=="0" (
    call :di "   [AVISO] no se pudo hacer el control de roturas."
)

:: El push NUNCA pide credenciales ni bloquea: si falla, queda anotado.
set "GIT_TERMINAL_PROMPT=0"
"%GIT%" add -A >> "%SALIDA%" 2>&1
"%GIT%" diff --cached --quiet
if errorlevel 1 (
    "%GIT%" commit -m "Datos %DATE:~-4%-%DATE:~3,2%-%DATE:~0,2% %TIME:~0,5%" >> "%SALIDA%" 2>&1
    "%GIT%" push origin master >> "%SALIDA%" 2>&1
    if errorlevel 1 (
        call :di "   [AVISO] No se pudo subir a GitHub. Revisar credenciales."
    ) else (
        call :di "   [OK] Respaldo subido a GitHub."
    )
) else (
    call :di "   [OK] Sin cambios: no se sube nada."
)

call :di "FIN %DATE% %TIME%"
:: Borrar el marcador libera la PC para que pueda volver a suspenderse.
del "%MARCADOR%" >nul 2>&1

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
call :di "[FIN] La PC puede suspenderse. Servidor y tunel quedan arriba."

:: El codigo de salida refleja si algo fallo (util para el Programador de
:: tareas). Se conserva el 0 de antes cuando todo anduvo bien.
if "%CADENA_CODIGO%"=="0" exit /b 0
call :di "FIN CON AVISOS: la cadena devolvio %CADENA_CODIGO%."
exit /b 1

:: ---- :di = mostrar en la ventana Y guardar en el log ----
:di
echo %~1
echo %~1>>"%SALIDA%"
goto :eof
