# -*- coding: utf-8 -*-
r"""Mapear las 36 sucursales a su zona, simulando desde cada ciudad.

La simulacion de checkout devuelve los puntos de retiro CERCANOS a las
coordenadas que se le pasan. Simulando desde cada ciudad se obtienen los puntos
de esa ciudad y, sobre todo, el `courierId` y el precio real de cada uno.
"""
import json
import urllib.request

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0"}
SEG = json.load(open("D:/Escritorio/MARKETMAX/config.json",
                     encoding="utf-8"))["vea_segment_cookie"]
H = dict(UA)
H["Cookie"] = "vtex_segment=" + SEG
H["Content-Type"] = "application/json"

URL = "https://www.vea.com.ar/api/checkout/pub/orderForms/simulation?sc=34"
# Item de referencia: un producto barato que suele estar en todas
ITEM = {"id": "253158", "quantity": 1,
        "seller": "jumboargentinav171sarmientoyalen"}

# Coordenadas de las ciudades de Mendoza (lat, lon)
CIUDADES = {
    "mendoza_capital": (-32.8895, -68.8458),
    "godoy_cruz": (-32.9278, -68.8495),
    "guaymallen": (-32.8967, -68.8307),
    "las_heras": (-32.8486, -68.8167),
    "lujan_de_cuyo": (-33.0342, -68.8781),
    "maipu": (-32.9800, -68.7900),
    "san_martin": (-33.0811, -68.4681),
    "san_rafael": (-34.6178, -68.3306),
    "general_alvear": (-34.9769, -67.6997),
    "malargue": (-35.4756, -69.5842),
    "san_carlos": (-33.7683, -69.0386),
    "tupungato": (-33.3694, -69.1347),
    "tunuyan": (-33.5689, -69.0153),
    "rivadavia": (-33.1833, -68.4500),
}


def simular(lat, lon):
    cuerpo = {
        "country": "ARG",
        "geoCoordinates": [str(lon), str(lat)],
        "items": [ITEM],
    }
    try:
        r = urllib.request.urlopen(urllib.request.Request(
            URL, data=json.dumps(cuerpo).encode(), headers=H, method="POST"),
            timeout=30)
        return json.loads(r.read())
    except Exception as e:
        return {"_error": str(getattr(e, "code", e))}


resultado = {}
for ciudad, (lat, lon) in CIUDADES.items():
    d = simular(lat, lon)
    if "_error" in d:
        print(f"{ciudad:18} ERR {d['_error']}")
        continue
    li = (d.get("logisticsInfo") or [{}])[0]
    puntos = []
    for sla in (li.get("slas") or []):
        nombre = str(sla.get("name") or "")
        if "Retiro" not in nombre:
            continue
        for did in (sla.get("deliveryIds") or []):
            puntos.append({
                "nombre": nombre.replace("Retiro en Tienda - ", "").strip(),
                "courierId": did.get("courierId"),
                "warehouseId": did.get("warehouseId"),
                "dockId": did.get("dockId"),
            })
    resultado[ciudad] = puntos
    print(f"{ciudad:18} {len(puntos)} puntos")

json.dump(resultado, open(
    "D:/Escritorio/MARKETMAX/tests/revision/_zonas.json", "w",
    encoding="utf-8"), ensure_ascii=False, indent=1)

print()
print("=== union de todos los puntos de retiro ===")
todos = {}
for ciudad, puntos in resultado.items():
    for p in puntos:
        todos[p["nombre"]] = {**p, "ciudad_detectada": ciudad}

print(f"{len(todos)} puntos distintos en total")
print()
print(f"{'PUNTO':52} {'WH':>6} {'COURIER':>12} CIUDAD")
print("-" * 100)
for n in sorted(todos):
    p = todos[n]
    print(f"{n[:50]:52} {str(p['warehouseId']):>6} "
          f"{str(p['courierId']):>12} {p['ciudad_detectada']}")
