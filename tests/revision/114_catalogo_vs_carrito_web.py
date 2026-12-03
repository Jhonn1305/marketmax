"""Sonda 35: ¿cual de los dos precios es el que muestra la web?

El carrito trae DOS precios por linea:
    price        = lista   (Nestle: 7.700,00)
    sellingPrice = oferta   (Nestle: 3.465,00)  <- la web muestra este

Y el catalogo (sin cookie de sucursal, que es lo que usa el scraper) trae:
    Price     = 3.465,00
    ListPrice = 7.700,00

En la sonda 108, los productos SIN descuento daban price == sellingPrice, pero
en la corrida grande (105) casi todos salian price == lista. Eso puede ser:

  (a) el carrito asigna el descuento "exclusivo online" a una sola linea por
      pedido: si es asi, `sellingPrice` NO sirve.
  (b) el descuento aplica a ciertos productos y el catalogo los tiene igual.

Esta sonda compara, producto por producto, TRES fuentes:
    catalogo Price (lo que ya scrapeamos)  vs  sellingPrice  vs  la web
en 12 productos de la ficha real.
"""
import asyncio
import json
import urllib.error
import urllib.request

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
BASE = "https://www.carrefour.com.ar"


def pedir(ruta, metodo="GET", cuerpo=None, timeout=90):
    datos = cuerpo.encode("utf-8") if isinstance(cuerpo, str) else cuerpo
    req = urllib.request.Request(BASE + ruta, data=datos, method=metodo)
    req.add_header("User-Agent", UA)
    req.add_header("Accept", "application/json")
    req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")[:300]
    except Exception as e:  # noqa: BLE001
        return 0, f"{type(e).__name__}: {e}"[:200]


print("=" * 78)
print("1) CARRITO DE 300 SKUs: ¿cuantas lineas traen sellingPrice < price?")
print("=" * 78)
M = []
d = 0
while len(M) < 300 and d <= 400:
    st, b = pedir(f"/api/catalog_system/pub/products/search?_from={d}&_to={d+49}&sc=1")
    if st not in (200, 206):
        break
    for p in json.loads(b):
        for it in (p.get("items") or []):
            if not it.get("itemId"):
                continue
            co = (it.get("sellers") or [{}])[0].get("commertialOffer") or {}
            M.append({"sku": str(it["itemId"]), "nombre": p.get("productName"),
                      "link": p.get("link"),
                      "seller": str((it.get("sellers") or [{}])[0].get("sellerId") or "1"),
                      "api": co.get("Price"), "api_list": co.get("ListPrice")})
    d += 50

st, b = pedir("/api/checkout/pub/orderForm?sc=1")
o = json.loads(b).get("orderFormId")
st2, b2 = pedir(f"/api/checkout/pub/orderForm/{o}/items?sc=1", "POST",
                json.dumps({"orderItems": [
                    {"id": x["sku"], "quantity": 2, "seller": x["seller"]} for x in M]}))
dc = json.loads(b2)
car = {str(i.get("id")): i for i in dc.get("items") or []}
print(f"  lineas en el carrito: {len(car)} de {len(M)}")

con_desc = 0
igual = 0
for x in M:
    it = car.get(x["sku"])
    if not it:
        continue
    p = (it.get("price") or 0) / 100
    sp = (it.get("sellingPrice") or 0) / 100
    if sp < p - 0.01:
        con_desc += 1
    api = x["api"] or 0
    if abs(api - sp) < 0.02:
        igual += 1
print(f"  lineas con sellingPrice < price : {con_desc}/{len(car)}")
print(f"  catalogo Price == sellingPrice  : {igual}/{len(car)}")

# unos ejemplos
print("\n  muestra:")
for x in M[:8]:
    it = car.get(x["sku"])
    if not it:
        continue
    print(f"    {str(x['nombre'])[:36]:<36} catalogo {x['api'] or 0:>10,.2f}  "
          f"selling {(it.get('sellingPrice') or 0)/100:>10,.2f}  "
          f"lista {x['api_list'] or 0:>10,.2f}")

print("\n" + "=" * 78)
print("2) 12 FICHAS REALES: catalogo vs carrito vs web")
print("=" * 78)
muestra = [x for x in M if x.get("link")][:12]


async def abrir(urls):
    from playwright.async_api import async_playwright
    res = {}
    async with async_playwright() as pw:
        br = await pw.chromium.launch()
        ctx = await br.new_context(locale="es-AR",
                                   timezone_id="America/Argentina/Buenos_Aires")
        pg = await ctx.new_page()
        for u in urls:
            try:
                await pg.goto(u, wait_until="domcontentloaded", timeout=90000)
                await pg.wait_for_timeout(3500)
                res[u] = await pg.evaluate(r"""() => {
                    const n = document.querySelector('[class*="sellingPriceValue"]');
                    if (!n) return null;
                    const g = c => { const e = n.querySelector('[class*="'+c+'"]');
                                     return e ? e.textContent.replace(/\D/g,'').trim() : ''; };
                    return (g('currencyInteger')||'0') + '.' +
                           (g('currencyGroup')||'000') + '.' +
                           (g('currencyFraction')||'00');
                }""")
            except Exception as e:  # noqa: BLE001
                res[u] = f"ERR {type(e).__name__}"
        await br.close()
    return res


urls = [BASE + x["link"] for x in muestra]
web = asyncio.run(abrir(urls))

print(f"  {'producto':<32} {'catalogo':>11} {'carrito':>11} {'web':>11}  ganador")
print("  " + "-" * 84)
vk = vc = emp = 0
for x in muestra:
    u = BASE + x["link"]
    w = web.get(u)
    wn = None
    if isinstance(w, str) and w.count(".") == 2:
        a, b_, c = w.split(".")
        wn = int(a + b_ + c) / 100
    it = car.get(x["sku"])
    sp = ((it.get("sellingPrice") or 0) / 100) if it else None
    api = x["api"]
    marca = "-"
    if wn is not None and sp is not None and api is not None:
        okc = abs(api - wn) < 0.02
        okcr = abs(sp - wn) < 0.02
        if okc and okcr:
            marca = "los dos"
            emp += 1
        elif okc:
            marca = "CATALOGO"
            vk += 1
        elif okcr:
            marca = "CARRITO"
            vc += 1
        else:
            marca = "NINGUNO"
    print(f"  {str(x['nombre'])[:32]:<32} {api or 0:>11,.2f} "
          f"{(sp or 0):>11,.2f} {(wn or 0):>11,.2f}  {marca}")
    if wn is None:
        print(f"      web: {w!r}")

print(f"\n  catalogo acierta {vk}/{len(muestra)} | carrito acierta {vc} | "
      f"los dos {emp} | ninguno {len(muestra)-vk-vc-emp}")
