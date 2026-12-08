"""Clasifica TODAS las etiquetas de descuento reales de la base con las mismas
regex que usa app/server.js, y avisa si alguna quedo sin clasificar."""
import json
import re
import sqlite3

DB = r"D:\Escritorio\MARKETMAX\db\marketmax.db"

# Copiadas tal cual de app/server.js
DTO_DIRECTO = re.compile(r"^\s*-?\s*(\d+(?:[.,]\d+)?)\s*%\s*(?:dto)?\s*$", re.I)
DTO_CONDICIONAL = re.compile(r"x\d+$|\d+\s*2da$|pagos?\s|\bpago\b|\d+\s*%\s*2da\b", re.I)


def tipo(t):
    if not t:
        return None
    t = str(t).strip()
    if DTO_CONDICIONAL.search(t):
        return "condicional"
    if DTO_DIRECTO.search(t):
        return "directo"
    return None


con = sqlite3.connect(DB)
etqs = [r[0] for r in con.execute(
    "SELECT DISTINCT discount FROM store_prices WHERE discount IS NOT NULL AND discount != ''"
)]
con.close()

grupos = {"directo": [], "condicional": [], None: []}
for e in etqs:
    grupos[tipo(e)].append(e)

print(f"etiquetas distintas: {len(etqs)}")
print(f"  directo     : {len(grupos['directo'])}")
print(f"  condicional : {len(grupos['condicional'])}")
print(f"  SIN CLASIFICAR: {len(grupos[None])}")

print("\ndirectas:", sorted(grupos["directo"]))
print("\ncondicionales:", sorted(grupos["condicional"]))
if grupos[None]:
    print("\n!!! SIN CLASIFICAR:", sorted(grupos[None]))

json.dump(grupos, open(r"D:\Escritorio\MARKETMAX\tests\revision\_etqs_clasificadas.json",
                       "w", encoding="utf-8"), ensure_ascii=False, indent=1)
