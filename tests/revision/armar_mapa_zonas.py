# -*- coding: utf-8 -*-
r"""Mapa completo: zona (seller) -> puntos de retiro con nombre."""
import json
import urllib.request
from concurrent.futures import ThreadPoolExecutor

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0"}
SEG = json.load(open("D:/Escritorio/MARKETMAX/config.json",
                     encoding="utf-8"))["vea_segment_cookie"]
H = dict(UA)
H["Cookie"] = "vtex_segment=" + SEG
H["Content-Type"] = "application/json"

URL = "https://www.vea.com.ar/api/checkout/pub/orderForms/simulation?sc=34"
COORDS = ["-68.8347960000000", "-32.9393590000000"]

# Las 8 zonas de Mendoza identificadas por precio
ZONAS = {
    "jumboargentinav171sarmientoyalen": "Mendoza Capital / Godoy Cruz / Guaymallén",
    "jumboargentinav185sanmartin1211": "Tunuyán",
    "jumboargentinav191irigoyen858": "San Rafael",
    "jumboargentinav545tupungato": "Tupungato",
    "jumboargentinav548sancarlos": "San Carlos",
    "jumboargentinav803avdellibertadornorte": "General Alvear",
    "jumboargentinav914malargue": "Malargüe",
}
# v194 es de San Juan, no Mendoza: se excluye.


def simular(seller):
    cuerpo = {"country": "ARG", "geoCoordinates": COORDS,
              "items": [{"id": "253158", "quantity": 1, "seller": seller}]}
    try:
        r = urllib.request.urlopen(urllib.request.Request(
            URL, data=json.dumps(cuerpo).encode(), headers=H, method="POST"),
            timeout=30)
        return json.loads(r.read())
    except Exception as e:
        return {"_error": str(getattr(e, "code", e))}


def puntos_de(seller):
    d = simular(seller)
    if "_error" in d:
        return []
    li = (d.get("logisticsInfo") or [{}])[0]
    out = []
    for sla in (li.get("slas") or []):
        nombre = str(sla.get("name") or "")
        if "Retiro" not in nombre:
            continue
        for did in (sla.get("deliveryIds") or []):
            out.append({
                "nombre": nombre.replace("Retiro en Tienda - ", "").strip(),
                "courierId": did.get("courierId"),
                "warehouseId": did.get("warehouseId"),
            })
    return out


mapa = {}
with ThreadPoolExecutor(max_workers=6) as ex:
    futuros = {s: ex.submit(puntos_de, s) for s in ZONAS}
    for seller, nombre_zona in ZONAS.items():
        pts = futuros[seller].result()
        mapa[nombre_zona] = {"seller": seller, "puntos": pts}

print("=== MAPA COMPLETO ===")
total = 0
for zona, info in sorted(mapa.items()):
    print(f"\n{zona}  ({info['seller'].replace('jumboargentinav', 'v')})")
    print(f"   {len(info['puntos'])} punto(s) de retiro:")
    for p in info["puntos"]:
        print(f"      · {p['nombre']}")
        total += 1
print(f"\nTOTAL de puntos de retiro mapeados: {total}")

json.dump(mapa, open(
    "D:/Escritorio/MARKETMAX/tests/revision/_mapa_zonas.json", "w",
    encoding="utf-8"), ensure_ascii=False, indent=1)
print("\nguardado en _mapa_zonas.json")
