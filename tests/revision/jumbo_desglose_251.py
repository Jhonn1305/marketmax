# -*- coding: utf-8 -*-
r"""¿De donde salen 251? Analizar los 2550 de C:3 por subcategoria."""
import json
import sys
from collections import Counter

sys.path.insert(0, "D:/Escritorio/MARKETMAX/JUMBO")
import Jumbo  # noqa: E402
from http_rapido import pedir_varios  # noqa: E402

vistos = {}
for desde in range(0, 2600, 50):
    cuerpos = pedir_varios(Jumbo.HOST, Jumbo.H,
                           [Jumbo._url(["C:3"], desde, desde + 49)],
                           hilos=1, timeout=45)
    c = cuerpos[0] if cuerpos else None
    if not c:
        break
    docs = json.loads(c)
    if not docs:
        break
    for d in docs:
        vistos[str(d.get("productId"))] = d
    if len(docs) < 50:
        break

print(f"descargados de C:3: {len(vistos)}")


def subcats(d):
    cats = d.get("categories") or []
    out = set()
    for c in cats:
        partes = [p for p in str(c).split("/") if p]
        if len(partes) >= 2 and partes[0] == "Frutas y Verduras":
            out.add("/".join(partes[:2]))
    return out


conteo = Counter()
for d in vistos.values():
    for s in subcats(d):
        conteo[s] += 1

print()
print("=== subcategorias dentro de lo descargado ===")
for s, k in conteo.most_common():
    print(f"   {k:5}  {s}")

print()
print("=== ¿TODOS los 2550 son de Frutas y Verduras? ===")
de_verd = [d for d in vistos.values() if subcats(d)]
print(f"   con categorias de Frutas y Verduras: {len(de_verd)}")
no_verd = [d for d in vistos.values() if not subcats(d)]
print(f"   sin categorias de Frutas y Verduras: {len(no_verd)}")
for d in no_verd[:5]:
    print(f"      {d.get('productName')[:50]!r} cats={d.get('categories')}")

print()
print("=== conteo total sumando subcategorias (como reporta la tienda) ===")
total_sub = sum(conteo.values())
print(f"   suma de todas las subcategorias: {total_sub}")
print(f"   productos distintos             : {len(de_verd)}")
