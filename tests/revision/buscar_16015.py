# -*- coding: utf-8 -*-
r"""¿Esta el productId 16015 en C:3? Buscar por nombre y por id."""
import json
import urllib.parse
import urllib.request

RAIZ = "D:/Escritorio/MARKETMAX"
cfg = json.load(open(RAIZ + "/config.json", encoding="utf-8"))
SEG = cfg.get("vea_segment_cookie") or cfg.get("vtex_segment")
CANAL = str(cfg.get("vea_salesChannel", 34))
CS = "https://www.vea.com.ar/api/catalog_system/pub/products/search"


def buscar(fqs, desde=0, tope=50):
    q = [f"_from={desde}", f"_to={desde + tope - 1}", "sc=" + CANAL]
    q += ["fq=" + urllib.parse.quote(f, safe="") for f in fqs]
    req = urllib.request.Request(CS + "?" + "&".join(q), headers={
        "Cookie": "vtex_segment=" + SEG, "User-Agent": "Mozilla/5.0"})
    try:
        return json.loads(urllib.request.urlopen(req, timeout=40).read())
    except Exception as e:
        return [{"_e": str(e)}]


print("=== ¿el productId 16015 tiene categorias de Frutas y Verduras? ===")
d = buscar(["alternateIds_RefId:23210315008"], 0, 0)
if d and "_e" not in d[0]:
    p = d[0]
    print(f"   productName={p.get('productName')!r}")
    print(f"   productId={p.get('productId')}")
    for c in p.get("categories", []):
        print(f"      {c}")
else:
    print("   no lo devuelve")

print()
print("=== ¿C:3 lo incluye si pido por categoryId exacto? ===")
for fq in ["C:3", "C:49", "C:222", "C:223"]:
    a = set()
    for desde in range(0, 2600, 100):
        docs = buscar([fq], desde, 100)
        if not docs or "_e" in docs[0]:
            break
        for x in docs:
            a.add(str(x.get("productId")))
        if len(docs) < 100:
            break
    print(f"   {fq:8} -> {len(a)} ids, tiene 16015={'SI' if '16015' in a else 'NO'}")

print()
print("=== ¿Cuenta 'Frutas y Verduras' real? (el total decia 4918) ===")
print("   C:3 total = 4918 pero solo veo ~1200 unicos por pagina...")
print("   ¿Sera que C:3 es la suma de categorias y hay duplicados?")

print()
print("=== Buscar por texto 'Tomate Redondo' y ver sus categorias ===")
docs = buscar([], 0, 20)
url = (CS + "?ft=" + urllib.parse.quote("Tomate Redondo") + f"&sc={CANAL}&_from=0&_to=19")
req = urllib.request.Request(url, headers={
    "Cookie": "vtex_segment=" + SEG, "User-Agent": "Mozilla/5.0"})
d = json.loads(urllib.request.urlopen(req, timeout=40).read())
for p in d[:8]:
    cats = p.get("categories", [])
    es_verd = any("Frutas y Verduras" in c for c in cats)
    marca = "VERD" if es_verd else "    "
    print(f"   [{marca}] pid={p.get('productId'):9} {p.get('productName')[:40]}")
    if p.get("productId") == 16015:
        print(f"          categorias: {cats}")
