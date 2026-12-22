"""Prueba completa del CRUD de productos manuales (paso 7)."""
import json
import sqlite3
import sys
import time
import urllib.error
import urllib.request

BASE = "http://127.0.0.1:3000"
DB = r"D:\Escritorio\Workstation\MARKETMAX\db\marketmax.db"
USER = f"prueba_manual_{int(time.time())}"
OTRO = USER + "_otro"

OK = FAIL = 0


def chequear(nombre, cond, detalle=""):
    global OK, FAIL
    if cond:
        OK += 1
        print(f"  OK    {nombre}")
    else:
        FAIL += 1
        print(f"  FALLA {nombre}   {detalle}")


def pedir(ruta, metodo="GET", cuerpo=None, tok=None):
    datos = json.dumps(cuerpo).encode() if cuerpo is not None else None
    req = urllib.request.Request(BASE + ruta, data=datos, method=metodo)
    req.add_header("Content-Type", "application/json")
    if tok:
        req.add_header("Authorization", "Bearer " + tok)
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            t = r.read()
            return r.status, (json.loads(t) if t else None)
    except urllib.error.HTTPError as e:
        t = e.read().decode("utf-8", "replace")
        try:
            return e.code, json.loads(t)
        except ValueError:
            return e.code, t[:200]


def limpiar():
    con = sqlite3.connect(DB)
    for u in (USER, OTRO):
        ids = [r[0] for r in con.execute(
            "SELECT id FROM users WHERE username = ?", (u,))]
        for uid in ids:
            eans = [r[0] for r in con.execute(
                "SELECT ean FROM manual_products WHERE owner_id = ?", (uid,))]
            con.execute("DELETE FROM manual_products WHERE owner_id = ?", (uid,))
            for e in eans:
                if not con.execute("SELECT 1 FROM manual_products WHERE ean = ?",
                                   (e,)).fetchone():
                    for t in ("store_prices", "price_history", "watchlist",
                              "notificaciones"):
                        con.execute(f"DELETE FROM {t} WHERE ean = ?", (e,))
                    con.execute("DELETE FROM products WHERE ean = ?", (e,))
            for t in ("watchlist", "notificaciones", "sessions"):
                con.execute(f"DELETE FROM {t} WHERE user_id = ?", (uid,))
            con.execute("DELETE FROM users WHERE id = ?", (uid,))
    con.commit()
    con.close()


limpiar()

print("=== 1. Crear cuenta ===")
st, d = pedir("/api/register", "POST", {"username": USER, "password": "probando123"})
tok = d.get("token") if isinstance(d, dict) else None
chequear("cuenta creada", st == 200 and tok, str(d)[:120])
st, d2 = pedir("/api/register", "POST", {"username": OTRO, "password": "probando123"})
tok2 = d2.get("token") if isinstance(d2, dict) else None

print("\n=== 2. GET vacío ===")
st, d = pedir("/api/manual_product", tok=tok)
chequear("arranca vacío", st == 200 and d["productos"] == [], str(d))
st, d = pedir("/api/manual_product")
chequear("sin sesión da 401", st == 401, str(st))

print("\n=== 3. Agregar sin EAN (genera EAN estable) ===")
st, d = pedir("/api/manual_product", "POST",
              {"name": "Fideos Oscar David", "brand": "Oscar David",
               "supermarket": "coto", "price": 1500.5}, tok)
ean1 = d.get("ean") if isinstance(d, dict) else None
chequear("creado", st == 200 and ean1, str(d)[:150])
chequear("el EAN es manual_<id>", str(ean1).startswith("manual_"), str(ean1))
chequear("NO es un timestamp", len(str(ean1)) < 16, str(ean1))

st, d = pedir("/api/manual_product", tok=tok)
chequear("aparece en la lista", len(d["productos"]) == 1, str(d)[:200])
p = d["productos"][0] if d["productos"] else {}
chequear("con el precio que se cargo", p.get("price") == 1500.5, str(p.get("price")))
chequear("en el super elegido", p.get("supermarket") == "coto", str(p.get("supermarket")))
chequear("marcado como EAN propio=False", p.get("ean_propio") is False, str(p.get("ean_propio")))

print("\n=== 4. Agregar con EAN propio ===")
st, d = pedir("/api/manual_product", "POST",
              {"name": "Pan casero del barrio", "ean": "2001234567890",
               "supermarket": "vea", "price": 800}, tok)
ean2 = d.get("ean") if isinstance(d, dict) else None
chequear("creado con EAN real", st == 200 and ean2 == "2001234567890", str(d)[:150])

st, d = pedir("/api/manual_product", tok=tok)
chequear("ahora hay 2", len(d["productos"]) == 2, str(len(d.get("productos", []))))
# Se busca el de EAN real
p2 = [x for x in d["productos"] if x["ean"] == "2001234567890"]
chequear("el de EAN real esta marcado ean_propio=True",
         p2 and p2[0]["ean_propio"] is True, str(p2)[:150])

print("\n=== 5. Validaciones ===")
for nombre, cuerpo, esperado in [
    ("sin nombre", {"name": "", "supermarket": "coto", "price": 10}, 400),
    ("sin precio", {"name": "x", "supermarket": "coto"}, 400),
    ("precio 0", {"name": "x", "supermarket": "coto", "price": 0}, 400),
    ("precio negativo", {"name": "x", "supermarket": "coto", "price": -5}, 400),
    ("super trucho", {"name": "x", "supermarket": "naides", "price": 10}, 400),
    ("EAN con letras", {"name": "x", "supermarket": "coto", "price": 10,
                        "ean": "abc123"}, 400),
]:
    st, _ = pedir("/api/manual_product", "POST", cuerpo, tok)
    chequear(f"rechaza {nombre}", st == esperado, f"dio {st}")

print("\n=== 6. No deja pisar un EAN del scraper ===")
con = sqlite3.connect(DB)
real = con.execute("SELECT ean FROM store_prices WHERE link IS NOT NULL LIMIT 1").fetchone()[0]
con.close()
st, d = pedir("/api/manual_product", "POST",
              {"name": "Robado", "ean": real, "supermarket": "coto", "price": 1}, tok)
chequear("rechaza un EAN que ya trae el scraper", st == 409, f"dio {st}: {d}")
print("   ", (d.get("error") if isinstance(d, dict) else d)[:120])

print("\n=== 7. Editar ===")
st, d = pedir(f"/api/manual_product/{ean1}", "PUT",
              {"name": "Fideos Oscar David (500g)", "brand": "Oscar David",
               "supermarket": "coto", "price": 1750}, tok)
chequear("editado", st == 200, str(d)[:150])
st, d = pedir("/api/manual_product", tok=tok)
p1 = [x for x in d["productos"] if x["ean"] == ean1][0]
chequear("el precio nuevo quedo", p1["price"] == 1750, str(p1["price"]))
chequear("el nombre nuevo quedo", "500g" in p1["name"], p1["name"])

print("\n=== 8. Cambiar de super ===")
st, d = pedir(f"/api/manual_product/{ean1}", "PUT",
              {"name": "Fideos Oscar David (500g)", "supermarket": "jumbo",
               "price": 1800}, tok)
chequear("cambio de super", st == 200, str(d)[:150])
st, d = pedir("/api/manual_product", tok=tok)
p1 = [x for x in d["productos"] if x["ean"] == ean1][0]
chequear("ahora esta en jumbo", p1["supermarket"] == "jumbo", p1["supermarket"])
con = sqlite3.connect(DB)
q = con.execute("SELECT store_id, price FROM store_prices WHERE ean = ?",
                (ean1,)).fetchall()
con.close()
chequear("quedó UNA sola fila de precio (no dos)", len(q) == 1, str(q))

print("\n=== 9. Aislamiento: otro usuario no lo ve ni lo toca ===")
st, d = pedir("/api/manual_product", tok=tok2)
chequear("el otro usuario no ve nada", st == 200 and d["productos"] == [],
         str(d)[:150])
st, d = pedir(f"/api/manual_product/{ean1}", "PUT",
              {"name": "Secuestrado", "supermarket": "coto", "price": 1}, tok2)
chequear("el otro NO puede editarlo", st == 404, f"dio {st}")
st, d = pedir(f"/api/manual_product/{ean1}", "DELETE", None, tok2)
chequear("el otro NO puede borrarlo", st == 404, f"dio {st}")

print("\n=== 10. El producto aparece en el listado de la página ===")
st, d = pedir(f"/api/products?eans={ean1}", tok=tok)
if st == 200:
    filas = d.get("rows", [])
    chequear("sale en /api/products", len(filas) == 1, str(len(filas)))
    if filas:
        chequear("con su precio", filas[0].get("prices", {}).get("jumbo") is not None,
                 str(filas[0].get("prices"))[:150])
else:
    chequear("sale en /api/products", False, f"HTTP {st}")

print("\n=== 11. Borrar uno ===")
st, d = pedir(f"/api/manual_product/{ean1}", "DELETE", None, tok)
chequear("borrado", st == 200, str(d)[:150])
st, d = pedir("/api/manual_product", tok=tok)
chequear("queda 1", len(d["productos"]) == 1, str(len(d.get("productos", []))))
con = sqlite3.connect(DB)
chequear("borró su price_history",
         con.execute("SELECT COUNT(*) FROM price_history WHERE ean = ?",
                     (ean1,)).fetchone()[0] == 0)
chequear("borró su store_prices",
         con.execute("SELECT COUNT(*) FROM store_prices WHERE ean = ?",
                     (ean1,)).fetchone()[0] == 0)
con.close()

print("\n=== 12. Borrar todos (Configuración) ===")
st, d = pedir("/api/manual_product", "DELETE", None, tok)
chequear("borrado masivo", st == 200 and d.get("borrados") == 1, str(d)[:150])
st, d = pedir("/api/manual_product", tok=tok)
chequear("quedó vacío", d["productos"] == [], str(d)[:120])

print("\n=== 13. load.py no los borra (la marca manual_products los protege) ===")
st, d = pedir("/api/manual_product", "POST",
              {"name": "Protegido", "supermarket": "coto", "price": 999}, tok)
ean3 = d.get("ean")
con = sqlite3.connect(DB)
marca = con.execute("SELECT store_id, owner_id FROM manual_products WHERE ean = ?",
                    (ean3,)).fetchall()
con.close()
chequear("quedó la marca en manual_products", len(marca) == 1, str(marca))
chequear("con el super correcto", marca and marca[0][0] == "coto", str(marca))

limpiar()

print(f"\nRESULTADO: {OK} OK, {FAIL} fallas")
sys.exit(1 if FAIL else 0)
