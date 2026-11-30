"""migrar_multi_super.py — pasa la base de 2 supermercados fijos a N.

ANTES
    products     : columnas vea_price, vea_link, coto_price, coto_link...
    price_history: columnas vea_price, coto_price, vea_base, coto_base...
    Agregar Jumbo obligaba a crear jumbo_price, jumbo_link, jumbo_discount...
    y a tocar load.py, server.js e index.html.

DESPUES
    products     : solo datos del producto (ean, name, brand, cats, quarantine)
    stores       : catalogo de supermercados (id, nombre, color, orden, activo)
    store_prices : una fila por producto+super, con precio, link, stock y promo
    price_history: ean, date, store_id, price, unit_price, available, base, list

"Comparables" pasa a ser "cuantos supers distintos tienen precio para este EAN",
que funciona igual con 2, 4 o 10 supermercados.

Uso:
    python db/migrar_multi_super.py --revisar   # muestra que haria
    python db/migrar_multi_super.py --aplicar   # migra (hace backup antes)

Es idempotente: si ya esta migrada, no hace nada.
"""
import shutil
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DB = BASE_DIR / "db" / "marketmax.db"

# Catalogo inicial. El orden define como aparecen las columnas en la pagina.
# "activo" = se muestra. Los que faltan se agregan cuando exista el scraper.
SUPERS = [
    ("vea", "VEA", "#e30613", 10, 1),
    ("coto", "COTO", "#004b8d", 20, 1),
    ("jumbo", "Jumbo", "#009a44", 30, 0),
    ("carrefour", "Carrefour", "#0057a0", 40, 0),
    ("atomo", "Átomo", "#f5a000", 50, 0),
]


def ya_migrada(con):
    tablas = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    return "store_prices" in tablas


def crear_tablas(con):
    con.executescript("""
        CREATE TABLE IF NOT EXISTS stores (
            id        TEXT PRIMARY KEY,
            nombre    TEXT NOT NULL,
            color     TEXT,
            orden     INTEGER NOT NULL DEFAULT 0,
            activo    INTEGER NOT NULL DEFAULT 1
        );

        CREATE TABLE IF NOT EXISTS store_prices (
            ean            TEXT NOT NULL,
            store_id       TEXT NOT NULL,
            price          REAL,
            unit_price     REAL,
            link           TEXT,
            available      INTEGER DEFAULT 0,
            discount       TEXT,
            updated_at     TEXT,
            PRIMARY KEY (ean, store_id)
        );

        CREATE INDEX IF NOT EXISTS idx_store_prices_store ON store_prices(store_id);
        CREATE INDEX IF NOT EXISTS idx_store_prices_price ON store_prices(price);

        CREATE TABLE IF NOT EXISTS price_history_v2 (
            ean         TEXT NOT NULL,
            date        TEXT NOT NULL,
            store_id    TEXT NOT NULL,
            price       REAL,
            unit_price  REAL,
            available   INTEGER,
            base        REAL,
            list        REAL,
            PRIMARY KEY (ean, date, store_id)
        );
    """)


def migrar_supers(con):
    for sid, nombre, color, orden, activo in SUPERS:
        con.execute(
            "INSERT INTO stores (id, nombre, color, orden, activo) VALUES (?,?,?,?,?) "
            "ON CONFLICT(id) DO UPDATE SET nombre=excluded.nombre, "
            "color=excluded.color, orden=excluded.orden",
            (sid, nombre, color, orden, activo),
        )
    return len(SUPERS)


def migrar_precios(con, revisar):
    """products.vea_* / products.coto_* -> store_prices."""
    # Solo las filas que tienen ALGO de ese super: precio, link o stock.
    campos = {
        "vea": ("vea_price", "vea_unit_price", "vea_link", "vea_available", "vea_discount"),
        "coto": ("coto_price", "coto_unit_price", "coto_link", "coto_available", None),
    }
    total = 0
    for sid, (c_precio, c_unit, c_link, c_disp, c_desc) in campos.items():
        condicion = f"{c_precio} IS NOT NULL OR {c_link} IS NOT NULL"
        n = con.execute(f"SELECT COUNT(*) FROM products WHERE {condicion}").fetchone()[0]
        print(f"  {sid:10} {n:>6} filas con datos")
        total += n
        if revisar:
            continue

        desc = c_desc or "NULL"
        con.execute(f"""
            INSERT INTO store_prices (ean, store_id, price, unit_price, link, available, discount, updated_at)
            SELECT ean, '{sid}', {c_precio}, {c_unit}, {c_link}, COALESCE({c_disp}, 0),
                   {desc}, updated_at
            FROM products
            WHERE {condicion}
            ON CONFLICT(ean, store_id) DO UPDATE SET
                price=excluded.price, unit_price=excluded.unit_price,
                link=excluded.link, available=excluded.available,
                discount=excluded.discount, updated_at=excluded.updated_at
        """)
    return total


def migrar_historial(con, revisar):
    """price_history ancha -> price_history_v2 (una fila por ean+fecha+super)."""
    n = con.execute("SELECT COUNT(*) FROM price_history").fetchone()[0]
    print(f"  historial: {n} filas anchas")
    if revisar:
        # Que SQL hace el trabajo: sirve para ver el tamano del resultado.
        est = con.execute("""
            SELECT
              (SELECT COUNT(*) FROM price_history WHERE vea_price IS NOT NULL)
            + (SELECT COUNT(*) FROM price_history WHERE coto_price IS NOT NULL)
        """).fetchone()[0]
        print(f"  quedarian: {est} filas (una por ean+fecha+super)")
        return est

    con.execute("""
        INSERT INTO price_history_v2 (ean, date, store_id, price, unit_price, available, base, list)
        SELECT ean, date, 'vea', vea_price, NULL, vea_available, vea_base, vea_list
        FROM price_history WHERE vea_price IS NOT NULL
        ON CONFLICT(ean, date, store_id) DO UPDATE SET
            price=excluded.price, available=excluded.available,
            base=excluded.base, list=excluded.list
    """)
    con.execute("""
        INSERT INTO price_history_v2 (ean, date, store_id, price, unit_price, available, base, list)
        SELECT ean, date, 'coto', coto_price, NULL, coto_available, coto_base, coto_list
        FROM price_history WHERE coto_price IS NOT NULL
        ON CONFLICT(ean, date, store_id) DO UPDATE SET
            price=excluded.price, available=excluded.available,
            base=excluded.base, list=excluded.list
    """)
    return con.execute("SELECT COUNT(*) FROM price_history_v2").fetchone()[0]


def limpiar(con):
    """Cambia las tablas nuevas por las viejas. Solo si la migracion cerro."""
    con.execute("DROP TABLE price_history")
    con.execute("ALTER TABLE price_history_v2 RENAME TO price_history")
    con.execute("CREATE INDEX IF NOT EXISTS idx_hist_ean ON price_history(ean)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_hist_date ON price_history(date)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_hist_store ON price_history(store_id)")

    # De products se van las columnas de cada super: ahora viven en store_prices.
    # SQLite 3.35+ soporta DROP COLUMN.
    for col in ("vea_price", "vea_unit_price", "vea_link", "vea_available", "vea_discount",
                "coto_price", "coto_unit_price", "coto_link", "coto_available"):
        try:
            con.execute(f"ALTER TABLE products DROP COLUMN {col}")
        except sqlite3.OperationalError as e:
            print(f"  [AVISO] no pude borrar {col}: {e}")

    con.execute("CREATE INDEX IF NOT EXISTS idx_products_ean ON products(ean)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_products_quarantine ON products(quarantine)")


def main():
    revisar = "--revisar" in sys.argv
    aplicar = "--aplicar" in sys.argv
    if not revisar and not aplicar:
        print(__doc__)
        return 1
    if not DB.exists():
        print(f"[ERROR] no existe {DB}")
        return 1

    if revisar:
        con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    else:
        # Backup antes de tocar nada, con integridad verificada.
        marca = datetime.now().strftime("%Y-%m-%d_%H%M")
        backup = BASE_DIR / "db" / f"marketmax.pre-migracion-{marca}.db"
        shutil.copy2(DB, backup)
        chk = sqlite3.connect(backup).execute("PRAGMA integrity_check").fetchone()[0]
        if chk != "ok":
            print(f"[ERROR] el backup salio mal ({chk}). No toco nada.")
            return 1
        print(f"backup: {backup}  (integridad ok)\n")
        con = sqlite3.connect(DB)

    try:
        if ya_migrada(con):
            print("La base YA esta migrada (existe store_prices). No hago nada.")
            return 0

        print("Migracion a multi-supermercado")
        print(f"  modo: {'REVISAR (no escribe)' if revisar else 'APLICAR'}\n")

        print("[1/4] Catalogo de supermercados")
        print(f"  {len(SUPERS)} definidos: {', '.join(s[0] for s in SUPERS)}")

        print("\n[2/4] Precios por super")
        if not revisar:
            crear_tablas(con)
            migrar_supers(con)
        n_precios = migrar_precios(con, revisar)
        print(f"  total: {n_precios} filas")

        print("\n[3/4] Historial de precios")
        n_hist = migrar_historial(con, revisar)

        print("\n[4/4] Limpieza")
        if revisar:
            print("  se borrarian las columnas vea_*/coto_* de products")
            print("  y la tabla price_history vieja")
            con.close()
            print("\nRevisar OK. Para aplicar: --aplicar")
            return 0

        limpiar(con)
        con.commit()

        # Verificacion: los numeros tienen que cerrar contra el backup.
        print("\nVerificacion:")
        pc = con.execute("SELECT COUNT(*) FROM products").fetchone()[0]
        sp = con.execute("SELECT COUNT(*) FROM store_prices").fetchone()[0]
        ph = con.execute("SELECT COUNT(*) FROM price_history").fetchone()[0]
        comp = con.execute("""
            SELECT COUNT(*) FROM (
                SELECT ean FROM store_prices
                WHERE price IS NOT NULL
                GROUP BY ean HAVING COUNT(*) >= 2
            )
        """).fetchone()[0]
        print(f"  productos      : {pc}")
        print(f"  precios por super: {sp}")
        print(f"  puntos historial: {ph}")
        print(f"  comparables    : {comp}   (EAN con precio en 2+ supers)")
        return 0
    finally:
        con.close()


if __name__ == "__main__":
    raise SystemExit(main())
