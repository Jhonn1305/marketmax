"""Carrefour, paso 14: como llegan los precios y promos a la pagina.

La categoria cargar productos via intelligent-search de VTEX y no lo
interceptamos en el paso anterior (filtramos solo por palabras de promo).

Ahora se capturan TODAS las llamadas a product_search / products/search y se
mira:
  - que campos de promo trae cada producto (`PromotionTeasers`, `teasers`,
    `discountHighlights`, `PriceWithoutTaxes`...)
  - el HTML de la ficha, buscando como se muestra la oferta

Esto dice si la promo de Carrefour viene en el catalogo (y entonces no hace
falta un endpoint aparte) o si hay que buscar otra via.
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
SALIDA = Path(__file__).resolve().parent / "productos_crudos.json"
# Campos de VTEX que llevan informacion de promocion/descuento
CAMPOS_PROMO = ("PromotionTeasers", "teasers", "PromotionPrices", "discountHighlights",
                "priceWithoutTaxes", "PriceWithoutTaxes", "ListPrice", "Price",
                "discountPercentage", "Discount", "promotion", "itemsWithPromotion")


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
            if "product_search" in u or "products/search" in u:
                try:
                    cuerpo = await resp.text()
                except Exception:
                    cuerpo = ""
                capturado.append({"url": u[:200], "status": resp.status, "cuerpo": cuerpo})

        pag.on("response", al_responder)
        await pag.goto(f"https://{HOST}/almacen", wait_until="domcontentloaded", timeout=90000)
        await pag.wait_for_timeout(8000)

        # Capturar tambien el texto de la grilla: como se ve la promo en pantalla
        print("--- como se ve una tarjeta en pantalla ---")
        try:
            tarjetas = await pag.eval_on_selector_all(
                "[class*=product-summary], [class*=ProductCard], article",
                """els => els.slice(0,6).map(e => (e.innerText||'').replace(/\\s+/g,' ').trim().slice(0,180))""")
            for t in tarjetas:
                if t:
                    print(f"  {t}")
        except Exception as e:
            print(f"  error: {e}")

        await nav.close()

    print(f"\n{len(capturado)} llamadas de busqueda capturadas")
    for c in capturado[:2]:
        print(f"  [{c['status']}] {len(c['cuerpo']):>8} B {c['url'][:150]}")

    # Analizar el primero con productos
    for c in capturado:
        try:
            d = json.loads(c["cuerpo"])
        except ValueError:
            continue
        productos = d.get("products") or (d if isinstance(d, list) else None)
        if not productos:
            continue

        print(f"\n=== {len(productos)} productos; campos de primer producto ===")
        p0 = productos[0]
        print(f"  {sorted(p0.keys())}")

        item = (p0.get("items") or [{}])[0]
        s = (item.get("sellers") or [{}])[0]
        co = s.get("commertialOffer") or {}
        print(f"\n  commertialOffer:")
        for k in sorted(co.keys()):
            v = co[k]
            if isinstance(v, (list, dict)):
                print(f"    {k:26} {json.dumps(v, ensure_ascii=False)[:220]}")
            else:
                print(f"    {k:26} {v}")

        # Buscar cualquier campo con pinta de promo en TODO el producto
        print("\n  campos con pinta de promo (en todo el producto):")
        encontrados = {}

        def caminar(o, ruta=""):
            if isinstance(o, dict):
                for k, v in o.items():
                    if any(p.lower() in k.lower() for p in CAMPOS_PROMO):
                        encontrados[f"{ruta}.{k}"] = v
                    caminar(v, f"{ruta}.{k}")
            elif isinstance(o, list):
                for i, v in enumerate(o[:3]):
                    caminar(v, f"{ruta}[{i}]")

        caminar(p0)
        for k, v in list(encontrados.items())[:20]:
            print(f"    {k[:70]:70} {json.dumps(v, ensure_ascii=False)[:120]}")
        break

    SALIDA.write_text(json.dumps(capturado[:3], ensure_ascii=False, indent=1)[:400000],
                      encoding="utf-8")
    print(f"\nguardado {SALIDA.name}")


asyncio.run(main())
