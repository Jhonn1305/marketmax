"""Sonda 38: catalogo vs carrito vs web, con links ABSOLUTOS y esperando el precio.

La sonda 114 fallo por dos errores mios:
  - sumaba BASE a un link que ya venia absoluto (`www.carrefour.com.arwww...`)
  - no esperaba a que apareciera el selector (4 s no alcanzan)

Ahora si:
  A) carrito de 300 SKUs: cuantas lineas traen descuento y si el catalogo
     coincide con `sellingPrice`
  B) 15 fichas reales: catalogo / carrito / web, quien gana
"""
import asyncio
import json
import urllib.error
import urllib.request

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
BASE = "https://www.carrefour.com.ar"


def pedir(ruta, metodo="GET", cuerpo=None, timeout=120):
    datos = cuerpo.encode("utf-8") if isinstance(cuerpo, str) else cuerpo
    req = urllib.request.Request(ruta if ruta.startswith("http") else BASE + ruta,
                                 data=datos, method=metodo)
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

print("=" * 78)
print("A) CARRITO 300 SKUs x 2 unidades")
print("=" * 78)
print(f"  lineas: {len(car)}/{len(M)}")
con = igual = men = 0
for x in M:
    it = car.get(x["sku"])
    if not it:
        continue
    p = (it.get("price") or 0) / 100
    sp = (it.get("sellingPrice") or 0) / 100
    if sp < p - 0.01:
        con += 1
    a = x["api"] or 0
    if abs(a - sp) < 0.02:
        igual += 1
    if sp < a - 0.02:
        men += 1
print(f"  sellingPrice < price (hay oferta) : {con}")
print(f"  catalogo Price == sellingPrice    : {igual}")
print(f"  carrito MAS BARATO que el catalogo: {men}")

print("\n" + "=" * 78)
print("B) 15 fichas: catalogo vs carrito vs web")
print("=" * 78)
muestra = [x for x in M if x.get("link")][:15]

JS = r"""() => {
    const n = document.querySelector('[class*="sellingPriceValue"]');
    if (!n) return null;
    const t = (n.innerText || '').replace(/\s+/g, ' ').trim();
    return t;
}"""


async def abrir(urls):
    from playwright.async_api import async_playwright
    res = {}
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        pg = await b.new_page()
        for u in urls:
            try:
                await pg.goto(u, wait_until="domcontentloaded", timeout=90000)
                try:
                    await pg.wait_for_selector('[class*="sellingPriceValue"]',
                                               timeout=20000)
                except Exception:  # noqa: BLE001
                    pass
                res[u] = await pg.evaluate(JS)
            except Exception as e:  # noqa: BLE001
                res[u] = f"ERR {type(e).__name__}"
        await b.close()
    return res


def a_num(t):
    """'$ 3.465,00 - 55%' -> 3465.0"""
    if not t:
        return None
    s = t.split("-")[0]
    s = "".join(c for c in s if c.isdigit() or c in ",.")
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    return float(s) if s else None


urls = [x["link"] for x in muestra]
web = asyncio.run(abrir(urls))

print(f"  {'producto':<30} {'catalogo':>11} {'carrito':>11} {'web':>11}  quien")
print("  " + "-" * 82)
vk = vc = emp = nin = 0
for x in muestra:
    w = web.get(x["link"])
    wn = a_num(w)
    it = car.get(x["sku"])
    sp = ((it.get("sellingPrice") or 0) / 100) if it else None
    api = x["api"]
    marca = "-"
    if wn is not None and sp is not None and api is not None:
        okc = abs(api - wn) < 0.02
        okcr = abs(sp - wn) < 0.02
        if okc and okcr:
            marca, emp = "los dos", emp + 1
        elif okc:
            marca, vk = "CATALOGO", vk + 1
        elif okcr:
            marca, vc = "CARRITO", vc + 1
        else:
            marca, nin = "NINGUNO", nin + 1
    print(f"  {str(x['nombre'])[:30]:<30} {api or 0:>11,.2f} {(sp or 0):>11,.2f} "
          f"{(wn or 0):>11,.2f}  {marca}")
    if wn is None:
        print(f"      web: {w!r}")

print(f"\n  catalogo {vk} | carrito {vc} | los dos {emp} | ninguno {nin}")
