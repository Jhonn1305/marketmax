import sqlite3
import json
import re
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
VEA_FILE = BASE_DIR / "VEA" / "vea_catalogo_v4.jsonl"
COTO_FILE = BASE_DIR / "COTO" / "coto_catalogo_v1.jsonl"
CFG_FILE = BASE_DIR / "config.json"
DB_FILE = Path(__file__).resolve().parent / "marketmax.db"

MIN_LINES_VEA = 500
MIN_LINES_COTO = 1000

# --- VEA: para reconsultar productos que desaparecieron del JSONL ---
_CFG = json.loads(CFG_FILE.read_text(encoding="utf-8")) if CFG_FILE.exists() else {}
_VEA_SC = _CFG.get("vea_salesChannel", "34")
_VEA_REGION = _CFG.get("vea_regionId", "")
_VEA_SEGMENT = _CFG.get("vea_segment_cookie", "")
_VEA_HEADERS = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}
if _VEA_SEGMENT:
    _VEA_HEADERS["Cookie"] = f"vtex_segment={_VEA_SEGMENT}"
VEARCH = "https://www.vea.com.ar/api/catalog_system/pub/products/search"
VEA_WORKERS = 8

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


def vea_lookup_ean(ean):
    """Consulta VEA por EAN. Devuelve {price, available, link, cats, name} o None.

    catalog_system ignora el stock salvo que se filtre: devuelve igual el producto
    con su precio real, así podemos recuperar los que desaparecieron del JSONL.
    """
    url = f"{VEARCH}?fq=alternateIds_Ean:{ean}&sc={_VEA_SC}"
    if _VEA_REGION:
        url += "&regionId=" + urllib.parse.quote(_VEA_REGION, safe="")

    for intento in range(3):
        try:
            with urllib.request.urlopen(
                urllib.request.Request(url, headers=_VEA_HEADERS), timeout=25
            ) as r:
                data = json.loads(r.read())
            break
        except Exception:
            if intento == 2:
                return None
            time.sleep(2)
    else:
        return None

    if not data:
        return None

    prod = data[0]
    mejor = None
    for item in prod.get("items") or []:
        for s in item.get("sellers") or []:
            if str(s.get("sellerId")) != "1":
                continue
            off = s.get("commertialOffer") or {}
            precio = off.get("Price")
            if not precio or precio <= 0:
                continue
            cand = {
                "price": float(precio),
                "list_price": round(float(off["ListPrice"]) / 100, 2) if off.get("ListPrice") else None,
                "available": off.get("IsAvailable") is True,
                "item_id": item.get("itemId"),
            }
            if mejor is None or (cand["available"], -cand["price"]) > (mejor["available"], -mejor["price"]):
                mejor = cand

    if mejor is None:
        return None

    mejor["link"] = prod.get("link")
    mejor["cats"] = prod.get("categories", [])
    mejor["name"] = prod.get("productName")
    mejor["brand"] = prod.get("brand")
    return mejor


def recuperar_desaparecidos(eans):
    """Reconsulta en VEA los EANs que ya no vinieron en el JSONL.

    Devuelve {ean: info} sólo para los que VEA sigue conociendo.
    """
    if not eans:
        return {}

    encontrados = {}
    with ThreadPoolExecutor(max_workers=VEA_WORKERS) as ex:
        futuros = {ex.submit(vea_lookup_ean, ean): ean for ean in eans}
        for i, fut in enumerate(futuros, 1):
            ean = futuros[fut]
            try:
                info = fut.result()
            except Exception:
                info = None
            if info:
                encontrados[ean] = info
    return encontrados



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

    # Si una fuente fallo (JSONL corto por sitio caido), su dict viene vacio.
    # ANTES eso se escribia como "sin precio y sin stock" en TODOS los
    # productos: COTO devolvio 86 en vez de 38k el 23/11 y la base quedo con
    # 317 comparables de 6.643. Una fuente ausente no es una fuente vacia:
    # hay que dejar los datos viejos intactos.
    vea_ok = bool(vea_data)
    coto_ok = bool(coto_data)
    if not vea_ok:
        print("[AVISO] VEA no trajo datos: se conservan los valores anteriores.")
    if not coto_ok:
        print("[AVISO] COTO no trajo datos: se conservan los valores anteriores.")
    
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
        # Solo se puede concluir "sin stock" si AMBAS fuentes trajeron datos.
        # Con una caida, ese juicio seria falso y mandaria todo a cuarentena.
        quarantine = 0
        quarantine_reason = None
        
        if vea_ok and coto_ok and not vea_avail and not coto_avail:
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

        # 🚨 DETECTOR DE EAN CRUZADO
        # Compara las primeras palabras IGNORANDO EL ORDEN: VEA y COTO a veces
        # las escriben al reves ("Aceituna Verde" vs "Aceitunas Verdes"). Mirar
        # solo las 2 primeras en orden marcaba miles de productos validos.
        if v and c:
            import unicodedata

            def _palabras(nombre):
                # Sin acentos, sin plurales simples: "aceitunas" == "aceituna"
                s = unicodedata.normalize("NFKD", nombre.lower())
                s = "".join(ch for ch in s if not unicodedata.combining(ch))
                out = []
                for w in s.split()[:4]:
                    w = w.strip(",.-()")
                    if len(w) > 3 and w.endswith("s"):
                        w = w[:-1]
                    if w:
                        out.append(w)
                return set(out)

            words_vea = _palabras(v.get("name", ""))
            words_coto = _palabras(c.get("name", ""))

            # Solo se marca si NO comparten NINGUNA palabra (error de EAN real)
            if words_vea and words_coto and not words_vea.intersection(words_coto):
                quarantine = 1
                quarantine_reason = "Posible error de EAN (Nombres incompatibles)"
                
        rows_to_upsert.append((
            ean, name, brand, cats_json,
            vea_price, vea_unit_price, vea_link, vea_avail,
            coto_price, coto_unit_price, coto_link, coto_avail,
            ahora, quarantine, quarantine_reason, vea_discount
        ))
        
    # Una fuente caida no puede borrar lo que ya estaba guardado: si VEA no
    # trajo datos, sus columnas no se tocan (COALESCE deja el valor previo).
    set_vea = (
        "vea_price=excluded.vea_price, vea_unit_price=excluded.vea_unit_price, "
        "vea_link=excluded.vea_link, vea_available=excluded.vea_available, "
        "vea_discount=excluded.vea_discount"
    ) if vea_ok else (
        "vea_price=COALESCE(products.vea_price, excluded.vea_price), "
        "vea_available=products.vea_available"
    )
    set_coto = (
        "coto_price=excluded.coto_price, coto_unit_price=excluded.coto_unit_price, "
        "coto_link=excluded.coto_link, coto_available=excluded.coto_available"
    ) if coto_ok else (
        "coto_price=COALESCE(products.coto_price, excluded.coto_price), "
        "coto_available=products.coto_available"
    )

    con.executemany(f"""
        INSERT INTO products (
            ean, name, brand, cats, 
            vea_price, vea_unit_price, vea_link, vea_available, 
            coto_price, coto_unit_price, coto_link, coto_available, 
            updated_at, quarantine, quarantine_reason, vea_discount
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(ean) DO UPDATE SET
            name=excluded.name, brand=excluded.brand, cats=excluded.cats,
            {set_vea},
            {set_coto},
            updated_at=excluded.updated_at,
            quarantine=excluded.quarantine, quarantine_reason=excluded.quarantine_reason
    """, rows_to_upsert)
    
    # 🚩 PRODUCTOS QUE SALIERON DEL CATÁLOGO.
    # Antes de flaggearlos, se reconsultan contra VEA: puede que el scrape no los
    # haya traído (sin stock al momento, cambio de categoría) y sigan existiendo
    # con otro precio. Si VEA los conoce, se usan esos datos en lugar del dato viejo.
    #
    # Si VEA fallo, "salio del catalogo" es mentira: no hay nada que comparar.
    # Se saltea el bloque entero para no flaggear todo el catalogo de una vez.
    vigentes = {r[0] for r in rows_to_upsert}
    desaparecidos = [] if not vea_ok else [
        ean for (ean,) in con.execute(
            "SELECT ean FROM products WHERE vea_available = 1 OR coto_available = 1"
        ).fetchall()
        if ean not in vigentes
    ]

    recuperados = {}
    if desaparecidos:
        print(f"[*] {len(desaparecidos)} productos fuera del JSONL: reconsultando VEA...")
        recuperados = recuperar_desaparecidos(desaparecidos)
        print(f"[*] recuperados desde VEA: {len(recuperados)}")

    fantasma = 0
    for ean in desaparecidos:
        info = recuperados.get(ean)
        if info and not info["available"]:
            # Existe en VEA pero sin stock: se guarda el precio real y se flaggea.
            con.execute(
                "UPDATE products SET vea_price = ?, vea_unit_price = ?, "
                "vea_available = 0, vea_discount = NULL, quarantine = 1, "
                "quarantine_reason = ? WHERE ean = ?",
                (info["price"], info["price"],
                 f"Flag: sin stock en VEA (${info['price']:,.0f})".replace(",", "."), ean),
            )
            fantasma += 1
        elif info:
            # Existe y tiene stock: vuelve a la lista sin flag.
            con.execute(
                "UPDATE products SET vea_price = ?, vea_unit_price = ?, "
                "vea_available = 1, vea_available = 1, vea_discount = NULL, "
                "quarantine = 0, quarantine_reason = NULL, "
                "vea_link = COALESCE(?, vea_link), "
                "cats = CASE WHEN ? != '[]' THEN ? ELSE cats END "
                "WHERE ean = ?",
                (info["price"], info["price"], info["link"],
                 json.dumps(info["cats"], ensure_ascii=False),
                 json.dumps(info["cats"], ensure_ascii=False), ean),
            )
        else:
            # VEA ya no lo conoce: se flaggea sin tocar el precio viejo.
            # coto_available solo se pisa si COTO trajo datos de verdad.
            con.execute(
                "UPDATE products SET vea_available = 0, "
                + ("coto_available = 0, " if coto_ok else "")
                + "quarantine = 1, "
                "quarantine_reason = 'Flag: ya no existe en VEA' "
                "WHERE ean = ?",
                (ean,),
            )
            fantasma += 1
    
    # 📈 GUARDAR HISTORIAL (Solo si al menos uno tiene stock)
    # Con una fuente caida, el punto de hoy quedaria con ese super en NULL y el
    # grafico "Ver mas" mostraria una caida que nunca existio.
    if vea_ok and coto_ok:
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
    
    print(f"[OK] Carga finalizada. Comparables: {comp} | Baneados: {baneados} | "
          f"Fuera de catálogo: {fantasma} | Recuperados de VEA: {len(recuperados)}")
    if not (vea_ok and coto_ok):
        print("[AVISO] No se guardo el historial de hoy: faltaron datos de una fuente.")
    con.close()

if __name__ == "__main__":
    main()
