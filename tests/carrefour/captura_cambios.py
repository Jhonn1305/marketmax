"""Captura: cinta de semaforos, header de la tabla y ventana de Ver mas."""
import asyncio
import json
import urllib.request
from pathlib import Path

from playwright.async_api import async_playwright

AQUI = Path(__file__).resolve().parent
API = "http://127.0.0.1:3000"


async def main():
    with urllib.request.urlopen(f"{API}/api/products?limit=40", timeout=60) as r:
        d = json.loads(r.read())
    # un producto con los 4 supers y otro con 2, para ver ambos casos
    p4 = next((x for x in d["rows"] if len(x.get("prices") or {}) == 4), d["rows"][0])
    p2 = next((x for x in d["rows"] if len(x.get("prices") or {}) == 2), d["rows"][1])

    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        pg = await b.new_page(viewport={"width": 1700, "height": 1050})
        await pg.goto(API + "/", wait_until="networkidle", timeout=90000)
        await pg.wait_for_timeout(2500)
        await pg.evaluate("() => { const m = document.querySelector('#auth-modal'); if (m) m.close(); }")
        await pg.wait_for_timeout(500)
        await pg.screenshot(path=str(AQUI / "1_pagina.png"))
        print("captura 1: pagina (cinta + header)")

        # Ver mas del producto con 4 supers
        await pg.evaluate("({ean,name}) => openDetails(ean,name)",
                          {"ean": p4["ean"], "name": p4["name"]})
        await pg.wait_for_timeout(3500)
        await pg.screenshot(path=str(AQUI / "2_vermas_4.png"))
        print(f"captura 2: Ver mas con 4 supers ({p4['ean']})")

        await pg.evaluate("() => document.getElementById('details-modal').close()")
        await pg.wait_for_timeout(600)
        await pg.evaluate("({ean,name}) => openDetails(ean,name)",
                          {"ean": p2["ean"], "name": p2["name"]})
        await pg.wait_for_timeout(3500)
        await pg.screenshot(path=str(AQUI / "3_vermas_2.png"))
        print(f"captura 3: Ver mas con 2 supers ({p2['ean']})")
        await b.close()


asyncio.run(main())
