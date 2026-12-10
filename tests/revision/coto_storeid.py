# -*- coding: utf-8 -*-
r"""¿El storeId de COTO cambia los resultados? Si no, no hay zonas que mapear."""
import json
import urllib.request

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0"}
HOST = "www.coto.com.ar"
BASE = "/sitios/cdigi/browse"

# El catalogo guarda el record_id con el storeId al final
# Ejemplo: "00000446-00000446-200" -> storeId 200
ids = set()
for i, linea in enumerate(open("D:/Escritorio/MARKETMAX/COTO/coto_catalogo_v1.jsonl",
                               encoding="utf-8")):
    if i > 3000:
        break
    d = json.loads(linea)
    rid = d.get("record_id") or ""
    if "-" in rid:
        ids.add(rid.split("-")[-1])
print(f"storeIds vistos en el catalogo: {sorted(ids)}")


def consultar(store_id):
    url = (f"https://{HOST}{BASE}?_dyncharsrc=cat000000"
           f"&product.sDisp_{store_id}=S&format=json")
    h = dict(UA)
    h["Accept"] = "application/json"
    try:
        r = urllib.request.urlopen(
            urllib.request.Request(url, headers=h), timeout=25)
        return r.read()
    except Exception as e:
        return f"ERR {getattr(e,'code',e)}".encode()


print()
print("=== ¿cambia el resultado segun el storeId? ===")
for sid in ["200", "1", "500", "999"]:
    c = consultar(sid)
    print(f"   storeId {sid:>4} -> {len(c):>7,} bytes")

print()
print("=== CONCLUSION ===")
print("   Si todos dan lo mismo, el storeId no distingue sucursales.")
print("   COTO publica un solo catalogo con stock; el storeId solo filtra")
print("   el atributo product.sDisp_<id>, que es SI/NO por producto.")
