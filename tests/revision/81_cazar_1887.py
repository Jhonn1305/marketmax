"""Sonda 2: cazar de donde sale 1887.3.

La sonda anterior mostro:
  - en pantalla: $ 38.500,00 (1 K.), $ 3.465,00 c/u, $ 7.700,00
  - JSON-LD: lowPrice=3465
  - API catalogo con sc: 3465
  - NO aparecio 1887.3 en ninguna respuesta

Asi que el 1887.3 no viene de la web publica. Hay que probar las variantes de la
API que usa el scraper: con y sin sc, con y sin regionId, y el endpoint de
"intelligent search" (el que usa el buscador) que devuelve precios por sucursal.
"""
import base64
import json
import urllib.parse

import http.client

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
HOST = "www.carrefour.com.ar"
EAN = "7613287529497"
PID = "679742"
BUSCADO = 1887.3


def pedir(ruta, host=HOST, cab=None):
    h = {"User-Agent": UA, "Accept": "application/json"}
    if cab:
        h.update(cab)
    try:
        c = http.client.HTTPSConnection(host, timeout=45)
        c.request("GET", ruta, headers=h)
        r = c.getresponse()
        b = r.read().decode("utf-8", "replace")
        st = r.status
        c.close()
        return st, b
    except Exception as e:
        return 0, str(e)


def precios_de(body):
    """Saca todos los pares precio/lista que haya en la respuesta."""
    try:
        d = json.loads(body)
    except (ValueError, TypeError):
        return None
    if not isinstance(d, (list, dict)):
        return None
    if isinstance(d, dict):
        d = d.get("products") or d.get("records") or [d]
    out = []
    for p in d:
        for item in p.get("items") or []:
            for s in item.get("sellers") or []:
                if str(s.get("sellerId")) != "1":
                    continue
                co = s.get("commertialOffer") or {}
                out.append((co.get("Price"), co.get("ListPrice"),
                            co.get("IsAvailable"), s.get("sellerName")))
    return out


# region de Mendoza
st, b = pedir("/api/checkout/pub/regions?country=ARG&postalCode=5501")
rid = None
try:
    rid = json.loads(b)[0]["id"]
except Exception:
    pass
print(f"regionId Mendoza: {str(rid)[:50]}...\n")

Q_EAN = urllib.parse.quote(f"alternateIds_Ean:{EAN}")
Q_PID = urllib.parse.quote(f"productId:{PID}")

PRUEBAS = [
    ("catalogo sc=1 (lo que usa el scraper)",
     f"/api/catalog_system/pub/products/search?fq={Q_EAN}&sc=1"),
    ("catalogo SIN sc",
     f"/api/catalog_system/pub/products/search?fq={Q_EAN}"),
    ("catalogo sc=1 + regionId",
     f"/api/catalog_system/pub/products/search?fq={Q_EAN}&sc=1&regionId="
     + urllib.parse.quote(rid or "", safe="")),
    ("catalogo por productId sc=1",
     f"/api/catalog_system/pub/products/search?fq={Q_PID}&sc=1"),
    ("catalogo sin sc por productId",
     f"/api/catalog_system/pub/products/search?fq={Q_PID}"),
    ("paginado _from/_to como _url()",
     f"/api/catalog_system/pub/products/search?_from=0&_to=49&sc=1&fq={Q_EAN}"),
    ("intelligent search",
     f"/api/io/_v/api/intelligent-search/product_search?query={EAN}&count=5"),
    ("intelligent search por nombre",
     "/api/io/_v/api/intelligent-search/product_search?query=nestle%20chocolate%20mani%2090&count=5"),
]

print("=" * 78)
print(f"{'PRUEBA':<42} {'Price':>10} {'ListPrice':>10} {'stock':>6}")
print("=" * 78)
hallado = []
for etq, ruta in PRUEBAS:
    st, b = pedir(ruta)
    if st != 200:
        print(f"{etq:<42} {'HTTP ' + str(st):>10}")
        continue
    ps = precios_de(b)
    if ps is None:
        print(f"{etq:<42} {'no parsea':>10}")
        continue
    if not ps:
        print(f"{etq:<42} {'0 ofertas':>10}")
        continue
    for pr, lp, av, sn in ps[:3]:
        marca = "  <<< 1887.3!" if pr and abs(float(pr) - BUSCADO) < 0.01 else ""
        print(f"{etq:<42} {str(pr):>10} {str(lp):>10} {str(av):>6}{marca}")
        if pr and abs(float(pr) - BUSCADO) < 0.01:
            hallado.append((etq, ruta))

# buscar 1887.3 en el CUERPO CRUDO de cada respuesta, aunque no parsee
print("\n" + "=" * 78)
print("BUSQUEDA DEL NUMERO EN EL CUERPO CRUDO")
print("=" * 78)
for etq, ruta in PRUEBAS:
    st, b = pedir(ruta)
    if str(BUSCADO) in b:
        print(f"  ENCONTRADO en: {etq}")
        i = b.find(str(BUSCADO))
        print(f"     ...{b[max(0,i-200):i+100]}...")
        hallado.append((etq, ruta))
    else:
        print(f"  no: {etq}")

if hallado:
    print("\n>>> FUENTES DONDE APARECE 1887.3:")
    for e, r in hallado:
        print(f"    {e}\n      {r[:150]}")
else:
    print("\n>>> 1887.3 NO aparece en ninguna variante de la API publica.")
