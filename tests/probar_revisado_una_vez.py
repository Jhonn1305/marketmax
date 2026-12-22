"""Un escondido revisado no vuelve a salir HASTA que cambie de precio."""
import csv
import sqlite3
import sys
import tempfile
from pathlib import Path

BASE = Path(r"D:\Escritorio\Workstation\MARKETMAX")
sys.path.insert(0, str(BASE / "db"))
sys.path.insert(0, str(BASE / "utils"))
import esquema  # noqa: E402
import generar_invalidos as gi  # noqa: E402
import importar_ean_revisados as ier  # noqa: E402

fallas = 0


def check(n, c, d=""):
    global fallas
    if c:
        print(f"  OK    {n}")
    else:
        fallas += 1
        print(f"  FALLA {n}   {d}")


# Base de prueba con 2 productos en cuarentena y su precio
con = sqlite3.connect(":memory:")
esquema.crear(con)
con.execute("INSERT INTO products (ean, name, quarantine, quarantine_reason, "
            "updated_at) VALUES ('111','A',1,'Sin stock en ningún súper', "
            "'2026-12-14')")
con.execute("INSERT INTO products (ean, name, quarantine, quarantine_reason, "
            "updated_at) VALUES ('222','B',1,'Sin stock en ningún súper', "
            "'2026-12-14')")
con.execute("INSERT INTO store_prices (ean, store_id, price, available) "
            "VALUES ('111','vea',100,1)")
con.execute("INSERT INTO store_prices (ean, store_id, price, available) "
            "VALUES ('222','vea',200,1)")
con.commit()

print("=== antes de revisar: los dos salen ===")
g, o, total = gi.juntar(con)
check("salen los 2", total == 2, total)

print("\n=== marcar 'ok' (está bien escondido) e importar con su precio ===")
tmp = Path(tempfile.mkdtemp()) / "r.csv"
tmp.write_text("ean,veredicto,precio\n111,igual,100.0\n", encoding="utf-8")
ier.importar(con, tmp)
con.commit()

g, o, total = gi.juntar(con)
check("el 111 ya NO sale (mismo precio)", total == 1, total)
check("el 222 sigue saliendo", any(x[0] == "222" for x in g["sin-stock"]))

print("\n=== cambia el precio del 111 ===")
con.execute("UPDATE store_prices SET price=150 WHERE ean='111'")
con.commit()
g, o, total = gi.juntar(con)
check("el 111 VUELVE a salir (cambió el precio)", total == 2, total)

print("\n=== se revisa de nuevo con el precio nuevo: desaparece ===")
tmp2 = Path(tempfile.mkdtemp()) / "r2.csv"
tmp2.write_text("ean,veredicto,precio\n111,igual,150.0\n", encoding="utf-8")
ier.importar(con, tmp2)
con.commit()
g, o, total = gi.juntar(con)
check("el 111 no sale más", total == 1, total)

print(f"\nRESULTADO: {'TODO BIEN' if not fallas else str(fallas) + ' FALLAS'}")
sys.exit(1 if fallas else 0)
