# -*- coding: utf-8 -*-
r"""Interceptar la API que usa /sucursales de Carrefour para ver las 33."""
import json

from playwright.sync_api import sync_playwright

llamadas = []
datos = {}

with sync_playwright() as p:
    nav = p.chromium.launch()
    pg = nav.new_page(viewport={"width": 1400, "height": 900})

    def on_response(res):
        url = res.url
        if any(k in url for k in ("sucursal", "store", "tienda", "pickup",
                                  "region")):
            try:
                cuerpo = res.text()
            except Exception:
                return
            llamadas.append((url, res.status, len(cuerpo)))
            if "mendoza" in cuerpo.lower() or "Mendoza" in cuerpo:
                datos[url] = cuerpo[:200000]

    pg.on("response", on_response)
    print("cargando /sucursales ...")
    pg.goto("https://www.carrefour.com.ar/sucursales",
            wait_until="networkidle", timeout=90000)
    pg.wait_for_timeout(6000)

    print()
    print("=== llamadas con 'store/sucursal/region' ===")
    for url, st, n in llamadas[:25]:
        print(f"   {st} {n:>8,}B  {url[:100]}")

    print()
    print(f"=== respuestas que mencionan Mendoza: {len(datos)} ===")
    for url, cuerpo in list(datos.items())[:3]:
        print(f"\n   {url[:100]}")
        print(f"   {cuerpo[:600]}")

    # tambien mirar el DOM
    texto = pg.inner_text("body")
    print()
    print(f"=== ¿la pagina renderiza las sucursales? ===")
    print(f"   'Mendoza' en el texto: {texto.count('Mendoza')}")
    print(f"   'Express': {texto.count('Express')}")
    print(f"   'Market': {texto.count('Market')}")
    print(f"   'Hipermercado': {texto.count('Hipermercado')}")
    print(f"   'MAXI': {texto.count('MAXI')}")

    nav.close()

json.dump([{"url": u, "status": s, "bytes": n} for u, s, n in llamadas],
          open("D:/Escritorio/MARKETMAX/tests/revision/_llamadas_carrefour.json",
               "w", encoding="utf-8"), indent=1)
