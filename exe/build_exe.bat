@echo off
setlocal enabledelayedexpansion
title MarketMax - Generar EXE

:: Compila MarketMax.cs en UN solo .exe valido para cualquier persona.
:: Solo lleva la IP y la MAC de esta PC. No lleva usuario ni claves:
:: cada quien escribe su usuario y clave en la pagina.
::
:: Uso:  build_exe.bat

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

echo.
echo ===================================================
echo    GENERANDO EXE
echo ===================================================
echo.

:: ---- 1. Datos de red ----
echo [1/4] Leyendo datos de red...
for /f "tokens=1,* delims==" %%a in ('D:\Python\python.exe "%APP%scripts\estado_red.py" 2^>nul') do set "%%a=%%b"
echo        IP:  %IP_LOCAL%
echo        MAC: %MAC%
if not defined IP_LOCAL (
    echo        [ERROR] No pude leer la IP.
    pause
    exit /b 1
)

:: ---- 2. config.txt temporal (se embebe, no se distribuye) ----
echo.
echo [2/4] Preparando configuracion interna...
set "TMPDIR=%TEMP%\mm_build"
if exist "%TMPDIR%" rmdir /s /q "%TMPDIR%"
mkdir "%TMPDIR%"

(
    echo # Generado automaticamente - datos de red de la PC de Juan
    echo IP=%IP_LOCAL%
    echo PUERTO=8765
    echo MAC=%MAC%
) > "%TMPDIR%\config.txt"

:: ---- 3. Compilar ----
set "ICONO="
if exist "%APP%exe\MarketMax.ico" set "ICONO=/win32icon:%APP%exe\MarketMax.ico"

echo.
echo [3/4] Compilando...
set "SALIDA=%APP%exe\MarketMax.exe"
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

:: ---- 4. Verificar ----
echo.
echo [4/4] Verificando...
for %%F in ("%SALIDA%") do echo        Archivo: %%~nxF  ^(%%~zF bytes^)

echo.
echo ===================================================
echo    LISTO
echo ===================================================
echo.
echo  Archivo generado:
echo      %SALIDA%
echo.
echo  Es el MISMO para todas las personas: solo lleva la
echo  IP de esta PC. Cada uno escribe su usuario y clave
echo  en la pagina la primera vez.
echo.
pause
