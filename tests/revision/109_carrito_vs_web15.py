"""Sonda 30: el precio de la web sale del carrito - prueba contra 15 fichas.

Hipotesis: `orderForm.items[].sellingPrice / 100` es el precio que muestra la
web. Si coincide en 15 productos distintos (con y sin descuento), queda
demostrado y se puede usar.

Se lee:
  - carrito : sellingPrice (y price = lista)
  - API sin cookie (lo que ya usa el scraper): sellers[].commertialOffer.Price
  - web     : abriendo las 15 fichas con Playwright
"""
import asyncio
import json
import urllib.error
import urllib.request

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
BASE = "https://www.carrefour.com.ar"


def pedir(ruta, metodo="GET", cuerpo=None, timeout=60):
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


def traer(palabras, n=15):
    out = []
    for p in palabras:
        for d in range(0, 200, 50):
            st, b = pedir(f"/api/catalog_system/pub/products/search?ft={p}"
                          f"&_from={d}&_to={d+49}&sc=1")
            if st not in (200, 206):
                break
            for pr in json.loads(b):
                for it in (pr.get("items") or []):
                    if not it.get("itemId"):
                        continue
                    of = ((it.get("sellers") or [{}])[0].get("commertialOffer") or {})
                    if (of.get("Price") or 0) <= 0:
                        continue
                    out.append({
                        "sku": str(it["itemId"]),
                        "nombre": pr.get("productName"),
                        "link": pr.get("link"),
                        "seller": str((it.get("sellers") or [{}])[0].get("sellerId") or "1"),
                        "api_price": of.get("Price"),
                        "api_list": of.get("ListPrice"),
                    })
            if len(out) >= n:
                return out[:n]
    return out[:n]


M = traer(("nestle", "cindor", "nesquik", "leche", "yerba", "aceite"))
print(f"material: {len(M)} productos")

print("\n" + "=" * 78)
print("CARRITO: sellingPrice de cada uno")
print("=" * 78)
st, b = pedir("/api/checkout/pub/orderForm?sc=1")
o = json.loads(b).get("orderFormId")
st2, b2 = pedir(f"/api/checkout/pub/orderForm/{o}/items?sc=1", "POST",
                json.dumps({"orderItems": [
                    {"id": x["sku"], "quantity": 2, "seller": x["seller"]} for x in M]}))
d = json.loads(b2)
car = {}
for it in d.get("items") or []:
    car[str(it.get("id"))] = {
        "selling": (it.get("sellingPrice") or 0) / 100,
        "price": (it.get("price") or 0) / 100,
        "qty": it.get("quantity"),
    }
print(f"  {len(car)} lineas")

print(f"\n  {'producto':<34} {'API':>10} {'carrito':>10} {'web':>10}  verdict")
print("  " + "-" * 84)


async def web(urls):
    from playwright.async_api import async_playwright
    res = {}

    async with async_playwright() as pw:
        br = await pw.chromium.launch()
        ctx = await br.new_context(locale="es-AR", timezone_id="America/Argentina/Buenos_Aires")
        pg = await ctx.new_page()
        for u in urls:
            try:
                await pg.goto(u, wait_until="domcontentloaded", timeout=90000)
                await pg.wait_for_timeout(3500)
                txt = await pg.evaluate("""() => {
                    const n = document.querySelector('[class*="sellingPriceValue"]');
                    if (!n) return null;
                    const g = c => { const e = n.querySelector('[class*="'+c+'"]');
                                     return e ? e.textContent.replace(/\\D/g,'').trim() : ''; };
                    return (g('currencyInteger')||'') + '.' +
                           (g('currencyGroup')||'000') + '.' +
                           (g('currencyFraction')||'00');
                }""")
                res[u] = txt
            except Exception as e:  # noqa: BLE001
                res[u] = f"ERR {type(e).__name__}"
        await br.close()
    return res


urls = [BASE + x["link"] for x in M if x.get("link")]
res = asyncio.run(web(urls))

ok = bad = 0
for x in M:
    u = BASE + x["link"]
    w = res.get(u)
    wtxt = "-"
    if isinstance(w, str) and "." in w:
        try:
            wtxt = f"{(int(w.split('.')[0])*1000 + int(w.split('.')[1])) :,}".replace(",", ".")
            # mejor: reconstruir numero
            partes = w.split(".")
            val = int(partes[0]) * 1 + int(partes[1]) / 1000 if False else None
        except Exception:  # noqa: BLE001
            wtxt = w
    c = car.get(x["sku"], {})
    api = x["api_price"]
    sell = c.get("selling")
    if isinstance(w, str) and w.count(".") == 2:
        a, b_, c_ = w.split(".")
        wn = int(a + b_ + c_) / 100
    else:
        wn = None
    marca = ""
    if wn is not None and sell is not None:
        if abs(wn - sell) < 0.02:
            marca = "carrito OK"
            ok += 1
        else:
            marca = "carrito NO"
            bad += 1
    print(f"  {str(x['nombre'])[:34]:<34} {api:>10,.2f} "
          f"{(sell if sell is not None else 0):>10,.2f} "
          f"{(wn if wn is not None else 0):>10,.2f}  {marca}")

print(f"\n  carrito coincide con la web: {ok}/{ok+bad}")
