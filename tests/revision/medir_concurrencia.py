"""¿La perdida es por CONCURRENCIA? Mismo lote, distintos numeros de hilos.

Los productos "sin stock" que si tenian stock, aislados, funcionan. Sospecha:
con 12 hilos muchos carritos en paralelo, Carrefour empieza a descartar items
sin avisar (devuelve 200 pero con menos items).

Se repite el MISMO lote de 500 SKUs con 1, 4, 8 y 12 hilos y se ven los
faltantes. Los 500 van en 2 carritos de 250.
"""
import json
import sys
import time
from pathlib import Path

BASE = Path(r"D:\Escritorio\MARKETMAX")
sys.path.insert(0, str(BASE / "CARREFOUR"))

import carrito  # noqa: E402

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")

N = 500
LOTE = 250


def skus(n):
    out = []
    with (BASE / "CARREFOUR" / "carrefour_catalogo_v1.jsonl").open(encoding="utf-8") as f:
        for linea in f:
            if not linea.strip():
                continue
            d = json.loads(linea)
            s = d.get("sku") or d.get("item_id") or d.get("id")
            if s:
                out.append(str(s))
            if len(out) >= n:
                break
    return out


def main():
    lista = skus(N)
    print(f"=== {len(lista)} SKUs en carritos de {LOTE} ===")
    print()
    print(f"{'HILOS':>6} {'devueltos':>10} {'faltan':>7} {'seg':>7}")
    for hilos in (1, 4, 8, 12):
        carrito.LOTE = LOTE
        carrito.HILOS = hilos
        t0 = time.perf_counter()
        res = carrito.precios(lista, UA, hilos=hilos, log=lambda *a: None)
        seg = time.perf_counter() - t0
        print(f"{hilos:>6} {len(res):>10} {len(lista) - len(res):>7} {seg:>7.1f}")
        time.sleep(4)

    print()
    print("Si 'faltan' sube con los hilos, la perdida es por CONCURRENCIA:")
    print("Carrefour descarta items cuando le PIDEN MUCHO A LA VEZ.")
    print("Si 'faltan' se mantiene, la perdida es de otro tipo.")


if __name__ == "__main__":
    main()
