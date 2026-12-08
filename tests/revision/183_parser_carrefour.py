"""Verifica el parser de Carrefour contra los links reales antes de escribir."""
import re
import sqlite3
import sys

sys.stdout.reconfigure(encoding="utf-8")
db = sqlite3.connect(r"D:\Escritorio\MARKETMAX\db\marketmax.db")


def nombre_de_carrefour(link):
    if not link:
        return None
    partes = [p for p in link.split("/") if p]
    if partes and re.fullmatch(r"p", partes[-1], re.I):
        partes.pop()
    if not partes:
        return None
    slug = partes[-1]
    txt = " ".join(slug.split("-")).strip()
    if len(txt) < 3 or not re.search(r"[a-z]{3,}", txt):
        return None
    return txt.title()


links = [l for (l,) in db.execute(
    "SELECT link FROM store_prices WHERE store_id='carrefour' "
    "AND link IS NOT NULL LIMIT 20000")]

ok = vacio = 0
basura = []
ejemplos = []
for l in links:
    n = nombre_de_carrefour(l)
    if n:
        ok += 1
        if len(ejemplos) < 10:
            ejemplos.append((n, l))
    else:
        vacio += 1
        if len(basura) < 8:
            basura.append(l)

print(f"links de carrefour: {len(links)}")
print(f"  nombre obtenido : {ok} ({ok*100/len(links):.1f}%)")
print(f"  sin nombre      : {vacio}")
print()
print("=== ejemplos OK ===")
for n, l in ejemplos:
    print(f"  {n[:60]:<62} <- ...{l[-46:]}")
print()
print("=== sin nombre (revisar a mano) ===")
for l in basura:
    print("  ", l)
