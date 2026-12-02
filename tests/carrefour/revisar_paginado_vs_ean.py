"""PRUEBA DECISIVA: la busqueda paginada trae precios distintos que el lookup.

El JSONL se arma con `_url(fqs, desde, hasta)` = products/search?_from=_to&fq=C:..&fq=P:[..]
El lookup por EAN devuelve Price=2500 List=2500.

Hay que pedir el MISMO producto DENTRO de la busqueda paginada de su categoria
y ver que precio trae ahi. Si ahi dice Price=1750, entonces VTEX devuelve
precios distintos segun como se consulte (cache por rango de precio).

El hermetico esta en /Hogar/Cocina y comedor/Hermeticos... que es C:71.
"""
import base64
import json
import sys
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent / "utils"))
from http_rapido import pedir_varios  # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HOST = "www.carrefour.com.ar"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0"
CS = "/api/catalog_system/pub/products/search"
REGION_MZ = ("U1cjY2FycmVmb3VyYXIwMDI5O2NhcnJlZm91cmFyMDA0MjtjYXJyZWZvdXJhcjAxMzc7"
             "Y2FycmVmb3VyYXIwMTY3O2NhcnJlZm91cmFyMDE5MTtjYXJyZWZvdXJhcjAyMTY7"
             "Y2FycmVmb3VyYXIwMjE4O2NhcnJlZm91cmFyMDI1ODtjYXJyZWZvdXJhcjA4OTk=")
seg = base64.b64encode(json.dumps({
    "channel": "1", "regionId": REGION_MZ, "currencyCode": "ARS",
    "currencySymbol": "$", "countryCode": "ARG", "cultureInfo": "es-AR",
    "channelPrivacy": "public"}).encode()).decode()
H = {"User-Agent": UA, "Accept": "application/json", "Cookie": f"vtex_segment={seg}"}
PID = "499578"
EAN = "7896359015160"


def ruta(fqs, desde, hasta=49):
    p = [f"_from={desde}", f"_to={hasta}", "sc=1"]
    p += ["fq=" + urllib.parse.quote(f, safe=":[]") for f in fqs]
    return f"{CS}?{'&'.join(p)}"


def precio_de(p):
    for item in p.get("items") or []:
        for s in item.get("sellers") or []:
            if str(s.get("sellerId")) != "1":
                continue
            co = s.get("commertialOffer") or {}
            if (co.get("Price") or 0) > 0:
                return (co.get("Price"), co.get("ListPrice"),
                        co.get("PriceWithoutDiscount"))
    return None


# El scraper usa estos tramos, y busca con fq=C:<cat> + fq=P:[lo TO hi]
TRAMOS = [(1, 500), (500, 1000), (1000, 2000), (2000, 3500), (3500, 5000),
          (5000, 8000), (8000, 12000), (12000, 20000), (20000, 40000),
          (40000, 100000), (100000, 500000), (500000, 99999999)]

print("=== buscando el producto DENTRO de la busqueda paginada por categoria ===")
for cat in ("71", "161", "222"):
    for lo, hi in TRAMOS:
        fqs = [f"C:{cat}", f"P:[{lo} TO {hi}]"]
        rutas = [ruta(fqs, d) for d in range(0, 2550, 50)]
        cuerpos = pedir_varios(HOST, H, rutas, hilos=16, timeout=45)
        for desde, c in zip(range(0, 2550, 50), cuerpos):
            if not c:
                continue
            try:
                dd = json.loads(c)
            except ValueError:
                continue
            for p in dd:
                if str(p.get("productId")) == PID:
                    pr = precio_de(p)
                    print(f"  C:{cat} P:[{lo} TO {hi}] _from={desde}")
                    print(f"    Price/List/PWD = {pr}")
                    if pr and pr[0] != 2500:
                        print(f"    <<< ACA DIFIERE (la API por EAN dice 2500)")
        # cortar si ya lo encontramos en este tramo
