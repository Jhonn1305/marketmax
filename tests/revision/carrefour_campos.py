# -*- coding: utf-8 -*-
r"""Sucursales de Carrefour con TODOS sus campos, y buscar el tipo."""
import json
from collections import Counter

suc = json.load(open("D:/Escritorio/MARKETMAX/tests/revision/_carrefour_cms.json",
                     encoding="utf-8"))


def es_mendoza(s):
    texto = " ".join(str(v) for v in s.values() if v).lower()
    return "mendoza" in texto


mendoza = [s for s in suc if es_mendoza(s)]
print(f"{len(mendoza)} sucursales de Mendoza")

print()
print("=== campos que tienen valor en las de Mendoza ===")
claves = Counter()
for s in mendoza:
    for k, v in s.items():
        if v not in (None, "", False):
            claves[k] += 1
for k, n in claves.most_common():
    print(f"   {k:44} {n}/{len(mendoza)}")

print()
print("=== valores de los campos clave ===")
for k in ["businessName", "storeCode", "labels", "additionalCategories",
          "administrativeArea", "locality", "postalCode"]:
    vals = Counter(str(s.get(k)) for s in mendoza if s.get(k))
    print(f"\n{k}:")
    for v, n in vals.most_common(8):
        print(f"   {n:>3}x  {v[:80]}")

print()
print("=== detalle completo de una ===")
ej = next(s for s in mendoza if "Perito Moreno" in str(s.get("addressLineOne")))
print(json.dumps(ej, ensure_ascii=False, indent=1)[:2000])
