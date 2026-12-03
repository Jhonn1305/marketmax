"""Sonda 43: validar la regla final contra la FICHA, con muestra a ciegas.

Regla (sonda 121, validada sobre 2.551 SKUs):
    um == 1  ->  precio = sellingPrice del carrito
    um != 1  ->  precio = Price del catalogo   (el carrito lo multiplica por um)

Ahora el control externo: abrir 20 fichas **al azar** (sin saber de antemano
que van a dar) y comparar con lo que la regla prediria.

Se marcan cuantas de las 20 eran por kilo, para asegurar que la muestra cubre
las dos ramas.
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
                      "cat": float(co["Price"])})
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
print(f"catalogo {len(M)} | carrito {len(car)}")

# 10 al azar + 10 por kilo a proposito, para cubrir las dos ramas
random.seed(20261203)
normales = [x for x in M if x["um"] == 1 and x["sku"] in car]
pesados = [x for x in M if x["um"] != 1 and x["sku"] in car]
muestra = random.sample(normales, min(10, len(normales))) + \
    random.sample(pesados, min(10, len(pesados)))
random.shuffle(muestra)

JS = r"""() => {
    const n = document.querySelector('[class*="sellingPriceValue"]');
    if (!n) return null;
    return (n.innerText || '').replace(/\s+/g, ' ').trim();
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
        res = {}
        for x in muestra:
            try:
                await pg.goto(x["link"], wait_until="domcontentloaded", timeout=90000)
                try:
                    await pg.wait_for_selector('[class*="sellingPriceValue"]',
                                               timeout=15000)
                except Exception:  # noqa: BLE001
                    pass
                res[x["sku"]] = await pg.evaluate(JS)
            except Exception as e:  # noqa: BLE001
                res[x["sku"]] = f"ERR {type(e).__name__}"
        await b.close()
    return res


web = asyncio.run(main())

print("\n" + "=" * 78)
print("20 FICHAS AL AZAR: la regla contra la web")
print("=" * 78)
print(f"  {'producto':<32} {'um':>5} {'catalogo':>11} {'carrito':>11} {'regla':>11} "
      f"{'WEB':>11}  ok")
print("  " + "-" * 96)
bien = mal = sin = 0
for x in muestra:
    it = car[x["sku"]]
    sp = (it.get("sellingPrice") or 0) / 100
    regla = sp if x["um"] == 1 else x["cat"]
    wn = a_num(web.get(x["sku"]))
    if wn is None:
        marca = f"web={web.get(x['sku'])!r}"
        sin += 1
    elif abs(regla - wn) < 0.02:
        marca = "SI"
        bien += 1
    else:
        marca = f"NO (dif {regla - wn:+,.2f})"
        mal += 1
    print(f"  {str(x['nombre'])[:32]:<32} {x['um']:>5} {x['cat']:>11,.2f} "
          f"{sp:>11,.2f} {regla:>11,.2f} {(wn or 0):>11,.2f}  {marca}")

print(f"\n  la regla acierta {bien}/{bien + mal}  (sin dato: {sin})")
print(f"  de la muestra, {sum(1 for x in muestra if x['um'] != 1)} eran por kilo")
