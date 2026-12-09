# -*- coding: utf-8 -*-
r"""¿C:48 con fq=M y C:3 devuelven lo mismo? y ¿se pierde algo?"""
import json
import urllib.parse
import urllib.request

RAIZ = "D:/Escritorio/MARKETMAX"
cfg = json.load(open(RAIZ + "/config.json", encoding="utf-8"))
SEG = cfg.get("vea_segment_cookie") or cfg.get("vtex_segment")
CANAL = str(cfg.get("vea_salesChannel", 34))
CS = "https://www.vea.com.ar/api/catalog_system/pub/products/search"


def traer(fqs, tope=3000):
    vistos = {}
    desde = 0
    while desde < tope:
        q = [f"_from={desde}", f"_to={desde + 49}", f"sc={CANAL}"]
        q += ["fq=" + urllib.parse.quote(f, safe="") for f in fqs]
        req = urllib.request.Request(CS + "?" + "&".join(q), headers={
            "Cookie": "vtex_segment=" + SEG, "User-Agent": "Mozilla/5.0"})
        try:
            docs = json.loads(urllib.request.urlopen(req, timeout=40).read())
        except Exception as e:
            print(f"   corte en _from={desde}: {e}")
            break
        if not docs:
            break
        for d in docs:
            vistos[d["productId"]] = d
        if len(docs) < 50:
            break
        desde += 50
    return vistos


print("=== A) C:3 solo ===")
a = traer(["C:3"])
print(f"   {len(a)} productos")

print("=== B) C:48 con fq=M (multi-categoria) y de ahí para abajo ===")
b = traer(["M:48"])
print(f"   M:48 -> {len(b)}")
b2 = traer(["M:49"])
print(f"   M:49 -> {len(b2)}")
b3 = traer(["M:3"])
print(f"   M:3  -> {len(b3)}")

print()
print("=== C) Verdulería (Verduras + Frutas) presentes en A ===")
verd = {pid: p for pid, p in a.items()
        if any("/Frutas y Verduras/Verduras/" in c or "/Frutas y Verduras/Frutas/" in c
               for c in p.get("categories", []))}
print(f"   de {len(a)} de C:3, {len(verd)} son frutas/verduras")
porKg = [p for p in verd.values() if p["productName"].lower().find("por kg") >= 0]
print(f"   de esas, {len(porKg)} dicen 'Por Kg'")

print()
print("=== D) ¿Entran los 3 SKU que me pasaste? ===")
for pid in ["170147", "167704", "13157"]:
    print(f"   productId {pid}: {'SI' if pid in a else 'NO'} en C:3")
