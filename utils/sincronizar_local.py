r"""sincronizar_local.py - baja los datos del dia y actualiza la base de la PC.

POR QUE EXISTE (seccion 77)
  Desde el 10/12 la actualizacion diaria la corre GitHub Actions. La base de
  la PC (`db/marketmax.db`) quedo en la fecha de la ultima corrida local
  (el 14/12). Las herramientas de la PC (servidor, monitor, visor) leen ESA
  base, asi que quedaban dias atrasadas.
  Este script baja el ultimo paquete publicado en Releases (el mismo que usa
  el .exe de mama) y lo mete en la base local. NO toca las tablas de los
  usuarios (users, watchlist, notificaciones, carrito, etc.): solo el
  catalogo, los precios, el historial y los supers.

QUE REEMPLAZA
  - products       (todo: nombre, marca, cats, quarantine)
  - store_prices   (todo: precio, unit, link, available, discount)
  - price_history  (se agrega por fecha; no borra fechas anteriores)
  - stores         (los 5 supers: nombre, color, orden; INSERT OR REPLACE)
  - sello_antes.json (la marca de la ultima corrida; lo usan informe/roturas)

USO
    python utils\sincronizar_local.py            # baja e importa
    python utils\sincronizar_local.py --ver      # dice si hay algo nuevo, no toca
    python utils\sincronizar_local.py --archivo ruta.zip   # zip ya bajado
    python utils\sincronizar_local.py --ultimo   # usa el cache local si existe

SALE CON 0 si la base ya estaba al dia o se actualizo; 1 si fallo.
"""
import argparse
import io
import json
import sqlite3
import sys
import urllib.error
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
DB = Path(__import__("os").environ.get("MARKETMAX_DB")) if __import__("os").environ.get("MARKETMAX_DB") \
    else BASE / "db" / "marketmax.db"
REPO = "Jhonn1305/marketmax"
CACHE = BASE / "logs" / "ultimo_paquete.zip"


def fecha_base():
    """Max date de price_history en la base local, o None."""
    if not DB.exists():
        return None
    try:
        con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
        f = con.execute("SELECT MAX(date) FROM price_history").fetchone()[0]
        con.close()
        return f
    except sqlite3.Error:
        return None


def ultimo_release():
    """(tag, url) del ultimo Release de datos, o (None, None)."""
    req = urllib.request.Request(
        f"https://api.github.com/repos/{REPO}/releases/latest",
        headers={"User-Agent": "MarketMax-sync"})
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            rel = json.load(r)
    except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError):
        return None, None
    tag = rel.get("tag_name", "")
    if not tag.startswith("datos-"):
        return None, None
    for a in rel.get("assets", []):
        if a.get("name") == "marketmax-paquete.zip":
            return tag, a.get("browser_download_url")
    return None, None


def bajar(url):
    req = urllib.request.Request(url, headers={"User-Agent": "MarketMax-sync"})
    with urllib.request.urlopen(req, timeout=180) as r:
        return r.read()


def leer_datos(contenido):
    """Devuelve (datos, version) del zip del paquete."""
    with zipfile.ZipFile(io.BytesIO(contenido)) as z:
        datos = json.loads(z.read("datos.json"))
        version = json.loads(z.read("version.json"))
    return datos, version


def aplicar(datos):
    """Mete los datos del dia en la base. Devuelve un resumen."""
    con = sqlite3.connect(str(DB))
    con.row_factory = sqlite3.Row
    ahora = datetime.now(timezone.utc).isoformat(timespec="seconds")
    fecha = datos.get("fecha_datos") or datetime.now().strftime("%Y-%m-%d")
    n_prod = n_prec = n_hist = 0

    # --- supers (stores) ---
    for s in datos.get("supers") or []:
        con.execute("INSERT INTO stores (id, nombre, color, orden, activo) "
                    "VALUES (?, ?, ?, ?, 1) "
                    "ON CONFLICT(id) DO UPDATE SET nombre=excluded.nombre, "
                    "color=excluded.color, orden=excluded.orden",
                    (s["id"], s.get("nombre") or s["id"], s.get("color"),
                     s.get("orden") or 0))

    # --- products ---
    con.execute("CREATE TEMP TABLE IF NOT EXISTS syn_prod (ean TEXT PRIMARY KEY)")
    con.execute("DELETE FROM syn_prod")
    filas = []
    for p in datos.get("productos") or []:
        filas.append((p["ean"], p.get("name") or "", p.get("brand") or "",
                      p.get("cats") or "[]", ahora,
                      int(p.get("quarantine") or 0),
                      p.get("quarantine_reason")))
    con.executemany("INSERT OR IGNORE INTO syn_prod (ean) VALUES (?)",
                    [(f[0],) for f in filas])
    con.executemany("""
        INSERT INTO products (ean, name, brand, cats, updated_at, quarantine, quarantine_reason)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(ean) DO UPDATE SET name=excluded.name, brand=excluded.brand,
          cats=excluded.cats, updated_at=excluded.updated_at,
          quarantine=excluded.quarantine, quarantine_reason=excluded.quarantine_reason
    """, filas)
    n_prod = len(filas)

    # --- store_prices (por (ean, store_id)) ---
    precios = []
    for ean, por_super in (datos.get("precios") or {}).items():
        for sid, v in (por_super or {}).items():
            precios.append((ean, sid, v.get("price"), v.get("unit_price"),
                            v.get("link"), 1 if v.get("available") else 0,
                            v.get("discount"), ahora))
    con.execute("CREATE TEMP TABLE IF NOT EXISTS syn_sp (ean TEXT, store_id TEXT)")
    con.execute("DELETE FROM syn_sp")
    con.executemany("DELETE FROM store_prices WHERE ean = ? AND store_id = ?", [])
    con.executemany("""
        INSERT INTO store_prices (ean, store_id, price, unit_price, link,
                                  available, discount, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(ean, store_id) DO UPDATE SET price=excluded.price,
          unit_price=excluded.unit_price, link=excluded.link,
          available=excluded.available, discount=excluded.discount,
          updated_at=excluded.updated_at
    """, precios)
    n_prec = len(precios)

    # --- price_history (historial del paquete + la foto del dia) ---
    hist = []
    for ean, por_fecha in (datos.get("historial") or {}).items():
        for f, por_super in (por_fecha or {}).items():
            for sid, v in (por_super or {}).items():
                precio = v.get("price") if isinstance(v, dict) else v
                if precio is None:
                    continue
                hist.append((ean, f, sid, precio))
    # precio de hoy: del bloque precios
    for ean, por_super in (datos.get("precios") or {}).items():
        for sid, v in (por_super or {}).items():
            if v and v.get("price"):
                hist.append((ean, fecha, sid, v.get("price")))
    con.executemany("""
        INSERT OR IGNORE INTO price_history (ean, date, store_id, price, available)
        VALUES (?, ?, ?, ?, 1)
    """, hist)
    n_hist = len(hist)

    con.commit()
    con.close()

    # --- sello_antes.json: marca de la ultima corrida ---
    try:
        (BASE / "db" / "sello_antes.json").write_text(json.dumps({
            "fecha": fecha,
            "actualizado": ahora,
            "productos": n_prod,
        }, ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass
    return {"fecha": fecha, "productos": n_prod, "precios": n_prec,
            "historial": n_hist}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ver", action="store_true", help="solo dice si hay algo nuevo")
    ap.add_argument("--archivo", help="zip ya descargado a mano")
    ap.add_argument("--ultimo", action="store_true",
                    help="usa el cache local si existe (sin bajar)")
    a = ap.parse_args()

    local = fecha_base()
    print(f"base local: {local or '(no existe)'}")

    contenido = None
    tag = None
    if a.archivo:
        contenido = Path(a.archivo).read_bytes()
        tag = "(archivo)"
    elif a.ultimo and CACHE.exists():
        contenido = CACHE.read_bytes()
        tag = "(cache)"
    else:
        tag, url = ultimo_release()
        if not url:
            print("[SALTEADO] no pude consultar el Release (sin internet o sin paquete).")
            return 0
        print(f"ultimo Release: {tag}")
        if local and tag == f"datos-{local}":
            print("la base local ya esta al dia.")
            return 0
        if a.ver:
            print("hay datos mas nuevos en el Release.")
            return 0
        try:
            contenido = bajar(url)
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            print(f"[ERROR] no pude bajar el paquete: {e}")
            return 1
        try:
            CACHE.parent.mkdir(exist_ok=True)
            CACHE.write_bytes(contenido)
        except OSError:
            pass

    try:
        datos, version = leer_datos(contenido)
    except (zipfile.BadZipFile, KeyError, ValueError) as e:
        print(f"[ERROR] el paquete no se puede leer: {e}")
        return 1

    fecha = datos.get("fecha_datos")
    if a.ver:
        print(f"datos del paquete: {fecha} | base local: {local}")
        return 0
    if local and fecha and fecha <= local:
        print(f"la base local ({local}) ya tiene esa fecha ({fecha}).")
        return 0

    print(f"bajando datos del {fecha} a la base local ...")
    res = aplicar(datos)
    print(f"[OK] base actualizada: {res['productos']:,} productos, "
          f"{res['precios']:,} precios, {res['historial']:,} puntos de historial "
          f"(fecha {res['fecha']})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
