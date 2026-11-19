@echo off
setlocal enabledelayedexpansion
title MarketMax - Generar EXE

:: Compila MarketMax.cs en un .exe con el config dentro.
:: Uso:  build_exe.bat <usuario>
::       build_exe.bat                    (pregunta el usuario)

:: %~dp0 termina en "\" (carpeta exe). Subimos un nivel y conservamos la barra:
::   APP = carpeta raiz + "\"
set "APP=%~dp0..\"
cd /d "%APP%"

set "CSC=C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
if not exist "%CSC%" set "CSC=C:\Windows\Microsoft.NET\Framework\v4.0.30319\csc.exe"
if not exist "%CSC%" (
    echo [ERROR] No encuentro el compilador de C# ^(csc.exe^).
    echo         Viene con Windows; proba en otra PC.
    pause
    exit /b 1
)

set "USUARIO=%~1"
if not defined USUARIO (
    echo Usuarios disponibles:
    D:\Python\python.exe "%APP%db\generar_acceso.py" --listar
    echo.
    set /p "USUARIO=Usuario para el exe: "
)
if not defined USUARIO (
    echo [ERROR] Hace falta un usuario.
    pause
    exit /b 1
)

echo.
echo ===================================================
echo    GENERANDO EXE PARA: %USUARIO%
echo ===================================================
echo.

:: ---- 1. Datos de red ----
echo [1/5] Leyendo datos de red...
for /f "tokens=1,* delims==" %%a in ('D:\Python\python.exe "%APP%scripts\estado_red.py" 2^>nul') do set "%%a=%%b"
echo        IP:  %IP_LOCAL%
echo        MAC: %MAC%

:: ---- 2. Codigo de acceso ----
echo.
echo [2/5] Generando codigo de acceso...
set "ACCESO="
for /f "usebackq delims=" %%C in (`D:\Python\python.exe "%APP%db\generar_acceso.py" --solo-codigo %USUARIO%`) do set "ACCESO=%%C"
if not defined ACCESO (
    echo        [ERROR] No se pudo generar. Verifica que el usuario exista.
    pause
    exit /b 1
)

:: ---- 3. config.txt temporal (se embebe, no se distribuye) ----
echo.
echo [3/5] Preparando configuracion interna...
set "TMPDIR=%TEMP%\mm_build"
if exist "%TMPDIR%" rmdir /s /q "%TMPDIR%"
mkdir "%TMPDIR%"

(
    echo # Generado automaticamente - no editar
    echo IP=%IP_LOCAL%
    echo PUERTO=8765
    echo MAC=%MAC%
    echo ACCESO=%ACCESO%
) > "%TMPDIR%\config.txt"

:: ---- 4. Icono (opcional, ayuda a que se vea "normal") ----
set "ICONO="
if exist "%APP%exe\MarketMax.ico" set "ICONO=/win32icon:%APP%exe\MarketMax.ico"

:: ---- 5. Compilar ----
echo.
echo [4/5] Compilando...
set "SALIDA=%APP%exe\MarketMax_%USUARIO%.exe"
if exist "%SALIDA%" del "%SALIDA%"

:: /target:exe = aplicacion de consola: muestra la ventana negra con el
:: progreso, igual que el .bat. Con /target:winexe no habria consola y el
:: usuario no veria nada.
"%CSC%" /nologo /target:exe /platform:anycpu /optimize+ ^
    /out:"%SALIDA%" ^
    /resource:"%TMPDIR%\config.txt",MarketMax.config.txt ^
    %ICONO% ^
    /reference:System.dll ^
    /reference:System.Core.dll ^
    /reference:System.Net.dll ^
    /reference:System.Windows.Forms.dll ^
    "%APP%exe\MarketMax.cs" > "%TMPDIR%\build.log" 2>&1

if errorlevel 1 (
    echo        [ERROR] Fallo la compilacion:
    type "%TMPDIR%\build.log"
    pause
    exit /b 1
)

if not exist "%SALIDA%" (
    echo        [ERROR] No se genero el exe.
    type "%TMPDIR%\build.log"
    pause
    exit /b 1
)

rmdir /s /q "%TMPDIR%"

:: ---- 6. Verificar ----
echo.
echo [5/5] Verificando...
for %%F in ("%SALIDA%") do echo        Archivo: %%~nxF  ^(%%~zF bytes^)

echo.
echo ===================================================
echo    LISTO
echo ===================================================
echo.
echo  Archivo generado:
echo      %SALIDA%
echo.
echo  Ese unico archivo ya lleva los datos adentro.
echo  Se puede mandar solo, sin la carpeta.
echo.
pause
