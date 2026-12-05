"""Sonda 69: ¿sc=3 acierta el stock? 20 fichas reales.

sc=3 dice NO disponible para 1.617 de 1.999 productos (80,9%) donde sc=1 dice
SI. Si sc=3 tuviera razon, Carrefour pasaria de 16.000 a ~3.000 productos con
stock. Es demasiado para aplicarlo sin ver las fichas.

Se abren 20 fichas de productos donde:
    sc=1 dice SI, sc=3 dice NO

Y se mira si la ficha dice "AGREGAR" (se puede comprar) o "No Disponible".

IMPORTANTE: se distingue el boton visible de la ficha. "AGREGAR" presente =
se puede comprar. "NO DISPONIBLE" = no se puede.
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


def pedir(ruta, timeout=120):
    req = urllib.request.Request(BASE + ruta)
    req.add_header("User-Agent", UA)
    req.add_header("Accept", "application/json")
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
random.seed(31415)
candidatos = random.sample(filas, min(1500, len(filas)))
print(f"catalogo: {len(filas)} | revisando {len(candidatos)} para encontrar "
      f"los que sc=3 marca sin stock")

# buscar los que sc=1 dice SI y sc=3 dice NO
res = {}
lock = threading.Lock()
cola = list(candidatos)


def trab():
    while True:
        with lock:
            if not cola:
                return
            f = cola.pop(0)
        d = {}
        for sc in ("1", "3"):
            st, b = pedir(f"/api/catalog_system/pub/products/search"
                          f"?fq=alternateIds_Ean:{f.get('ean')}&sc={sc}")
            if st != 200 or not b:
                continue
            try:
                prod = json.loads(b)
            except ValueError:
                continue
            for p in prod:
                for it in p.get("items") or []:
                    for s in it.get("sellers") or []:
                        if str(s.get("sellerId")) != "1":
                            continue
                        co = s.get("commertialOffer") or {}
                        d[sc] = {"disp": bool(co.get("IsAvailable")),
                                 "price": co.get("Price")}
                        break
        if "1" in d and "3" in d:
            with lock:
                res[f["ean"]] = {**d, "name": f.get("name"),
                                 "link": f.get("link")}


hs = [threading.Thread(target=trab) for _ in range(12)]
[h.start() for h in hs]
[h.join() for h in hs]

conflicto = [{"ean": e, **v} for e, v in res.items()
             if v["1"]["disp"] and not v["3"]["disp"]]
print(f"  encontrados con sc=1 SI y sc=3 NO: {len(conflicto)}")

random.seed(777)
muestra = random.sample(conflicto, min(20, len(conflicto)))

JS = r"""() => {
    const body = document.body.innerText || '';
    const t = n => n ? (n.innerText || '').replace(/\s+/g, ' ').trim() : null;
    const btns = [...document.querySelectorAll('button')]
        .map(b => (b.innerText || '').trim()).filter(Boolean);
    return {
        venta: t(document.querySelector('[class*="sellingPriceValue"]')),
        hayAgregar: btns.some(x => /^agregar$/i.test(x)),
        hayNoDisp: /no disponible/i.test(body.slice(0, 8000)),
        botones: btns.slice(0, 12),
    };
}"""


async def main():
    from playwright.async_api import async_playwright
    out = {}
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        pg = await b.new_page()
        for c in muestra:
            if not c.get("link"):
                continue
            try:
                await pg.goto(c["link"], wait_until="domcontentloaded",
                              timeout=90000)
                await pg.wait_for_timeout(4500)
                out[c["ean"]] = await pg.evaluate(JS)
            except Exception as e:  # noqa: BLE001
                out[c["ean"]] = {"error": type(e).__name__}
        await b.close()
    return out


web = asyncio.run(main())

print("\n" + "=" * 92)
print("20 FICHAS: ¿sc=3 tiene razón?")
print("=" * 92)
print(f"  {'producto':<40} {'sc1':>5} {'sc3':>5} {'ficha':<16} verdicto")
print("  " + "-" * 90)

sc3_ok = sc1_ok = ambiguo = 0
for c in muestra:
    r = web.get(c["ean"]) or {}
    if r.get("error"):
        print(f"  {str(c.get('name'))[:40]:<40} {'':>5} {'':>5} "
              f"error {r['error']}")
        continue
    agregar = r.get("hayAgregar")
    nodisp = r.get("hayNoDisp")
    if agregar:
        ficha = "SE PUEDE"
        ver = "acierta sc=1"
        sc1_ok += 1
    elif nodisp:
        ficha = "NO DISP."
        ver = "acierta sc=3"
        sc3_ok += 1
    else:
        ficha = "?"
        ver = "ambiguo"
        ambiguo += 1
    print(f"  {str(c.get('name'))[:40]:<40} {'SI':>5} {'NO':>5} "
          f"{ficha:<16} {ver}")

print(f"\n  acierta sc=1 (se puede comprar): {sc1_ok}")
print(f"  acierta sc=3 (no disponible)   : {sc3_ok}")
print(f"  ambiguo                        : {ambiguo}")
