# -*- coding: utf-8 -*-
r"""Carrefour: nombres de los puntos de retiro desde deliveryIds."""
import json
import urllib.request

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0",
      "Accept": "application/json"}

item = None
for linea in open("D:/Escritorio/MARKETMAX/CARREFOUR/carrefour_catalogo_v1.jsonl",
                  encoding="utf-8"):
    linea = linea.strip()
    if not linea:
        continue
    d = json.loads(linea)
    if d.get("available") and d.get("sku"):
        item = d
        break

SIM = "https://www.carrefour.com.ar/api/checkout/pub/orderForms/simulation?sc=1"
h = dict(UA)
h["Content-Type"] = "application/json"


def simular(coords, seller="1"):
    cuerpo = {"country": "ARG", "geoCoordinates": coords,
              "items": [{"id": str(item.get("sku")), "quantity": 1,
                         "seller": seller}]}
    r = urllib.request.urlopen(urllib.request.Request(
        SIM, data=json.dumps(cuerpo).encode(), headers=h, method="POST"),
        timeout=30)
    return json.loads(r.read())


print("=== COORDENADAS DE MENDOZA: puntos de retiro con nombre ===")
d = simular(["-68.8348", "-32.9394"])
li = (d.get("logisticsInfo") or [{}])[0]
for sla in (li.get("slas") or []):
    nombre = str(sla.get("name") or "")
    if "Retiro" not in nombre:
        continue
    print(f"\n   {nombre}")
    for did in (sla.get("deliveryIds") or []):
        print(f"      dockId={did.get('dockId')} "
              f"warehouseId={did.get('warehouseId')}")
        print(f"      courierName={did.get('courierName')!r}")
    psi = sla.get("pickupStoreInfo") or {}
    if any(psi.values()):
        print(f"      pickupStoreInfo: {json.dumps(psi, ensure_ascii=False)}")

print()
print("=== ¿desde otra ciudad cambian los puntos? (San Rafael) ===")
d2 = simular(["-68.3306", "-34.6178"])
li2 = (d2.get("logisticsInfo") or [{}])[0]
nombres2 = [s.get("name") for s in (li2.get("slas") or [])]
print(f"   {len(nombres2)} SLAs desde San Rafael")
for n in nombres2[:5]:
    print(f"      {n}")

print()
print("=== ¿desde Buenos Aires? ===")
d3 = simular(["-58.3816", "-34.6037"])
li3 = (d3.get("logisticsInfo") or [{}])[0]
nombres3 = [s.get("name") for s in (li3.get("slas") or [])]
print(f"   {len(nombres3)} SLAs desde CABA")
for n in nombres3[:5]:
    print(f"      {n}")
