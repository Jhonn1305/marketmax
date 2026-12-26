"""Construye el catalogo SQLite local que consume el servidor Node.

Entrada: datos livianos de Electron (productos/precios/supers) y, si existe,
historial por EAN. Salida: un unico archivo SQLite con:

- products / store_prices / stores / price_history
- products_fts (FTS5 para nombres, marcas, links y EAN)
- product_families / product_variants (vacios: lugar para el matcher futuro)

El archivo es de solo lectura para la app; se regenera en cada publicacion.
No incluye cuentas, sesiones ni perfiles.
"""
from __future__ import annotations

import json
import os
import sqlite3
import unicodedata
from pathlib import Path


def _sin_tildes(texto: str) -> str:
    t = unicodedata.normalize("NFKD", str(texto or ""))
    return "".join(c for c in t if not unicodedata.combining(c)).lower()


def _categoria_raiz(cats) -> str:
    """Mismo criterio que raizDeCats() del adaptador JSON (arbol anidado)."""
    try:
        arr = json.loads(cats) if isinstance(cats, str) else cats
    except Exception:
        return ""
    best = ""

    def recorrer(x):
        nonlocal best
        if isinstance(x, str):
            if len(x) > len(best):
                best = x
        elif isinstance(x, list):
            for y in x:
                recorrer(y)

    recorrer(arr)
    return best.strip("/").split("/")[0] if best.strip("/") else ""


ESQUEMA = """
CREATE TABLE IF NOT EXISTS products (
    ean TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    brand TEXT,
    cats TEXT,
    updated_at TEXT NOT NULL,
    quarantine INTEGER DEFAULT 0,
    quarantine_reason TEXT,
    image_url TEXT,
    cats_root TEXT
);
CREATE TABLE IF NOT EXISTS stores (
    id TEXT PRIMARY KEY,
    nombre TEXT NOT NULL,
    color TEXT,
    orden INTEGER NOT NULL DEFAULT 0,
    activo INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS store_prices (
    ean TEXT NOT NULL,
    store_id TEXT NOT NULL,
    price REAL,
    unit_price REAL,
    link TEXT,
    available INTEGER DEFAULT 0,
    discount TEXT,
    updated_at TEXT,
    sku TEXT,
    PRIMARY KEY (ean, store_id)
);
CREATE TABLE IF NOT EXISTS price_history (
    ean TEXT NOT NULL,
    date TEXT NOT NULL,
    store_id TEXT NOT NULL,
    price REAL,
    unit_price REAL,
    available INTEGER,
    base REAL,
    list REAL,
    PRIMARY KEY (ean, date, store_id)
);
CREATE TABLE IF NOT EXISTS product_caidas (
    ean TEXT NOT NULL,
    dias INTEGER NOT NULL,
    store_id TEXT NOT NULL,
    caida REAL NOT NULL DEFAULT 0,
    PRIMARY KEY (ean, dias, store_id)
);
CREATE TABLE IF NOT EXISTS actualizacion (
    store_id TEXT PRIMARY KEY,
    fecha TEXT,
    puntos INTEGER NOT NULL DEFAULT 0,
    al_dia INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS product_families (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre TEXT NOT NULL,
    marca TEXT,
    clave_norm TEXT UNIQUE,
    created_at TEXT
);
CREATE TABLE IF NOT EXISTS product_variants (
    ean TEXT PRIMARY KEY,
    family_id INTEGER REFERENCES product_families(id),
    attrs_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_sp_ean ON store_prices(ean);
CREATE INDEX IF NOT EXISTS idx_sp_store ON store_prices(store_id);
CREATE INDEX IF NOT EXISTS idx_sp_disponible ON store_prices(store_id, ean)
    WHERE available = 1 AND price IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_ph_ean ON price_history(ean);
CREATE INDEX IF NOT EXISTS idx_ph_date ON price_history(date);
CREATE INDEX IF NOT EXISTS idx_ph_ean_date ON price_history(ean, date, store_id);
CREATE INDEX IF NOT EXISTS idx_caidas_dias ON product_caidas(dias, store_id, caida);
CREATE INDEX IF NOT EXISTS idx_products_updated ON products(updated_at);
CREATE VIRTUAL TABLE IF NOT EXISTS products_fts USING fts5(
    ean UNINDEXED,
    name,
    brand,
    links,
    tokenize = 'unicode61 remove_diacritics 2'
);
"""


def _leer_historial_dir(directorio: Path) -> dict:
    """Acepta shards de Electron (historial-*.json.gz) o cache viejo (shard-*.json.gz)."""
    import gzip

    out: dict = {}
    for patron in ("historial-*.json.gz", "shard-*.json.gz"):
        for ruta in sorted(Path(directorio).glob(patron)):
            try:
                with gzip.open(ruta, "rt", encoding="utf-8") as fh:
                    d = json.load(fh)
                h = d.get("historial") or {}
                for ean, fechas in h.items():
                    out.setdefault(str(ean), {}).update(fechas or {})
            except Exception:
                continue
    return out


def construir_db(datos: dict, historial: dict | None, destino: Path,
                 incluir_precios: bool = True) -> dict:
    """Crea la DB desde cero. Devuelve contadores para logs.

    `incluir_precios=False` genera la base para la app: productos, tiendas e
    índices; ofertas/caídas/actualizacion/FTS se cargan al aplicar shards.
    """
    destino = Path(destino)
    if destino.exists():
        destino.unlink()
    con = sqlite3.connect(str(destino))
    try:
        con.execute("PRAGMA journal_mode=OFF")
        con.execute("PRAGMA synchronous=OFF")
        con.execute("PRAGMA temp_store=MEMORY")
        con.executescript(ESQUEMA)
        fecha = str(datos.get("fecha_datos") or datos.get("generado") or "")[:10] or None

        supers = datos.get("supers") or []
        for i, s in enumerate(supers):
            if isinstance(s, str):
                s = {"id": s, "nombre": s.upper()}
            con.execute(
                "INSERT OR REPLACE INTO stores(id,nombre,color,orden,activo) VALUES(?,?,?,?,1)",
                (str(s.get("id") or ""), str(s.get("nombre") or s.get("id") or ""),
                 s.get("color"), int(s.get("orden") or (i + 1) * 10)),
            )

        if incluir_precios:
            for sid, a in (datos.get("actualizacion") or {}).items():
                if not isinstance(a, dict):
                    continue
                con.execute(
                    "INSERT OR REPLACE INTO actualizacion(store_id,fecha,puntos,al_dia) VALUES(?,?,?,?)",
                    (str(sid), a.get("fecha"), int(a.get("puntos") or 0), 1 if a.get("al_dia") else 0),
                )

        precios = datos.get("precios") or {}
        productos = datos.get("productos") or []
        n_precios = 0
        fts_rows = []
        for p in productos:
            ean = str(p.get("ean") or "")
            if not ean:
                continue
            nombre = str(p.get("name") or "Sin nombre")
            marca = str(p.get("brand") or "")
            con.execute(
                "INSERT OR REPLACE INTO products(ean,name,brand,cats,updated_at,quarantine,quarantine_reason,image_url,cats_root)"
                " VALUES(?,?,?,?,?,?,?,?,?)",
                (ean, nombre, marca, p.get("cats"), fecha or str(p.get("updated_at") or ""),
                 1 if p.get("quarantine") else 0, p.get("quarantine_reason"), p.get("image_url"),
                 _categoria_raiz(p.get("cats"))),
            )
            if incluir_precios:
                ofertas = precios.get(ean) or {}
                enlaces = []
                for sid, v in ofertas.items():
                    if not isinstance(v, dict):
                        continue
                    enlaces.append(str(v.get("link") or ""))
                    con.execute(
                        "INSERT OR REPLACE INTO store_prices(ean,store_id,price,unit_price,link,available,discount,updated_at,sku)"
                        " VALUES(?,?,?,?,?,?,?,?,?)",
                        (ean, str(sid), v.get("price"), v.get("unit_price"), v.get("link"),
                         1 if v.get("available") else 0, v.get("discount"), fecha, v.get("sku")),
                    )
                    n_precios += 1
                fts_rows.append((ean, _sin_tildes(nombre), _sin_tildes(marca), " ".join(enlaces) + " " + ean))
        if incluir_precios:
            con.executemany("INSERT INTO products_fts(ean,name,brand,links) VALUES(?,?,?,?)", fts_rows)

        # El historial diario viaja en los shards comprimidos (ya existentes).
        # Para la vista de caidas guardamos solo el resultado precalculado por
        # ventana/super que ya trae el snapshot; evita 1,5 M filas de detalle
        # diario en la DB local.
        n_caidas = 0
        filas_caidas = []
        for p in (productos if incluir_precios else []):
            ean = str(p.get("ean") or "")
            if not ean:
                continue
            por_ventana = p.get("caidas_por_super") or {}
            for dias, por_sid in por_ventana.items():
                for sid, valor in (por_sid or {}).items():
                    try:
                        v = float(valor or 0)
                        if v > 0:
                            filas_caidas.append((ean, int(dias), str(sid), v))
                    except (TypeError, ValueError):
                        continue
                    if v > 0:
                        n_caidas += 1
        con.executemany(
            "INSERT OR REPLACE INTO product_caidas(ean,dias,store_id,caida) VALUES(?,?,?,?)",
            filas_caidas,
        )
        con.commit()
        con.execute("ANALYZE")
        return {
            "productos": len(productos), "ofertas": n_precios, "caidas": n_caidas,
            "bytes": destino.stat().st_size, "fecha": fecha,
        }
    finally:
        con.close()


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--datos", required=True)
    ap.add_argument("--historial-dir")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    datos = json.loads(Path(a.datos).read_text(encoding="utf-8"))
    h = _leer_historial_dir(Path(a.historial_dir)) if a.historial_dir else (datos.get("historial") or {})
    print(construir_db(datos, h, Path(a.out)))


if __name__ == "__main__":
    main()
