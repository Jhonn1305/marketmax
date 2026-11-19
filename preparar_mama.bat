@echo off
setlocal enabledelayedexpansion
title MarketMax - Preparar todo

set "APP=%~dp0"
cd /d "%APP%"

echo ===================================================
echo    PREPARACION DE MARKETMAX
echo ===================================================
echo.

:: ---- 1. Datos de red ----
echo [1/5] Leyendo datos de red de esta PC...
for /f "tokens=1,* delims==" %%a in ('D:\Python\python.exe "%APP%scripts\estado_red.py" 2^>nul') do set "%%a=%%b"
if not defined IP_LOCAL (
    echo        [ERROR] No pude leer la IP. Revisar Python.
    pause
    exit /b 1
)
echo        IP local:   %IP_LOCAL%
echo        MAC cable:  %MAC%
echo        IP publica: %IP_PUBLICA%
echo.

:: ---- 2. Tarea diaria 08:00 ----
echo [2/5] Programando actualizacion diaria a las 08:00...
powershell -NoProfile -ExecutionPolicy Bypass -File "%APP%scripts\configurar_tarea.ps1"
echo.

:: ---- 3. Guardian de encendido ----
echo [3/5] Instalando guardian de encendido...
powershell -NoProfile -ExecutionPolicy Bypass -File "%APP%scripts\configurar_guardian.ps1"
echo.

:: ---- 4. Carpeta para mama ----
echo [4/5] Preparando la carpeta para la PC de mama...
set "DEST=%APP%para_mama"
if exist "%DEST%" rmdir /s /q "%DEST%"
mkdir "%DEST%"

powershell -NoProfile -Command ^
  "$src='%APP%MiMama.bat'; $dst='%DEST%\MiMama.bat';" ^
  "$c = Get-Content -LiteralPath $src -Raw;" ^
  "$c = $c.Replace('IP_TU_PC_PLACEHOLDER','%IP_LOCAL%').Replace('MAC_PLACEHOLDER','%MAC%');" ^
  "Set-Content -LiteralPath $dst -Value $c -Encoding ASCII -NoNewline"
powershell -NoProfile -Command ^
  "$src='%APP%LEEME_para_mama.txt'; $dst='%DEST%\LEEME.txt';" ^
  "$c = Get-Content -LiteralPath $src -Raw;" ^
  "Set-Content -LiteralPath $dst -Value $c -Encoding UTF8 -NoNewline"
echo        Creado: %DEST%\MiMama.bat y LEEME.txt
echo.

:: ---- 5. Resumen ----
echo [5/5] Verificando...
sc query | findstr /i "MarketMax" >nul
schtasks /Query /TN "MarketMax - Actualizar" >nul 2>&1
if errorlevel 1 (echo        Tarea diaria: FUERA) else (echo        Tarea diaria: OK)
schtasks /Query /TN "MarketMax - Guardian" >nul 2>&1
if errorlevel 1 (echo        Guardian:     FUERA) else (echo        Guardian:     OK)
netstat -ano | findstr ":8765 .*LISTENING" >nul
if errorlevel 1 (echo        Puerto 8765:  cerrado) else (echo        Puerto 8765:  escuchando)
echo.

echo ===================================================
echo    LISTO
echo ===================================================
echo.
echo  Copia esta carpeta a la PC de mama (por USB o red):
echo      %DEST%
echo.
echo  Despues, en esa PC, doble clic en:
echo      MiMama.bat
echo.
echo  TE VA A PEDIR PERMISO DE WINDOWS la primera vez
echo  (porque hace una llamada de red). Es normal.
echo.
pause
