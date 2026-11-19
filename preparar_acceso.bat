@echo off
setlocal enabledelayedexpansion
title MarketMax - Preparar acceso para una persona

set "APP=%~dp0"
cd /d "%APP%"

echo ===================================================
echo    MARKETMAX - PREPARAR ACCESO
echo ===================================================
echo.
echo  Genera una carpeta lista para copiar a la PC de
echo  otra persona. Incluye el acceso automatico.
echo.

:: ---- Nombre de la persona ----
set "PERSONA=%~1"
if not defined PERSONA (
    set /p "PERSONA=Nombre de la persona (ej. Mama): "
)
if not defined PERSONA (
    echo  [ERROR] Hace falta un nombre.
    pause
    exit /b 1
)

:: Limpiamos caracteres que no sirven como nombre de carpeta
set "PERSONA=%PERSONA: =_%"

echo.
echo  Persona: %PERSONA%
echo.

:: ---- Datos de red de esta PC ----
echo [1/4] Leyendo datos de red...
for /f "tokens=1,* delims==" %%a in ('D:\Python\python.exe "%APP%scripts\estado_red.py" 2^>nul') do set "%%a=%%b"
echo        IP local:  %IP_LOCAL%
echo        MAC cable: %MAC%
echo.

:: ---- Usuario y clave del sitio ----
echo [2/4] Cuenta de MarketMax para esta persona.
echo        (si todavia no existe, se crea desde la web con "Registrarse")
set "USUARIO=%PERSONA%"
set /p "USUARIO=Usuario [%PERSONA%]: "
set /p "CLAVE=Clave del sitio: "
if not defined CLAVE (
    echo        [AVISO] Sin clave: la pagina va a pedir login a mano.
)
echo.

:: ---- Carpeta de destino ----
echo [3/4] Generando la carpeta...
set "DEST=%APP%para_%PERSONA%"
if exist "%DEST%" rmdir /s /q "%DEST%"
mkdir "%DEST%"

copy /y "%APP%MarketMax.bat" "%DEST%\MarketMax.bat" >nul

(
    echo # Datos de conexion para MarketMax
    echo # No hace falta editar nada: esta todo puesto.
    echo IP=%IP_LOCAL%
    echo PUERTO=8765
    echo MAC=%MAC%
    echo USUARIO=%USUARIO%
    echo CLAVE=%CLAVE%
) > "%DEST%\config.txt"

(
    echo MARKETMAX - Como usarlo
    echo =======================
    echo.
    echo 1. Hace doble clic en MarketMax.bat
    echo 2. Espera unos segundos
    echo 3. Se abre la pagina sola en el navegador
    echo.
    echo La direccion CAMBIA cada dia: siempre hay que abrir
    echo MarketMax.bat, no guardar el link de antes.
    echo.
    echo Si aparece un mensaje de error, mandale una foto
    echo a Juan.
) > "%DEST%\LEEME.txt"

echo        Creado: %DEST%
echo.

:: ---- Recordatorio de firewall ----
echo [4/4] Comprobando permisos de red...
netsh advfirewall firewall show rule name="MarketMax 3000" >nul 2>&1
if errorlevel 1 (
    echo        [IMPORTANTE] Falta abrir los puertos.
    echo        Ejecuta una sola vez, como administrador:
    echo            abrir_puertos.bat
    echo        Sin eso, las otras PCs no pueden conectarse.
) else (
    echo        Puertos OK.
)

echo.
echo ===================================================
echo    LISTO
echo ===================================================
echo.
echo  Copia esta carpeta a la PC de %PERSONA%:
echo      %DEST%
echo.
echo  Adentro esta MarketMax.bat.
echo.
pause
