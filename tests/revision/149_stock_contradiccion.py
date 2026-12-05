"""Sonda 63: ¿el carrito o el catalogo acierta el stock?

Contradicciones medidas:
    Nestle Semi Amargo 25g   carrito: 50 unidades    ficha: "No Disponible"
    Frambuesas Carrefour     catalogo: IsAvailable=False
    Arandanos Carrefour      catalogo: IsAvailable=False

La ficha de la gaseosa dice "No Disponible". El carrito acepta 50. Uno de los
dos miente.

Se buscan TODOS los productos donde el catalogo dice IsAvailable=False pero
el carrito los acepta, y se abren 12 fichas para ver que dice la web de verdad.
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
print(f"productos en el JSONL: {len(filas)}")

# 1) el catalogo crudo: que dice IsAvailable hoy
print("\nreconsultando IsAvailable en la API...")
import threading  # noqa: E402

api, lock, cola = {}, threading.Lock(), list(filas)


def trab():
    while True:
        with lock:
            if not cola:
                return
            f = cola.pop(0)
        st, b = pedir(f"/api/catalog_system/pub/products/search"
                      f"?fq=alternateIds_Ean:{f.get('ean')}&sc=1")
        if st not in (200, 206) or not b:
            continue
        try:
            d = json.loads(b)
        except ValueError:
            continue
        for p in d:
            for it in p.get("items") or []:
                for s in it.get("sellers") or []:
                    if str(s.get("sellerId")) != "1":
                        continue
                    co = s.get("commertialOffer") or {}
                    with lock:
                        api[f["ean"]] = bool(co.get("IsAvailable"))
                    break


hs = [threading.Thread(target=trab) for _ in range(16)]
[h.start() for h in hs]
[h.join() for h in hs]
print(f"  {len(api)} con dato")

# 2) el carrito: se manda todo de a 300
print("\nconsultando el carrito...")
car = {}
for i in range(0, len(filas), 300):
    lote = filas[i:i + 300]
    st, b = pedir("/api/checkout/pub/orderForm?sc=1")
    if st != 200:
        continue
    o = json.loads(b)["orderFormId"]
    st2, b2 = pedir(f"/api/checkout/pub/orderForm/{o}/items?sc=1", "POST",
                    json.dumps({"orderItems": [
                        {"id": f["sku"], "quantity": 50, "seller": "1"}
                        for f in lote if f.get("sku")]}))
    if st2 != 200:
        continue
    try:
        for it in json.loads(b2).get("items") or []:
            car[str(it.get("id"))] = it.get("quantity") or 0
    except ValueError:
        pass
print(f"  {len(car)} lineas en el carrito")

# 3) las contradicciones
contradicen = []
for f in filas:
    ean = f.get("ean")
    if ean not in api:
        continue
    cat_disp = api[ean]
    q = car.get(str(f.get("sku")))
    car_disp = q is not None and q > 0
    if cat_disp != car_disp:
        contradicen.append({"ean": ean, "sku": f.get("sku"),
                            "name": f.get("name"), "link": f.get("link"),
                            "api": cat_disp, "carrito": q if car_disp else 0,
                            "jsonl_avail": f.get("available")})

print("\n" + "=" * 78)
print(f"CONTRADICCIONES: {len(contradicen)}")
print("=" * 78)
api_no_car_si = [c for c in contradicen if not c["api"] and c["carrito"]]
api_si_car_no = [c for c in contradicen if c["api"] and not c["carrito"]]
print(f"  API dice NO, carrito dice SI : {len(api_no_car_si)}")
print(f"  API dice SI, carrito dice NO : {len(api_si_car_no)}")

for c in api_no_car_si[:8]:
    print(f"    {c['name'][:46]:<46} api=NO carrito={c['carrito']}")
print("  ...")
for c in api_si_car_no[:8]:
    print(f"    {c['name'][:46]:<46} api=SI carrito=NO")

# 4) abrir fichas de las contradicciones para ver quien acierta
JS = r"""() => {
    const t = n => n ? (n.innerText || '').replace(/\s+/g, ' ').trim() : null;
    const body = (document.body.innerText || '');
    const v = document.querySelector('[class*="sellingPriceValue"]');
    return {
        venta: t(v),
        nodisponible: /no disponible|sin stock|agotado/i.test(body.slice(0, 6000)),
        agregar: /agregar|comprar|añadir|sumar/i.test(body.slice(0, 6000)),
    };
}"""

random.seed(1234)
muestra = (random.sample(api_no_car_si, min(8, len(api_no_car_si))) +
           random.sample(api_si_car_no, min(4, len(api_si_car_no))))


async def main():
    from playwright.async_api import async_playwright
    res = {}
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        pg = await b.new_page()
        for c in muestra:
            if not c.get("link"):
                continue
            try:
                await pg.goto(c["link"], wait_until="domcontentloaded",
                              timeout=90000)
                await pg.wait_for_timeout(4000)
                res[c["ean"]] = await pg.evaluate(JS)
            except Exception as e:  # noqa: BLE001
                res[c["ean"]] = {"error": type(e).__name__}
        await b.close()
    return res


web = asyncio.run(main())

print("\n" + "=" * 78)
print("LO QUE DICE LA FICHA DE VERDAD")
print("=" * 78)
for c in muestra:
    r = web.get(c["ean"]) or {}
    quien = "API" if c["api"] else "CARRITO"
    dice = ("SIN STOCK" if r.get("nodisponible") else
            "CON STOCK" if r.get("agregar") else "?")
    acierta = ""
    if r.get("nodisponible") is not None:
        ficha_disp = not r.get("nodisponible")
        if ficha_disp == c["api"]:
            acierta = "-> acierta la API"
        elif ficha_disp == bool(c["carrito"]):
            acierta = "-> acierta el CARRITO"
    print(f"  {c['name'][:40]:<40} {quien:>8} ={str(c['api']):>5} "
          f"carrito={c['carrito']:>3} ficha={dice:<10} {acierta}")
