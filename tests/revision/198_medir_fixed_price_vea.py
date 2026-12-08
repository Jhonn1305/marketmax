"""Cuantos productos de VEA tienen promo de PRECIO FIJO (y por eso estan mal)."""
import json
import sys

sys.stdout.reconfigure(encoding="utf-8")

productos = []
with open(r"D:\Escritorio\MARKETMAX\VEA\vea_catalogo_v4.jsonl",
          encoding="utf-8") as f:
    for l in f:
        productos.append(json.loads(l))

con_dto = [p for p in productos if p.get("discount")]
print(f"productos en el JSONL de VEA: {len(productos)}")
print(f"con descuento aplicado      : {len(con_dto)}")

# Los que tienen descuento: comparar price_final contra price*(1-eff) no sirve
# sin la API. Lo que si se puede ver es cuantos tienen '%' que no cierra con
# un numero redondo, y cuantos guardan un descuento raro.
from collections import Counter
c = Counter(p.get("discount") for p in con_dto)
print("\ndescuentos mas frecuentes:")
for d, n in c.most_common(12):
    print(f"  {str(d):<10} {n:>6}")

print("\n=== casos donde price_final NO coincide con el % guardado ===")
raros = 0
for p in con_dto[:20000]:
    base, fin, dto = p.get("price"), p.get("price_final"), p.get("discount")
    if not base or not fin or not dto:
        continue
    try:
        pct = abs(float(str(dto).replace("%", "").replace("-", ""))) / 100
    except ValueError:
        continue
    esperado = round(base * (1 - pct), 2)
    if abs(esperado - fin) > 1:
        raros += 1
        if raros <= 5:
            print(f"  {str(p.get('name'))[:45]:<47} base={base} dto={dto} "
                  f"esperado={esperado} guardado={fin}")
print(f"  total raros: {raros} de {len(con_dto)}")
