@echo off
title MarketMax - Actualizador
color 0B
echo ===================================================
echo    MARKETMAX - ACTUALIZACION Y REINICIO
echo ===================================================
echo.

echo [1/3] Cerrando servidor y terminal de logs anterior...
taskkill /F /IM node.exe >nul 2>&1
taskkill /F /FI "WINDOWTITLE eq MarketMax Logs" >nul 2>&1
echo    Entorno cerrado.

echo.
echo [2/3] Actualizando precios en la base de datos existente...
:: 🔥 Ya NO borramos la base de datos. Solo corremos load.py
D:\Python\python.exe -u "D:\Escritorio\MARKETMAX\db\load.py"
echo.

echo [3/3] Iniciando servidor Node en una nueva ventana...
cd /d "D:\Escritorio\MARKETMAX\app"
start "MarketMax Logs" cmd /k "npm.cmd start"

echo.
echo ===================================================
echo    ¡PROCESO COMPLETADO! 
echo    Tus reportes e historial estan a salvo.
echo    Esta ventana se cerrara en 3 segundos...
echo ===================================================
timeout /t 3 >nul
exit