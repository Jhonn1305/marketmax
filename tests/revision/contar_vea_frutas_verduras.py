# -*- coding: utf-8 -*-
r"""Cuánto de 'Frutas y Verduras' de VEA se descarga realmente."""
import json
import urllib.parse
import urllib.request

RAIZ = "D:/Escritorio/MARKETMAX"
cfg = json.load(open(RAIZ + "/config.json", encoding="utf-8"))
SEG = cfg.get("vea_segment_cookie") or cfg.get("vtex_segment")
CANAL = str(cfg.get("vea_salesChannel", 34))
CS = "https://www.vea.com.ar/api/catalog_system/pub/products/search"


def contar(fqs):
    q = [f"_from=0", f"_to=4", f"sc={CANAL}"]
    q += ["fq=" + urllib.parse.quote(f, safe="") for f in fqs]
    url = CS + "?" + "&".join(q)
    req = urllib.request.Request(url, headers={
        "Cookie": "vtex_segment=" + SEG, "User-Agent": "Mozilla/5.0"})
    try:
        r = urllib.request.urlopen(req, timeout=30)
        total = r.headers.get("resources/total", "?")
        link = r.headers.get("resources/total", "?")
        docs = json.loads(r.read())
        return total, len(docs)
    except Exception as e:
        return "ERR " + str(e), 0


print("=== TOTAL por categoría (VEA) ===")
for nombre, cid in [("Frutas y Verduras", 3), ("Frutas", 48), ("Verduras", 49),
                    ("Hortalizas Pesadas", None), ("Hortalizas Livianas", None)]:
    if cid:
        t, n = contar([f"C:{cid}"])
        print(f"{nombre:22} C:{cid:<6} total={t}")
    else:
        t, n = contar(["ctgm:" + nombre])
        print(f"{nombre:22} ctgm      total={t}")

print()
print("=== Verduras desglosadas (2do nivel del árbol) ===")
req = urllib.request.Request("https://www.vea.com.ar/api/catalog_system/pub/category/tree/3",
                             headers={"Cookie": "vtex_segment=" + SEG, "User-Agent": "Mozilla/5.0"})
arbol = json.loads(urllib.request.urlopen(req, timeout=30).read())
for n in arbol:
    if n.get("id") == 3:
        for h in n.get("children", []):
            t, _ = contar([f"C:{h['id']}"])
            print(f"  {h['name']:40} id={h['id']:<8} total={t}")
            for g in h.get("children", []):
                t2, _ = contar([f"C:{g['id']}"])
                print(f"      {g['name']:36} id={g['id']:<8} total={t2}")
