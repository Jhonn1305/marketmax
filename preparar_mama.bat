@echo off
setlocal
title MarketMax - Preparar

set "APP=%~dp0"
cd /d "%APP%"

echo ===================================================
echo    PREPARACION DE MARKETMAX
echo ===================================================
echo.

:: 1. Datos de red de esta PC
echo [1/4] Leyendo datos de red...
for /f "tokens=1,* delims==" %%a in ('D:\Python\python.exe "%APP%scripts\estado_red.py" 2^>nul') do set "%%a=%%b"
echo        IP local:   %IP_LOCAL%
echo        MAC cable:  %MAC%
echo        IP publica: %IP_PUBLICA%
echo.

:: 2. Empaquetar lo que necesita la PC de mama
echo [2/4] Preparando carpeta para mama...
set "DEST=%APP%para_mama"
if not exist "%DEST%" mkdir "%DEST%"

copy /y "%APP%MiMama.bat" "%DEST%\MiMama.bat" >nul

:: Rellenamos los datos reales de red en la copia de mama
powershell -NoProfile -Command ^
  "$p='%DEST%\MiMama.bat'; $c=Get-Content $p -Raw;" ^
  "$c=$c -replace 'set \"IP_TU_PC=[^\"]*\"','set \"IP_TU_PC=%IP_LOCAL%\"';" ^
  "$c=$c -replace 'set \"MAC=[^\"]*\"','set \"MAC=%MAC%\"';" ^
  "Set-Content $p $c -Encoding ASCII"
echo        Listo: %DEST%\MiMama.bat
echo.

:: 3. Tarea programada diaria 08:00
echo [3/4] Programando actualizacion diaria a las 08:00...
schtasks /Delete /TN "MarketMax - Actualizar" /F >nul 2>&1
schtasks /Create /TN "MarketMax - Actualizar" ^
  /TR "\"%APP%actualizar.bat\"" ^
  /SC DAILY /ST 08:00 ^
  /RL HIGHEST /F >nul
if errorlevel 1 (
    echo        [ERROR] No se pudo crear la tarea. Ejecutar como administrador.
) else (
    powershell -NoProfile -Command ^
      "$s=Get-ScheduledTask -TaskName 'MarketMax - Actualizar';" ^
      "$s.Settings.WakeToRun=$true; $s.Settings.StartWhenAvailable=$true;" ^
      "$s.Settings.DisallowStartIfOnBatteries=$false; $s.Settings.ExecutionTimeLimit='PT3H';" ^
      "Set-ScheduledTask -TaskName 'MarketMax - Actualizar' -Settings $s | Out-Null"
    echo        OK: todos los dias a las 08:00
)
echo.

:: 4. Iniciar el guardian de encendido
echo [4/4] Iniciando guardian de encendido...
call "%APP%scripts\instalar_guardian.bat"
echo.

echo ===================================================
echo    LISTO
echo ===================================================
echo.
echo  En la PC de mama: copiar la carpeta
echo     %DEST%
echo  y ejecutar el archivo MiMama.bat de adentro.
echo.
pause
