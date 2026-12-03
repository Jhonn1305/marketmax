@echo off
title Monitor de precios - MarketMax
cd /d "D:\Escritorio\MARKETMAX\monitor"

echo Regenerando el visor...
D:\Python\python.exe ver.py --html
D:\Python\python.exe ver.py --csv >nul 2>&1

start "" "D:\Escritorio\MARKETMAX\monitor\monitor.html"

rem Muestra el resumen en la consola y espera, para que se pueda leer.
D:\Python\python.exe ver.py
echo.
echo ---------------------------------------------------------------
echo  El visor quedo abierto en el navegador (monitor.html).
echo  Esta ventana se puede cerrar.
echo ---------------------------------------------------------------
pause
