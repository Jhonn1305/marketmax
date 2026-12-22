"""Crea las tablas del sistema de notificaciones (Nivel 1).

Tablas:
  notificaciones       que producto de que usuario quiere avisos (campanita)
  alertas_pendientes   "cache" de lo que HOY cumple la regla. Se recalcula
                       entero cuando la base cambia (sello), no por request.

Regla de disparo (una sola, sin inventario):
  - el producto esta en la campanita del usuario,
  - el mejor precio disponible (menor entre los supers disponibles) es al
    menos UMBRAL_PCT mas barato que el precio ANTERIOR del mismo super,
  - y/o tiene una promo activa (descuento directo o condicional).

Idempotente: se puede correr las veces que sea.
"""
import sqlite3
import sys

DB = r"D:\Escritorio\Workstation\MARKETMAX\db\marketmax.db"

SQL = """
CREATE TABLE IF NOT EXISTS notificaciones (
  user_id      INTEGER NOT NULL,
  ean          TEXT NOT NULL,
  activo       INTEGER NOT NULL DEFAULT 1,
  umbral_pct   REAL NOT NULL DEFAULT 5,
  dias_freno   INTEGER NOT NULL DEFAULT 7,
  ultimo_aviso TEXT,
  creado_en    TEXT NOT NULL,
  PRIMARY KEY (user_id, ean)
);

CREATE INDEX IF NOT EXISTS idx_notif_user_activo
  ON notificaciones(user_id, activo);

CREATE TABLE IF NOT EXISTS alertas_pendientes (
  user_id        INTEGER NOT NULL,
  ean            TEXT NOT NULL,
  motivo         TEXT NOT NULL,
  store_id       TEXT NOT NULL,
  precio         REAL,
  precio_antes   REAL,
  pct            REAL,
  etiqueta       TEXT,
  updated_at     TEXT NOT NULL,
  PRIMARY KEY (user_id, ean, store_id)
);

CREATE TABLE IF NOT EXISTS alertas_enviadas (
  id        INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id   INTEGER NOT NULL,
  ean       TEXT NOT NULL,
  store_id  TEXT NOT NULL,
  precio    REAL,
  agua_en   TEXT NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS idx_alertas_enviadas_unico
  ON alertas_enviadas(user_id, ean, store_id, agua_en);
"""


def main():
    con = sqlite3.connect(DB)
    con.executescript(SQL)
    con.commit()

    for nombre in ("notificaciones", "alertas_pendientes", "alertas_enviadas"):
        cols = [c[1] for c in con.execute(f"PRAGMA table_info({nombre})")]
        n = con.execute(f"SELECT COUNT(*) FROM {nombre}").fetchone()[0]
        print(f"{nombre}: filas={n} columnas={','.join(cols)}")

    idx = [r[0] for r in con.execute(
        "SELECT name FROM sqlite_master WHERE type = 'index' "
        "AND (tbl_name LIKE 'notificac%' OR tbl_name LIKE 'alertas%')"
    )]
    print("indices:", idx)
    con.close()


if __name__ == "__main__":
    sys.exit(main())
