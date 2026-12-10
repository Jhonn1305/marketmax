# -*- coding: utf-8 -*-
r"""La cookie `seguimiento_seller` elige la sucursal. Probar con cada una."""
import json
import urllib.request
from concurrent.futures import ThreadPoolExecutor

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0"}
OBJ = "23210317001"
REF_MENDOZA = 6790.0


def consultar(seller, extra_cookies=""):
    """Consulta con la cookie seguimiento_seller."""
    cookie = f"seguimiento_seller={seller}"
    if extra_cookies:
        cookie += "; " + extra_cookies
    h = dict(UA)
    h["Cookie"] = cookie
    url = ("https://www.vea.com.ar/api/catalog_system/pub/products/search"
           f"?fq=alternateIds_RefId:{OBJ}&sc=34&_from=0&_to=0")
    try:
        d = json.loads(urllib.request.urlopen(
            urllib.request.Request(url, headers=h), timeout=25).read())
        if not d:
            return None
        o = d[0]["items"][0]["sellers"][0]["commertialOffer"]
        return o.get("Price"), o.get("IsAvailable")
    except Exception:
        return None


# Candidatas de Mendoza: las 8 conocidas + algunas del dropdown
CANDIDATAS = [
    "jumboargentinav171sarmientoyalen",       # conocida (Mendoza)
    "jumboargentinav185sanmartin1211",
    "jumboargentinav191irigoyen858",
    "jumboargentinav19425demayoyjujuy",
    "jumboargentinav545tupungato",
    "jumboargentinav548sancarlos",
    "jumboargentinav803avdellibertadornorte",
    "jumboargentinav914malargue",
    # esta es la que el usuario eligio en la captura: Perito Moreno 1481
    "jumboargentinav546bdalvian",
    # control negativo (otra region)
    "jumboargentinav008chivilcoy",
]

print(f"{'SELLER':42} {'PRECIO':>10} {'STOCK':>7}  ZONA")
print("-" * 74)
resultados = {}
with ThreadPoolExecutor(max_workers=6) as ex:
    futuros = {s: ex.submit(consultar, s) for s in CANDIDATAS}
    for s in CANDIDATAS:
        r = futuros[s].result()
        if r is None:
            print(f"{s:42} {'sin datos':>10}")
            continue
        p, a = r
        resultados[s] = (p, a)
        zona = "MENDOZA" if p and abs(p - REF_MENDOZA) < 1 else "otra"
        print(f"{s:42} {p:>10} {str(a):>7}  {zona}")

print()
print("=== ¿la cookie cambia el resultado? comparar con regionId ===")
print("   Si los precios coinciden con lo de antes, la cookie SI elige sucursal.")
