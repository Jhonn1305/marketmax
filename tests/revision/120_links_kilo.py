"""Sonda 41: los links de los productos por peso son distintos.

La sonda 119 dio `venta: None` en los 4 productos por peso. Mi hipotesis es que
usé links inventados. Esta sonda toma los links DEL CATALOGO (que es lo que
usa el scraper) para productos con `unitMultiplier != 1` y los abre.
"""
import asyncio
import json
import urllib.error
import urllib.request

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
BASE = "https://www.carrefour.com.ar"


def pedir(u):
    req = urllib.request.Request(u)
    req.add_header("User-Agent", UA)
    try:
        with urllib.request.urlopen(req, timeout=90) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, ""
    except Exception:  # noqa: BLE001
        return 0, ""


pesados = []
d = 0
while d <= 1500 and len(pesados) < 40:
    st, b = pedir(f"{BASE}/api/catalog_system/pub/products/search?_from={d}&_to={d+49}&sc=1")
    if st not in (200, 206):
        break
    for p in json.loads(b):
        for it in (p.get("items") or []):
            um = it.get("unitMultiplier")
            if um not in (None, 1, 1.0):
                co = (it.get("sellers") or [{}])[0].get("commertialOffer") or {}
                pesados.append({"sku": str(it["itemId"]),
                                "nombre": p.get("productName"),
                                "link": p.get("link"),
                                "um": um,
                                "cat": co.get("Price")})
    d += 50

print(f"{len(pesados)} productos por peso con link")
for x in pesados[:6]:
    print(f"  um={x['um']:<5} cat={x['cat']:>10,.2f}  {x['link']}")

JS = r"""() => {
    const q = s => document.querySelector(s);
    const t = n => n ? (n.innerText || '').replace(/\s+/g, ' ').trim() : null;
    const venta = q('[class*="sellingPriceValue"]');
    const body = document.body.innerText || '';
    const m = body.match(/[^\n]*\b(por kg|por kilo|\/kg|x kg)\b[^\n]*/gi) || [];
    const cont = venta ? venta.closest('div') : null;
    const padre = cont ? (cont.parentElement || cont) : null;
    return {
        venta: t(venta),
        lista: t(q('[class*="listPriceValue"]')),
        padre: padre ? t(padre).slice(0, 260) : null,
        menciones: m.slice(0, 5),
        titulo: t(q('h1')),
    };
}"""


async def main():
    from playwright.async_api import async_playwright
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        pg = await b.new_page()
        for x in pesados[:6]:
            await pg.goto(x["link"], wait_until="domcontentloaded", timeout=90000)
            try:
                await pg.wait_for_selector('[class*="sellingPriceValue"]',
                                           timeout=15000)
            except Exception:  # noqa: BLE001
                pass
            r = await pg.evaluate(JS)
            print("\n" + "=" * 78)
            print(f"{x['nombre']}   um={x['um']}  catalogo={x['cat']:,.2f}")
            print("=" * 78)
            print(f"  titulo     : {r['titulo']!r}")
            print(f"  venta      : {r['venta']!r}")
            print(f"  lista      : {r['lista']!r}")
            print(f"  padre      : {r['padre']!r}")
            print(f"  menciones  : {r['menciones']}")
        await b.close()


asyncio.run(main())
