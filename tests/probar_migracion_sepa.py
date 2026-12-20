"""Prueba la migración de la tabla sepa_checks vieja sin tocar la base real."""
import sqlite3
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "db"))
import sepa  # noqa: E402


def main():
    original = sepa.DB_FILE
    try:
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "sepa.db"
            con = sqlite3.connect(db)
            con.executescript("""
                CREATE TABLE sepa_checks (
                    ean TEXT NOT NULL, store_id TEXT NOT NULL, date TEXT NOT NULL,
                    estado TEXT, PRIMARY KEY (ean, store_id, date)
                );
                INSERT INTO sepa_checks VALUES ('7790001', 'vea', '2026-12-18', 'difiere');
                INSERT INTO sepa_checks VALUES ('7790001', 'vea', '2026-12-19', 'ok');
                INSERT INTO sepa_checks VALUES ('7790002', 'coto', '2026-12-19', 'ok');
            """)
            con.commit()
            con.close()
            sepa.DB_FILE = db
            con = sepa.abrir_db()
            cols = {r[1] for r in con.execute("PRAGMA table_info(sepa_checks)")}
            assert {"fecha", "racha", "precio_sepa", "precio_nuestro", "sepa_desc"} <= cols, cols
            assert "date" not in cols
            fila = con.execute(
                "SELECT fecha, estado, racha FROM sepa_checks WHERE ean='7790001'"
            ).fetchone()
            assert tuple(fila) == ("2026-12-19", "ok", 0), tuple(fila)
            assert con.execute("SELECT COUNT(*) FROM sepa_checks").fetchone()[0] == 2
            con.execute("UPDATE sepa_checks SET racha=2 WHERE ean='7790001'")
            con.commit()
            con.close()
            con = sepa.abrir_db()
            assert con.execute(
                "SELECT racha FROM sepa_checks WHERE ean='7790001'"
            ).fetchone()[0] == 2
            con.close()
    finally:
        sepa.DB_FILE = original
    print("PRUEBA_MIGRACION_SEPA_OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
