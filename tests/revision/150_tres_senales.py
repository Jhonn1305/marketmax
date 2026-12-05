"""Sonda 64: las tres senales de stock en conflicto, y el caso Nestle.

Para cada producto de Carrefour hay tres senales:
  1. API  : catalogo crudo, commertialOffer.IsAvailable
  2. CARRITO: si el carrito lo acepta y con cuanta cantidad
  3. FICHA: lo que muestra la pagina del producto (para un subconjunto)

La sonda 149 encontro 4.189 productos donde la API dice NO y el carrito SI.
Esta sonda:
  A) cuenta las tres combinaciones posibles de API x CARRITO
  B) mira el caso Nestle Semi Amargo 25g en detalle
  C) mide cuantos productos quedan "sin stock" si se aplica la regla
     "el carrito solo puede quitar stock, nunca agregar"
  D) abre 15 fichas MAS para tener mas evidencia sobre quien acierta
"""
import asyncio
import json
import random
import threading
import urllib.error
import urllib.request

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
BASE = "https://www.carrefour.com.ar"
NESTLE_EAN = "8445291565364"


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
print(f"productos: {len(filas)}")

# ---------- A: API ----------
print("\n[1/3] API (IsAvailable)...")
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
                        api[f["ean"]] = {"disp": bool(co.get("IsAvailable")),
                                         "price": co.get("Price")}
                    break


hs = [threading.Thread(target=trab) for _ in range(16)]
[h.start() for h in hs]
[h.join() for h in hs]
print(f"      {len(api)} con dato")

# ---------- B: CARRITO ----------
print("[2/3] carrito...")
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
print(f"      {len(car)} lineas")

# ---------- cruce ----------
grupos = {"API_si_CAR_si": [], "API_si_CAR_no": [],
          "API_no_CAR_si": [], "API_no_CAR_no": []}
for f in filas:
    if f.get("ean") not in api:
        continue
    a = api[f["ean"]]["disp"]
    q = car.get(str(f.get("sku")), 0)
    c = q > 0
    grupos[f"API_{'si' if a else 'no'}_CAR_{'si' if c else 'no'}"].append(f)

print("\n" + "=" * 78)
print("A) LAS CUATRO COMBINACIONES")
print("=" * 78)
for k in ("API_si_CAR_si", "API_si_CAR_no", "API_no_CAR_si", "API_no_CAR_no"):
    print(f"  {k:<18} {len(grupos[k]):>6}")

print("\n" + "=" * 78)
print("B) EL CASO NESTLE SEMI AMARGO 25g")
print("=" * 78)
for f in filas:
    if f.get("ean") == NESTLE_EAN:
        print(f"  JSONL   : price={f.get('price')} lista={f.get('list_price')} "
              f"disc={f.get('discount')} avail={f.get('available')}")
        print(f"  API     : {api.get(NESTLE_EAN)}")
        print(f"  CARRITO : qty={car.get(str(f.get('sku')))}")
        print(f"  link    : {f.get('link')}")

print("\n" + "=" * 78)
print("C) IMPACTO DE LA REGLA 'el carrito solo quita'")
print("=" * 78)
hoy_disp = len(grupos["API_si_CAR_si"]) + len(grupos["API_si_CAR_no"]) + \
    len(grupos["API_no_CAR_si"])
regla_disp = len(grupos["API_si_CAR_si"])
print(f"  con la regla de HOY (solo el carrito)   : {len(car)} con stock")
print(f"  con la regla NUEVA (API y carrito)      : {regla_disp} con stock")
print(f"  se perderian                             : {len(car) - regla_disp}")

print("\n" + "=" * 78)
print("D) 15 FICHAS MAS: quien acierta")
print("=" * 78)
random.seed(99)
muestra = (random.sample(grupos["API_no_CAR_si"], 10) +
           random.sample(grupos["API_si_CAR_no"], 5))

JS = r"""() => {
    const body = (document.body.innerText || '').slice(0, 6000);
    const t = n => n ? (n.innerText || '').replace(/\s+/g, ' ').trim() : null;
    return {
        nodisponible: /no disponible|sin stock|agotado/i.test(body),
        venta: t(document.querySelector('[class*="sellingPriceValue"]')),
    };
}"""


async def main():
    from playwright.async_api import async_playwright
    res = {}
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        pg = await b.new_page()
        for f in muestra:
            if not f.get("link"):
                continue
            try:
                await pg.goto(f["link"], wait_until="domcontentloaded",
                              timeout=90000)
                await pg.wait_for_timeout(4000)
                res[f["ean"]] = await pg.evaluate(JS)
            except Exception as e:  # noqa: BLE001
                res[f["ean"]] = {"error": type(e).__name__}
        await b.close()
    return res


web = asyncio.run(main())

api_ok = car_ok = 0
for f in muestra:
    r = web.get(f["ean"]) or {}
    if "nodisponible" not in r:
        continue
    ficha_disp = not r["nodisponible"]
    a = api[f["ean"]]["disp"]
    c = car.get(str(f.get("sku")), 0) > 0
    if ficha_disp == a:
        api_ok += 1
    elif ficha_disp == c:
        car_ok += 1
    print(f"  {str(f.get('name'))[:42]:<42} "
          f"api={str(a):<5} car={str(c):<5} "
          f"ficha={'SIN' if r['nodisponible'] else 'CON':<4}")

print(f"\n  la API acierta   : {api_ok}")
print(f"  el carrito acierta: {car_ok}")

# ---------------------------------------------------------------- guardar
# Se guarda TODO el catalogo con las tres senales para que
# `generar_revision.py` arme la pagina de revision a mano.
print("\n[3/3] guardando senales para la revision manual...")
salida = []
for f in filas:
    ean = f.get("ean")
    if ean not in api:
        continue
    r = web.get(ean) or {}
    ficha = None
    if "nodisponible" in r:
        ficha = not r["nodisponible"]
    q = car.get(str(f.get("sku")), 0)
    salida.append({
        "ean": ean,
        "name": f.get("name"),
        "link": f.get("link"),
        "price": f.get("price"),
        "discount": f.get("discount"),
        "api": api[ean]["disp"],
        "carrito": q,
        "ficha": ficha,
    })

ruta = r"D:\Escritorio\MARKETMAX\db\senales_stock.json"
import pathlib  # noqa: E402

pathlib.Path(ruta).write_text(
    json.dumps({
        "fecha": __import__("datetime").datetime.now().isoformat(timespec="seconds"),
        "total": len(salida),
        "con_ficha_verificada": sum(1 for s in salida if s["ficha"] is not None),
        "items": salida,
    }, ensure_ascii=False), encoding="utf-8")
print(f"      {len(salida)} productos -> {ruta}")
