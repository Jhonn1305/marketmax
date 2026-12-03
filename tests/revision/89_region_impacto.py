"""Sonda 10: cuanto del catalogo cambia segun como se arme el regionId.

Hallazgo: la URL del catalogo devuelve precios DISTINTOS segun la cookie:
  sin cookie                          -> el precio de la web
  regionId con las 9 sucursales       -> toma el mas bajo de cualquiera
  regionId con SOLO carrefourar0029   -> los precios de ese hiper
  regionId con las otras 8            -> sin descuento

Se mide en una muestra real: cuantos productos cambian de precio entre
"las 9 juntas" y "sin region". Si son pocos, el arreglo es acotado; si son
muchos, hay que cambiar el criterio.
"""
import base64
import json
import sys
import urllib.parse

sys.path.insert(0, r"D:\Escritorio\MARKETMAX\CARREFOUR")
sys.path.insert(0, r"D:\Escritorio\MARKETMAX")

import Carrefour as C                      # noqa: E402
from utils.http_rapido import Sesion, pedir_varios  # noqa: E402

# muestra de EANs del JSONL actual, con y sin descuento
EANS = []
con_dto = sin_dto = 0
for ln in open(r"D:\Escritorio\MARKETMAX\CARREFOUR\carrefour_catalogo_v1.jsonl",
               encoding="utf-8"):
    d = json.loads(ln)
    if not d.get("ean"):
        continue
    if d.get("discount") and con_dto < 30:
        EANS.append(d["ean"])
        con_dto += 1
    elif not d.get("discount") and sin_dto < 30:
        EANS.append(d["ean"])
        sin_dto += 1
print(f"muestra: {len(EANS)} productos ({con_dto} con descuento, {sin_dto} sin)")


def seg(rid):
    return base64.b64encode(json.dumps({
        "channel": "1", "regionId": rid, "currencyCode": "ARS",
        "currencySymbol": "$", "countryCode": "ARG", "cultureInfo": "es-AR",
        "channelPrivacy": "public"}).encode()).decode()


# regionId de Mendoza (las 9 juntas)
s = Sesion(C.HOST, headers={"User-Agent": C.UA, "Accept": "application/json"},
           timeout=60, verboso=False)
rid9, _ = C.region_de_mendoza(s)
s.cerrar()
dec = base64.b64decode(rid9 + "==").decode()
sucs = dec.split("#")[-1].split(";")
print(f"regionId de Mendoza: {len(sucs)} sucursales")
print(f"  {sucs}")

rid8 = "SW#" + ";".join(x for x in sucs if x != "carrefourar0029")
rid1 = "SW#carrefourar0029"
rid_web = "SW#carrefourar0002;carrefourar0899"


def precios(cab, etq, hilos=4):
    rutas = [C._url([f"alternateIds_Ean:{e}"], 0, 49) for e in EANS]
    cuerpos = pedir_varios(C.HOST, cab, rutas, hilos=hilos, timeout=60)
    out = {}
    for e, t in zip(EANS, cuerpos):
        if not t:
            continue
        try:
            d = json.loads(t)
        except ValueError:
            continue
        if not d:
            continue
        for it in d[0]["items"]:
            for sl in it["sellers"]:
                if str(sl.get("sellerId")) != "1":
                    continue
                co = sl["commertialOffer"]
                pr = co.get("Price")
                if pr:
                    out[e] = float(pr)
                break
            break
    print(f"  {etq:<42} {len(out):>3}/{len(EANS)} leidos")
    return out


print("\n" + "=" * 78)
print("MIDIENDO EL MISMO CATALOGO CON DISTINTOS regionId")
print("=" * 78)
p_sin = precios({"User-Agent": C.UA, "Accept": "application/json"},
                "SIN cookie (precio de la web)")
p_9 = precios({"User-Agent": C.UA, "Accept": "application/json",
               "Cookie": "vtex_segment=" + seg(rid9)},
              "9 sucursales (lo que hace el scraper)")
p_1 = precios({"User-Agent": C.UA, "Accept": "application/json",
               "Cookie": "vtex_segment=" + seg(rid1)},
              "SOLO carrefourar0029")
p_8 = precios({"User-Agent": C.UA, "Accept": "application/json",
               "Cookie": "vtex_segment=" + seg(rid8)},
              "las otras 8 (sin 0029)")
p_w = precios({"User-Agent": C.UA, "Accept": "application/json",
               "Cookie": "vtex_segment=" + seg(rid_web)},
              "regionId de la WEB (0002;0899)")

print("\n" + "=" * 78)
print("COMPARACIONES")
print("=" * 78)


def cmp(a, b, na, nb):
    comunes = [e for e in a if e in b]
    dif = [e for e in comunes if abs(a[e] - b[e]) > 0.01]
    print(f"  {na:<26} vs {nb:<26} {len(dif):>3}/{len(comunes):>3} distintos "
          f"({100*len(dif)//max(len(comunes),1)}%)")
    return dif


d1 = cmp(p_9, p_sin, "9 sucursales", "sin cookie")
d2 = cmp(p_9, p_1, "9 sucursales", "solo 0029")
d3 = cmp(p_9, p_w, "9 sucursales", "regionId de la web")
d4 = cmp(p_sin, p_w, "sin cookie", "regionId de la web")
d5 = cmp(p_sin, p_1, "sin cookie", "solo 0029")

print("\n  ejemplos (9 sucursales vs sin cookie):")
for e in d1[:10]:
    print(f"    {e}  9suc={p_9[e]:>10.2f}  web={p_sin[e]:>10.2f}  "
          f"0029={p_1.get(e, 0):>10.2f}  8suc={p_8.get(e, 0):>10.2f}")
