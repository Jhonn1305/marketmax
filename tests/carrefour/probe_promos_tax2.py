"""Carrefour, paso 18: bajar getAllPromotionsAndTaxes COMPLETO y ver su forma.

La captura anterior se corto a 300 KB. Aca se guarda entera y se analiza la
estructura: si trae las promos con sus skus, se pueden bajar catalogo y
descuentos por separado sin depender de la grilla.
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
AQUI = Path(__file__).resolve().parent


async def main():
    capturado = {}
    async with async_playwright() as p:
        nav = await p.chromium.launch(headless=True)
        ctx = await nav.new_context(
            viewport={"width": 1400, "height": 900}, locale="es-AR",
            user_agent=("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"))
        pag = await ctx.new_page()

        async def al_responder(resp):
            if "_v/private/graphql/v1" not in resp.url or capturado:
                return
            try:
                cuerpo = await resp.text()
                d = json.loads(cuerpo)
            except Exception:
                return
            if "getAllPromotionsAndTaxes" not in (d.get("data") or {}):
                return
            capturado["url"] = resp.url
            capturado["post"] = resp.request.post_data
            capturado["cuerpo"] = cuerpo

        pag.on("response", al_responder)
        await pag.goto(f"https://{HOST}/almacen", wait_until="domcontentloaded", timeout=90000)
        await pag.wait_for_timeout(11000)
        await nav.close()

    if not capturado:
        print("no se capturo")
        return

    (AQUI / "promos_tax_completo.json").write_text(
        json.dumps(capturado, ensure_ascii=False), encoding="utf-8")
    print(f"guardado ({len(capturado['cuerpo'])} chars)")
    print(f"POST body: {capturado['post']}")

    nodo = json.loads(capturado["cuerpo"])["data"]["getAllPromotionsAndTaxes"]
    print(f"\ntipo: {type(nodo).__name__}")
    if isinstance(nodo, dict):
        for k, v in nodo.items():
            desc = f"lista[{len(v)}]" if isinstance(v, list) else type(v).__name__
            print(f"  {k}: {desc}")
            if isinstance(v, list) and v:
                print(f"    -> {json.dumps(v[0], ensure_ascii=False)[:500]}")
            elif isinstance(v, dict):
                print(f"    -> {json.dumps(v, ensure_ascii=False)[:500]}")
    elif isinstance(nodo, list):
        print(f"lista de {len(nodo)}; primero:")
        print(json.dumps(nodo[0], ensure_ascii=False, indent=1)[:900])


asyncio.run(main())
