"""Prueba el motor de alertas (Nivel 1) contra el servidor real.

Crea un usuario de prueba, le mete productos en la campanita y compara el
"que avisaria" del servidor contra un calculo INDEPENDIENTE hecho en Python
leyendo la base directo. Si los dos no coinciden, hay un bug.

Al final borra el usuario de prueba y sus datos.
"""
import json
import sqlite3
import time
import urllib.request

BASE = "http://127.0.0.1:3000"
DB = r"D:\Escritorio\MARKETMAX\db\marketmax.db"
USUARIO = f"prueba_alertas_{int(time.time())}"


def api(metodo, ruta, cuerpo=None, token=None):
    datos = json.dumps(cuerpo).encode() if cuerpo is not None else None
    req = urllib.request.Request(BASE + ruta, data=datos, method=metodo)
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", "Bearer " + token)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


# ---------- calculo independiente, en Python, leyendo la base directo ----------
def esperado(eans):
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    hoy = con.execute("SELECT MAX(date) FROM price_history").fetchone()[0]
    ayer = con.execute(
        "SELECT MAX(date) FROM price_history WHERE date < ?", (hoy,)
    ).fetchone()[0]

    mejores = {}
    for r in con.execute(
        """SELECT sp.ean, sp.store_id, sp.price, sp.discount
           FROM store_prices sp
           JOIN (SELECT ean, MIN(price) mn FROM store_prices
                 WHERE available=1 AND price>0 GROUP BY ean) m
             ON m.ean=sp.ean AND m.mn=sp.price
           WHERE sp.available=1 AND sp.price>0"""
    ):
        if r["ean"] in eans and r["ean"] not in mejores:
            mejores[r["ean"]] = r

    antes = {}
    if ayer:
        ph = ",".join("?" * len(eans))
        for r in con.execute(
            f"""SELECT ean, store_id, price FROM price_history
                WHERE date=? AND ean IN ({ph}) AND available=1 AND price>0""",
            [ayer, *eans],
        ):
            antes[(r["ean"], r["store_id"])] = r["price"]

    salida = {}
    for ean in eans:
        m = mejores.get(ean)
        if not m:
            continue
        p = antes.get((ean, m["store_id"]))
        pct = (1 - m["price"] / p) * 100 if p else None
        dto = m["discount"]
        hay_promo = bool(dto)
        hay_baja = pct is not None and pct >= 5
        if hay_baja or hay_promo:
            salida[ean] = {
                "store": m["store_id"],
                "precio": m["price"],
                "pct": round(pct, 1) if pct is not None else None,
                "motivo": "baja" if hay_baja else "promo",
            }
    con.close()
    return salida, hoy, ayer


# ---------------------------------------------------------------- la prueba
tok = api("POST", "/api/register", {"username": USUARIO, "password": "prueba12345"})
token = tok["token"]
print("usuario de prueba:", USUARIO)

# Muestra: 400 productos con historial de ayer, para tener variedad de casos.
con = sqlite3.connect(DB)
eans = [r[0] for r in con.execute(
    """SELECT sp.ean FROM store_prices sp
       WHERE sp.available=1 AND sp.price>0 AND sp.store_id IN ('coto','vea')
       ORDER BY sp.price DESC LIMIT 400"""
)]
con.close()

for ean in eans:
    api("POST", "/api/alertas", {"ean": ean}, token)
print("productos en la campanita:", len(eans))

t0 = time.perf_counter()
pend = api("GET", "/api/alertas/pendientes?forzar=1", token=token)
ms = (time.perf_counter() - t0) * 1000
print(f"el server tardo {ms:.0f} ms")
print("dia:", pend["dia"], "| avisaria:", pend["total"])

esp, hoy, ayer = esperado(set(eans))
print("calculo independiente dice:", len(esp))

# Comparo EAN por EAN.
delServer = {i["ean"]: i for i in pend["items"]}
faltan = set(esp) - set(delServer)
sobran = set(delServer) - set(esp)
distintos = []
for ean in set(esp) & set(delServer):
    a, b = esp[ean], delServer[ean]
    if a["store"] != b["store_id"] or abs((a["pct"] or 0) - (b["pct"] or 0)) > 0.15 \
       or a["motivo"] != b["motivo"]:
        distintos.append((ean, a, b))

print("\n=== COMPARACION ===")
print("solo en mi calculo:", len(faltan))
print("solo en el server :", len(sobran))
print("valores distintos :", len(distintos))
for ean, a, b in distintos[:5]:
    print("  ", ean, "python:", a, "| server:", b)

print("\n=== muestra de lo que avisaria ===")
for it in pend["items"][:8]:
    print(f"  {it['nombre'][:42]:42} {it['store_id']:9} "
          f"${it['precio']:>9,.0f} pct={it['pct']} motivo={it['motivo']} "
          f"etq={it['etiqueta']} comparacion_vieja={it['comparacion_vieja']}")

# Limpieza.
con = sqlite3.connect(DB)
uid = con.execute("SELECT id FROM users WHERE username=?", (USUARIO,)).fetchone()[0]
for t in ("notificaciones", "alertas_pendientes", "alertas_enviadas", "sessions"):
    con.execute(f"DELETE FROM {t} WHERE user_id=?", (uid,))
con.execute("DELETE FROM users WHERE id=?", (uid,))
con.commit()
con.close()
print("\nusuario de prueba borrado")

ok = not faltan and not sobran and not distintos
print("\nRESULTADO:", "OK - coinciden" if ok else "NO COINCIDEN")
