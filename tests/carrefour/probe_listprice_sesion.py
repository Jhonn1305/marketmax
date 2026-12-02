"""Carrefour, paso 3: el precio de lista y el stock por sucursal.

Dos cosas prometedoras:
  a) ListPrice viene distinto de Price (3030 vs 1970). En Jumbo era basura
     (x82 por impuestos). Hay que ver si en Carrefour es REAL:
     1970/3030 = 65% -> un 35% de descuento. Coincide con lo que se ve en la web?
  b) AvailableQuantity=99999 y IsAvailable=True para todo => es el stock
     "sin sucursal", igual que Jumbo. Hay que conseguir el vtex_segment.

Para (b) se prueba:
  1. /api/sessions sin cookie (como se descubrio en Jumbo)
  2. la home: que cookies setea, que hay en el HTML (regionId, storeId)
  3. /api/checkout/pub/regions
"""
import json
import sys
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent / "utils"))
from http_rapido import Sesion  # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HOST = "www.carrefour.com.ar"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0"
H = {"User-Agent": UA, "Accept": "application/json"}
CS = "/api/catalog_system/pub/products/search"


def url(fqs=(), desde=0, hasta=49, sc=1):
    p = [f"_from={desde}", f"_to={hasta}", f"sc={sc}"]
    p += ["fq=" + urllib.parse.quote(f, safe=":[]") for f in fqs]
    return CS + "?" + "&".join(p)


if __name__ == "__main__":
    ses = Sesion(HOST, headers=H, timeout=45)
    try:
        print("=== A. ListPrice: es un precio real? ===")
        d = ses.json(url(("P:[1 TO 99999999]",), 0, 49))
        filas = []
        for p in d or []:
            for item in p.get("items") or []:
                for s in item.get("sellers") or []:
                    co = s.get("commertialOffer") or {}
                    pr, lp = co.get("Price"), co.get("ListPrice")
                    if pr and lp and lp > pr:
                        filas.append((p.get("productName")[:44], pr, lp,
                                      round((1 - pr / lp) * 100)))
        print(f"  de 50 productos, {len(filas)} tienen ListPrice > Price")
        for f in filas[:8]:
            print(f"    {f[0]:44} ${f[1]:<9} lista ${f[2]:<9} -{f[3]}%")
        # proporciones tipicas
        props = sorted({f[3] for f in filas})
        print(f"  descuentos vistos: {props}")

        print("\n=== B. /api/sessions sin cookie ===")
        for q in ("?items=checkout,store,regionId,sc",
                  "?items=regionId",
                  "?items=store"):
            d = ses.json("/api/sessions" + q)
            print(f"  {q:40} -> {str(d)[:150]}")

        print("\n=== C. /api/checkout/pub/regions ===")
        print(f"  {str(ses.json('/api/checkout/pub/regions'))[:200]}")

        print("\n=== D. la home: cookies y pistas de sucursal ===")
        req = urllib.request.Request(f"https://{HOST}/", headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=45) as r:
            html = r.read().decode("utf-8", "replace")
            cookies = r.headers.get_all("Set-Cookie") or []
        print(f"  HTML {len(html)} bytes, {len(cookies)} cookies")
        for c in cookies[:12]:
            print(f"    {c.split(';')[0][:100]}")
        for clave in ("regionId", "storeId", "salesChannel", "SEGMENTO", "sucursal"):
            i = html.find(clave)
            if i >= 0:
                print(f"  '{clave}' en HTML: ...{html[max(0, i - 40):i + 90]}...".replace("\n", " "))
    finally:
        ses.cerrar()
