"""Sonda 75: cuantos EAN estan compartidos por productos DISTINTOS.

Caso Silisur: el EAN 7796399000563 lo usan
    Carrefour -> "Lava autos Silisur con silicona 600 cc."
    Jumbo    -> "Shampoo Lava Coche Silisur Siliconado Manzana X 600cc"
    VEA      -> idem Jumbo
COTO     -> mismo EAN, otro link

Son productos distintos con el mismo codigo de barras. Comparar sus precios
no tiene sentido.

Se mide sobre TODA la base cuantos EAN tienen nombres que NO se parecen entre
dos o mas cadenas. Se usa la misma idea de comparacion de palabras que ya usa
load.py para la cuarentena.
"""
import json
import re
import sqlite3
import unicodedata
from collections import defaultdict

DB = r"D:\Escritorio\MARKETMAX\db\marketmax.db"

# palabras que no distinguen producto
VACIAS = {
    "de", "del", "la", "el", "los", "las", "con", "x", "por", "para", "y",
    "gr", "grs", "g", "kg", "ml", "cc", "l", "lt", "lts", "cm", "mm", "un",
    "uni", "u", "pack", "caja", "bolsa", "botella", "envase", "pote",
}


def normalizar(s):
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore")
    s = s.decode().lower()
    s = re.sub(r"[^a-z0-9 ]+", " ", s)
    return s


def palabras(s):
    return {p for p in normalizar(s).split() if len(p) >= 3 and p not in VACIAS}


def medidas(s):
    """Los numeros con unidad: 600cc, 150g... sirven para distinguir."""
    return set(re.findall(r"\d+\s*(?:cc|ml|gr|grs|g|kg|l|lt|lts|cm)\b",
                          normalizar(s)))


con = sqlite3.connect(DB)
filas = con.execute("""
    SELECT sp.ean, sp.store_id, sp.price, sp.link, p.name
    FROM store_prices sp
    JOIN products p ON p.ean = sp.ean
    WHERE sp.price IS NOT NULL AND p.quarantine = 0
      AND p.name != 'Sin nombre'
""").fetchall()

# nombre por (ean, store) sacado del LINK cuando se puede, si no el de products
por_ean = defaultdict(dict)
for ean, sid, price, link, nombre in filas:
    # el "slug" del link suele tener el nombre que usa ESA cadena
    slug = ""
    if link:
        slug = link.rstrip("/").rsplit("/", 1)[-1]
        slug = slug.rsplit("-", 1)[0]      # saca el id final
    por_ean[ean][sid] = {"price": price, "link": link,
                         "nombre": nombre, "slug": slug}

print(f"EAN con precio en 2+ cadenas: "
      f"{sum(1 for v in por_ean.values() if len(v) >= 2)}")

compartidos = []
for ean, por_super in por_ean.items():
    if len(por_super) < 2:
        continue
    supers = list(por_super)
    for i in range(len(supers)):
        for j in range(i + 1, len(supers)):
            a, b = supers[i], supers[j]
            na = por_super[a]["slug"] or por_super[a]["nombre"]
            nb = por_super[b]["slug"] or por_super[b]["nombre"]
            pa, pb = palabras(na), palabras(nb)
            if not pa or not pb:
                continue
            # proporcion de palabras en comun respecto del mas chico
            comunes = pa & pb
            base = min(len(pa), len(pb))
            ratio = len(comunes) / base if base else 0
            if ratio < 0.5:
                compartidos.append({
                    "ean": ean, "a": a, "b": b,
                    "name_a": por_super[a]["nombre"],
                    "name_b": por_super[b]["nombre"],
                    "slug_a": na[:60], "slug_b": nb[:60],
                    "price_a": por_super[a]["price"],
                    "price_b": por_super[b]["price"],
                    "ratio": round(ratio, 2),
                })

print(f"\nPARES con nombres distintos (<50% de palabras en comun): "
      f"{len(compartidos)}")
print(f"EAN afectados: {len({c['ean'] for c in compartidos})}")

print("\n" + "=" * 78)
print("LOS 15 PEORES (menos palabras en comun)")
print("=" * 78)
compartidos.sort(key=lambda x: x["ratio"])
for c in compartidos[:15]:
    print(f"\n  EAN {c['ean']}  (ratio {c['ratio']})")
    print(f"    {c['a']:<9} ${c['price_a']:>9,.0f}  {c['name_a'][:52]}")
    print(f"    {c['b']:<9} ${c['price_b']:>9,.0f}  {c['name_b'][:52]}")
    dif = abs(c["price_a"] - c["price_b"]) / max(c["price_a"], c["price_b"])
    print(f"    diferencia de precio: {dif*100:.0f}%")

print("\n" + "=" * 78)
print("EL CASO SILISUR")
print("=" * 78)
for c in compartidos:
    if c["ean"] == "7796399000563":
        print(f"  {c['a']:<9} ${c['price_a']:>9,.0f}  {c['name_a']}")
        print(f"  {c['b']:<9} ${c['price_b']:>9,.0f}  {c['name_b']}")
        print(f"  ratio de palabras en comun: {c['ratio']}")

# muestras de comparacion de precios
print("\n" + "=" * 78)
print("¿CUANTO AFECTA AL COMPARADOR?")
print("=" * 78)
con_dif = [c for c in compartidos
           if abs(c["price_a"] - c["price_b"]) > 0.5 * max(c["price_a"],
                                                           c["price_b"], 1)]
print(f"  pares con >50% de diferencia de precio: {len(con_dif)}")
por_super = defaultdict(int)
for c in compartidos:
    por_super[c["a"]] += 1
    por_super[c["b"]] += 1
print(f"  pares por cadena: {dict(por_super)}")
