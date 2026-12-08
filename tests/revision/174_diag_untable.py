"""Por que la API devuelve 26 de 41: revisa los dos filtros del motor."""
import sqlite3
import sys
import unicodedata

sys.stdout.reconfigure(encoding="utf-8")
db = sqlite3.connect(r"D:\Escritorio\MARKETMAX\db\marketmax.db")

NEUTRAS = set((
    "de del la el los las lo con sin por para y e o u a al en "
    "gr grs g kg kgs ml cc lt lts l cm mm m2 un uni unid u "
    "pack caja bolsa botella envase pote sob sobre display "
    "sabor tipo estilo linea"
).split())


def norm(s):
    s = unicodedata.normalize("NFD", (s or "").lower())
    return "".join(ch for ch in s if unicodedata.category(ch) != "Mn")


palabras = ["queso", "untable"]
filas = db.execute("SELECT ean, name, brand FROM products WHERE name != 'Sin nombre'").fetchall()

aprobadas, rechazadas = [], []
for ean, name, brand in filas:
    nn, mn = norm(name), norm(brand)
    toks = {p for p in nn.split() if len(p) >= 3 and p not in NEUTRAS}
    toks |= {p for p in mn.split() if len(p) >= 3 and p not in NEUTRAS}
    if not all(p in toks for p in palabras):
        continue
    # filtro de substring
    if not all(p in nn or p in mn for p in palabras):
        rechazadas.append((name, brand, sorted(toks)))
        continue
    aprobadas.append((name, brand))

print(f"pasan tokens: {len(aprobadas) + len(rechazadas)}")
print(f"  aprobadas : {len(aprobadas)}")
print(f"  rechazadas: {len(rechazadas)}  <-- substring")
print()
for n, b, t in rechazadas[:15]:
    print(f"  {n[:62]:<64} marca={b[:14]:<16} tokens={t[:5]}")
