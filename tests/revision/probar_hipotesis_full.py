# -*- coding: utf-8 -*-
r"""Probar la hipotesis FullSellingPrice con varios productos y tramos exactos."""
import json
import urllib.parse
import urllib.request

RAIZ = "D:/Escritorio/MARKETMAX"
cfg = json.load(open(RAIZ + "/config.json", encoding="utf-8"))
SEG = cfg.get("vea_segment_cookie") or cfg.get("vtex_segment")
CANAL = str(cfg.get("vea_salesChannel", 34))
CS = "https://www.vea.com.ar/api/catalog_system/pub/products/search"

# (refid, nombre) - con su Price y mult que ya conocemos
CASOS = [
    ("23210315008", "Tomate Redondo", 3290.0, 0.1),
    ("23210314001", "Tomate Perita", 6490.0, 0.1),
    ("23210317001", "Tomate Cherry", 6790.0, 0.1),
]


def refids_en(lo, hi):
    q = ["_from=0", "_to=49", "sc=" + CANAL]
    q += ["fq=" + urllib.parse.quote(f, safe="")
          for f in ["C:3", f"P:[{lo} TO {hi}]"]]
    req = urllib.request.Request(CS + "?" + "&".join(q), headers={
        "Cookie": "vtex_segment=" + SEG, "User-Agent": "Mozilla/5.0"})
    try:
        docs = json.loads(urllib.request.urlopen(req, timeout=30).read())
    except Exception:
        return set()
    s = set()
    for d in docs:
        for it in d.get("items", []):
            for r in it.get("referenceId") or []:
                if r.get("Key") == "RefId":
                    s.add(r["Value"])
    return s


print("Verificar: ¿el producto esta en el tramo de su FullSellingPrice vs su Price?")
print(f"{'PRODUCTO':20} {'Price':>7} {'mult':>5} {'FullSell':>9} {'tramo Full?':>12} {'tramo Price?':>13}")
print("-" * 76)
for refid, nombre, price, mult in CASOS:
    full = price * mult
    m = 20  # margen
    en_full = refid in refids_en(full - m, full + m)
    en_price = refid in refids_en(price - m, price + m)
    print(f"{nombre:20} {price:>7.0f} {mult:>5} {full:>9.0f} "
          f"{('SI' if en_full else 'NO'):>12} {('SI' if en_price else 'NO'):>13}")

print()
print("=== tramos muy angostos alrededor de FullSellingPrice ===")
for refid, nombre, price, mult in CASOS:
    full = price * mult
    print(f"\n{nombre}: FullSelling={full:.0f}")
    for d in (1, 5, 20, 50, 100, 200, 500):
        a = refid in refids_en(full - d, full + d)
        print(f"   P:[{full - d:.0f} TO {full + d:.0f}] -> {'SI' if a else 'no'}")
