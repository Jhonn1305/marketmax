import sqlite3
import json
import re
from datetime import datetime, timezone
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
VEA_FILE = BASE_DIR / "VEA" / "vea_catalogo_v4.jsonl"
COTO_FILE = BASE_DIR / "COTO" / "coto_catalogo_v1.jsonl"
DB_FILE = Path(__file__).resolve().parent / "marketmax.db"

MIN_LINES_VEA = 500
MIN_LINES_COTO = 1000

# 🔥 SCHEMA CORREGIDO: Tablas separadas para productos e historial
SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS products (
    ean            TEXT PRIMARY KEY,
    name           TEXT NOT NULL,
    brand          TEXT,
    cats           TEXT,
    vea_price      REAL,
    vea_unit_price REAL,
    vea_link       TEXT,
    vea_available  INTEGER,
    coto_price     REAL,
    coto_unit_price REAL,
    coto_link      TEXT,
    coto_available INTEGER,
    updated_at     TEXT NOT NULL,
    quarantine        INTEGER DEFAULT 0,
    quarantine_reason TEXT,
    vea_discount   TEXT
);

CREATE TABLE IF NOT EXISTS price_history (
    ean             TEXT,
    date            TEXT,
    vea_price       REAL,
    coto_price      REAL,
    vea_available   INTEGER,
    coto_available  INTEGER,
    PRIMARY KEY (ean, date)
);
"""

def is_valid_ean(ean):
    if not ean or not isinstance(ean, str) or not ean.isdigit(): return False
    if len(ean) not in (8, 12, 13, 14): return False
    p = int(ean[:3])
    if 200 <= p <= 299 or 978 <= p <= 979: return False
    return True

def load_jsonl(filepath, source_name, min_lines):
    if not filepath.exists(): return {}
    data = {}
    line_count = 0
    with open(filepath, "r", encoding="utf-8") as f:
        for line in f:
            line_count += 1
            try: p = json.loads(line)
            except: continue
            ean = p.get("ean")
            if is_valid_ean(ean): data[ean] = p
    if line_count < min_lines: return {}
    return data

def main():
    con = sqlite3.connect(DB_FILE)
    con.executescript(SCHEMA_SQL)
    
    vea_data = load_jsonl(VEA_FILE, "VEA", MIN_LINES_VEA)
    coto_data = load_jsonl(COTO_FILE, "COTO", MIN_LINES_COTO)
    
    ahora = datetime.now(timezone.utc).isoformat(timespec="seconds")
    rows_to_upsert = []
    all_eans = set(vea_data.keys()) | set(coto_data.keys())
    
    for ean in all_eans:
        v = vea_data.get(ean)
        c = coto_data.get(ean)
        
        name = (v or {}).get("name") or (c or {}).get("name") or "Sin nombre"
        brand = (v or {}).get("brand") or (c or {}).get("brand") or ""
        cats = (v or {}).get("cats") or (c or {}).get("cats") or []
        cats_json = json.dumps(cats, ensure_ascii=False)
        
        # price_final = precio con promo aplicada; price = precio de lista del catalog_system
        vea_price = None
        if v:
            vea_price = v.get("price_final")
            if vea_price is None:
                vea_price = v.get("price")
        vea_avail = 1 if v and v.get("available") else 0
        vea_link = v.get("link") if v else None
        vea_qty = v.get("unit_multiplier", 1) if v else 1
        vea_unit_price = (vea_price / vea_qty) if vea_price and vea_qty > 0 else None
        vea_discount = v.get("discount") if v else None
        
        coto_price = c.get("price") if c else None
        coto_avail = 1 if c and c.get("available") else 0
        coto_qty = c.get("unit_multiplier", 1) if c else 1
        coto_unit_price = (coto_price / coto_qty) if coto_price and coto_qty > 0 else None
        
        coto_link = None
        if c:
            record_id = c.get("record_id")
            if record_id:
                coto_link = f"https://www.coto.com.ar/productos/_/R-{record_id}"
        
        # --- CUARENTENA ---
        quarantine = 0
        quarantine_reason = None
        
        if not vea_avail and not coto_avail:
            quarantine = 1
            quarantine_reason = "Sin stock en ambos súper"
            
        if vea_avail and vea_price is not None and vea_price < 100:
            quarantine = 1
            quarantine_reason = f"Precio VEA irrisorio (${vea_price})"
            
        if vea_price and coto_price:
            ratio = max(vea_price, coto_price) / min(vea_price, coto_price)
            if ratio > 6:
                quarantine = 1
                quarantine_reason = f"Diferencia extrema ({ratio:.1f}x)"

        # 🚨 DETECTOR DE FALSOS POSITIVOS (Relajado para evitar falsos baneos masivos)
        if v and c:
            name_vea = v.get("name", "").lower()
            name_coto = c.get("name", "").lower()
            
            # Solo baneamos si las primeras 2 palabras son completamente distintas
            words_vea = set(name_vea.split()[:2])
            words_coto = set(name_coto.split()[:2])
            
            if not words_vea.intersection(words_coto) and len(words_vea) > 0 and len(words_coto) > 0:
                quarantine = 1
                quarantine_reason = "Posible error de EAN (Nombres incompatibles)"
                
        rows_to_upsert.append((
            ean, name, brand, cats_json,
            vea_price, vea_unit_price, vea_link, vea_avail,
            coto_price, coto_unit_price, coto_link, coto_avail,
            ahora, quarantine, quarantine_reason, vea_discount
        ))
        
    con.executemany("""
        INSERT INTO products (
            ean, name, brand, cats, 
            vea_price, vea_unit_price, vea_link, vea_available, 
            coto_price, coto_unit_price, coto_link, coto_available, 
            updated_at, quarantine, quarantine_reason, vea_discount
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(ean) DO UPDATE SET
            name=excluded.name, brand=excluded.brand, cats=excluded.cats,
            vea_price=excluded.vea_price, vea_unit_price=excluded.vea_unit_price,
            vea_link=excluded.vea_link, vea_available=excluded.vea_available,
            coto_price=excluded.coto_price, coto_unit_price=excluded.coto_unit_price,
            coto_link=excluded.coto_link, coto_available=excluded.coto_available,
            updated_at=excluded.updated_at,
            quarantine=excluded.quarantine, quarantine_reason=excluded.quarantine_reason,
            vea_discount=excluded.vea_discount
    """, rows_to_upsert)
    
    # 📈 GUARDAR HISTORIAL (Solo si al menos uno tiene stock)
    con.execute("DELETE FROM price_history WHERE date = date('now')") 
    historial_rows = []
    for row in rows_to_upsert:
        ean, _, _, _, vea_price, _, _, vea_avail, coto_price, _, _, coto_avail, _, _, _, _ = row
        if vea_avail == 1 or coto_avail == 1:
            historial_rows.append((
                ean, datetime.now(timezone.utc).strftime('%Y-%m-%d'),
                vea_price, coto_price, vea_avail, coto_avail
            ))
    
    con.executemany("""
        INSERT INTO price_history (ean, date, vea_price, coto_price, vea_available, coto_available)
        VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT(ean, date) DO UPDATE SET
            vea_price=excluded.vea_price, coto_price=excluded.coto_price,
            vea_available=excluded.vea_available, coto_available=excluded.coto_available
    """, historial_rows)
    
    con.commit()
    
    comp = con.execute("SELECT COUNT(*) FROM products WHERE vea_price IS NOT NULL AND coto_price IS NOT NULL AND quarantine=0").fetchone()[0]
    baneados = con.execute("SELECT COUNT(*) FROM products WHERE quarantine=1").fetchone()[0]
    
    print(f"[OK] Carga finalizada. Comparables: {comp} | Baneados: {baneados}")
    con.close()

if __name__ == "__main__":
    main()
