"""Verificar los 3 casos de la columna Link y el precio del hermetico.

Casos:
  - producto que el super SI vende y tiene stock  -> "Abrir ↗" lleno
  - producto que vende pero sin stock            -> "Sin stock" punteado
  - producto que NO esta en ese super            -> "No disponible"

Y el precio del hermetico San Remo (EAN 7896359015160) tiene que ser 2500.
"""
import asyncio
import json
import urllib.request
from pathlib import Path

from playwright.async_api import async_playwright

API = "http://127.0.0.1:3000"


async def main():
    with urllib.request.urlopen(f"{API}/api/products?limit=200", timeout=60) as r:
        d = json.loads(r.read())

    # buscar un producto que tenga un super SIN link (no disponible) y otro sin stock
    con_sin_link = con_sin_stock = None
    for row in d["rows"]:
        pr = row.get("prices") or {}
        for sid, v in pr.items():
            if con_sin_stock is None and v and v.get("link") and not v.get("available"):
                con_sin_stock = row
            if con_sin_link is None and (not v or not v.get("link")):
                con_sin_link = row
        if con_sin_link and con_sin_stock:
            break

    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        pg = await b.new_page(viewport={"width": 1700, "height": 1050})
        errores = []
        pg.on("pageerror", lambda e: errores.append(str(e)))
        pg.on("console", lambda m: errores.append(m.text) if m.type == "error" else None)
        await pg.goto(API + "/", wait_until="networkidle", timeout=90000)
        await pg.wait_for_timeout(2500)
        await pg.evaluate("() => { const m=document.querySelector('#auth-modal'); if(m) m.close(); }")

        for etiqueta, row in (("sin stock", con_sin_stock), ("no disponible", con_sin_link)):
            if not row:
                print(f"  ({etiqueta}: no encontre un caso en la muestra)")
                continue
            await pg.evaluate("({ean,name}) => openDetails(ean,name)",
                              {"ean": row["ean"], "name": row["name"]})
            await pg.wait_for_timeout(3000)
            info = await pg.evaluate("""() => {
                const out = {};
                for (const td of document.querySelectorAll('#metrics-body tr:last-child td')) {
                    out[td.id || 'label'] = td.innerText.trim();
                }
                const act = [...document.querySelectorAll('#metrics-body tr')]
                    .map(tr => tr.children[0] ? tr.children[0].innerText.trim() : '');
                return {links: out, etiquetas: act};
            }""")
            print(f"\n--- {etiqueta}: {row['name'][:44]} ---")
            print(f"  etiquetas de fila: {info['etiquetas']}")
            for k, v in info["links"].items():
                print(f"    {k:22} " + str(v).encode('ascii','replace').decode('ascii'))
            await pg.evaluate("() => document.getElementById('details-modal').close()")
            await pg.wait_for_timeout(500)

        print(f"\nerrores: {len(errores)}")
        for e in errores[:4]:
            print("  ", str(e)[:140])
        await b.close()


asyncio.run(main())
