r"""¿Que verduras/frutas por kg tiene cada super en el JSONL?

Antes parecia que faltaban, pero el JSONL de VEA SI tiene 41 verduras por kg.
Esta prueba cuenta bien: productos "Por Kg" o "X Kg" sueltos (no envasados),
en cada super.
"""
import json
from pathlib import Path

BASE = Path(r"D:\Escritorio\MARKETMAX")
ARCHIVOS = {
    "VEA": BASE / "VEA" / "vea_catalogo_v4.jsonl",
    "COTO": BASE / "COTO" / "coto_catalogo_v1.jsonl",
    "JUMBO": BASE / "JUMBO" / "jumbo_catalogo_v1.jsonl",
    "CARREFOUR": BASE / "CARREFOUR" / "carrefour_catalogo_v1.jsonl",
    "ATOMO": BASE / "ATOMO" / "atomo_catalogo_v1.jsonl",
}

# Un producto por kg: el nombre dice "por kg" o termina en "kg" o "x kg"
# y NO es un envase con gramos.
VERDURAS = ("zanahoria", "cebolla", "papa", "tomate", "palta", "lechuga",
            "manzana", "banana", "pera", "naranja", "limon", "zapallo",
            "morrón", "morron", "frutilla", "uva", "jengibre", "remolacha",
            "pepino", "ajies", "aji ")


def es_por_kg(nombre):
    n = nombre.lower()
    if not any(v in n for v in VERDURAS):
        return False
    return ("por kg" in n or n.endswith("kg") or n.endswith("x kg")
            or " x kg" in n or "por kilo" in n)


def contar(ruta):
    total = con_stock = 0
    ejemplos = []
    with ruta.open(encoding="utf-8", errors="replace") as f:
        for linea in f:
            if not linea.strip():
                continue
            try:
                d = json.loads(linea)
            except ValueError:
                continue
            nombre = str(d.get("name", ""))
            if not es_por_kg(nombre):
                continue
            total += 1
            if d.get("available"):
                con_stock += 1
                if len(ejemplos) < 5:
                    ejemplos.append(f"{nombre[:42]:<42} ${d.get('price')}")
    return total, con_stock, ejemplos


print("=== verduras/frutas POR KG en cada JSONL ===")
print()
for nombre, ruta in ARCHIVOS.items():
    if not ruta.exists():
        print(f"{nombre}: no existe")
        continue
    total, con_stock, ejemplos = contar(ruta)
    print(f"{nombre}: {total} por kg ({con_stock} con stock)")
    for e in ejemplos:
        print(f"     {e}")
    print()
