# -*- coding: utf-8 -*-
r"""¿Las 36 sucursales comparten los 8 sellers? Buscar el nombre -> seller.

La captura trae admin_cultureInfo, que no habia visto. Y una sesion autenticada.
Aca NO se guarda la sesion: solo se usa en memoria para la prueba.
"""
import base64
import json
import urllib.parse
import urllib.request

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0",
      "Accept": "application/json"}

HOST = "www.vea.com.ar"
# El segmento de la captura (identico al nuestro, pero con admin_cultureInfo)
SEG_CAPTURA = ("eyJjYW1wYWlnbnMiOm51bGwsImNoYW5uZWwiOiIzNCIsInByaWNlVGFibGVzIjpudWxs"
               "LCJyZWdpb25JZCI6IlUxY2phblZ0WW05aGNtZGxiblJwYm1GMk1UY3hjMkZ5YldsbGJuUnZl"
               "V0ZzWlc0PSIsInV0bV9jYW1wYWlnbiI6bnVsbCwidXRtX3NvdXJjZSI6bnVsbCwidXRtaV9j"
               "YW1wYWlnbiI6bnVsbCwiY3VycmVuY3lDb2RlIjoiQVJTIiwiY3VycmVuY3lTeW1ib2wiOiIk"
               "IiwiY291bnRyeUNvZGUiOiJBUkciLCJjdWx0dXJlSW5mbyI6ImVzLUFSIiwiYWRtaW5fY3Vs"
               "dHVyZUluZm8iOiJlcy1BUiIsImNoYW5uZWxQcml2YWN5IjoicHVibGljIn0")

dec = json.loads(base64.b64decode(SEG_CAPTURA + "=="))
print("=== el segmento de la captura ===")
for k, v in dec.items():
    print(f"   {k}: {str(v)[:70]}")

print()
print("=== 1) ¿El endpoint de 'guardar tienda' existe? ===")
RUTAS = [
    ("POST", "/api/segments", {"storeName": "Vea Mendoza Godoy Cruz Perito Moreno 1481"}),
    ("GET", "/api/segments?storeName=" + urllib.parse.quote(
        "Vea Mendoza Godoy Cruz Perito Moreno 1481")),
    ("GET", "/api/checkout/pub/regions/pickupPoints?country=ARG&postalCode=5501"),
]

for item in RUTAS:
    metodo, ruta = item[0], item[1]
    cuerpo = item[2] if len(item) > 2 else None
    url = f"https://{HOST}{ruta}"
    datos = json.dumps(cuerpo).encode() if cuerpo else None
    h = dict(UA)
    h["Cookie"] = "vtex_segment=" + SEG_CAPTURA
    if datos:
        h["Content-Type"] = "application/json"
    try:
        r = urllib.request.urlopen(urllib.request.Request(
            url, data=datos, headers=h, method=metodo), timeout=25)
        c = r.read()
        print(f"   {metodo:4} {ruta[:60]:62} {r.getcode()} {len(c):,}B")
        if 0 < len(c) < 600:
            print(f"        {c.decode('utf-8','replace')[:280]}")
    except Exception as e:
        print(f"   {metodo:4} {ruta[:60]:62} {getattr(e,'code','ERR')}")

print()
print("=== 2) ¿Cuantos pickupPoints hay en la region de Mendoza? ===")
url = f"https://{HOST}/api/checkout/pub/regions?country=ARG&postalCode=5501&sc=34"
h = dict(UA)
h["Cookie"] = "vtex_segment=" + SEG_CAPTURA
try:
    d = json.loads(urllib.request.urlopen(
        urllib.request.Request(url, headers=h), timeout=30).read())
    lista = d if isinstance(d, list) else [d]
    print(f"   {len(lista)} regiones")
    for reg in lista:
        rid = reg.get("id", "")
        sels = reg.get("sellers") or []
        try:
            dec_rid = base64.b64decode(rid).decode()
        except Exception:
            dec_rid = rid
        # buscar las de Mendoza
        mend = [s.get("id") for s in sels
                if s.get("id") in ("jumboargentinav171sarmientoyalen",
                                   "jumboargentinav185sanmartin1211",
                                   "jumboargentinav191irigoyen858",
                                   "jumboargentinav19425demayoyjujuy",
                                   "jumboargentinav545tupungato",
                                   "jumboargentinav548sancarlos",
                                   "jumboargentinav803avdellibertadornorte",
                                   "jumboargentinav914malargue")]
        if mend:
            print(f"      >>> region con {len(mend)} de las 8 de Mendoza: {mend}")
        print(f"      id={dec_rid[:90]}")
except Exception as e:
    print(f"   ERR {e}")
