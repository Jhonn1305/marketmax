# -*- coding: utf-8 -*-
r"""¿En que categoria esta 16015 y aparecen las subcategorias ahora?"""
import json
import urllib.parse
import urllib.request

RAIZ = "D:/Escritorio/MARKETMAX"
cfg = json.load(open(RAIZ + "/config.json", encoding="utf-8"))
SEG = cfg.get("vea_segment_cookie") or cfg.get("vtex_segment")
CANAL = str(cfg.get("vea_salesChannel", 34))
CS = "https://www.vea.com.ar/api/catalog_system/pub/products/search"
OBJ = "16015"


def pagina(fqs, desde, tope=49):
    q = [f"_from={desde}", f"_to={desde + tope}", "sc=" + CANAL]
    q += ["fq=" + urllib.parse.quote(f, safe="") for f in fqs]
    req = urllib.request.Request(CS + "?" + "&".join(q), headers={
        "Cookie": "vtex_segment=" + SEG, "User-Agent": "Mozilla/5.0"})
    try:
        return json.loads(urllib.request.urlopen(req, timeout=40).read())
    except Exception:
        return None


def recolectar(fqs, limite=2600):
    ids = set()
    for desde in range(0, limite, 50):
        docs = pagina(fqs, desde)
        if docs is None or not docs:
            break
        for d in docs:
            ids.add(str(d.get("productId")))
        if len(docs) < 50:
            break
    return ids


print(f"Buscando productId {OBJ} (Tomate Redondo) en cada categoria")
for nombre, cid in [("Frutas y Verduras", 3), ("Verduras", 49),
                    ("Hortalizas Livianas", 222), ("Hortalizas Pesadas", 223),
                    ("Frutas", 48), ("Frutas Sueltas", 221)]:
    ids = recolectar([f"C:{cid}"])
    print(f"  C:{cid:<5} {nombre:22} -> {len(ids):5} ids | 16015: "
          f"{'SI' if OBJ in ids else 'NO'}")

print()
print("=== ¿Y con C:/id/ (barra final)? ===")
for nombre, cid in [("Verduras", 49), ("Hortalizas Livianas", 222)]:
    ids = recolectar([f"C:/{cid}/"])
    print(f"  C:/{cid}/ {nombre:20} -> {len(ids):5} ids | 16015: "
          f"{'SI' if OBJ in ids else 'NO'}")
