"""Sonda 68: sc=1 contra sc=3 en TODO el catalogo de Carrefour.

En la sonda 154, para el Nestle Semi Amargo 25g:
    sc=1  ->  IsAvailable=True   Price=596,43
    sc=3  ->  IsAvailable=False  Price=994,05

Y la ficha dice "AGREGAR" con $596,43. O sea que el precio de la ficha es el de
sc=1, y el de sc=3 es OTRO. Antes de cambiar nada hay que medir:

  A) cuantos productos cambian IsAvailable entre sc=1 y sc=3
  B) cuando cambia el precio, cual coincide con la ficha (muestra de 12 fichas)
  C) que devuelve el carrito con sc=3
  D) cuantos productos existen en sc=3 y no en sc=1

Se usa una muestra grande y representativa: 2.000 productos al azar.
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
N = 2000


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
random.seed(2026)
muestra = random.sample(filas, min(N, len(filas)))
print(f"catalogo: {len(filas)} | muestra: {len(muestra)}")

# ---------- consultar sc=1 y sc=3 ----------
print("\n[1/3] consultando sc=1 y sc=3...")
res = {"1": {}, "3": {}}
lock = threading.Lock()
cola = list(muestra)


def trab():
    while True:
        with lock:
            if not cola:
                return
            f = cola.pop(0)
        for sc in ("1", "3"):
            st, b = pedir(f"/api/catalog_system/pub/products/search"
                          f"?fq=alternateIds_Ean:{f.get('ean')}&sc={sc}")
            if st != 200 or not b:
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
                            res[sc][f["ean"]] = {
                                "disp": bool(co.get("IsAvailable")),
                                "price": co.get("Price"),
                                "list": co.get("ListPrice"),
                            }
                        break


hs = [threading.Thread(target=trab) for _ in range(12)]
[h.start() for h in hs]
[h.join() for h in hs]
print(f"      sc=1: {len(res['1'])} | sc=3: {len(res['3'])}")

# ---------- A) cambios de disponibilidad ----------
print("\n" + "=" * 78)
print("A) ¿CAMBIA LA DISPONIBILIDAD ENTRE sc=1 Y sc=3?")
print("=" * 78)
ambos = [e for e in res["1"] if e in res["3"]]
igual = [(e, res["1"][e]["disp"]) for e in ambos
         if res["1"][e]["disp"] == res["3"][e]["disp"]]
dist = [(e, res["1"][e]["disp"], res["3"][e]["disp"]) for e in ambos
        if res["1"][e]["disp"] != res["3"][e]["disp"]]
print(f"  productos en los dos : {len(ambos)}")
print(f"  misma disponibilidad : {len(igual)}")
print(f"  DISTINTA             : {len(dist)} "
      f"({len(dist)/max(len(ambos),1)*100:.1f}%)")
si_no = [d for d in dist if d[1] and not d[2]]
no_si = [d for d in dist if not d[1] and d[2]]
print(f"    sc=1 SÍ, sc=3 NO : {len(si_no)}   <- el caso del Nestle")
print(f"    sc=1 NO, sc=3 SÍ : {len(no_si)}")

# ---------- B) cambios de precio ----------
print("\n" + "=" * 78)
print("B) ¿CAMBIA EL PRECIO?")
print("=" * 78)
mismo = difp = 0
cambios = []
for e in ambos:
    p1, p3 = res["1"][e]["price"], res["3"][e]["price"]
    if not p1 or not p3:
        continue
    if abs(p1 - p3) < 0.02:
        mismo += 1
    else:
        difp += 1
        cambios.append((e, p1, p3))
print(f"  mismo precio  : {mismo}")
print(f"  precio distinto: {difp} ({difp/max(mismo+difp,1)*100:.1f}%)")
if cambios:
    ratios = [max(a, b) / min(a, b) for _, a, b in cambios if a and b]
    ratios.sort()
    print(f"  ratio sc1/sc3 : mediana {ratios[len(ratios)//2]:.3f} "
          f"min {ratios[0]:.3f} max {ratios[-1]:.3f}")

# ---------- C) el carrito con sc=3 ----------
print("\n" + "=" * 78)
print("C) EL CARRITO CON sc=3")
print("=" * 78)
sku_muestra = [f["sku"] for f in muestra[:200] if f.get("sku")]
for sc in ("1", "3"):
    st, b = pedir(f"/api/checkout/pub/orderForm?sc={sc}")
    if st != 200:
        print(f"  crear carrito sc={sc}: HTTP {st}")
        continue
    o = json.loads(b)["orderFormId"]
    st2, b2 = pedir(f"/api/checkout/pub/orderForm/{o}/items?sc={sc}", "POST",
                    json.dumps({"orderItems": [
                        {"id": s, "quantity": 50, "seller": "1"}
                        for s in sku_muestra]}))
    print(f"  sc={sc}: HTTP {st2}", end="")
    if st2 == 200:
        try:
            d = json.loads(b2)
            entraron = len(d.get("items") or [])
            print(f" | entraron {entraron}/{len(sku_muestra)}")
        except ValueError:
            print(" | respuesta no JSON")
    else:
        print(f" | {b2[:100]}")

# ---------- D) que precio muestra la ficha ----------
print("\n" + "=" * 78)
print("D) 12 FICHAS: ¿el precio real es sc=1 o sc=3?")
print("=" * 78)
random.seed(7)
casos = [c for c in cambios if c[1] and c[2]]
sel = random.sample(casos, min(12, len(casos)))
por_ean = {f["ean"]: f for f in muestra}

JS = r"""() => {
    const t = n => n ? (n.innerText || '').replace(/\s+/g, ' ').trim() : null;
    return {venta: t(document.querySelector('[class*="sellingPriceValue"]'))};
}"""


def a_num(t):
    if not t:
        return None
    s = t.split("-")[0]
    s = "".join(c for c in s if c.isdigit() or c in ",")
    return float(s.replace(",", ".")) if s else None


async def main():
    from playwright.async_api import async_playwright
    out = {}
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        pg = await b.new_page()
        for e, p1, p3 in sel:
            f = por_ean.get(e)
            if not f or not f.get("link"):
                continue
            try:
                await pg.goto(f["link"], wait_until="domcontentloaded",
                              timeout=90000)
                await pg.wait_for_timeout(4000)
                out[e] = await pg.evaluate(JS)
            except Exception:  # noqa: BLE001
                pass
        await b.close()
    return out


web = asyncio.run(main())

g1 = g3 = ning = 0
for e, p1, p3 in sel:
    wn = a_num((web.get(e) or {}).get("venta"))
    if wn is None:
        continue
    if abs(wn - p1) < 0.02:
        g1 += 1
        marca = "sc=1"
    elif abs(wn - p3) < 0.02:
        g3 += 1
        marca = "sc=3"
    else:
        ning += 1
        marca = "ninguno"
    f = por_ean.get(e)
    print(f"  {str(f.get('name'))[:36]:<36} sc1={p1:>10,.2f} "
          f"sc3={p3:>10,.2f} ficha={wn:>10,.2f} -> {marca}")

print(f"\n  acierta sc=1: {g1} | acierta sc=3: {g3} | ninguno: {ning}")
