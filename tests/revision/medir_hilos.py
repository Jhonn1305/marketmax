"""Con LOTE=250 (seguro), ¿cuantos hilos conviene?

Mas hilos = menos tiempo, hasta que Carrefour empieza a limiter o a fallar.
Se para en el primer caso con fallos o con tiempos que empeoran.

Uso: python tests\\revision\\medir_hilos.py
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

N_SKUS = 2000
LOTE = 250          # el nuevo valor, bajo el corte de 300


def skus_reales(n):
    out = []
    with (BASE / "CARREFOUR" / "carrefour_catalogo_v1.jsonl").open(encoding="utf-8") as f:
        for linea in f:
            if not linea.strip():
                continue
            d = json.loads(linea)
            sku = d.get("sku") or d.get("item_id") or d.get("id")
            if sku:
                out.append(str(sku))
            if len(out) >= n:
                break
    return out


def main():
    skus = skus_reales(N_SKUS)
    carritos_n = (len(skus) + LOTE - 1) // LOTE
    print(f"=== {len(skus)} SKUs, LOTE={LOTE} -> {carritos_n} carritos ===")
    print()
    print(f"{'HILOS':>6} {'seg':>7} {'devueltos':>10} {'s/carrito':>10} {'nota':>18}")

    resultados = []
    for hilos in (8, 12, 16, 20, 24):
        carrito.LOTE = LOTE
        carrito.HILOS = hilos
        t0 = time.perf_counter()
        res = carrito.precios(skus, UA, hilos=hilos, log=lambda *a: None)
        seg = time.perf_counter() - t0
        por_carrito = seg / carritos_n
        notas = []
        if len(res) < len(skus) * 0.9:
            notas.append("perdio muchos")
        resultados.append((hilos, seg, len(res)))
        print(f"{hilos:>6} {seg:>7.1f} {len(res):>10} {por_carrito:>10.2f} "
              f"{', '.join(notas):>18}")
        time.sleep(4)

    print()
    mejor = min(resultados, key=lambda r: r[1])
    base = resultados[0]
    print(f"mejor: {mejor[0]} hilos en {mejor[1]:.1f} s")
    print(f"vs {base[0]} hilos: {(1 - mejor[1] / base[1]) * 100:.0f}% mas rapido")
    proyeccion = mejor[1] / len(skus) * 21_000
    print()
    print(f"Proyeccion para los 21.000 de Carrefour: {proyeccion:.0f} s "
          f"({proyeccion / 60:.1f} min)")
    print(f"  (hoy tarda 435 s solo el carrito)")


if __name__ == "__main__":
    main()
