"""Sonda 47: productos POR KILO con descuento. La formula final.

Sobre 2.551 SKUs quedo claro:
   um == 1  ->  sellingPrice es el precio que muestra la ficha
   um != 1  ->  sellingPrice = precio_kilo * um, asi que
                precio_kilo = sellingPrice / um

Falta el cruce: un producto por kilo que ADEMAS tenga descuento. Para esos, el
catalogo (precio de gondola sin descuento) no alcanza y hay que usar
sellingPrice / um.

Esta sonda:
  1) busca los SKUs con um != 1 que tengan priceTags en el carrito
  2) verifica en TODOS que selling == catalogo * um o que selling < catalogo * um
  3) abre 10 fichas de esos y comprueba la formula contra la web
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
            M.append({"sku": sku, "nombre": p.get("productName"), "link": p["link"],
                      "um": it.get("unitMultiplier") or 1,
                      "cat": float(co["Price"]),
                      "teasers": [str(t.get("Name") or t.get("<Name>k__BackingField") or "")
                                  for t in (co.get("Teasers") or [])]})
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

pesados = []
for x in M:
    it = car.get(x["sku"])
    if not it or x["um"] == 1:
        continue
    sell = (it.get("sellingPrice") or 0) / 100
    um = it.get("unitMultiplier") or x["um"]
    pesados.append({**x, "um_carrito": um, "sell": sell,
                    "por_kilo": sell / um if um else None,
                    "tags": len(it.get("priceTags") or []),
                    "qty": it.get("quantity")})

print("=" * 78)
print(f"PRODUCTOS POR KILO: {len(pesados)}")
print("=" * 78)
con_desc = [x for x in pesados if x["tags"]]
sin_desc = [x for x in pesados if not x["tags"]]
print(f"  con priceTags (descuento): {len(con_desc)}")
print(f"  sin descuento            : {len(sin_desc)}")

exacto = sum(1 for x in pesados
             if abs(x["sell"] - x["cat"] * x["um_carrito"]) < 0.02)
print(f"\n  selling == catalogo * um : {exacto}/{len(pesados)}")
malo = [x for x in pesados if abs(x["sell"] - x["cat"] * x["um_carrito"]) >= 0.02]
print(f"  los que no cumplen       : {len(malo)}")
for x in malo[:8]:
    print(f"    {x['nombre'][:36]:<36} um {x['um_carrito']:<4} cat {x['cat']:>10,.2f} "
          f"sell {x['sell']:>10,.2f}  cat*um {x['cat']*x['um_carrito']:>10,.2f} "
          f"| selling/um {x['por_kilo']:>10,.2f}  tags {x['tags']}")

print("\n" + "=" * 78)
print("LOS QUE TIENEN DESCUENTO (ahi manda selling/um, no el catalogo)")
print("=" * 78)
print(f"  {'producto':<32} {'um':>5} {'catalogo':>10} {'sell':>10} "
      f"{'sell/um':>10} {'ratio':>7}")
for x in sorted(con_desc, key=lambda z: z["cat"] / z["por_kilo"], reverse=True)[:15]:
    print(f"  {str(x['nombre'])[:32]:<32} {x['um_carrito']:<5} {x['cat']:>10,.2f} "
          f"{x['sell']:>10,.2f} {x['por_kilo']:>10,.2f} "
          f"{x['cat']/x['por_kilo']:>7.3f}")
    if x["teasers"]:
        print(f"       teaser: {x['teasers'][0][:70]}")

# ------------------------------------------------------------- fichas
random.seed(4242)
muestra = random.sample(con_desc, min(10, len(con_desc)))

JS = r"""() => {
    const t = n => n ? (n.innerText || '').replace(/\s+/g, ' ').trim() : null;
    const v = document.querySelector('[class*="sellingPriceValue"]');
    if (!v) return null;
    const c = v.closest('div');
    const p = c ? (c.parentElement || c) : null;
    return {venta: t(v), padre: p ? t(p).slice(0, 200) : null};
}"""


def a_num(t):
    if not t:
        return None
    s = t.split("-")[0]
    s = "".join(ch for ch in s if ch.isdigit() or ch in ",.")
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
print("10 POR KILO CON DESCUENTO: selling/um contra la FICHA")
print("=" * 78)
print(f"  {'producto':<30} {'um':>5} {'catalogo':>10} {'sell/um':>10} {'WEB':>10}  ok")
print("  " + "-" * 82)
bien = mal = 0
for x in muestra:
    r = web.get(x["sku"]) or {}
    wn = a_num(r.get("venta"))
    ok = wn is not None and abs(x["por_kilo"] - wn) < 0.02
    cal = wn is not None and abs(x["cat"] - wn) < 0.02
    if ok:
        bien += 1
    elif wn is not None:
        mal += 1
    marca = "SI" if ok else ("no (acierta catalogo)" if cal else "NO")
    print(f"  {str(x['nombre'])[:30]:<30} {x['um_carrito']:<5} {x['cat']:>10,.2f} "
          f"{x['por_kilo']:>10,.2f} {(wn or 0):>10,.2f}  {marca}")

print(f"\n  selling/um acierta {bien}/{bien+mal} de los por kilo con descuento")
