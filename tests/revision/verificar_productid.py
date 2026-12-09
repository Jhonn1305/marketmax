# -*- coding: utf-8 -*-
r"""¿Se pisan productos en seen_a? ¿Que productId tienen los 4 que faltan?"""
import json
import urllib.parse
import urllib.request

RAIZ = "D:/Escritorio/MARKETMAX"
cfg = json.load(open(RAIZ + "/config.json", encoding="utf-8"))
SEG = cfg.get("vea_segment_cookie") or cfg.get("vtex_segment")
CANAL = str(cfg.get("vea_salesChannel", 34))
CS = "https://www.vea.com.ar/api/catalog_system/pub/products/search"

FALTAN = {"23210315008": "Tomate Redondo", "23210349001": "Pimiento Verde",
          "23210346001": "Pimiento Rojo", "23210466001": "Pepino Mini"}
ESTAN = {"23210314001": "Tomate Perita", "23210317001": "Tomate Cherry",
         "23210320001": "Zapallito Redondo", "23210306001": "Pepino"}

# productIds que SI quedaron en el JSONL
en_jsonl = {}
for linea in open(RAIZ + "/VEA/vea_catalogo_v4.jsonl", encoding="utf-8"):
    linea = linea.strip()
    if not linea:
        continue
    d = json.loads(linea)
    en_jsonl[str(d.get("id"))] = d

print("=== productId de cada producto segun la API ===")
print(f"{'REFID':14} {'NOMBRE':20} {'productId':10} {'EN JSONL?':10} {'enel JSONL como':30}")
print("-" * 96)
for refid, nombre in {**FALTAN, **ESTAN}.items():
    url = (CS + "?fq=" + urllib.parse.quote("alternateIds_RefId:" + refid, safe="") +
           "&sc=" + CANAL + "&_from=0&_to=0")
    req = urllib.request.Request(url, headers={
        "Cookie": "vtex_segment=" + SEG, "User-Agent": "Mozilla/5.0"})
    d = json.loads(urllib.request.urlopen(req, timeout=30).read())
    if not d:
        print(f"{refid:14} {nombre:20} (API no lo devuelve)")
        continue
    pid = str(d[0]["productId"])
    en = pid in en_jsonl
    otro = en_jsonl[pid]["name"] if en else ""
    print(f"{refid:14} {nombre:20} {pid:10} {('SI' if en else 'NO'):10} {otro[:30]:30}")

print()
print("=== ¿Hay productIds repetidos en el JSONL? (no pasaria) ===")
print(f"   filas: {len(en_jsonl)}")

print()
print("=== ¿Cuantos items tiene cada producto faltante? ===")
for refid, nombre in FALTAN.items():
    url = (CS + "?fq=" + urllib.parse.quote("alternateIds_RefId:" + refid, safe="") +
           "&sc=" + CANAL + "&_from=0&_to=0")
    req = urllib.request.Request(url, headers={
        "Cookie": "vtex_segment=" + SEG, "User-Agent": "Mozilla/5.0"})
    d = json.loads(urllib.request.urlopen(req, timeout=30).read())
    if not d:
        continue
    p = d[0]
    print(f"\n   {nombre} (productId={p['productId']}) items={len(p.get('items', []))}")
    for it in p.get("items", [])[:4]:
        refs = [r["Value"] for r in (it.get("referenceId") or []) if r.get("Key") == "RefId"]
        print(f"      itemId={it.get('itemId')} ean={it.get('ean')} refs={refs}")
