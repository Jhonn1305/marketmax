"""Cuantos productos tienen precio distinto entre la API y la web?

El mouse Logitech difiere ($20.900 en el scrape vs $19.000 en la ficha). Hay que
saber si es un caso aislado (el precio cambio en el dia) o si hay un sesgo
sistematico.

Se toma una muestra aleatoria de 20 productos del JSONL, se abre cada ficha con
el navegador y se compara el JSON-LD contra el precio guardado.
"""
import asyncio
import json
import random
import re
import sys
from pathlib import Path

from playwright.async_api import async_playwright

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

BASE = Path(__file__).resolve().parent.parent.parent
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")


def muestra(n=20):
    filas = []
    with (BASE / "CARREFOUR" / "carrefour_catalogo_v1.jsonl").open(encoding="utf-8") as f:
        for linea in f:
            if linea.strip():
                o = json.loads(linea)
                if o.get("available") and o.get("link") and o.get("price"):
                    filas.append(o)
    random.seed(7)
    return random.sample(filas, min(n, len(filas)))


async def main():
    filas = muestra(20)
    print(f"comparando {len(filas)} productos al azar contra la ficha\n")
    igual = distinto = noleido = 0
    difs = []
    async with async_playwright() as p:
        b = await p.chromium.launch()
        ctx = await b.new_context(locale="es-AR", user_agent=UA)
        pg = await ctx.new_page()
        for f in filas:
            try:
                await pg.goto(f["link"], wait_until="domcontentloaded", timeout=60000)
                await pg.wait_for_timeout(2200)
                html = await pg.content()
                m = re.search(r'"@type"\s*:\s*"Product".{0,3000}?"price"\s*:\s*"?([\d.,]+)"?',
                              html, re.S)
                if not m:
                    noleido += 1
                    continue
                web = float(m.group(1).replace(".", "").replace(",", "."))
                if abs(web - f["price"]) < 0.02:
                    igual += 1
                else:
                    distinto += 1
                    pct = (web - f["price"]) / f["price"] * 100
                    difs.append((f["name"], f["price"], web, pct))
            except Exception:
                noleido += 1
        await b.close()

    print(f"  iguales   : {igual}")
    print(f"  distintos : {distinto}")
    print(f"  no leidos : {noleido}")
    if difs:
        print("\n  diferencias (catalogo -> web):")
        for nom, cat, web, pct in difs:
            print(f"    {str(nom)[:44]:44} ${cat:>10,.0f} -> ${web:>10,.0f}  ({pct:+.1f}%)")
        prom = sum(p for _, _, _, p in difs) / len(difs)
        print(f"\n  diferencia promedio: {prom:+.2f}%")


asyncio.run(main())
