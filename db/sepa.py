"""sepa.py — Descarga y extrae los precios de SEPA (Precios Claros) de Mendoza.

SEPA es la fuente oficial de precios a nivel sucursal. Se usa SOLO para
certificar lo que ya scrapeamos, no como fuente de catalogo:

  - Se baja el ZIP del dia (~320 MB) del portal de datos abiertos.
  - Se extraen unicamente las filas de VEA (Cencosud) y COTO de Mendoza.
  - Se comparan contra store_prices.
  - El archivo se borra: mañana se descarga el nuevo.

El dataset solo guarda 7 dias rodantes (un ZIP por dia de la semana que se
sobrescribe), asi que NO sirve como historico. Sirve como certificador.

Uso:
    python db/sepa.py --verificar        # verifica la porcion que toca hoy
    python db/sepa.py --verificar --todo # verifica todo (tarda mas)
    python db/sepa.py --descargar        # solo baja y extrae (deja el csv)
    python db/sepa.py --limpiar          # borra el archivo descargado
    python db/sepa.py --estado           # que se verifico y cuando
"""
import argparse
import csv
import io
import json
import os
import re
import sqlite3
import sys
import time
import unicodedata
import urllib.request
import zipfile
import zlib
from collections import defaultdict
from datetime import date, datetime, timezone
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

BASE_DIR = Path(__file__).resolve().parent.parent
DB_FILE = BASE_DIR / "db" / "marketmax.db"
# El archivo se borra despues de cada corrida: nunca se guarda en el repo.
TMP_ZIP = Path(os.environ.get("TEMP", "/tmp")) / "sepa_marketmax.zip"
TMP_CSV = Path(os.environ.get("TEMP", "/tmp")) / "sepa_marketmax.csv"

RECURSO = "https://datos.produccion.gob.ar/dataset/6f47ec76-d1ce-4e34-a7e1-621fe9b1d0b5"
# La provision da un ZIP distinto por dia de la semana. El contenido es el
# mismo feed; se pide el del dia en curso y si falla se cae al del lunes.
DIAS = ["lunes", "martes", "miercoles", "jueves", "viernes", "sabado", "domingo"]
URLS = {
    "lunes": "https://datos.produccion.gob.ar/dataset/6f47ec76-d1ce-4e34-a7e1-621fe9b1d0b5/resource/0a9069a9-06e8-4f98-874d-da5578693290/download/sepa_lunes.zip",
    "martes": "https://datos.produccion.gob.ar/dataset/6f47ec76-d1ce-4e34-a7e1-621fe9b1d0b5/resource/0a9069a9-06e8-4f98-874d-da5578693290/download/sepa_martes.zip",
}

# Cadenas que nos importan. El id_comercio sale de comercio.csv, no se
# hardcodea: cambiar de chunk es normal, los CUIT no.
CUITS = {"30590360763": "vea", "30548083156": "coto"}
PROVINCIA_MENDOZA = "AR-M"

# Tolerancia para considerar que el precio coincide. VEA redondea distinto que
# COTO y el scrap toma el precio de catalogo, no el de sucursal.
TOLERANCIA = 0.02


# ---------------------------------------------------------------- descarga

def descargar(destino=TMP_CSV, forzar=False):
    """Baja el ZIP de SEPA y deja un CSV solo con Mendoza de VEA y COTO."""
    if destino.exists() and not forzar:
        print(f"[SEPA] ya esta en {destino.name} ({destino.stat().st_size/1e6:.1f} MB)")
        return destino

    hoy = date.today().weekday()
    orden = [DIAS[hoy]] + [d for d in DIAS if d != DIAS[hoy]]
    ultimo_error = None
    for dia in orden:
        url = URLS.get(dia)
        if not url:
            continue
        t0 = time.time()
        print(f"[SEPA] bajando sepa_{dia}.zip ...")
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=900) as r:
                data = r.read()
        except Exception as e:
            ultimo_error = e
            print(f"[SEPA]   fallo: {e}")
            continue
        print(f"[SEPA]   {len(data)/1e6:.0f} MB en {time.time()-t0:.0f}s")

        filas = _extraer(data)
        if not filas:
            print("[SEPA]   no trajo filas utiles, probando otro dia")
            continue

        with open(destino, "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f, delimiter="\t")
            w.writerow(["store_id", "sucursal", "ean", "descripcion",
                        "precio_lista", "precio_ref", "promo1"])
            w.writerows(filas)
        print(f"[SEPA] {len(filas)} precios de Mendoza en {destino.name}")
        return destino

    raise RuntimeError(f"[SEPA] no se pudo descargar: {ultimo_error}")


def _extraer(data):
    """Recorre el ZIP y devuelve las filas de VEA/COTO de Mendoza.

    Optimizado: se filtra por id_comercio ANTES de parsear el CSV completo y
    solo se abren las sucursales de Mendoza.
    """
    filas = []
    exterior = zipfile.ZipFile(io.BytesIO(data))

    for nombre in exterior.namelist():
        if not nombre.endswith(".zip"):
            continue
        try:
            interno = zipfile.ZipFile(io.BytesIO(exterior.read(nombre)))
        except zipfile.BadZipFile:
            continue          # hay chunks vacios (0 bytes)
        if "comercio.csv" not in interno.namelist():
            continue

        # 1) que cadena es este chunk
        cab_com = interno.read("comercio.csv").decode("utf-8-sig", "replace").splitlines()
        if len(cab_com) < 2:
            continue
        campos = cab_com[1].split("|")
        if len(campos) < 4:
            continue
        cuit = campos[2].strip()
        store = CUITS.get(cuit)
        if not store:
            continue
        id_comercio = campos[0].strip()

        # 2) sus sucursales de Mendoza
        sucursales = set()
        try:
            txt = interno.read("sucursales.csv").decode("utf-8-sig", "replace")
        except KeyError:
            continue
        lineas = txt.splitlines()
        cab = lineas[0].split("|")
        try:
            ip = cab.index("sucursales_provincia")
            isuc = cab.index("id_sucursal")
        except ValueError:
            continue
        for l in lineas[1:]:
            c = l.split("|")
            if len(c) > ip and c[ip] == PROVINCIA_MENDOZA:
                sucursales.add(c[isuc])
        if not sucursales:
            continue

        # 3) productos de esas sucursales
        try:
            prod = interno.read("productos.csv").decode("utf-8-sig", "replace")
        except KeyError:
            continue
        lineas = prod.splitlines()
        pcab = lineas[0].split("|")
        try:
            i_suc = pcab.index("id_sucursal")
            i_prod = pcab.index("id_producto")
            i_des = pcab.index("productos_descripcion")
            i_lis = pcab.index("productos_precio_lista")
            i_ref = pcab.index("productos_precio_referencia")
            i_pro = pcab.index("productos_leyenda_promo1")
        except ValueError:
            continue

        # OJO: `productos_ean` es un FLAG (1 = tiene codigo, no el codigo).
        # El EAN real viene en `id_producto`, a 13 digitos con ceros a la
        # izquierda. Para COTO coincide con el EAN de siempre; para VEA es un
        # codigo interno de Cencosud ("0000000205870"), que NO cruza con el
        # EAN de vea.com.ar.
        for l in lineas[1:]:
            c = l.split("|")
            if len(c) <= i_pro:
                continue
            if c[i_suc] not in sucursales:
                continue
            ean = c[i_prod].strip().lstrip("0")
            if not ean or not ean.isdigit() or len(ean) < 8:
                continue
            try:
                lista = float(c[i_lis] or 0)
            except ValueError:
                continue
            if lista <= 0:
                continue
            filas.append([store, c[i_suc], ean, c[i_des].strip()[:120],
                          f"{lista:.2f}", c[i_ref].strip(), c[i_pro].strip()])

    return filas


# ---------------------------------------------------------------- base


SEPA_COLUMNS = (
    "ean", "store_id", "fecha", "estado", "precio_sepa",
    "precio_nuestro", "sepa_desc", "racha",
)


def _crear_tabla_sepa(con, nombre="sepa_checks"):
    con.execute(f"""
    CREATE TABLE IF NOT EXISTS {nombre} (
      ean            TEXT NOT NULL,
      store_id       TEXT NOT NULL,
      fecha          TEXT NOT NULL,
      estado         TEXT NOT NULL,
      precio_sepa    REAL,
      precio_nuestro REAL,
      sepa_desc      TEXT,
      racha          INTEGER DEFAULT 0,
      PRIMARY KEY (ean, store_id)
    )""")


def _migrar_sepa_checks(con, columnas):
    """Pasa la tabla vieja (date, PK por fecha) a la que usa este script."""
    con.execute("ALTER TABLE sepa_checks RENAME TO sepa_checks_anterior")
    _crear_tabla_sepa(con)
    fecha = "fecha" if "fecha" in columnas else "date"
    def expr(nombre, defecto):
        return nombre if nombre in columnas else defecto
    con.execute(f"""
        INSERT OR REPLACE INTO sepa_checks ({", ".join(SEPA_COLUMNS)})
        SELECT ean, store_id, {fecha}, {expr("estado", "'ok'")},
               {expr("precio_sepa", "NULL")}, {expr("precio_nuestro", "NULL")},
               {expr("sepa_desc", "NULL")}, {expr("racha", "0")}
        FROM sepa_checks_anterior
        ORDER BY {fecha} ASC
    """)
    con.execute("DROP TABLE sepa_checks_anterior")
    con.execute("CREATE INDEX IF NOT EXISTS idx_sepa_estado ON sepa_checks(estado)")


def abrir_db():
    con = sqlite3.connect(DB_FILE)
    con.row_factory = sqlite3.Row
    columnas = {r[1] for r in con.execute("PRAGMA table_info(sepa_checks)")}
    if not columnas:
        _crear_tabla_sepa(con)
        con.execute("CREATE INDEX IF NOT EXISTS idx_sepa_estado ON sepa_checks(estado)")
        con.commit()
    elif not set(SEPA_COLUMNS).issubset(columnas):
        try:
            _migrar_sepa_checks(con, columnas)
            con.commit()
        except Exception:
            con.rollback()
            raise
    return con


def porcion_hoy(eans, hoy=None):
    """El 1/7 de los productos que le toca a hoy.

    Se usa CRC32 del EAN y no el orden de la tabla: asi la particion es
    estable aunque se agreguen o borren productos, y un producto siempre cae
    el mismo dia de la semana.
    """
    hoy = hoy or date.today()
    objetivo = hoy.weekday()          # 0 = lunes ... 6 = domingo
    return [e for e in eans if zlib.crc32(e.encode()) % 7 == objetivo]


# ---------------------------------------------------------------- verificar


def _precio_lista(price, discount):
    """Devuelve el precio SIN descuento.

    `price` ya viene con la promo aplicada. Para comparar contra SEPA (que
    publica precio de gondola) hay que deshacer el descuento directo.
    Los descuentos condicionales (3x2, 70% 2da) no cambian el precio de una
    unidad, asi que no se tocan.
    """
    if not price:
        return price
    m = re.match(r"^\s*-?\s*(\d+(?:[.,]\d+)?)\s*%\s*(?:dto)?\s*$", str(discount or ""), re.I)
    if not m:
        return price
    pct = float(m.group(1).replace(",", ".")) / 100.0
    if pct <= 0 or pct >= 1:
        return price
    return round(price / (1 - pct), 2)

def normalizar(s):
    s = unicodedata.normalize("NFKD", (s or "").lower())
    return "".join(ch for ch in s if not unicodedata.combining(ch))


def verificar(con, todo=False, dias_umbral=3):
    """Compara los productos de la porcion contra SEPA.

    Solo se guardan los que NO coinciden: los iguales no aportan nada y son la
    mayoria. Un producto verificado igual la semana pasada queda marcado si
    hoy vuelve a estar bien (no hace falta reescribirlo).
    """
    csv_path = descargar()

    # Indice EAN -> (descripcion, {store: precio})
    sepa = defaultdict(lambda: {"desc": "", "precios": {}})
    with open(csv_path, encoding="utf-8") as f:
        r = csv.DictReader(f, delimiter="\t")
        for fila in r:
            e = fila["ean"]
            sepa[e]["precios"][fila["store_id"]] = float(fila["precio_lista"])
            if not sepa[e]["desc"]:
                sepa[e]["desc"] = fila["descripcion"]
    print(f"[SEPA] {len(sepa)} EAN distintos en el archivo")

    # Que comparamos: el PRECIO DE LISTA, no el precio con promo.
    # SEPA publica el precio de gondola. Nuestro `price` ya tiene el descuento
    # aplicado, asi que compararlo contra SEPA daba "difiere" en el 89% de los
    # casos por una razon esperada y no por un error de scraping.
    # El precio de lista se reconstruye: price_con_dto = precio_lista * (1 - pct).
    filas = con.execute("""
        SELECT sp.ean, sp.store_id, sp.price, sp.discount
        FROM store_prices sp
        JOIN products p ON p.ean = sp.ean
        WHERE sp.price IS NOT NULL
    """).fetchall()

    por_ean = defaultdict(dict)
    for ean, sid, price, discount in filas:
        por_ean[ean][sid] = _precio_lista(price, discount)

    objetivos = list(por_ean.keys()) if todo else porcion_hoy(list(por_ean.keys()))
    print(f"[SEPA] verificando {len(objetivos)} productos "
          f"({'todos' if todo else 'la porcion de hoy'})")

    hoy = date.today().isoformat()
    ok = difiere = no_esta = 0
    cambios = []

    for ean in objetivos:
        nuestros = por_ean[ean]
        info = sepa.get(ean)
        peor = None
        for sid, precio in nuestros.items():
            if not precio:
                continue
            if not info or sid not in info["precios"]:
                estado, otro = "no_esta", None
            else:
                otro = info["precios"][sid]
                rel = abs(precio - otro) / otro
                estado = "ok" if rel <= TOLERANCIA else "difiere"
            if estado == "ok":
                continue
            if peor is None or (estado == "difiere" and peor[0] != "difiere"):
                peor = (estado, sid, otro, info["desc"] if info else None)

        if peor is None:
            # Coincide: se guarda el estado `ok` (sin precios) para que la
            # pagina pueda marcarlo y para que la racha vuelva a cero.
            ok += 1
            con.execute("""
                INSERT INTO sepa_checks (ean, store_id, fecha, estado, precio_sepa,
                                         precio_nuestro, sepa_desc, racha)
                VALUES (?, ?, ?, 'ok', NULL, ?, NULL, 0)
                ON CONFLICT(ean, store_id) DO UPDATE SET
                  fecha=excluded.fecha, estado='ok', racha=0,
                  precio_sepa=NULL, sepa_desc=NULL
            """, (ean, next(iter(nuestros)), hoy, nuestros.get(next(iter(nuestros)))))
            continue

        estado, sid, otro, desc = peor
        if estado == "difiere":
            difiere += 1
        else:
            no_esta += 1

        # Racha: cuantos dias seguidos lleva sin coincidir
        # La racha solo cuenta si el ultimo chequeo fue en OTRO dia. Si se
        # corre dos veces el mismo dia (una prueba, una correccion) no debe
        # sumar: lo que interesa es "dias seguidos", no "corridas seguidas".
        prev = con.execute(
            "SELECT racha, fecha FROM sepa_checks WHERE ean=? AND store_id=?",
            (ean, sid)).fetchone()
        if not prev:
            racha = 1
        elif prev[1] == hoy:
            racha = prev[0] or 1
        else:
            racha = (prev[0] or 0) + 1
        if racha >= dias_umbral:
            cambios.append((ean, sid, racha, estado, nuestros.get(sid), otro))

        con.execute("""
            INSERT INTO sepa_checks (ean, store_id, fecha, estado, precio_sepa,
                                     precio_nuestro, sepa_desc, racha)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(ean, store_id) DO UPDATE SET
              fecha=excluded.fecha, estado=excluded.estado,
              precio_sepa=excluded.precio_sepa, precio_nuestro=excluded.precio_nuestro,
              sepa_desc=excluded.sepa_desc, racha=excluded.racha
        """, (ean, sid, hoy, estado, otro, nuestros.get(sid), desc, racha))

    con.commit()
    print(f"[SEPA] OK {ok} | difiere {difiere} | no esta {no_esta}")

    if cambios:
        print(f"\n[AVISO] {len(cambios)} productos llevan {dias_umbral}+ dias seguidos "
              f"sin coincidir con SEPA:")
        for ean, sid, racha, estado, nuestro, otro in cambios[:20]:
            print(f"  {ean} {sid:5} racha={racha}d {estado:8} "
                  f"nuestro={nuestro} sepa={otro}")

    con.execute("DELETE FROM sepa_checks WHERE fecha < date(?, '-30 days')", (hoy,))
    con.commit()
    return {"ok": ok, "difiere": difiere, "no_esta": no_esta,
            "avisos": len(cambios)}


def estado(con):
    hoy = date.today().isoformat()
    print("=== verificacion SEPA ===")
    total = con.execute("SELECT COUNT(*) FROM store_prices WHERE price IS NOT NULL").fetchone()[0]
    chequeados = con.execute("SELECT COUNT(DISTINCT ean) FROM sepa_checks").fetchone()[0]
    print(f"  productos con precio : {total}")
    print(f"  con un chequeo SEPA  : {chequeados} ({100*chequeados//max(total,1)}%)")
    print(f"  chequeados hoy       : {con.execute('SELECT COUNT(DISTINCT ean) FROM sepa_checks WHERE fecha=?', (hoy,)).fetchone()[0]}")
    print()
    for est, n in con.execute("SELECT estado, COUNT(*) FROM sepa_checks GROUP BY estado ORDER BY 2 DESC"):
        print(f"  {n:6}  {est}")
    print()
    rachas = con.execute("""SELECT ean, store_id, racha, estado FROM sepa_checks
                            WHERE racha >= 3 ORDER BY racha DESC LIMIT 10""").fetchall()
    if rachas:
        print("  con racha de 3+ dias:")
        for ean, sid, r, est in rachas:
            print(f"    {ean} {sid:5} {r} dias ({est})")


def limpiar():
    for p in (TMP_ZIP, TMP_CSV):
        if p.exists():
            mb = p.stat().st_size / 1e6
            p.unlink()
            print(f"[SEPA] borrado {p.name} ({mb:.0f} MB)")
        else:
            print(f"[SEPA] {p.name} no estaba")


def main():
    ap = argparse.ArgumentParser(description="Certificacion de precios contra SEPA")
    ap.add_argument("--verificar", action="store_true", help="verifica la porcion de hoy")
    ap.add_argument("--todo", action="store_true", help="verifica todo (no solo 1/7)")
    ap.add_argument("--descargar", action="store_true", help="solo descarga y extrae")
    ap.add_argument("--limpiar", action="store_true", help="borra el archivo descargado")
    ap.add_argument("--estado", action="store_true", help="muestra que se verifico")
    args = ap.parse_args()

    if args.limpiar:
        limpiar()
        return
    con = abrir_db()
    try:
        if args.estado:
            estado(con)
        elif args.descargar:
            descargar(forzar=True)
        elif args.verificar:
            verificar(con, todo=args.todo)
            limpiar()
        else:
            ap.print_help()
    finally:
        con.close()


if __name__ == "__main__":
    main()
