"""Carrefour, paso 15: que endpoint usa la pagina para listar productos?

No hubo llamadas a product_search. VTEX ahora usa una API distinta
(`/_v/api/intelligent-search/...`) o graphql. Hay que verlo.

Se capturan TODAS las llamadas XHR/fetch (no solo las que parecen promo) y se
ordena por cuantas trae y su tamano, para identificar la de productos.
"""
import asyncio
import json
import sys
from pathlib import Path

from playwright.async_api import async_playwright

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HOST = "www.carrefour.com.ar"


async def main():
    llamadas = []
    async with async_playwright() as p:
        nav = await p.chromium.launch(headless=True)
        ctx = await nav.new_context(
            viewport={"width": 1400, "height": 900}, locale="es-AR",
            user_agent=("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"))
        pag = await ctx.new_page()

        async def al_responder(resp):
            rt = resp.request.resource_type
            if rt not in ("xhr", "fetch"):
                return
            try:
                cuerpo = await resp.text()
            except Exception:
                cuerpo = ""
            llamadas.append({"url": resp.url, "status": resp.status,
                             "tipo": rt, "bytes": len(cuerpo),
                             "json": cuerpo[:200000]})

        pag.on("response", al_responder)
        await pag.goto(f"https://{HOST}/almacen", wait_until="domcontentloaded", timeout=90000)
        await pag.wait_for_timeout(9000)
        for _ in range(3):
            await pag.mouse.wheel(0, 1500)
            await pag.wait_for_timeout(2000)
        await nav.close()

    print(f"{len(llamadas)} llamadas xhr/fetch\n")
    print("--- las mas grandes (candidatas a listado de productos) ---")
    for c in sorted(llamadas, key=lambda x: -x["bytes"])[:12]:
        ruta = c["url"].split("?")[0].replace(f"https://{HOST}", "")
        print(f"  {c['bytes']:>9} B [{c['status']}] {ruta[:110]}")

    # Buscar la que tenga productos con EAN / ean / itemId
    for c in sorted(llamadas, key=lambda x: -x["bytes"]):
        if "ean" not in c["json"].lower() and "itemId" not in c["json"]:
            continue
        print(f"\n=== {c['url'].split('?')[0][:150]} ({c['bytes']} B) ===")
        try:
            d = json.loads(c["json"])
        except ValueError:
            print("  no es JSON")
            continue
        print(f"  claves raiz: {list(d.keys()) if isinstance(d, dict) else type(d)}")
        prods = d.get("products") if isinstance(d, dict) else None
        if prods:
            p0 = prods[0]
            print(f"  {len(prods)} productos; claves: {sorted(p0.keys())}")
            item = (p0.get("items") or [{}])[0]
            print(f"  item claves: {sorted(item.keys())}")
            s = (item.get("sellers") or [{}])[0]
            co = s.get("commertialOffer") or {}
            print(f"  oferta: Price={co.get('Price')} ListPrice={co.get('ListPrice')} "
                  f"discountHighlights={co.get('discountHighlights')}")
            print(f"  teasers={json.dumps(p0.get('PromotionTeasers') or item.get('teasers'))[:300]}")
            print(f"  items.teasers={json.dumps(item.get('teasers'))[:300]}")
        break

    # Guardar la URL exacta de la mejor candidata
    Path(__file__).resolve().parent.joinpath("llamadas.json").write_text(
        json.dumps([{k: v for k, v in c.items() if k != "json"} for c in llamadas],
                   ensure_ascii=False, indent=1), encoding="utf-8")


asyncio.run(main())
