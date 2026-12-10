# -*- coding: utf-8 -*-
r"""Identificar las sucursales de MENDOZA de verdad.

Una sucursal de Mendoza se reconoce porque su regionId devuelve precios y stock
distintos de la sucursal de Buenos Aires. Se compara con un producto conocido.
"""
import base64
import json
import urllib.request

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0"}
HOST = "www.vea.com.ar"
OBJ = "23210317001"   # Tomate Cherry Por Kg

# Las que paso el usuario, mas las que aparecieron en el listado
CANDIDATAS = [
    "jumboargentinav171sarmientoyalen",   # la conocida (Mendoza)
    "jumboargentinav125sarmientotucuman",
    "jumboargentinav184lavalle",
    "jumboargentinav185sanmartin1211",
    "jumboargentinav399sanmartin",
    "jumboargentinav545tupungato",
    "jumboargentinav546bdalvian",
    "jumboargentinav548sancarlos",
    "jumboargentinav657sarmientoyohiggins",
    "jumboargentinav803avdellibertadornorte",
    "jumboargentinav914malargue",
]


def consultar(store):
    rid = base64.b64encode(f"SW#{store}".encode()).decode()
    seg = base64.b64encode(json.dumps({
        "channel": "34", "regionId": rid, "currencyCode": "ARS",
        "countryCode": "ARG", "cultureInfo": "es-AR",
        "channelPrivacy": "public",
    }).encode()).decode()
    url = (f"https://{HOST}/api/catalog_system/pub/products/search"
           f"?fq=alternateIds_RefId:{OBJ}&sc=34&_from=0&_to=0")
    hdr = dict(UA)
    hdr["Cookie"] = "vtex_segment=" + seg
    try:
        d = json.loads(urllib.request.urlopen(
            urllib.request.Request(url, headers=hdr), timeout=25).read())
    except Exception as e:
        return None, f"ERR {getattr(e,'code',e)}"
    if not d:
        return None, "sin datos"
    o = d[0]["items"][0]["sellers"][0]["commertialOffer"]
    return (o.get("Price"), o.get("IsAvailable"),
            o.get("AvailableQuantity")), "ok"


print(f"{'SUCURSAL':42} {'PRECIO':>10} {'STOCK':>7} {'QTY':>8}")
print("-" * 72)
for s in CANDIDATAS:
    datos, estado = consultar(s)
    if datos:
        p, a, q = datos
        print(f"{s:42} {p:>10} {str(a):>7} {str(q):>8}")
    else:
        print(f"{s:42} {estado:>10}")
