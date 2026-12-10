# -*- coding: utf-8 -*-
r"""Simular que un super quedo atras y ver que responde /api/actualizacion."""
import json
import shutil
import sqlite3
import urllib.request
from pathlib import Path

BASE = Path("D:/Escritorio/MARKETMAX")
DB = BASE / "db" / "marketmax.db"
COPIA = BASE / "tests" / "revision" / "_prueba_fechas.db"

# Se trabaja sobre una COPIA para no tocar la base real.
shutil.copy(DB, COPIA)
con = sqlite3.connect(COPIA)

# Simular que atomo no trajo nada los ultimos 3 dias
con.execute("DELETE FROM price_history WHERE store_id='atomo' AND date > '2026-12-06'")
con.commit()

filas = con.execute("""
    SELECT store_id, MAX(date) fecha, COUNT(*) puntos
    FROM price_history WHERE available=1 AND price>0
    GROUP BY store_id
""").fetchall()
con.close()

print("=== consulta con atomo atrasado 3 dias ===")
hoy = max(f[1] for f in filas)
for sid, fecha, puntos in filas:
    al_dia = fecha == hoy
    marca = "AL DIA" if al_dia else f"ATRASADO ({(__import__('datetime').date.fromisoformat(hoy) - __import__('datetime').date.fromisoformat(fecha)).days} dias)"
    print(f"   {sid:10} {fecha}  {puntos:>7} puntos  {marca}")

print()
print("=== que texto mostraria la pagina ===")


def dias(fecha, hoy):
    from datetime import date
    return (date.fromisoformat(hoy) - date.fromisoformat(fecha)).days


for sid, fecha, puntos in filas:
    d = dias(fecha, hoy)
    if d <= 0:
        corto, largo, viejo = "hoy", f"Datos de hoy ({fecha})", False
    elif d == 1:
        corto, largo, viejo = "1 d", f"Datos de ayer ({fecha})", True
    else:
        corto, largo, viejo = f"{d} d", f"Datos de hace {d} días ({fecha})", True
    clase = "CHIP AMBAR" if viejo else "CHIP VERDE"
    print(f"   {sid:10} [{corto:>5}] {largo:32} {clase}")

COPIA.unlink()
print()
print("(base de prueba borrada)")
