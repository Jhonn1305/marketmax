# -*- coding: utf-8 -*-
r"""¿Por que solo encontré 6 sucursales de Mendoza de 36?

Las que aparecen en la lista del sitio pueden no estar en las "regiones" de un
CP, pero sí existir como seller. Probar los nombres de las calles.
"""
import base64
import json
import urllib.request

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0"}
HOST = "www.vea.com.ar"
OBJ = "23210317001"

# Nombres de las sucursales que paso el usuario, para inferir posibles storeId
SOSPECHOSAS = [
    "jumboargentinav162lujan",            # "Vea Mendoza Luján de Cuyo"
    "jumboargentinav191irigoyen858",
    "jumboargentinav19425demayoyjujuy",
    "jumboargentinav402patricia",         # "Patricias Mendocinas"
    "jumboargentinav440chacabuco",
    "jumboargentinav631sanpedro",
    "jumboargentinav696sanjuan",
]


def consultar(store):
    rid = base64.b64encode(f"SW#{store}".encode()).decode()
    seg = base64.b64encode(json.dumps({
        "channel": "34", "regionId": rid, "currencyCode": "ARS",
        "countryCode": "ARG", "cultureInfo": "es-AR", "channelPrivacy": "public",
    }).encode()).decode()
    url = (f"https://{HOST}/api/catalog_system/pub/products/search"
           f"?fq=alternateIds_RefId:{OBJ}&sc=34&_from=0&_to=0")
    hdr = dict(UA)
    hdr["Cookie"] = "vtex_segment=" + seg
    try:
        d = json.loads(urllib.request.urlopen(
            urllib.request.Request(url, headers=hdr), timeout=25).read())
        if not d:
            return None
        o = d[0]["items"][0]["sellers"][0]["commertialOffer"]
        return o.get("Price")
    except Exception:
        return None


print("El discriminador: Mendoza = $6790. Otra region = $5320.37")
print()
for s in SOSPECHOSAS:
    p = consultar(s)
    if p is None:
        print(f"   {s:42} -> (sin datos)")
    else:
        marca = "MENDOZA" if abs(p - 6790.0) < 1 else "otra region"
        print(f"   {s:42} ${p:>10,.2f}  {marca}")

print()
print("=== ¿el CP filtra la lista de sucursales? ===")
for cp in ["5500", "5501", "5519", "5600"]:
    url = ("https://www.vea.com.ar/api/checkout/pub/regions"
           f"?country=ARG&postalCode={cp}&sc=34")
    try:
        d = json.loads(urllib.request.urlopen(
            urllib.request.Request(url, headers=UA), timeout=25).read())
        lista = d if isinstance(d, list) else [d]
        n = sum(len(r.get("sellers") or []) for r in lista)
        print(f"   CP {cp}: {len(lista)} regiones, {n} sellers")
    except Exception as e:
        print(f"   CP {cp}: ERR {getattr(e,'code',e)}")
