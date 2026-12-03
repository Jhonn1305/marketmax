"""Sonda 44: los 648 con descuento del carrito, contra la ficha real.

En la sonda 121, de 2.424 productos por unidad, 648 tenian en el carrito un
precio MAS BARATO que el catalogo y ninguno mas caro. Puede ser:

  (a) el carrito ve ofertas que el catalogo sin cookie NO ve  -> usar carrito
  (b) el carrito aplica promos (2do al 70%, tarjeta) que la ficha no muestra
      como precio suelto -> usar el carrito seria mal

Se abren 20 fichas de esos 648, al azar, y se compara:
    catalogo  |  carrito (sellingPrice)  |  web (sellingPriceValue)
y ademas se capturan las menciones del bloque de precio (por si hay texto de
promo: "-55%", "2do al 70%", etc.) para saber de donde sale cada numero.
"""
import asyncio
import json
import random
import urllib.error
import urllib.request

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
BASE = "https://www.carrefour.com.ar"


def pedir(ruta, metodo="GET", cuerpo=None, timeout=120):
    datos = cuerpo.encode("utf-8") if isinstance(cuerpo, str) else cuerpo
    req = urllib.request.Request(
        ruta if ruta.startswith("http") else BASE + ruta,
        data=datos, method=metodo)
    req.add_header("User-Agent", UA)
    req.add_header("Accept", "application/json")
    req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, ""
    except Exception:  # noqa: BLE001
        return 0, ""


M, vistos = [], set()
d = 0
while d <= 2500:
    st, b = pedir(f"/api/catalog_system/pub/products/search?_from={d}&_to={d+49}&sc=1")
    if st not in (200, 206):
        break
    for p in json.loads(b):
        for it in (p.get("items") or []):
            sku = str(it.get("itemId") or "")
            if not sku or sku in vistos or not p.get("link"):
                continue
            s1 = next((s for s in (it.get("sellers") or [])
                       if str(s.get("sellerId")) == "1"), None)
            if not s1:
                continue
            co = s1.get("commertialOffer") or {}
            if (co.get("Price") or 0) <= 0:
                continue
            vistos.add(sku)
            M.append({"sku": sku, "nombre": p.get("productName"),
                      "link": p["link"], "um": it.get("unitMultiplier") or 1,
                      "cat": float(co["Price"]),
                      "cat_list": co.get("ListPrice"),
                      "teasers": [t.get("Name") or t.get("<Name>k__BackingField")
                                  for t in (co.get("Teasers") or [])][:3]})
    d += 50

car = {}
for i in range(0, len(M), 300):
    lote = M[i:i + 300]
    st, b = pedir("/api/checkout/pub/orderForm?sc=1")
    if st != 200:
        continue
    o = json.loads(b).get("orderFormId")
    st2, b2 = pedir(f"/api/checkout/pub/orderForm/{o}/items?sc=1", "POST",
                    json.dumps({"orderItems": [
                        {"id": x["sku"], "quantity": 8, "seller": "1"} for x in lote]}))
    if st2 != 200:
        continue
    for it in json.loads(b2).get("items") or []:
        car[str(it.get("id"))] = it

# los que el carrito baja, y solo con um == 1
bajan = []
for x in M:
    it = car.get(x["sku"])
    if not it or x["um"] != 1:
        continue
    sp = (it.get("sellingPrice") or 0) / 100
    if sp < x["cat"] - 0.02:
        bajan.append({**x, "sp": sp, "qty": it.get("quantity"),
                      "price": (it.get("price") or 0) / 100,
                      "tags": [(t.get("name") or "")[-40:]
                               for t in (it.get("priceTags") or [])][:2]})
print(f"catalogo {len(M)} | carrito {len(car)} | con descuento en carrito {len(bajan)}")

random.seed(20261203)
muestra = random.sample(bajan, min(20, len(bajan)))

JS = r"""() => {
    const t = n => n ? (n.innerText || '').replace(/\s+/g, ' ').trim() : null;
    const venta = document.querySelector('[class*="sellingPriceValue"]');
    if (!venta) return null;
    const cont = venta.closest('div');
    const padre = cont ? (cont.parentElement || cont) : null;
    // textos de promo alrededor del precio
    const promo = [...document.querySelectorAll(
        '[class*="promotion"], [class*="Promotion"], [class*="discount"], [class*="Discount"], [class*="teaser"]')]
        .map(t).filter(Boolean).slice(0, 6);
    return {
        venta: t(venta),
        lista: t(document.querySelector('[class*="listPriceValue"]')),
        padre: padre ? t(padre).slice(0, 200) : null,
        promo: promo,
    };
}"""


def a_num(t):
    if not t:
        return None
    s = t.split("-")[0]
    s = "".join(c for c in s if c.isdigit() or c in ",.")
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    return float(s) if s else None


async def main():
    from playwright.async_api import async_playwright
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        pg = await b.new_page()
        out = {}
        for x in muestra:
            try:
                await pg.goto(x["link"], wait_until="domcontentloaded", timeout=90000)
                try:
                    await pg.wait_for_selector('[class*="sellingPriceValue"]',
                                               timeout=15000)
                except Exception:  # noqa: BLE001
                    pass
                out[x["sku"]] = await pg.evaluate(JS)
            except Exception as e:  # noqa: BLE001
                out[x["sku"]] = {"error": type(e).__name__}
        await b.close()
    return out


web = asyncio.run(main())

print("\n" + "=" * 78)
print("20 DE LOS 648, CONTRA LA FICHA")
print("=" * 78)
print(f"  {'producto':<30} {'catalogo':>10} {'carrito':>10} {'WEB':>10}  quien")
print("  " + "-" * 84)
vc = vk = nin = 0
for x in muestra:
    r = web.get(x["sku"]) or {}
    wn = a_num(r.get("venta"))
    marca = "?"
    if wn is not None:
        okc = abs(x["cat"] - wn) < 0.02
        okcr = abs(x["sp"] - wn) < 0.02
        if okc and okcr:
            marca = "los dos"
        elif okcr:
            marca, vc = "CARRITO", vc + 1
        elif okc:
            marca, vk = "CATALOGO", vk + 1
        else:
            marca, nin = "NINGUNO", nin + 1
    print(f"  {str(x['nombre'])[:30]:<30} {x['cat']:>10,.2f} {x['sp']:>10,.2f} "
          f"{(wn or 0):>10,.2f}  {marca}")
    if wn is not None and marca not in ("los dos",):
        print(f"      promo ficha: {r.get('promo')}")
        print(f"      padre      : {r.get('padre')}")
        print(f"      teaser cat : {x['teasers']}  priceTags: {x['tags']}")

print(f"\n  carrito {vc} | catalogo {vk} | ninguno {nin} | los dos "
      f"{len(muestra)-vc-vk-nin}")

# resumen de la diferencia
difs = [x["cat"] / x["sp"] for x in muestra if x["sp"]]
if difs:
    print(f"\n  ratio catalogo/carrito: mediana "
          f"{sorted(difs)[len(difs)//2]:.4f} | min {min(difs):.4f} | max {max(difs):.4f}")
