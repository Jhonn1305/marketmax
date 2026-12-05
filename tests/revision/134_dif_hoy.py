"""Sonda 55: la discrepancia de centavos, medida AHORA contra la ficha.

Las medidas viejas ya no sirven: entre la medicion y ahora pasaron ~19 h y el
precio de los vinos cambio (el Cabernet Reserva daba 9.433,33 y ahora el
carrito dice 8.000,40).

Esta sonda toma 15 vinos que el carrito baja (3x2), y para cada uno:
    - carrito: sellingPrice con 3 unidades (lo que activa el 3x2)
    - ficha  : el precio que muestra la web AHORA
y mide la diferencia exacta en pesos. Con eso se sabe si la discrepancia de
centavos existe hoy y de cuanto es.
"""
import asyncio
import json
import random
import urllib.error
import urllib.request

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
BASE = "https://www.carrefour.com.ar"


def pedir(ruta, metodo="GET", cuerpo=None, timeout=120):
    datos = cuerpo.encode("utf-8") if isinstance(cuerpo, str) else cuerpo
    req = urllib.request.Request(BASE + ruta, data=datos, method=metodo)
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


filas = [json.loads(l) for l in
         open(r"D:\Escritorio\MARKETMAX\CARREFOUR\carrefour_catalogo_v1.jsonl",
              encoding="utf-8")]
vinos = [f for f in filas
         if f.get("available") and f.get("link") and f.get("sku") and
         any(p in (f.get("name") or "").lower()
             for p in ("vino", "espumante", "sidra", "cerveza"))]
print(f"bebidas con link: {len(vinos)}")

random.seed(31337)
muestra = random.sample(vinos, min(15, len(vinos)))

# carrito con 3 unidades (activa el 3x2)
st, b = pedir("/api/checkout/pub/orderForm?sc=1")
oid = json.loads(b)["orderFormId"]
st2, b2 = pedir(f"/api/checkout/pub/orderForm/{oid}/items?sc=1", "POST",
                json.dumps({"orderItems": [
                    {"id": f["sku"], "quantity": 3, "seller": "1"}
                    for f in muestra]}))
dc = json.loads(b2)
car = {str(i.get("id")): i for i in dc.get("items") or []}
print(f"entraron al carrito: {len(car)}/{len(muestra)}")

JS = r"""() => {
    const t = n => n ? (n.innerText || '').replace(/\s+/g, ' ').trim() : null;
    const v = document.querySelector('[class*="sellingPriceValue"]');
    return {venta: t(v)};
}"""


def a_num(t):
    if not t:
        return None
    s = t.split("-")[0]
    s = "".join(c for c in s if c.isdigit() or c in ",")
    return float(s.replace(",", ".")) if s else None


async def main():
    from playwright.async_api import async_playwright
    res = {}
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        pg = await b.new_page()
        for f in muestra:
            try:
                await pg.goto(f["link"], wait_until="domcontentloaded",
                              timeout=90000)
                try:
                    await pg.wait_for_selector('[class*="sellingPriceValue"]',
                                               timeout=15000)
                except Exception:  # noqa: BLE001
                    pass
                res[f["sku"]] = await pg.evaluate(JS)
            except Exception as e:  # noqa: BLE001
                res[f["sku"]] = {"error": type(e).__name__}
        await b.close()
    return res


web = asyncio.run(main())

print("\n" + "=" * 92)
print("CARRITO (3 u) vs FICHA, medido ahora")
print("=" * 92)
print(f"  {'producto':<34} {'carrito':>11} {'ficha':>11} {'cuenta':>11} "
      f"{'dif':>9}")
print("  " + "-" * 90)

filas_out = []
for f in muestra:
    it = car.get(f["sku"])
    r = web.get(f["sku"]) or {}
    wn = a_num(r.get("venta"))
    if not it or wn is None:
        continue
    q = it.get("quantity") or 1
    sell = it.get("sellingPrice") / 100
    cuenta = round(sell, 2)
    dif = cuenta - wn
    filas_out.append((f["name"], q, sell, cuenta, wn, dif))
    print(f"  {f['name'][:34]:<34} {sell:>11,.4f} {wn:>11,.2f} "
          f"{cuenta:>11,.2f} {dif:>+9.2f}")

print("\n" + "=" * 92)
print("RESUMEN")
print("=" * 92)
if filas_out:
    difs = [abs(x[5]) for x in filas_out]
    exactos = sum(1 for d in difs if d < 0.02)
    centavos = sum(1 for d in difs if 0.02 <= d <= 1.0)
    grandes = sum(1 for d in difs if d > 1.0)
    print(f"  medidos          : {len(filas_out)}")
    print(f"  exactos          : {exactos}")
    print(f"  difieren < $1    : {centavos}   (rango "
          f"{min([d for d in difs if 0.02 <= d <= 1.0], default=0):.2f} - "
          f"{max([d for d in difs if 0.02 <= d <= 1.0], default=0):.2f})")
    print(f"  difieren > $1    : {grandes}")
    print(f"  diferencia maxima: ${max(difs):,.2f}")
