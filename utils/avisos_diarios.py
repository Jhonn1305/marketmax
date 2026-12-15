"""avisos_diarios.py — registra qué avisos de la campanita corresponden hoy.

POR QUE NO USA LA API
Antes esto hablaba con `http://127.0.0.1:3000` (el servidor Node). Eso funciona
en la PC, pero **en GitHub Actions no hay servidor**: el runner arranca, corre y
se va. Al migrar la actualización a Actions ese paso se caía.

Ahora en vez de pedir `/api/alertas/pendientes` se calcula lo mismo acá, con las
MISMAS reglas y la MISMA SQL que `app/server.js` (`calcularAlertas`). Si alguna
de las dos cambia, la otra tiene que cambiar también: hay una prueba que compara
las dos (tests/probar_avisos.py).

QUE REGISTRA
Para cada usuario con campanita puesta, los productos que:
  1. BAJARON   el mejor precio cayó >= umbral_pct% contra el precio anterior del
               MISMO super (no contra otro: eso es diferencia entre cadenas).
  2. OFERTA    el super tiene una promo activa.
Después aplica el FRENO: no repite un aviso del mismo producto antes de
`dias_freno` días. Sin freno, un producto con promo permanente manda un mensaje
por día y a la semana silencian el bot.

Uso:
    python utils\\avisos_diarios.py              # registra lo de hoy
    python utils\\avisos_diarios.py --simular    # muestra, no escribe
    python utils\\avisos_diarios.py --usuario juanserra
"""
import argparse
import os
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

BASE_DIR = Path(__file__).resolve().parent.parent
DB_FILE = Path(os.environ.get("MARKETMAX_DB")) if os.environ.get("MARKETMAX_DB") \
    else BASE_DIR / "db" / "marketmax.db"

# Mismos valores que app/server.js.
ALERTA_DIAS_FRENO = 7
ALERTA_UMBRAL_PCT = 5

# Tipos de descuento que se consideran "hay una promo". Espejo de tipoDescuento.
#   precio_fijo / descuento_directo / condicional (3x2, 2da al X%)
# El texto libre de `discount` se parsea igual que en el servidor.
import re

RE_PCT = re.compile(r"(\d+(?:[.,]\d+)?)\s*%")
RE_COND = re.compile(r"(\d+)\s*x\s*(\d+)|2da|segunda", re.I)
RE_FIJO = re.compile(r"precio\s*fijo", re.I)


def tipo_descuento(texto):
    """Qué clase de promo es, o None si no hay. Espejo de tipoDescuento() del server."""
    if not texto:
        return None
    t = str(texto).strip()
    if not t:
        return None
    if RE_FIJO.search(t):
        return "precio_fijo"
    if RE_COND.search(t):
        return "condicional"
    if RE_PCT.search(t):
        return "descuento_directo"
    # Hay texto pero no es un formato conocido: cuenta como promo igual.
    return "descuento_directo"


def foto_actual(con):
    return con.execute("SELECT MAX(date) d FROM price_history").fetchone()["d"]


def foto_anterior(con, hoy):
    return con.execute(
        "SELECT MAX(date) d FROM price_history WHERE date < ?", (hoy,)
    ).fetchone()["d"]


def hay_agua(con, hoy):
    return con.execute(
        "SELECT 1 FROM price_history WHERE date = ? LIMIT 1", (hoy,)).fetchone() \
        is not None


# La misma SQL que SQL_MEJOR del servidor: el menor precio entre los supers con
# stock, por producto.
SQL_MEJOR = """
  SELECT sp.ean, sp.store_id, sp.price, sp.discount
  FROM store_prices sp
  JOIN (SELECT ean, MIN(price) mn FROM store_prices
        WHERE available = 1 AND price > 0 GROUP BY ean) m
    ON m.ean = sp.ean AND m.mn = sp.price
  WHERE sp.available = 1 AND sp.price > 0
"""


def calcular(con, uid):
    """Devuelve la lista de avisos que cumplen la regla, ya sin el freno.

    Espejo exacto de calcularAlertas() del servidor.
    """
    vigentes = con.execute("""
        SELECT n.ean, n.umbral_pct, n.dias_freno, n.ultimo_aviso,
               p.name, p.brand
        FROM notificaciones n
        LEFT JOIN products p ON p.ean = n.ean
        WHERE n.user_id = ? AND n.activo = 1
        ORDER BY n.ean
    """, (uid,)).fetchall()
    if not vigentes:
        return []

    hoy = foto_actual(con)
    if not hoy:
        return []
    ayer = foto_anterior(con, hoy)
    agua = hay_agua(con, hoy)

    eans = [v["ean"] for v in vigentes]
    ph = ",".join("?" * len(eans))
    mejores = con.execute(f"{SQL_MEJOR} AND sp.ean IN ({ph})", eans).fetchall()
    # Si un producto tiene el mismo precio en dos supers, se queda el primero
    # (el servidor hace exactamente lo mismo con el Map).
    por_ean = {}
    for m in mejores:
        por_ean.setdefault(m["ean"], m)

    # Precio del MISMO super en la foto anterior.
    ant = {}
    if ayer:
        for f in con.execute(f"""
            SELECT ean, store_id, price FROM price_history
            WHERE date = ? AND ean IN ({ph}) AND available = 1 AND price > 0
        """, [ayer] + eans):
            ant[(f["ean"], f["store_id"])] = f["price"]

    filas = []
    for v in vigentes:
        m = por_ean.get(v["ean"])
        if not m:
            continue
        antes = ant.get((v["ean"], m["store_id"]))
        umbral = v["umbral_pct"] if v["umbral_pct"] is not None else ALERTA_UMBRAL_PCT

        pct = None
        if antes and antes > 0:
            pct = (1 - m["price"] / antes) * 100

        tipo = tipo_descuento(m["discount"])
        hay_baja = pct is not None and pct >= umbral
        hay_promo = tipo is not None
        if not hay_baja and not hay_promo:
            continue

        filas.append({
            "user_id": uid,
            "ean": v["ean"],
            "motivo": "baja" if hay_baja else "promo",
            "store_id": m["store_id"],
            "precio": m["price"],
            "precio_antes": antes,
            "pct": round(pct, 1) if pct is not None else None,
            "etiqueta": m["discount"],
            "tipo_promo": tipo,
            # Un día sin foto invalida la comparación: se dice, no se inventa 0.
            "comparacion_vieja": (not agua) or (antes is None),
            "nombre": v["name"],
            "marca": v["brand"],
            "dias_freno": v["dias_freno"],
            "ultimo_aviso": v["ultimo_aviso"],
        })
    return filas


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--simular", action="store_true", help="no escribe nada")
    ap.add_argument("--usuario", help="solo un usuario")
    args = ap.parse_args()

    if not DB_FILE.exists():
        print(f"[ERROR] No existe la base: {DB_FILE}")
        return 1
    con = sqlite3.connect(str(DB_FILE))
    con.row_factory = sqlite3.Row

    foto = foto_actual(con)
    if not foto:
        print("[ERROR] El historial de precios está vacío: no hay contra qué comparar.")
        con.close()
        return 1
    previa = foto_anterior(con, foto)
    print(f"foto del día: {foto}   (anterior: {previa or 'ninguna'})")

    sql = """SELECT DISTINCT u.id, u.username
             FROM users u JOIN notificaciones n ON n.user_id = u.id
             WHERE n.activo = 1"""
    params = []
    if args.usuario:
        sql += " AND u.username = ?"
        params.append(args.usuario)
    usuarios = con.execute(sql + " ORDER BY u.username", params).fetchall()

    if not usuarios:
        print("Nadie tiene la campanita puesta: no hay nada que registrar.")
        con.close()
        return 0

    if previa is None:
        print("[AVISO] no hay foto anterior: las bajas no se pueden medir.")

    ahora = datetime.now(timezone.utc)
    total = 0
    por_usuario = {}

    for u in usuarios:
        filas = calcular(con, u["id"])
        # FRENO: no repetir antes de dias_freno.
        avisados = []
        for it in filas:
            dias = it["dias_freno"] or ALERTA_DIAS_FRENO
            ultimo = it["ultimo_aviso"]
            if ultimo:
                try:
                    desde = (ahora - datetime.fromisoformat(
                        str(ultimo).replace("Z", "+00:00"))).days
                except ValueError:
                    desde = dias + 1
                if desde < dias:
                    continue
            avisados.append(it)

        print(f"\n{u['username']}: {len(filas)} cumplen la regla, "
              f"{len(avisados)} pasan el freno.")
        for it in avisados:
            marca = " (comparación dudosa)" if it["comparacion_vieja"] else ""
            pct = f"{it['pct']:+.1f}%" if it["pct"] is not None else "   -  "
            print(f"   {it['motivo']:<6} {pct:>7}  ${it['precio']:>10,.0f} "
                  f"{str(it['nombre'] or it['ean'])[:44]:44} "
                  f"{it['store_id']}{marca}")

        por_usuario[u["username"]] = avisados
        total += len(avisados)

        if args.simular:
            continue
        ts = datetime.now(timezone.utc).isoformat()
        for it in avisados:
            # `alertas_pendientes` es la ficha de cada aviso (motivo, %,
            # precio anterior, etiqueta) que despues lee `enviar_telegram.py`
            # para armar el mensaje. Antes la llenaba el servidor al consultar
            # `/api/alertas/pendientes`; en Actions ese servidor NO existe y la
            # tabla quedaba vacia: el mensaje salia sin nombre ni motivo
            # (seccion 71). El servidor borra y rehace las filas del usuario
            # (`DELETE ... WHERE user_id = ?`), asi que aca se hace igual.
            con.execute("DELETE FROM alertas_pendientes WHERE user_id = ?", (u["id"],))
            con.execute("""
                INSERT OR REPLACE INTO alertas_pendientes
                  (user_id, ean, motivo, store_id, precio, precio_antes, pct,
                   etiqueta, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (u["id"], it["ean"], it["motivo"], it["store_id"], it["precio"],
                  it["precio_antes"], it["pct"], it["etiqueta"], ts))
            con.execute("""
                INSERT OR IGNORE INTO alertas_enviadas
                  (user_id, ean, store_id, precio, agua_en)
                VALUES (?, ?, ?, ?, ?)
            """, (u["id"], it["ean"], it["store_id"], it["precio"], foto))
            if not it["comparacion_vieja"]:
                # El freno SOLO se mueve cuando la comparación fue limpia.
                # Si no, una foto rota silenciaría el producto una semana.
                con.execute("UPDATE notificaciones SET ultimo_aviso = ? "
                            "WHERE user_id = ? AND ean = ? AND activo = 1",
                            (ts, u["id"], it["ean"]))
        con.commit()

    if args.simular:
        print(f"\nSIMULACIÓN: {total} aviso(s) sin registrar nada.")
    else:
        print(f"\n{total} aviso(s) registrados en alertas_enviadas para {foto}.")
    con.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
