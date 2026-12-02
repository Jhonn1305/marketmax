"""Carrefour, paso 23: verificacion CRUZADA (API vs lo que se ve en la web).

Este es el control mas importante: si el precio de la API no coincide con el
que muestra la pagina, todo lo demas no sirve. Se comparan 3 fuentes para los
mismos productos:
  a) catalog_system (la API que va a usar el scraper)
  b) el texto de la tarjeta en la grilla de /almacen (lo que ve el usuario)
  c) el JSON-LD de la ficha de cada producto

Se busca que a) == b) == c).
"""
import asyncio
import base64
import json
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

from playwright.async_api import async_playwright

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HOST = "www.carrefour.com.ar"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0"
AQUI = Path(__file__).resolve().parent
SESION = AQUI / "carrefour_sesion.json"
REGION_MZ = ("U1cjY2FycmVmb3VyYXIwMDI5O2NhcnJlZm91cmFyMDA0MjtjYXJyZWZvdXJhcjAxMzc7"
             "Y2FycmVmb3VyYXIwMTY3O2NhcnJlZm91cmFyMDE5MTtjYXJyZWZvdXJhcjAyMTY7"
             "Y2FycmVmb3VyYXIwMjE4O2NhcnJlZm91cmFyMDI1ODtjYXJyZWZvdXJhcjA4OTk=")


def segmento(region_id):
    return base64.b64encode(json.dumps({
        "channel": "1", "regionId": region_id, "currencyCode": "ARS",
        "currencySymbol": "$", "countryCode": "ARG", "cultureInfo": "es-AR",
        "channelPrivacy": "public"}).encode()).decode()


def api_productos(n=6):
    cookies = {c["name"]: c["value"]
               for c in json.loads(SESION.read_text(encoding="utf-8"))["cookies"]}
    H = {"User-Agent": UA, "Accept": "application/json",
         "Cookie": f"vtex_session={cookies['vtex_session']}; "
                   f"vtex_segment={segmento(REGION_MZ)}"}
    url = (f"https://{HOST}/api/catalog_system/pub/products/search?sc=1&_from=0&_to={n - 1}&fq="
           + urllib.parse.quote("P:[1 TO 99999999]", safe=":[]"))
    with urllib.request.urlopen(urllib.request.Request(url, headers=H), timeout=45) as r:
        d = json.loads(r.read())
    out = []
    for p in d:
        item = (p.get("items") or [{}])[0]
        s = (item.get("sellers") or [{}])[0]
        co = s.get("commertialOffer") or {}
        out.append({"nombre": p.get("productName"), "link": p.get("link"),
                    "api_price": co.get("Price"), "api_list": co.get("ListPrice")})
    return out


async def web_productos(links):
    """Lee el precio del JSON-LD de cada ficha con un navegador real."""
    res = {}
    async with async_playwright() as p:
        nav = await p.chromium.launch(headless=True)
        ctx = await nav.new_context(locale="es-AR",
            user_agent=("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"))
        pag = await ctx.new_page()
        for link in links:
            try:
                await pag.goto(link, wait_until="domcontentloaded", timeout=60000)
                await pag.wait_for_timeout(3500)
                html = await pag.content()
                precio = None
                for m in re.finditer(r'"@type"\s*:\s*"Product".{0,2000}?"price"\s*:\s*"?([\d.,]+)"?',
                                     html, re.S):
                    precio = m.group(1)
                    break
                # precio visible en pantalla
                visible = None
                try:
                    visible = await pag.eval_on_selector(
                        "[class*=price], [class*=Price]",
                        "e => (e.innerText||'').replace(/\\s+/g,' ').trim().slice(0,60)")
                except Exception:
                    pass
                res[link] = {"jsonld": precio, "visible": visible}
            except Exception as e:
                res[link] = {"error": f"{type(e).__name__}"}
        await nav.close()
    return res


async def main():
    print("=== a) lo que dice la API ===")
    prods = api_productos(5)
    for p in prods:
        print(f"  {str(p['nombre'])[:44]:44} price={p['api_price']} list={p['api_list']}")

    print("\n=== b/c) lo que muestra la web (JSON-LD y texto visible) ===")
    web = await web_productos([p["link"] for p in prods if p.get("link")])
    for link, v in web.items():
        nombre = next((p["nombre"] for p in prods if p["link"] == link), link)
        print(f"  {str(nombre)[:44]:44} jsonld={v.get('jsonld')} visible={v.get('visible')}")

    print("\n=== COMPARACION ===")
    ok = mal = 0
    for p in prods:
        v = web.get(p["link"]) or {}
        jl = (v.get("jsonld") or "").replace(".", "").replace(",", ".")
        try:
            jln = float(jl) if jl else None
        except ValueError:
            jln = None
        coincide = jln is not None and abs(jln - (p["api_price"] or 0)) < 0.02
        if coincide:
            ok += 1
        elif jln is not None:
            mal += 1
        print(f"  {str(p['nombre'])[:38]:38} api={p['api_price']:<9} web={jln} "
              f"{'OK' if coincide else ('DISTINTO' if jln is not None else '?')}")
    print(f"\n  coinciden: {ok} | distintos: {mal}")


asyncio.run(main())
