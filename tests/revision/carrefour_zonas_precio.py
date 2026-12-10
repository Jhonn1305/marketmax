# -*- coding: utf-8 -*-
r"""¿Carrefour tiene precios distintos por punto de retiro, o es uno solo?"""
import json
import urllib.request
from concurrent.futures import ThreadPoolExecutor

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0",
      "Accept": "application/json"}
HOST = "www.carrefour.com.ar"

# Items de prueba (EAN reales del catalogo)
EANS = ["7790045826200", "7790070507341", "7790170902503"]
SELLERS = ["carrefourar0029", "carrefourar0042", "carrefourar0216"]

print("=== 1) ¿el precio cambia segun la region de Carrefour? ===")
print("   (carrefourar0029 = Hiper Mendoza Azul)")
print()


def consultar(seller, ean):
    import base64
    # Carrefour no arma regionId con SW#; se prueba el segmento con el CP
    seg = base64.b64encode(json.dumps({
        "channel": "1", "regionId": seller, "currencyCode": "ARS",
        "countryCode": "ARG", "cultureInfo": "es-AR",
        "channelPrivacy": "public"}).encode()).decode()
    h = dict(UA)
    h["Cookie"] = "vtex_segment=" + seg
    url = (f"https://{HOST}/api/catalog_system/pub/products/search"
           f"?fq=alternateIds_Ean:{ean}&sc=1&_from=0&_to=0")
    try:
        d = json.loads(urllib.request.urlopen(
            urllib.request.Request(url, headers=h), timeout=25).read())
        if not d:
            return None
        o = d[0]["items"][0]["sellers"][0]["commertialOffer"]
        return o.get("Price"), o.get("IsAvailable")
    except Exception:
        return None


with ThreadPoolExecutor(max_workers=6) as ex:
    futuros = {(s, e): ex.submit(consultar, s, e) for s in SELLERS for e in EANS}
    resultados = {k: f.result() for k, f in futuros.items()}

print(f"{'EAN':18} " + " ".join(f"{s[-8:]:>12}" for s in SELLERS))
print("-" * 60)
for ean in EANS:
    fila = []
    for s in SELLERS:
        r = resultados.get((s, ean))
        if r:
            fila.append(f"{r[0]:>12}")
        else:
            fila.append(f"{'—':>12}")
    print(f"{ean:18} " + " ".join(fila))

print()
print("=== 2) ¿la cookie de region de Carrefour es como la de VEA? ===")
for cp in ["5501", "1000"]:
    url = (f"https://{HOST}/api/checkout/pub/regions"
           f"?country=ARG&postalCode={cp}&sc=1")
    try:
        d = json.loads(urllib.request.urlopen(
            urllib.request.Request(url, headers=UA), timeout=25).read())
        lista = d if isinstance(d, list) else [d]
        total = sum(len(r.get("sellers") or []) for r in lista)
        print(f"   CP {cp}: {len(lista)} regiones, {total} sellers")
    except Exception as e:
        print(f"   CP {cp}: ERR {getattr(e,'code',e)}")
