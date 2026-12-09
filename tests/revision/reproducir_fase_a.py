# -*- coding: utf-8 -*-
r"""Reproducir fase_a() de VEA y ver si los 4 entran en seen_a."""
import json
import sys

sys.path.insert(0, "D:/Escritorio/MARKETMAX/VEA")
import VEA  # noqa: E402

OBJETIVOS = {
    "16015": "Tomate Redondo",
    "34687": "Pimiento Verde",
    "35088": "Pimiento Rojo",
    "1372623": "Pepino Mini",
}

print("Corriendo fase_a() de verdad...")
seen = VEA.fase_a()
print()
print(f"fase_a devolvio {len(seen)} productos")
print()
print("=== ¿Estan los 4? ===")
for pid, nombre in OBJETIVOS.items():
    esta = pid in seen
    print(f"   {nombre:20} productId={pid:10} -> {'SI' if esta else 'NO'}")
    if esta:
        p = seen[pid]
        print(f"      name={p.get('name')!r} refid={p.get('refid')} "
              f"avail={p.get('available')} price={p.get('price')}")

print()
print("=== ¿Que hay en seen con nombres parecidos? ===")
for pid, p in seen.items():
    n = (p.get("name") or "").lower()
    if "tomate redondo" in n or "pimiento verde" in n or "pimiento rojo" in n or "pepino mini" in n:
        print(f"   pid={pid:10} {p.get('name')!r} refid={p.get('refid')}")
