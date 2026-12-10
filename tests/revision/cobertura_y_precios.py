# -*- coding: utf-8 -*-
r"""¿Cuantas de las 36 del dropdown quedan cubiertas? ¿Y el precio de cada zona?"""
import base64
import json
import re
import urllib.request
from concurrent.futures import ThreadPoolExecutor

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0"}
SEG = json.load(open("D:/Escritorio/MARKETMAX/config.json",
                     encoding="utf-8"))["vea_segment_cookie"]

# Las 36 del dropdown (normalizadas)
DROPDOWN = [
    "Mendoza Barrio Dalvian", "Mendoza Capital Paso de los Andes 82",
    "Mendoza Capital R Panamericana 2675", "Mendoza General Alvear",
    "Mendoza Godoy Cruz 3868", "Mendoza Godoy Cruz América 2780 y Chuquisaca",
    "Mendoza Godoy Cruz Av San Martin Sur 698",
    "Mendoza Godoy Cruz Paso de los Andes 850",
    "Mendoza Godoy Cruz Perito Moreno 1481", "Mendoza Godoy Cruz Sarmiento 998",
    "Mendoza Guaymallén Godoy Cruz 1150", "Mendoza Guaymallén Ignacio Molina",
    "Mendoza Guaymallén Lamadrid 300, Dorrego", "Mendoza Guaymallén Plaza Shopping",
    "Mendoza Guaymallén Tomás Godoy Cruz", "Mendoza Jorge A",
    "Mendoza Jorge A. Calle 897", "Mendoza La Barraca Mall",
    "Mendoza Las Heras Independencia y Chacabuco",
    "Mendoza Las Heras Lisandro Moyano 302", "Mendoza Las Heras San Miguel 1650",
    "Mendoza Lavalle 942 Rivadavia", "Mendoza Luján de Cuyo", "Mendoza Maipú",
    "Mendoza Maipu Urquiza 3620", "Mendoza Malargue",
    "Mendoza Patricias Mendocinas 1730", "Mendoza Rodeo de la Cruz",
    "Mendoza San Carlos", "Mendoza San Lorenzo y 9 de Julio",
    "Mendoza San Rafael", "Mendoza San Rafael Av Libertador 755",
    "Mendoza San Rafael Bartolome Mitre 890", "Mendoza Trapero Sosa 15",
    "Mendoza Tunuyán", "Mendoza Tupungato",
]

mapa = json.load(open("D:/Escritorio/MARKETMAX/tests/revision/_mapa_zonas.json",
                      encoding="utf-8"))
puntos = []
for zona, info in mapa.items():
    for p in info["puntos"]:
        puntos.append({**p, "zona": zona, "seller": info["seller"]})


def normaliza(t):
    t = t.lower().replace("vea ", "").replace("mendoza", "")
    re_t = re.sub(r"[^a-z0-9 ]", " ", t)
    return " ".join(re_t.split())


palabras_ignorar = {"de", "la", "y", "el", "los", "las", "av", "calle", "san"}


def coincide(drop, punto):
    a = set(normaliza(drop).split()) - palabras_ignorar
    b = set(normaliza(punto).split()) - palabras_ignorar
    if not a:
        return False
    comunes = a & b
    # coincide si comparte al menos 2 palabras significativas, o si una
    # es un numero de calle que aparece en la otra
    numeros_a = {w for w in a if w.isdigit()}
    numeros_b = {w for w in b if w.isdigit()}
    if numeros_a & numeros_b and len(comunes) >= 1:
        return True
    return len(comunes) >= 2


print("=== cobertura de las 36 del dropdown ===")
cubiertas = 0
sin_cubrir = []
for d in DROPDOWN:
    match = None
    for p in puntos:
        if coincide(d, p["nombre"]):
            match = p
            break
    if match:
        cubiertas += 1
        print(f"   OK    {d[:44]:46} -> {match['zona']}")
    else:
        sin_cubrir.append(d)
        print(f"   FALTA {d[:44]:46} -> sin mapear")

print()
print(f"cubiertas: {cubiertas}/{len(DROPDOWN)}")

if sin_cubrir:
    print()
    print("=== sin mapear ===")
    for d in sin_cubrir:
        print(f"   · {d}")

print()
print("=== precio real de cada zona (Tomate Cherry) ===")
OBJ = "23210317001"


def precio_zona(seller):
    rid = base64.b64encode(f"SW#{seller}".encode()).decode()
    seg = base64.b64encode(json.dumps({
        "channel": "34", "regionId": rid, "currencyCode": "ARS",
        "countryCode": "ARG", "cultureInfo": "es-AR", "channelPrivacy": "public",
    }).encode()).decode()
    h = dict(UA)
    h["Cookie"] = "vtex_segment=" + seg
    url = ("https://www.vea.com.ar/api/catalog_system/pub/products/search"
           f"?fq=alternateIds_RefId:{OBJ}&sc=34&_from=0&_to=0")
    try:
        dd = json.loads(urllib.request.urlopen(
            urllib.request.Request(url, headers=h), timeout=25).read())
        if not dd:
            return seller, None, None
        o = dd[0]["items"][0]["sellers"][0]["commertialOffer"]
        return seller, o.get("Price"), o.get("IsAvailable")
    except Exception:
        return seller, None, None


with ThreadPoolExecutor(max_workers=6) as ex:
    res = list(ex.map(precio_zona, [i["seller"] for i in mapa.values()]))

print(f"{'ZONA':44} {'PRECIO':>10} {'STOCK':>6}")
print("-" * 64)
zona_de_seller = {i["seller"]: z for z, i in mapa.items()}
for seller, p, a in res:
    z = zona_de_seller.get(seller, seller)
    print(f"{z[:42]:44} {str(p):>10} {str(a):>6}")
