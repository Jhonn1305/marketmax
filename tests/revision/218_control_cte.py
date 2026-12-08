"""Control: la CTE no cambio ningun resultado ni ningun total."""
import json
import sys
import urllib.parse
import urllib.request

sys.stdout.reconfigure(encoding="utf-8")
BASE = "http://127.0.0.1:3000/api/products"


def pedir(**p):
    p.setdefault("limit", 200)
    url = BASE + "?" + urllib.parse.urlencode(p)
    with urllib.request.urlopen(url, timeout=120) as r:
        return json.load(r)


print("=== totales por vista (deben coincidir con los medidos antes) ===")
esperados = {
    "diff": 9420,
    "caida": None,
    "tie": 743,
    "excl": 18957,
}
for vista, esp in esperados.items():
    d = pedir(vista=vista, **({"dias": 30} if vista == "caida" else {}))
    ok = "" if esp is None else ("  OK" if d["total"] == esp else f"  <-- ESPERADO {esp}")
    print(f"  vista={vista:<6} total={d.get('total'):<7}{ok}")

print()
print("=== orden por diferencia (de mayor a menor) ===")
d = pedir(vista="diff", limit=20)
difs = [round(f["dif"] * 100, 1) for f in d["rows"]]
print("  ", difs[:10])
print("  ordenado:", all(difs[i] >= difs[i + 1] for i in range(len(difs) - 1)))

print()
print("=== los campos siguen completos en la primera fila ===")
f = d["rows"][0]
print("  ean:", f.get("ean"))
print("  name:", str(f.get("name"))[:40])
print("  dif:", f.get("dif"))
print("  prices (supers):", list(f.get("prices", {}).keys()))
print("  winner:", (f.get("winner") or {}).get("store_id"))
print("  alerta_nombres:", f.get("alerta_nombres"))
