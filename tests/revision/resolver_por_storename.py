# -*- coding: utf-8 -*-
r"""GET /api/segments?storeName=<nombre> SIN cookie: ¿resuelve cada sucursal?"""
import base64
import json
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0",
      "Accept": "application/json"}

# Las 36 del dropdown
NOMBRES = [
    "Vea Mendoza Barrio Dalvian",
    "Vea Mendoza Capital Paso de los Andes 82",
    "Vea Mendoza Capital R Panamericana 2675",
    "Vea Mendoza General Alvear",
    "Vea Mendoza Godoy Cruz 3868",
    "Vea Mendoza Godoy Cruz América 2780 y Chuquisaca",
    "Vea Mendoza Godoy Cruz Av San Martin Sur 698",
    "Vea Mendoza Godoy Cruz Paso de los Andes 850",
    "Vea Mendoza Godoy Cruz Perito Moreno 1481",
    "Vea Mendoza Godoy Cruz Sarmiento 998",
    "Vea Mendoza Guaymallén Godoy Cruz 1150",
    "Vea Mendoza Guaymallén Ignacio Molina",
    "Vea Mendoza Guaymallén Lamadrid 300, Dorrego",
    "Vea Mendoza Guaymallén Plaza Shopping",
    "Vea Mendoza Guaymallén Tomás Godoy Cruz",
    "Vea Mendoza Jorge A",
    "Vea Mendoza Jorge A. Calle 897",
    "Vea Mendoza La Barraca Mall",
    "Vea Mendoza Las Heras Independencia y Chacabuco",
    "Vea Mendoza Las Heras Lisandro Moyano 302",
    "Vea Mendoza Las Heras San Miguel 1650",
    "Vea Mendoza Lavalle 942 Rivadavia",
    "Vea Mendoza Luján de Cuyo",
    "Vea Mendoza Maipú",
    "Vea Mendoza Maipu Urquiza 3620",
    "Vea Mendoza Malargue",
    "Vea Mendoza Patricias Mendocinas 1730",
    "Vea Mendoza Rodeo de la Cruz",
    "Vea Mendoza San Carlos",
    "Vea Mendoza San Lorenzo y 9 de Julio",
    "Vea Mendoza San Rafael",
    "Vea Mendoza San Rafael Av Libertador 755",
    "Vea Mendoza San Rafael Bartolome Mitre 890",
    "Vea Mendoza Trapero Sosa 15",
    "Vea Mendoza Tunuyán",
    "Vea Mendoza Tupungato",
]


def resolver(nombre):
    url = ("https://www.vea.com.ar/api/segments?storeName="
           + urllib.parse.quote(nombre))
    try:
        d = json.loads(urllib.request.urlopen(
            urllib.request.Request(url, headers=UA), timeout=20).read())
        rid = (d.get("segment") or d).get("regionId") or ""
        if not rid:
            return nombre, None
        try:
            return nombre, base64.b64decode(rid + "==").decode()
        except Exception:
            return nombre, rid
    except Exception as e:
        return nombre, f"ERR {getattr(e,'code',e)}"


print("GET /api/segments?storeName=<nombre>  (sin cookie)")
print()
res = []
with ThreadPoolExecutor(max_workers=8) as ex:
    res = list(ex.map(resolver, NOMBRES))

unicos = set()
for nombre, rid in res:
    if rid and not str(rid).startswith("ERR"):
        unicos.add(rid)
    print(f"   {nombre[:48]:50} {(rid or 'null')[:46]}")

print()
print(f"=== {len(unicos)} regionIds distintos de {len(NOMBRES)} nombres ===")
for r in sorted(unicos):
    print(f"   {r}")
