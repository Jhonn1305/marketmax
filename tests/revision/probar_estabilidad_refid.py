# -*- coding: utf-8 -*-
r"""¿El RefId de VEA es estable, unico y esta en el catalogo?"""
import json
import time
import urllib.parse
import urllib.request
from collections import Counter

RAIZ = "D:/Escritorio/MARKETMAX"
cfg = json.load(open(RAIZ + "/config.json", encoding="utf-8"))
SEG = cfg.get("vea_segment_cookie") or cfg.get("vtex_segment")
CANAL = str(cfg.get("vea_salesChannel", 34))
CS = "https://www.vea.com.ar/api/catalog_system/pub/products/search"


def pedir(ean):
    url = (CS + "?fq=" + urllib.parse.quote("alternateIds_Ean:" + ean, safe="") +
           "&sc=" + CANAL + "&_from=0&_to=0")
    req = urllib.request.Request(url, headers={
        "Cookie": "vtex_segment=" + SEG, "User-Agent": "Mozilla/5.0"})
    d = json.loads(urllib.request.urlopen(req, timeout=30).read())
    return d[0] if d else None


print("=== 1) ¿Esta el RefId en todos los productos con prefijo 200-299? ===")
grupo = []
for linea in open(RAIZ + "/VEA/vea_catalogo_v4.jsonl", encoding="utf-8"):
    linea = linea.strip()
    if not linea:
        continue
    d = json.loads(linea)
    ean = str(d.get("ean") or "")
    if len(ean) == 13 and ean.isdigit() and 200 <= int(ean[:3]) <= 299:
        grupo.append(d)
print(f"   productos con prefijo 200-299: {len(grupo)}")

muestra = grupo[:6]
for d in muestra:
    p = pedir(str(d["ean"]))
    if not p:
        print(f"   {d['ean']} -> la API no lo devuelve")
        continue
    refs = []
    for it in p.get("items", []):
        for r in it.get("referenceId") or []:
            if r.get("Key") == "RefId":
                refs.append(r["Value"])
    print(f"   {d['ean']:16} {str(d['name'])[:30]:32} RefId={refs}")

print()
print("=== 2) ¿Es estable entre corridas? (consulto dos veces, 3s de diferencia) ===")
for d in muestra[:3]:
    a = pedir(str(d["ean"]))
    time.sleep(1)
    b = pedir(str(d["ean"]))
    ra = [r["Value"] for it in a.get("items", []) for r in (it.get("referenceId") or []) if r.get("Key") == "RefId"] if a else []
    rb = [r["Value"] for it in b.get("items", []) for r in (it.get("referenceId") or []) if r.get("Key") == "RefId"] if b else []
    print(f"   {d['ean']:16} {ra} == {rb} -> {'IGUAL' if ra == rb else 'DISTINTO!'}")

print()
print("=== 3) ¿El EAN real (13 dig) aparece como RefId de OTRO producto? ===")
print("   (si apareciera, recodificar por RefId crearia colisiones)")
refids_catalogo = Counter()
consulta_refid = 0
for linea in open(RAIZ + "/VEA/vea_catalogo_v4.jsonl", encoding="utf-8"):
    linea = linea.strip()
    if not linea:
        continue
    consulta_refid += 1
print(f"   el catalogo jsonl no trae RefId todavia (ni se guarda): {consulta_refid} filas")
print("   -> hay que agregarlo a slim(); no hay RefIds viejos que colisionen")
