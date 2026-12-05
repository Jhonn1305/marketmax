"""Verificacion despues de refrescar las promos de Jumbo.

Antes: 4.664 productos con price_final (39,7%), de los cuales ~92% vencidos.
Ahora deberia quedar solo lo que el endpoint devuelve hoy.
"""
import json

ANTES = r"D:\Escritorio\MARKETMAX\JUMBO\jumbo_antes_promos_viejas.jsonl"
AHORA = r"D:\Escritorio\MARKETMAX\JUMBO\jumbo_catalogo_v1.jsonl"
EAN_KREA = "7800155655017"

antes = [json.loads(l) for l in open(ANTES, encoding="utf-8")]
ahora = [json.loads(l) for l in open(AHORA, encoding="utf-8")]

ca = sum(1 for f in antes if f.get("price_final") is not None)
ch = sum(1 for f in ahora if f.get("price_final") is not None)
print("=" * 70)
print("CONTEO")
print("=" * 70)
print(f"  productos            : {len(antes)} -> {len(ahora)}")
print(f"  con price_final antes: {ca}")
print(f"  con price_final ahora: {ch}")
print(f"  se limpiaron         : {ca - ch}")

mv = sum(1 for a, b in zip(antes, ahora)
         if a.get("price_final") is not None and b.get("price_final") is None)
print(f"  promos vencidas borradas: {mv}")

# el price nunca se toca
cambios_precio = sum(1 for a, b in zip(antes, ahora)
                     if a.get("price") != b.get("price"))
print(f"  precios (price) cambiados: {cambios_precio}  <- tiene que ser 0")

print("\n" + "=" * 70)
print("EL PACK KREA")
print("=" * 70)
for nombre, filas in (("ANTES", antes), ("AHORA", ahora)):
    f = next((x for x in filas if x.get("ean") == EAN_KREA), None)
    if f:
        print(f"  {nombre}: price={f.get('price')} "
              f"price_final={f.get('price_final')} "
              f"discount={f.get('discount')}")

print("\n" + "=" * 70)
print("LOS QUE SOBREVIVIERON: distribucion de descuentos")
print("=" * 70)
from collections import Counter  # noqa: E402

c = Counter(f.get("discount") for f in ahora if f.get("discount"))
for k, v in c.most_common(10):
    print(f"  {k:<8} {v:>5}")
