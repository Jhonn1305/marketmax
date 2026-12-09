# -*- coding: utf-8 -*-
r"""¿Por que via entra cada producto al scraper? Replicar fase_a paso a paso."""
import json
import sys

sys.path.insert(0, "D:/Escritorio/MARKETMAX/VEA")
import VEA  # noqa: E402

# Los 4 que faltan y 4 que estan
FALTAN = {"16015": "Tomate Redondo", "34687": "Pimiento Verde",
          "35088": "Pimiento Rojo", "1372623": "Pepino Mini"}
ESTAN = {"170146": "Tomate Perita", "170147": "Tomate Cherry",
         "170152": "Zapallito Redondo", "74277": "Pepino"}

print("=== VEA: plan de hojas para 'Frutas y Verduras' (id 3) ===")
arbol = VEA.HOST  # referencia
print(f"   PRICE_STEPS = {VEA.PRICE_STEPS}")
print(f"   SAFE_A = {VEA.SAFE_A}")
print(f"   MAX_PAGES_A = {VEA.MAX_PAGES_A}")
print(f"   PAGINA = {VEA.PAGINA}")

print()
print("=== totales por tramo de precio en C:3 ===")
fqs0 = [f"P:[{lo} TO {hi}]" for lo, hi in VEA.PRICE_STEPS]
consultas = [["C:3", f] for f in fqs0]
ts = VEA.totales(VEA.HOST, VEA.H, [VEA._url_cs(fq, 0, 4) for fq in consultas],
                 hilos=VEA.MAX_WORKERS)
for (lo, hi), t in zip(VEA.PRICE_STEPS, ts):
    print(f"   P:[{lo} TO {hi}] -> {t} productos")

print()
print("=== ¿Cuantas paginas descargaria? ===")
total_pag = sum(min(VEA.MAX_PAGES_A, -(-t // VEA.PAGINA)) for t in ts if t > 0)
print(f"   total paginas: {total_pag}")

print()
print("=== ¿Los faltantes estan en C:3 SIN filtro de precio? ===")
rutas = [VEA._url_cs(["C:3"], p * 50, p * 50 + 49) for p in range(60)]
vistos = set()
for c in VEA.pedir_varios(VEA.HOST, VEA.H, rutas, hilos=VEA.MAX_WORKERS, timeout=45):
    if not c:
        continue
    try:
        docs = json.loads(c)
    except (TypeError, ValueError):
        continue
    for d in docs:
        vistos.add(str(d.get("productId")))
print(f"   C:3 plano devolvio {len(vistos)} productIds distintos")
for pid, nombre in {**FALTAN, **ESTAN}.items():
    print(f"   {nombre:20} pid={pid:10} -> {'SI' if pid in vistos else 'NO'}")
