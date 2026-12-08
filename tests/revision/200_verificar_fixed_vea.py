"""Verifica la camisa y los casos de precio fijo despues del arreglo."""
import json
import sys

sys.stdout.reconfigure(encoding="utf-8")
RUTA = r"D:\Escritorio\MARKETMAX\VEA\vea_catalogo_v4.jsonl"

CASOS = {
    "38597756": "Camisa URB (el caso del usuario)",
    "7790580134457": None,
}

objetivo = []
for nombre, ean in [
    ("Camisa Hombre A Manga Larga Mao Blue", "38597756"),
    ("Arvejas Secas 300 Grs Arcor", None),
    ("Salsa Golf 209 Grs 220 Ml Dánica", None),
    ("Aderezo Ketchup 220 Grs Danica", None),
    ("Fideos Tallarín N°5 500 Grs Lucchetti", None),
]:
    objetivo.append((nombre, ean))

encontrados = {}
with open(RUTA, encoding="utf-8") as f:
    for l in f:
        d = json.loads(l)
        n = d.get("name") or ""
        for nombre, ean in objetivo:
            if (ean and d.get("ean") == ean) or n.startswith(nombre[:30]):
                encontrados.setdefault(nombre, d)

print("=== despues del arreglo ===")
for nombre, _ in objetivo:
    d = encontrados.get(nombre)
    if not d:
        print(f"  {nombre[:40]:<42} NO ENCONTRADO")
        continue
    print(f"  {nombre[:40]:<42}")
    print(f"     price={d.get('price'):>10}  price_final={d.get('price_final'):>10}  "
          f"discount={d.get('discount')}")

print()
print("=== control general ===")
tot = con = malos = 0
with open(RUTA, encoding="utf-8") as f:
    for l in f:
        d = json.loads(l)
        tot += 1
        if not d.get("discount"):
            continue
        con += 1
        base, fin = d.get("price"), d.get("price_final")
        if base and fin and fin > base:
            malos += 1
print(f"  productos        : {tot}")
print(f"  con descuento    : {con}")
print(f"  precio_final > price (imposible): {malos}")
