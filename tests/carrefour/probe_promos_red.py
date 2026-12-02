"""Carrefour, paso 13: donde vive de verdad la promo de Carrefour.

/_v/search-promotions da 404 en Carrefour: ese endpoint es de VEA/Jumbo, no de
todos los VTEX. Hay que buscar el propio.

Estrategia: abrir una ficha de producto con Playwright, interceptar TODO el
trafico XHR hacia VTEX y ver que endpoints de promocion/descuento se llaman y
que devuelven. Es el mismo metodo que funciono para descubrir cosas en VEA.

Endpoints VTEX candidatos a probar a mano tambien:
  /api/catalog_system/pub/products/search (ya conocido)
  /_v/private/graphql/v1
  /api/checkout/pub/orderForms/simulation   (trae "ratesAndBenefits"?)
  /api/catalog_system/pub/products/variations/{id}
"""
import asyncio
import base64
import json
import sys
import urllib.parse
import urllib.request
from pathlib import Path

from playwright.async_api import async_playwright

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

BASE = Path(__file__).resolve().parent.parent.parent
SALIDA = Path(__file__).resolve().parent / "interceptado.json"
HOST = "www.carrefour.com.ar"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0"


async def main():
    capturado = []
    async with async_playwright() as p:
        nav = await p.chromium.launch(headless=True)
        ctx = await nav.new_context(
            viewport={"width": 1400, "height": 900}, locale="es-AR",
            user_agent=("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"))
        pag = await ctx.new_page()

        async def al_responder(resp):
            u = resp.url
            if any(k in u for k in ("promotion", "promo", "benefit", "discount",
                                    "graphql", "simulation", "pricing")):
                try:
                    cuerpo = await resp.text()
                except Exception:
                    cuerpo = ""
                capturado.append({"url": u[:300], "status": resp.status,
                                  "bytes": len(cuerpo), "cuerpo": cuerpo[:3000]})

        pag.on("response", al_responder)

        # Ir a una categoria que tiene ofertas fuertes
        url = f"https://{HOST}/almacen"
        print(f"abriendo {url} ...")
        await pag.goto(url, wait_until="domcontentloaded", timeout=90000)
        await pag.wait_for_timeout(9000)

        # Scrollear para disparar carga de productos
        for _ in range(4):
            await pag.mouse.wheel(0, 1400)
            await pag.wait_for_timeout(1800)

        await nav.close()

    print(f"\n{len(capturado)} respuestas de interes:")
    vistos = set()
    for c in capturado:
        clave = c["url"].split("?")[0]
        if clave in vistos:
            continue
        vistos.add(clave)
        print(f"\n  [{c['status']}] {c['bytes']:>8} B  {c['url']}")
        print(f"      {c['cuerpo'][:300]!r}")

    SALIDA.write_text(json.dumps(capturado, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\nguardado {SALIDA.name}")


asyncio.run(main())
