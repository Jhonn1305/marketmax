# -*- coding: utf-8 -*-
r"""Buscar el ID real de cada sucursal de retiro en la respuesta completa."""
import json
import urllib.request

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0"}
SEG = json.load(open("D:/Escritorio/MARKETMAX/config.json",
                     encoding="utf-8"))["vea_segment_cookie"]
H = dict(UA)
H["Cookie"] = "vtex_segment=" + SEG
H["Content-Type"] = "application/json"

url = "https://www.vea.com.ar/api/checkout/pub/orderForms/simulation?sc=34"
cuerpo = {
    "country": "ARG",
    "geoCoordinates": ["-68.8347960000000", "-32.9393590000000"],
    "items": [{"id": "253158", "quantity": 1,
               "seller": "jumboargentinav171sarmientoyalen"}],
}
d = json.loads(urllib.request.urlopen(urllib.request.Request(
    url, data=json.dumps(cuerpo).encode(), headers=H, method="POST"),
    timeout=30).read())

li = (d.get("logisticsInfo") or [{}])[0]
slas = li.get("slas") or []
print(f"{len(slas)} SLAs en total")
print()
print("=== TODOS los campos de un SLA de retiro ===")
for sla in slas:
    if "Retiro" in str(sla.get("name")):
        print(json.dumps(sla, ensure_ascii=False, indent=1))
        break

print()
print("=== ¿que SLAs NO son retiro? ===")
for sla in slas:
    if "Retiro" not in str(sla.get("name")):
        print(f"   {sla.get('name')!r} price={sla.get('price')} "
              f"pickup={sla.get('pickupStoreInfo')}")
        break

print()
print("=== todos los ids de las SLAs de retiro ===")
ids = []
for sla in slas:
    n = str(sla.get("name") or "")
    if "Retiro" in n:
        ids.append((n, sla.get("id")))
for n, i in ids[:5]:
    print(f"   {n[:56]:58} id={i}")
print(f"   ... {len(ids)} en total")

print()
print("=== ¿el id de la SLA contiene un codigo de tienda? ===")
import re
for n, i in ids:
    m = re.search(r"(\d{2,6})", str(i))
    if m:
        print(f"   {n[:50]:52} -> id tiene numero {m.group(1)}")
        break
