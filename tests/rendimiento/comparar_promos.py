"""Compara la salida del scraper de promociones original vs el nuevo.

Debe ser IDENTICA campo por campo (price_final, discount, promo_name). Si algo
difiere, la copia no reemplaza al original.
"""
import json
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent.parent
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def cargar(p, clave):
    d = {}
    with open(p, encoding="utf-8") as f:
        for linea in f:
            o = json.loads(linea)
            d[str(o.get(clave))] = o
    return d


def comparar(nombre, orig, nuevo, clave):
    a = cargar(orig, clave)
    b = cargar(nuevo, clave)
    print(f"=== {nombre} ===")
    print(f"  filas: original={len(a)} nuevo={len(b)}")

    solo_a = set(a) - set(b)
    solo_b = set(b) - set(a)
    print(f"  solo en original={len(solo_a)}  solo en nuevo={len(solo_b)}")

    difs = []
    for k in set(a) & set(b):
        for campo in ("price", "price_final", "discount", "promo_name"):
            va, vb = a[k].get(campo), b[k].get(campo)
            if va != vb:
                difs.append((k, campo, va, vb))
                break

    print(f"  con diferencias: {len(difs)} de {len(set(a) & set(b))}")
    for k, campo, va, vb in difs[:10]:
        print(f"    {k} {campo}: {va!r} -> {vb!r}")

    con_dto_a = sum(1 for o in a.values() if o.get("discount"))
    con_dto_b = sum(1 for o in b.values() if o.get("discount"))
    print(f"  con descuento: original={con_dto_a} nuevo={con_dto_b}")
    ok = not solo_a and not solo_b and not difs
    print(f"  => {'IDENTICO' if ok else 'DISTINTO'}\n")
    return ok


if __name__ == "__main__":
    ok1 = comparar("VEA promociones",
                   BASE / "VEA" / "vea_catalogo_v4.jsonl.orig",
                   BASE / "VEA" / "vea_catalogo_v4.jsonl",
                   "item_id")
    ok2 = comparar("Jumbo promociones",
                   BASE / "JUMBO" / "jumbo_catalogo_v1.jsonl.orig",
                   BASE / "JUMBO" / "jumbo_catalogo_v1.jsonl",
                   "sku")
    print("RESULTADO:", "AMBOS IDENTICOS" if (ok1 and ok2) else "HAY DIFERENCIAS")
