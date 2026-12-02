"""Compara el JSONL nuevo de COTO contra el respaldo y explica las diferencias."""
import json

def cargar(p):
    d = {}
    for l in open(p, encoding="utf-8"):
        l = l.strip()
        if not l:
            continue
        o = json.loads(l)
        d[o["ean"]] = o
    return d


viejo = cargar("COTO/coto_catalogo_v1.jsonl.bak")
nuevo = cargar("COTO/coto_catalogo_v1.jsonl")

print(f"viejo={len(viejo)}  nuevo={len(nuevo)}")
perdidos = sorted(set(viejo) - set(nuevo))
nuevos = sorted(set(nuevo) - set(viejo))
print(f"perdidos={len(perdidos)}  nuevos={len(nuevos)}\n")

print("--- productos que estaban y ya no estan ---")
for e in perdidos[:20]:
    o = viejo[e]
    print(f"  {e:15} id={str(o.get('id')):12} {str(o.get('name'))[:50]:50} stock={o.get('available')}")

print("\n--- productos nuevos (no estaban) ---")
for e in nuevos[:10]:
    o = nuevo[e]
    print(f"  {e:15} id={str(o.get('id')):12} {str(o.get('name'))[:50]:50} stock={o.get('available')}")

# ¿los perdidos siguen existiendo en el catalogo? buscar por ean en el nuevo raw
comunes = set(viejo) & set(nuevo)
dif = []
for e in comunes:
    a, b = viejo[e], nuevo[e]
    for k in ("price", "available", "discount"):
        if a.get(k) != b.get(k):
            dif.append((e, k, a.get(k), b.get(k)))
            break
print(f"\n--- comunes con algun cambio: {len(dif)} de {len(comunes)} "
      f"({100 * len(dif) / max(len(comunes), 1):.1f}%) ---")
from collections import Counter
print("  por campo:", dict(Counter(k for _, k, _, _ in dif)))
