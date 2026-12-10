# -*- coding: utf-8 -*-
r"""Interceptar la API de sucursales de Carrefour sin esperar networkidle."""
import json

from playwright.sync_api import sync_playwright

llamadas = []
mendoza = {}

with sync_playwright() as p:
    nav = p.chromium.launch()
    pg = nav.new_page(viewport={"width": 1400, "height": 900})

    def on_response(res):
        url = res.url
        if not any(k in url for k in ("sucursal", "store", "tienda", "pickup",
                                      "region", "locator")):
            return
        try:
            cuerpo = res.text()
        except Exception:
            return
        llamadas.append((url, res.status, len(cuerpo)))
        if "endoza" in cuerpo:
            mendoza[url] = cuerpo

    pg.on("response", on_response)
    print("cargando /sucursales (domcontentloaded) ...")
    try:
        pg.goto("https://www.carrefour.com.ar/sucursales",
                wait_until="domcontentloaded", timeout=60000)
    except Exception as e:
        print(f"   goto: {e}")
    pg.wait_for_timeout(12000)

    print()
    print("=== llamadas relevantes ===")
    for url, st, n in llamadas[:30]:
        print(f"   {st} {n:>9,}B  {url[:96]}")

    print()
    print(f"=== respuestas con 'endoza': {len(mendoza)} ===")
    for url, cuerpo in list(mendoza.items())[:2]:
        print(f"\n   {url[:100]}")
        print(f"   {cuerpo[:500]}")

    texto = pg.inner_text("body")
    print()
    print("=== ¿la pagina muestra las sucursales? ===")
    for k in ["Mendoza", "Express", "Market", "Hipermercado", "MAXI"]:
        print(f"   '{k}': {texto.count(k)}")

    nav.close()

json.dump([{"url": u, "status": s, "bytes": n} for u, s, n in llamadas],
          open("D:/Escritorio/MARKETMAX/tests/revision/_llamadas_carrefour.json",
               "w", encoding="utf-8"), indent=1)

if mendoza:
    primero = list(mendoza.values())[0]
    open("D:/Escritorio/MARKETMAX/tests/revision/_carrefour_sucursales.json",
         "w", encoding="utf-8").write(primero)
    print("\nrespuesta guardada en _carrefour_sucursales.json")
