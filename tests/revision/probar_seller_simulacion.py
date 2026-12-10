# -*- coding: utf-8 -*-
r"""¿Cambiar el seller en la simulacion devuelve los puntos de esa zona?

Si v548 (San Carlos) devuelve el punto "San Carlos", entonces cada seller
tiene su propio warehouse y sus propios puntos de retiro.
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
COORDS = ["-68.8347960000000", "-32.9393590000000"]

SELLERS = {
    "v171": "jumboargentinav171sarmientoyalen",
    "v185": "jumboargentinav185sanmartin1211",
    "v191": "jumboargentinav191irigoyen858",
    "v194": "jumboargentinav19425demayoyjujuy",
    "v545": "jumboargentinav545tupungato",
    "v548": "jumboargentinav548sancarlos",
    "v803": "jumboargentinav803avdellibertadornorte",
    "v914": "jumboargentinav914malargue",
}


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


for etiqueta, seller in SELLERS.items():
    d = simular(seller)
    print(f"\n=== {etiqueta} ===")
    if "_error" in d:
        print(f"   ERR {d['_error']}")
        continue
    li = (d.get("logisticsInfo") or [{}])[0]
    slas = li.get("slas") or []
    retiro = []
    for sla in slas:
        nombre = str(sla.get("name") or "")
        if "Retiro" in nombre:
            for did in (sla.get("deliveryIds") or []):
                retiro.append((nombre.replace("Retiro en Tienda - ", "").strip(),
                               did.get("warehouseId"), did.get("courierId")))
    print(f"   {len(slas)} SLAs, {len(retiro)} de retiro")
    # ¿trae el punto de esa zona?
    for n, wh, cid in retiro[:4]:
        print(f"      {n[:56]:58} wh={wh} {cid}")
    if len(retiro) > 4:
        print(f"      ... y {len(retiro) - 4} mas")
