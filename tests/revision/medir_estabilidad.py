"""¿El carrito de Carrefour devuelve MENOS productos con lotes grandes, sin cortar?

La prueba anterior mostro:
  - lote 240 -> acepto 240 (0 faltan)
  - lote 400 -> acepto 300 (100 faltan, CORTE claro)

Pero en la corrida real con LOTE=250 siguen apareciendo productos sin stock
que SI lo tienen. Hipotesis: Carrefour no "corta" a 300 de golpe; empieza a
DESCARTAR items cuando el carrito se acerca al tope, aunque devuelva 250.

Prueba: mismo lote de SKUs, tamanos distintos, medir cuantos vuelven.
Se repite 3 veces cada tamano para ver si es estable.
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


def un_lote(lista):
    carrito.LOTE = len(lista)
    res = carrito.precios(lista, UA, hilos=1, log=lambda *a: None)
    return len(res)


def main():
    print("=== estabilidad del carrito: mismos SKUs, tamanos distintos ===")
    print("(3 repeticiones de cada tamano: si baja, el carrito DESCARTA)")
    print()
    print(f"{'tamano':>8} {'vuelta 1':>10} {'vuelta 2':>10} {'vuelta 3':>10} {'min':>6}")
    for n in (50, 100, 150, 200, 250):
        lista = skus(n)
        vals = []
        for _ in range(3):
            vals.append(un_lote(lista))
            time.sleep(2)
        print(f"{n:>8} {vals[0]:>10} {vals[1]:>10} {vals[2]:>10} {min(vals):>6}")
        time.sleep(3)

    print()
    print("Si 'min' es casi igual a 'tamano', el carrito es confiable hasta ahi.")
    print("Si 'min' cae, ese tamano pierde productos y NO conviene usarlo.")


if __name__ == "__main__":
    main()
