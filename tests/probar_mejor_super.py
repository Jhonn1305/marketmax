"""El "mejor súper para esta lista": servidor y adaptador tienen que coincidir."""
import json
import sqlite3
import urllib.request

BASE = "http://127.0.0.1:3000"
CON = sqlite3.connect(r"file:D:\Escritorio\Workstation\MARKETMAX\db\marketmax.db?mode=ro", uri=True)
fallas = 0


def check(n, c, d=""):
    global fallas
    if c:
        print(f"  OK    {n}")
    else:
        fallas += 1
        print(f"  FALLA {n}   {d}")


# Carrito: 8 productos que estén en 2+ supers (los comparables de verdad)
eans = [r[0] for r in CON.execute("""
    SELECT ean FROM store_prices WHERE available = 1 AND price > 0
    GROUP BY ean HAVING COUNT(DISTINCT store_id) >= 2
    ORDER BY RANDOM() LIMIT 8
""")]
items = [{"ean": e, "cantidad": 1} for e in eans]
print("carrito de", len(items), "productos")

req = urllib.request.Request(BASE + "/api/cart/calcular",
                             data=json.dumps({"items": items}).encode(),
                             headers={"Content-Type": "application/json"})
d = json.load(urllib.request.urlopen(req, timeout=30))

s = d.get("super_de_la_lista") or {}
print("\n=== por súper (cuánto de la lista cubre cada uno) ===")
for x in s.get("por_super", []):
    print(f"   {x['sid']:10s} {x['n']:2d}/{s.get('productos')} productos  "
          f"total ${x['total']:>12,.2f}  faltan {x.get('faltan')}")
print("\n=== reparto (cada cosa donde está más barata) ===")
r = s.get("reparto") or {}
print(f"   paradas: {r.get('paradas')}  total ${r.get('total', 0):,.2f}")
for x in r.get("supers", []):
    print(f"   {x['sid']:10s} {x['n']:2d} productos  ${x['total']:>12,.2f}")
print(f"\n   todo en uno: {s.get('todo_en_uno') or '(ningún súper tiene la lista completa)'}")
ah = s.get("ahorro_reparto")
print(f"   ahorro de hacer paradas: "
      f"{'no comparable (ningún súper cubre la lista)' if ah is None else f'${ah:,.2f}'}")

check("devuelve super_de_la_lista", bool(s), str(d.keys())[:80])
check("hay productos por súper", len(s.get("por_super", [])) > 0)
check("la mezcla ordenada por total desc",
      all(s["reparto"]["supers"][i]["total"] >= s["reparto"]["supers"][i + 1]["total"]
          for i in range(len(s["reparto"]["supers"]) - 1)))
check("el reparto cubre todos los productos",
      sum(x["n"] for x in s["reparto"]["supers"]) == len(items),
      sum(x["n"] for x in s["reparto"]["supers"]))

# El ahorro sólo se informa si un súper cubre la lista ENTERA. Si no la cubre,
# comparar su total con el reparto es comparar listas distintas (el bug que
# tenía la primera versión: daba que las paradas salían MÁS caras).
completo = next((x for x in s["por_super"] if x["n"] == len(items)), None)
if completo:
    check("con un súper completo, el reparto no es más caro",
          s["reparto"]["total"] <= completo["total"] + 0.01,
          f"{s['reparto']['total']} vs {completo['total']}")
    check("el ahorro se informa", s["ahorro_reparto"] is not None, s["ahorro_reparto"])
else:
    check("sin súper completo, NO se informa ahorro (sería mentir)",
          s["ahorro_reparto"] is None, s["ahorro_reparto"])
    check("y se sabe cuántos faltan por súper",
          all("faltan" in x for x in s["por_super"]))

check("_cant no viaja en el detalle",
      all("_cant" not in x for x in d["detalle"]), "quedó _cant")
check("el total del carrito sigue igual", d["total"] > 0, d["total"])

# Que el súper más recomendado tenga sentido: comparar con el cálculo directo
mejor = s["por_super"][0]
manual = 0
for e in eans:
    r = CON.execute("SELECT MIN(price) FROM store_prices WHERE ean = ? "
                    "AND store_id = ? AND available = 1 AND price > 0",
                    (e, mejor["sid"])).fetchone()[0]
    manual += r or 0
check("el total del súper elegido coincide",
      abs(manual - mejor["total"]) < 0.02, f"{manual} vs {mejor['total']}")

print(f"\nRESULTADO: {'TODO BIEN' if not fallas else str(fallas) + ' FALLAS'}")
