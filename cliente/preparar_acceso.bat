@echo off
setlocal enabledelayedexpansion
title MarketMax - Preparar acceso para una persona

:: Vive en cliente\, pero los scripts y la base estan en la raiz del proyecto.
:: APP = raiz; CLIENTE = esta carpeta.
set "APP=%~dp0..\"
set "CLIENTE=%~dp0"
cd /d "%APP%"

echo ===================================================
echo    MARKETMAX - PREPARAR ACCESO
echo ===================================================
echo.
echo  Genera una carpeta lista para copiar a la PC de
echo  otra persona. La pagina se abre ya con su sesion.
echo.

:: ---- 1. Usuario ----
echo [1/5] Usuarios existentes:
D:\Python\python.exe "%APP%db\generar_acceso.py" --listar
echo.

set "USUARIO=%~1"
if not defined USUARIO (
    set /p "USUARIO=Usuario para esta persona: "
)
if not defined USUARIO (
    echo  [ERROR] Hace falta un usuario.
    pause
    exit /b 1
)

:: ---- 2. Codigo de acceso ----
echo.
echo [2/5] Generando codigo de acceso para "%USUARIO%"...
set "CODIGO="
for /f "usebackq delims=" %%C in (`D:\Python\python.exe "%APP%db\generar_acceso.py" --solo-codigo %USUARIO%`) do set "CODIGO=%%C"
if not defined CODIGO (
    echo  [ERROR] No se pudo generar el codigo.
    echo          Verifica que el usuario exista.
    pause
    exit /b 1
)
echo        Codigo generado para %USUARIO%.

:: ---- 3. Datos de red ----
echo.
echo [3/5] Leyendo datos de red...
for /f "tokens=1,* delims==" %%a in ('D:\Python\python.exe "%APP%scripts\estado_red.py" 2^>nul') do set "%%a=%%b"
echo        IP local:  %IP_LOCAL%
echo        MAC cable: %MAC%

:: ---- 4. Carpeta ----
echo.
echo [4/5] Generando la carpeta...
set "DEST=%APP%para_%USUARIO%"
if exist "%DEST%" rmdir /s /q "%DEST%"
mkdir "%DEST%"

copy /y "%CLIENTE%MarketMax.bat" "%DEST%\MarketMax.bat" >nul

(
    echo # Datos de conexion para MarketMax
    echo # Cada linea importa: no borrar ninguna.
    echo IP=%IP_LOCAL%
    echo PUERTO=8765
    echo MAC=%MAC%
    echo ACCESO=%CODIGO%
) > "%DEST%\config.txt"

(
    echo MARKETMAX - COMO USARLO
    echo =======================
    echo.
    echo 1. Doble clic en MarketMax.bat
    echo 2. Espera unos segundos
    echo 3. Se abre la pagina sola, ya con tu sesion
    echo.
    echo No hace falta escribir usuario ni clave: la pagina
    echo te reconoce sola.
    echo.
    echo La direccion CAMBIA cada dia: siempre hay que abrir
    echo MarketMax.bat, no guardar el link de antes.
    echo.
    echo Si sale un error, mandale una foto a Juan.
) > "%DEST%\LEEME.txt"

echo        Creado: %DEST%
echo.

:: ---- 5. Firewall ----
echo [5/5] Comprobando permisos de red...
netsh advfirewall firewall show rule name="MarketMax 3000" >nul 2>&1
if errorlevel 1 (
    echo        [IMPORTANTE] Falta abrir los puertos.
    echo        Ejecuta una sola vez, como administrador:
    echo            abrir_puertos.bat
) else (
    echo        Puertos OK.
)

echo.
echo ===================================================
echo    LISTO
echo ===================================================
echo.
echo  Copia esta carpeta a la PC de esa persona:
echo      %DEST%
echo.

:: ---- Extra: generar el .exe (uno solo, igual para todos) ----
echo  Tambien puedo generar el .exe unico de acceso.
echo  Ese archivo sirve para cualquier persona: no lleva usuarios.
set /p "HACER_EXE=Generar el .exe ahora? [s/N]: "
if /i "!HACER_EXE!"=="s" (
    echo.
    call "%APP%exe\build_exe.bat"
)
echo.
pause
