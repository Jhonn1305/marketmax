# -*- coding: utf-8 -*-
r"""¿Que magnitud usa el filtro P:? Probar el mismo producto en muchos tramos."""
import json
import urllib.parse
import urllib.request

RAIZ = "D:/Escritorio/MARKETMAX"
cfg = json.load(open(RAIZ + "/config.json", encoding="utf-8"))
SEG = cfg.get("vea_segment_cookie") or cfg.get("vtex_segment")
CANAL = str(cfg.get("vea_salesChannel", 34))
CS = "https://www.vea.com.ar/api/catalog_system/pub/products/search"
OBJ = "23210315008"   # Price=3290, ListPrice=297738


def aparece(lo, hi):
    q = ["_from=0", "_to=49", "sc=" + CANAL]
    q += ["fq=" + urllib.parse.quote(f, safe="") for f in ["C:3", f"P:[{lo} TO {hi}]"]]
    req = urllib.request.Request(CS + "?" + "&".join(q), headers={
        "Cookie": "vtex_segment=" + SEG, "User-Agent": "Mozilla/5.0"})
    try:
        docs = json.loads(urllib.request.urlopen(req, timeout=30).read())
    except Exception:
        return None
    for d in docs:
        for it in d.get("items", []):
            for r in it.get("referenceId") or []:
                if r.get("Key") == "RefId" and r["Value"] == OBJ:
                    return True
    return False


print("Tomate Redondo: Price=3290, ListPrice=297738 (=2977.38)")
print("¿En que tramo aparece?")
casos = [(0, 100), (100, 200), (200, 300), (300, 400), (400, 500),
         (500, 600), (600, 800), (800, 1000), (1000, 2000),
         (2000, 3000), (2500, 3500), (2900, 3000), (2970, 2980), (2977, 2978)]
for lo, hi in casos:
    r = aparece(lo, hi)
    if r is None:
        print(f"   P:[{lo} TO {hi}] -> ERROR")
    elif r:
        print(f"   P:[{lo} TO {hi}] -> APARECE  <<<")
    else:
        print(f"   P:[{lo} TO {hi}] -> no")
