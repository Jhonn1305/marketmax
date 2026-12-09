"""¿El carrito de Carrefour devuelve TODOS los productos del lote, o los corta?

En la prueba anterior, un lote de 600 devolvio solo 295 productos. Si Carrefour
corta el carrito a ~300 items, subir el LOTE no sirve: se perderian productos.

Esto importa mucho: si el corte existe, un lote grande hace que los productos
que quedan afuera se marquen SIN STOCK cuando en realidad si tienen. Seria un
error peor que ser lento.

Uso: python tests\\revision\\medir_corte_carrito.py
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


def probar(n, etiqueta):
    skus = skus_reales(n)
    carrito.LOTE = n          # un solo carrito
    carrito.HILOS = 1
    t0 = time.perf_counter()
    res = carrito.precios(skus, UA, hilos=1, log=lambda *a: None)
    seg = time.perf_counter() - t0
    faltan = len(skus) - len(res)
    print(f"  {etiqueta:>22}: pedi {len(skus):>4}, devolvio {len(res):>4}, "
          f"faltan {faltan:>4} ({seg:>5.1f} s)")
    return len(skus), len(res)


def main():
    print("=== ¿carrito corta los productos? (un solo lote, 1 hilo) ===")
    print()
    resultados = []
    for n in (100, 250, 300, 350, 500):
        resultados.append(probar(n, f"lote de {n}"))
        time.sleep(3)

    print()
    print("=== conclusion ===")
    corte = [r for r in resultados if r[1] < r[0] - 5]
    if corte:
        print("SI CORTA. A partir de estos tamanos se pierden productos:")
        for pedidos, devueltos in corte:
            print(f"  con {pedidos} pedidos devolvio {devueltos} "
                  f"(se perdieron {pedidos - devueltos})")
        print()
        print("Lo que se pierde se marcaría SIN STOCK sin serlo: NO conviene")
        print("subir el LOTE por encima del punto de corte.")
    else:
        print("NO corta: todos los tamanos devolvieron (casi) todo.")
        print("Entonces subir el LOTE es seguro para bajar el tiempo.")


if __name__ == "__main__":
    main()
