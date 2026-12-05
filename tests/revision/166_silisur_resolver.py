"""Sonda 77: el EAN 7796399000563 tiene DOS productos distintos.

    Carrefour -> "Lava autos Silisur con silicona 600 cc."   link .../lava-autos-silisur-con-silicona-600-cc/p
    Jumbo/VEA -> "Shampoo Lava Coche Silisur Siliconado Manzana X 600cc"

Nuestra base los junta porque comparten EAN y muestra el nombre de Jumbo con el
precio de Carrefour. Hay que decidir:

  A) ¿Se puede distinguir por el LINK? (los slugs son distintos)
  B) ¿Cuantos casos como este hay en total?
  C) ¿Cual es el nombre que deberia mostrarse? (el del ganador, no el de otro)

Se mide todo antes de tocar nada.
"""
import json
import re
import sqlite3
import unicodedata
from collections import defaultdict
from pathlib import Path

DB = r"D:\Escritorio\MARKETMAX\db\marketmax.db"
BASE = Path(r"D:\Escritorio\MARKETMAX")
ARCHIVOS = {
    "vea": BASE / "VEA" / "vea_catalogo_v4.jsonl",
    "coto": BASE / "COTO" / "coto_catalogo_v1.jsonl",
    "jumbo": BASE / "JUMBO" / "jumbo_catalogo_v1.jsonl",
    "carrefour": BASE / "CARREFOUR" / "carrefour_catalogo_v1.jsonl",
    "atomo": BASE / "ATOMO" / "atomo_catalogo_v1.jsonl",
}

VACIAS = {"de", "del", "la", "el", "los", "las", "con", "x", "por", "para",
          "y", "gr", "grs", "g", "kg", "ml", "cc", "lt", "lts", "cm", "mm",
          "un", "uni", "u", "pack", "caja", "bolsa", "botella", "envase",
          "pote", "sob"}


def palabras(s):
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore")
    s = s.decode().lower()
    s = re.sub(r"[^a-z0-9 ]+", " ", s)
    return {p for p in s.split() if len(p) >= 3 and p not in VACIAS}


print("=" * 78)
print("A) EL CASO SILISUR: nombre real de cada cadena")
print("=" * 78)
nombres = defaultdict(dict)
for sid, ruta in ARCHIVOS.items():
    if not ruta.exists():
        continue
    for linea in open(ruta, encoding="utf-8"):
        try:
            d = json.loads(linea)
        except ValueError:
            continue
        if d.get("ean") == "7796399000563":
            nombres[sid] = {
                "name": d.get("name"),
                "price": d.get("price_final") or d.get("price"),
                "link": d.get("link"),
            }
for sid, v in nombres.items():
    print(f"\n  {sid:<10} ${v['price'] or 0:>10,.2f}")
    print(f"             {v['name']}")
    print(f"             {v['link']}")

# cuantos tienen el MISMO link (mismo producto) vs distinto
links = {sid: (v["link"] or "") for sid, v in nombres.items() if v["link"]}
print(f"\n  cadenas con link: {len(links)}")
print(f"  links distintos : {len(set(links.values()))}")

print("\n" + "=" * 78)
print("B) ¿CUANTOS EAN ASI HAY EN TODA LA BASE?")
print("=" * 78)
# Todos los nombres por EAN desde los JSONL
por_ean = defaultdict(dict)
for sid, ruta in ARCHIVOS.items():
    if not ruta.exists():
        continue
    for linea in open(ruta, encoding="utf-8"):
        try:
            d = json.loads(linea)
        except ValueError:
            continue
        ean, nom = d.get("ean"), d.get("name")
        if ean and nom:
            por_ean[ean][sid] = {
                "name": nom,
                "price": d.get("price_final") or d.get("price"),
            }

conflictos = []
for ean, por_super in por_ean.items():
    if len(por_super) < 2:
        continue
    supers = list(por_super)
    for i in range(len(supers)):
        for j in range(i + 1, len(supers)):
            a, b = supers[i], supers[j]
            wa = palabras(por_super[a]["name"])
            wb = palabras(por_super[b]["name"])
            if not wa or not wb:
                continue
            ratio = len(wa & wb) / min(len(wa), len(wb))
            if ratio < 0.4:
                conflictos.append({
                    "ean": ean, "a": a, "b": b,
                    "na": por_super[a]["name"], "nb": por_super[b]["name"],
                    "pa": por_super[a]["price"], "pb": por_super[b]["price"],
                    "ratio": round(ratio, 2),
                })

print(f"  pares con nombres distintos (<40%): {len(conflictos)}")
print(f"  EAN afectados: {len({c['ean'] for c in conflictos})}")

# de esos, en cuantos el precio NO es parecido (serian productos distintos de
# verdad, no solo nombre distinto con el mismo precio)
distintos_precio = [c for c in conflictos
                    if c["pa"] and c["pb"]
                    and abs(c["pa"] - c["pb"]) > 0.3 * max(c["pa"], c["pb"])]
print(f"  con ademas precio muy distinto (>30%): {len(distintos_precio)}")

print("\n" + "=" * 78)
print("C) LA BASE: que nombre se esta mostrando")
print("=" * 78)
con = sqlite3.connect(DB)
for r in con.execute(
        "select ean, name, brand from products where ean = '7796399000563'"):
    print(f"  products: {r[0]} | {r[1]}")
print()
for r in con.execute(
        "select store_id, price, available, link from store_prices "
        "where ean = '7796399000563'"):
    sid, precio, disp, link = r
    slug = ""
    if link:
        slug = link.rstrip("/").rsplit("/", 1)[-1].replace("-", " ")
    print(f"  {sid:<10} ${precio or 0:>10,.2f} avail={disp}")
    print(f"             nombre en el link: {slug[:60]}")

print("\n" + "=" * 78)
print("D) ¿CUANTOS PRODUCTOS TIENEN EL NOMBRE DE OTRA CADENA?")
print("=" * 78)
# products.name es UNO SOLO por EAN: el que gano al cargar (el ultimo).
# Se cuenta cuantos EAN tienen nombre que no coincide con el de la cadena que
# gana en precio.
filas = con.execute("""
    SELECT p.ean, p.name, sp.store_id, sp.link, sp.price
    FROM products p JOIN store_prices sp ON sp.ean = p.ean
    WHERE sp.price IS NOT NULL AND sp.available = 1 AND p.quarantine = 0
      AND p.name != 'Sin nombre'
""").fetchall()
por_ean = defaultdict(list)
for ean, nom, sid, link, precio in filas:
    slug = ""
    if link:
        slug = link.rstrip("/").rsplit("/", 1)[-1].replace("-", " ")
    por_ean[ean].append({"sid": sid, "nom": nom, "slug": slug,
                         "price": precio})

mal = 0
ejemplos = []
for ean, lista in por_ean.items():
    if len(lista) < 2:
        continue
    mas_barato = min(lista, key=lambda x: x["price"])
    wp = palabras(mas_barato["nom"])
    ws = palabras(mas_barato["slug"])
    if not wp or not ws:
        continue
    if len(wp & ws) / min(len(wp), len(ws)) < 0.4:
        mal += 1
        if len(ejemplos) < 6:
            ejemplos.append((ean, mas_barato["nom"], mas_barato["slug"],
                             mas_barato["sid"], mas_barato["price"]))

print(f"  productos donde el NOMBRE mostrado no es el de la cadena ganadora:")
print(f"    {mal}")
for e in ejemplos:
    print(f"\n    EAN {e[0]}")
    print(f"      se muestra : {e[1]}")
    print(f"      el link de {e[3]} dice: {e[2][:60]} (${e[4]:,.2f})")
