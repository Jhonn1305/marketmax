# -*- coding: utf-8 -*-
"""Diagnostico: por que atomo no reporta en el monitor."""
import json
import sqlite3
import sys

sys.path.insert(0, r"D:\Escritorio\MARKETMAX\monitor")
import monitor  # noqa: E402

monitor.MADRE_DATOS = json.loads(monitor.MADRE.read_text(encoding="utf-8"))
con = sqlite3.connect(monitor.DB)
eans = list(monitor.MADRE_DATOS["base"]["atomo"].keys())
marcas = ",".join("?" * len(eans))
for ean, link in con.execute(
        f"SELECT ean, link FROM store_prices WHERE store_id='atomo' AND ean IN ({marcas})", eans):
    if link:
        monitor.ENLACES_ATOMO[ean] = link
con.close()

print(f"eans en la base base: {len(eans)}")
print(f"links cargados: {len(monitor.ENLACES_ATOMO)}")
faltan = [e for e in eans if e not in monitor.ENLACES_ATOMO]
if faltan:
    print(f"sin link: {len(faltan)} -> {faltan[:3]}")

r = monitor.una_pasada(["atomo"], None)
leidos = r.get("atomo") or {}
print(f"leidos: {len(leidos)}")
for k, v in list(leidos.items())[:3]:
    print("  ", k, v)
