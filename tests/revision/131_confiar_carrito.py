"""Sonda 52: ¿el carrito es confiable en los productos con IsAvailable False?

La Sidra Dada quedo mal: el carrito le puso -35% sobre 6.777,77, pero el
catalogo la marca `IsAvailable: False`. Antes de meter una regla "si no esta
disponible, no confiar en el carrito", hay que medir si eso es cierto o si
los no-disponibles tambien reciben precios validos.

Se compara, para 40 productos de cada grupo (disponible / no disponible):
    - catalogo (Price, ListPrice, IsAvailable)
    - carrito  (price, sellingPrice, priceTags)
    - ficha    (precio que ve el cliente)

El resultado decide la regla.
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


print("leyendo el JSONL...")
filas = [json.loads(l) for l in
         open(r"D:\Escritorio\MARKETMAX\CARREFOUR\carrefour_catalogo_v1.jsonl",
              encoding="utf-8")]
print(f"  {len(filas)} productos")

print("reconsultando IsAvailable...")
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
        for p in json.loads(b):
            for it in p.get("items") or []:
                for s in it.get("sellers") or []:
                    if str(s.get("sellerId")) != "1":
                        continue
                    co = s.get("commertialOffer") or {}
                    if (co.get("Price") or 0) <= 0:
                        continue
                    with lock:
                        api[f["ean"]] = {
                            "price": float(co["Price"]),
                            "lista": float(co["ListPrice"] or 0),
                            "avail": bool(co.get("IsAvailable")),
                            "sku": str(it.get("itemId")),
                        }
                    break


hs = [threading.Thread(target=trab) for _ in range(16)]
[h.start() for h in hs]
[h.join() for h in hs]
print(f"  {len(api)} con datos")

disp = [f for f in filas if f.get("ean") in api and api[f["ean"]]["avail"]]
nodisp = [f for f in filas if f.get("ean") in api and not api[f["ean"]]["avail"]]
print(f"  disponibles {len(disp)} | no disponibles {len(nodisp)}")

# los que el carrito bajo en cada grupo
def baja(grupo, minimo=1.0):
    out = []
    for f in grupo:
        a = api[f["ean"]]["price"]
        n = f.get("price") or 0
        if n and a / n >= minimo:
            out.append((f, a, n))
    return out


random.seed(9)
sel_disp = random.sample(baja(disp, 1.05), min(20, len(baja(disp, 1.05))))
sel_nodisp = random.sample(baja(nodisp, 1.05), min(20, len(baja(nodisp, 1.05))))
print(f"  muestra: {len(sel_disp)} disponibles-bajados, "
      f"{len(sel_nodisp)} no-disponibles-bajados")

JS = r"""() => {
    const t = n => n ? (n.innerText || '').replace(/\s+/g, ' ').trim() : null;
    const v = document.querySelector('[class*="sellingPriceValue"]');
    return {venta: t(v), lista: t(document.querySelector('[class*="listPriceValue"]'))};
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
    res = {}
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        pg = await b.new_page()
        for etiqueta, sel in (("DISP", sel_disp), ("NODISP", sel_nodisp)):
            for f, a, n in sel:
                if not f.get("link"):
                    continue
                try:
                    await pg.goto(f["link"], wait_until="domcontentloaded",
                                  timeout=90000)
                    try:
                        await pg.wait_for_selector('[class*="sellingPriceValue"]',
                                                   timeout=15000)
                    except Exception:  # noqa: BLE001
                        pass
                    res[(etiqueta, f["ean"])] = await pg.evaluate(JS)
                except Exception as e:  # noqa: BLE001
                    res[(etiqueta, f["ean"])] = {"error": type(e).__name__}
        await b.close()
    return res


web = asyncio.run(main())

for etiqueta, sel in (("DISPONIBLES que el carrito bajo", sel_disp),
                      ("NO DISPONIBLES que el carrito bajo", sel_nodisp)):
    print("\n" + "=" * 78)
    print(etiqueta)
    print("=" * 78)
    print(f"  {'producto':<30} {'api':>10} {'carrito':>10} {'ficha':>10}  gana")
    ok_api = ok_car = ning = 0
    for f, a, n in sel:
        r = web.get((("DISP" if "DISPONIBLES" in etiqueta and "NO" not in etiqueta
                      else "NODISP"), f["ean"])) or {}
        wn = a_num(r.get("venta"))
        if wn is None:
            marca = "sin ficha"
        elif abs(wn - a) < 0.02:
            marca, ok_api = "API", ok_api + 1
        elif abs(wn - n) < 0.02:
            marca, ok_car = "CARRITO", ok_car + 1
        else:
            marca, ning = "ninguno", ning + 1
        print(f"  {str(f['name'])[:30]:<30} {a:>10,.2f} {n:>10,.2f} "
              f"{(wn or 0):>10,.2f}  {marca}")
    tot = ok_api + ok_car + ning
    if tot:
        print(f"\n  API {ok_api} ({ok_api/tot*100:.0f}%) | CARRITO {ok_car} "
              f"({ok_car/tot*100:.0f}%) | ninguno {ning}")


asyncio.run(main())
