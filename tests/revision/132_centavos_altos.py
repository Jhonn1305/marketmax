"""Sonda 53: comprobar el "centavos al mas alto" contra los 5 vinos medidos.

Del turno anterior, carrito vs ficha de la web:
    Vino Cabernet Reserva        9.433,80  vs  9.433,33  -> 47 centavos
    Vino Malbec Nave             4.419,55  vs  4.419,33  -> 22 centavos
    Espumante Salentein         12.133,94  vs 12.133,33  -> 61 centavos
    Vino Malbec Tierra del Fuego 8.000,40  vs  8.000,00  -> 40 centavos
    Vino cabernet franc Salentein 16.734,17 vs 16.733,33  -> 84 centavos

La regla nueva: si el precio de lista del carrito esta a <= $1 del de oferta,
se toma el de lista. Comprueba que ahora de exactamente lo de la ficha.
"""
import sys

sys.path.insert(0, r"D:\Escritorio\MARKETMAX\CARREFOUR")
import carrito  # noqa: E402

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")

# (sku, nombre, precio carrito viejo, precio ficha)
CASOS = [
    ("", "Vino Cabernet Reserva", 9433.80, 9433.33),
    ("", "Vino Malbec Nave", 4419.55, 4419.33),
    ("", "Espumante Salentein", 12133.94, 12133.33),
    ("", "Vino Malbec Tierra del Fuego", 8000.40, 8000.00),
    ("", "Vino cabernet franc Salentein", 16734.17, 16733.33),
]

import json  # noqa: E402

# buscar los SKU por nombre en el catalogo
filas = [json.loads(l) for l in
         open(r"D:\Escritorio\MARKETMAX\CARREFOUR\carrefour_catalogo_v1.jsonl",
              encoding="utf-8")]
elegidos = []
for sku, nombre, viejo, ficha in CASOS:
    f = next((x for x in filas
              if nombre.lower() in (x.get("name") or "").lower()), None)
    if f:
        elegidos.append((f["sku"], f["name"], viejo, ficha))

print(f"{len(elegidos)} de {len(CASOS)} encontrados en el catalogo\n")
print(f"  {'producto':<38} {'viejo':>10} {'nuevo':>10} {'ficha':>10}  ok")
print("  " + "-" * 82)

datos = carrito.precios([e[0] for e in elegidos], UA, hilos=1)
bien = mal = 0
for sku, nombre, viejo, ficha in elegidos:
    d = datos.get(sku) or {}
    nuevo = d.get("price")
    if nuevo is None:
        print(f"  {nombre[:38]:<38} {'-- no entro --'}")
        continue
    if abs(nuevo - ficha) < 0.02:
        marca, bien = "SI", bien + 1
    else:
        marca, mal = f"no ({nuevo - ficha:+.2f})", mal + 1
    print(f"  {nombre[:38]:<38} {viejo:>10,.2f} {nuevo:>10,.2f} {ficha:>10,.2f}  {marca}")

print(f"\n  la regla acierta {bien}/{bien + mal}")

# control: que NO toque los descuentos grandes
print("\n  control: el Nestle tiene que seguir en 3.465,00 (no 7.700)")
d = carrito.precios(["52054"], UA, hilos=1).get("52054")
print(f"    Nestle: {d}")
