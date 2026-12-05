"""Sonda 72: ¿cuanto cambia el catalogo con la cookie de Godoy Cruz?

La cookie de sesion cambia DOS cosas:
    Nestle Semi Amargo : IsAvailable False (antes True), Price 2.209 (antes 596)
    Nestle 90g         : IsAvailable True  (igual),      Price 3.465 (igual)

Antes de ponerla en el scraper hay que medir el impacto:
  A) cuantos productos cambian IsAvailable
  B) cuantos cambian de precio, y en que direccion
  C) si el precio con cookie coincide con la ficha (12 fichas, con navegador)

Se trabaja sobre una muestra de 1.500 productos al azar.
"""
import asyncio
import json
import random
import threading
import time
import urllib.error
import urllib.request

SEGMENTO = ("eyJjYW1wYWlnbnMiOm51bGwsImNoYW5uZWwiOiIxIiwicHJpY2VUYWJsZXMiOm51bGwsInJlZ2lv"
            "bklkIjoiVTFjalkyRnljbVZtYjNWeVlYSXdNRFU1TzJOaGNuSmxabTkxY21GeU1EZzVPUT09IiwidXRt"
            "X2NhbXBhaWduIjpudWxsLCJ1dG1fc291cmNlIjpudWxsLCJ1dG1pX2NhbXBhaWduIjpudWxsLCJj"
            "dXJyZW5jeUNvZGUiOiJBUlMiLCJjdXJyZW5jeVN5bWJvbCI6IiQiLCJjb3VudHJ5Q29kZSI6IkFS"
            "RyIsImN1bHR1cmVJbmZvIjoiZXMtQVIiLCJhZG1pbl9jdWx0dXJlSW5mbyI6ImVzLUFSIiwiY2hh"
            "bm5lbFByaXZhY3kiOiJwdWJsaWMiLCJmYWNldHMiOiJkZWxpdmVyeVpvbmVzSGFzaD05NTBkMTA4"
            "NDk3MmM5NDMwMDE2ODc0MGQ4NjM1NDcwOTtwaWNrdXBQb2ludHNIYXNoPTMyOTljZTUzOWRhNzYx"
            "MWRmNTU5MDU1MDAzZWIyOGQ2O2NvdW50cnk9QVJHO2Nvb3JkaW5hdGVzPS02OC44NDc0NzcyLCAt"
            "MzIuOTIyNDcwNTsifQ")
BASE = "https://www.carrefour.com.ar"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
N = 1500


def pedir(ruta, con_cookie):
    h = {"User-Agent": UA, "Accept": "application/json"}
    if con_cookie:
        h["Cookie"] = f"vtex_segment={SEGMENTO}"
    req = urllib.request.Request(BASE + ruta, headers=h)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read().decode("utf-8", "replace"))
    except Exception:  # noqa: BLE001
        return None


filas = [json.loads(l) for l in
         open(r"D:\Escritorio\MARKETMAX\CARREFOUR\carrefour_catalogo_v1.jsonl",
              encoding="utf-8")]
random.seed(555)
muestra = random.sample(filas, min(N, len(filas)))
print(f"catalogo: {len(filas)} | muestra: {N}")

print("\n[1/2] consultando SIN cookie y CON cookie...")
res = {"sin": {}, "con": {}}
lock = threading.Lock()
cola = list(muestra)
t0 = time.time()


def trab():
    while True:
        with lock:
            if not cola:
                return
            f = cola.pop(0)
        for modo in ("sin", "con"):
            d = pedir(f"/api/catalog_system/pub/products/search"
                      f"?fq=alternateIds_Ean:{f.get('ean')}&sc=1",
                      con_cookie=(modo == "con"))
            if not d:
                continue
            for p in d:
                for it in p.get("items") or []:
                    for s in it.get("sellers") or []:
                        if str(s.get("sellerId")) != "1":
                            continue
                        co = s.get("commertialOffer") or {}
                        with lock:
                            res[modo][f["ean"]] = {
                                "disp": bool(co.get("IsAvailable")),
                                "price": co.get("Price"),
                                "qty": co.get("AvailableQuantity"),
                            }
                        break


hs = [threading.Thread(target=trab) for _ in range(10)]
[h.start() for h in hs]
[h.join() for h in hs]
print(f"      {time.time()-t0:.0f}s | sin={len(res['sin'])} con={len(res['con'])}")

ambos = [e for e in res["sin"] if e in res["con"]]

print("\n" + "=" * 78)
print("A) ¿CAMBIA LA DISPONIBILIDAD CON LA COOKIE?")
print("=" * 78)
dist_disp = [(e, res["sin"][e]["disp"], res["con"][e]["disp"]) for e in ambos
             if res["sin"][e]["disp"] != res["con"][e]["disp"]]
si_no = [d for d in dist_disp if d[1] and not d[2]]
no_si = [d for d in dist_disp if not d[1] and d[2]]
print(f"  productos comparados : {len(ambos)}")
print(f"  misma disponibilidad : {len(ambos) - len(dist_disp)}")
print(f"  DISTINTA             : {len(dist_disp)} "
      f"({len(dist_disp)/max(len(ambos),1)*100:.1f}%)")
print(f"    sin cookie SI, con cookie NO : {len(si_no)}   <- el Nestle")
print(f"    sin cookie NO, con cookie SI : {len(no_si)}")
con_stock_con = sum(1 for e in ambos if res["con"][e]["disp"])
con_stock_sin = sum(1 for e in ambos if res["sin"][e]["disp"])
print(f"\n  con stock SIN cookie: {con_stock_sin}")
print(f"  con stock CON cookie: {con_stock_con}")

print("\n" + "=" * 78)
print("B) ¿CAMBIA EL PRECIO CON LA COOKIE?")
print("=" * 78)
cambios = []
for e in ambos:
    p1, p2 = res["sin"][e]["price"], res["con"][e]["price"]
    if not p1 or not p2:
        continue
    if abs(p1 - p2) >= 0.02:
        cambios.append((e, p1, p2))
print(f"  mismo precio   : {len(ambos) - len(cambios)}")
print(f"  precio distinto: {len(cambios)} "
      f"({len(cambios)/max(len(ambos),1)*100:.1f}%)")
if cambios:
    suben = sum(1 for _, a, b in cambios if b > a)
    bajan = sum(1 for _, a, b in cambios if b < a)
    ratios = sorted(max(a, b) / min(a, b) for _, a, b in cambios if a and b)
    print(f"    sube con cookie : {suben}")
    print(f"    baja con cookie : {bajan}")
    print(f"    ratio mediana   : {ratios[len(ratios)//2]:.3f} "
          f"| max {ratios[-1]:.2f}")

# ---------------------------------------------------------- fichas
print("\n" + "=" * 78)
print("C) 12 FICHAS CON COOKIE: ¿el precio coincide?")
print("=" * 78)
random.seed(11)
sel = random.sample(ambos, min(40, len(ambos)))
por_ean = {f["ean"]: f for f in muestra}
sel = [e for e in sel if por_ean.get(e, {}).get("link")][:12]

JS = r"""() => {
    const t = n => n ? (n.innerText || '').replace(/\s+/g, ' ').trim() : null;
    const btns = [...document.querySelectorAll('button')]
        .map(b => (b.innerText || '').replace(/\s+/g, ' ').trim());
    return {
        venta: t(document.querySelector('[class*="sellingPriceValue"]')),
        hayAgregar: btns.some(x => /^agregar$/i.test(x)),
        hayNoDisp: /no disponible/i.test((document.body.innerText || '').slice(0, 9000)),
    };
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
        ctx = await b.new_context(locale="es-AR",
                                  timezone_id="America/Argentina/Buenos_Aires")
        await ctx.add_cookies([{
            "name": "vtex_segment", "value": SEGMENTO,
            "domain": "www.carrefour.com.ar", "path": "/",
        }])
        pg = await ctx.new_page()
        for e in sel:
            f = por_ean[e]
            try:
                await pg.goto(f["link"], wait_until="domcontentloaded",
                              timeout=90000)
                await pg.wait_for_timeout(4500)
                out[e] = await pg.evaluate(JS)
            except Exception:  # noqa: BLE001
                pass
        await b.close()
    return out


web = asyncio.run(main())

g_con = g_sin = 0
for e in sel:
    r = web.get(e) or {}
    wn = a_num(r.get("venta"))
    pc = res["con"][e]["price"]
    ps = res["sin"][e]["price"]
    marca = ""
    if wn is not None:
        if abs(wn - (pc or 0)) < 0.02:
            marca = "CON cookie"
            g_con += 1
        elif abs(wn - (ps or 0)) < 0.02:
            marca = "SIN cookie"
            g_sin += 1
        else:
            marca = "ninguno"
    boton = "AGREGAR" if r.get("hayAgregar") else (
        "NO DISP" if r.get("hayNoDisp") else "?")
    print(f"  {str(por_ean[e].get('name'))[:34]:<34} "
          f"sin={ps:>9,.2f} con={pc:>9,.2f} ficha={wn or 0:>9,.2f} "
          f"{boton:<8} {marca}")

print(f"\n  acierta CON cookie : {g_con}")
print(f"  acierta SIN cookie : {g_sin}")
