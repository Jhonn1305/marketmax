import json
import time
import sys
import concurrent.futures
from datetime import datetime
from pathlib import Path
from urllib.request import Request, urlopen

# --- CONFIGURACIÓN ---
BASE_DIR = Path(__file__).resolve().parent.parent
CFG = json.loads((BASE_DIR / "config.json").read_text(encoding="utf-8"))
SALES_CHANNEL = CFG.get("vea_salesChannel", "34")
SEGMENT_COOKIE = CFG.get("vea_segment_cookie", "")

CS = "https://www.vea.com.ar/api/catalog_system/pub/products/search"
JSONL_FILE = BASE_DIR / "VEA" / "vea_catalogo_v4.jsonl"
JSONL_TMP = BASE_DIR / "VEA" / "vea_catalogo_v4.tmp"

H_NO_COOKIE = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}
H_CON_COOKIE = {"User-Agent": "Mozilla/5.0", "Accept": "application/json", "Cookie": f"vtex_segment={SEGMENT_COOKIE}"}

# --- UTILIDADES ---
def ts(): return datetime.now().strftime("%H:%M:%S")
def log(msg): print(f"[{ts()}] {msg}", flush=True)

def format_elapsed(seconds):
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    if h > 0: return f"{h}h {m}m {s}s"
    elif m > 0: return f"{m}m {s}s"
    return f"{s}s"

def print_progress(iteration, total, prefix='', length=40):
    percent = f"{100 * (iteration / float(total)):.1f}"
    filled = int(length * iteration // total)
    bar = '#' * filled + '-' * (length - filled)
    sys.stdout.write(f'\r{prefix} |{bar}| {percent}%')
    sys.stdout.flush()
    if iteration == total: sys.stdout.write('\n')

# --- SCRAPER ---
def fetch_real_price(pid):
    url = f"{CS}?fq=productId:{pid}&sc={SALES_CHANNEL}"
    price_con_cookie = None
    price_sin_cookie = None
    multiplier = 1.0
    
    # 1. Consulta CON cookie (Precio Regional)
    try:
        with urlopen(Request(url, headers=H_CON_COOKIE), timeout=10) as r:
            data = json.loads(r.read())
            if data:
                for item in data[0].get("items", []):
                    multiplier = item.get("unitMultiplier", 1.0)
                    for s in item.get("sellers", []):
                        if str(s.get("sellerId")) == "1":
                            p_val = s.get("commertialOffer", {}).get("Price")
                            if p_val: price_con_cookie = p_val
    except Exception:
        pass

    # 2. Si es un PACK (multiplier > 1), buscamos el precio SIN cookie (Total)
    if multiplier > 1:
        try:
            with urlopen(Request(url, headers=H_NO_COOKIE), timeout=10) as r:
                data = json.loads(r.read())
                if data:
                    for item in data[0].get("items", []):
                        for s in item.get("sellers", []):
                            if str(s.get("sellerId")) == "1":
                                p_val = s.get("commertialOffer", {}).get("Price")
                                if p_val: price_sin_cookie = p_val
        except Exception:
            pass

    # 🔥 LÓGICA DEFINITIVA (Solo importa el multiplicador)
    if multiplier > 1 and price_sin_cookie:
        return pid, price_sin_cookie # Es un pack, usamos el total nacional
    else:
        return pid, price_con_cookie # Es unidad, usamos el precio regional

def main():
    if not JSONL_FILE.exists():
        log("❌ No se encontró el archivo JSONL original.")
        return

    log("Leyendo catálogo base...")
    productos = {}
    with open(JSONL_FILE, "r", encoding="utf-8") as f:
        for line in f:
            p = json.loads(line)
            productos[p["id"]] = p

    all_ids = list(productos.keys())
    total = len(all_ids)
    
    log(f"Total de productos a verificar: {total}")
    log("Buscando precios (Packs usan SIN cookie, Unidades usan CON cookie)...")

    MAX_WORKERS = 40
    procesados = 0

    with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        futuros = {executor.submit(fetch_real_price, pid): pid for pid in all_ids}
        
        for futuro in concurrent.futures.as_completed(futuros):
            pid, price = futuro.result()
            procesados += 1
            
            if pid in productos and price:
                productos[pid]["price"] = price
                
            if procesados % 50 == 0 or procesados == total:
                print_progress(procesados, total, prefix='Progreso:', length=40)

    log("Escribiendo archivo JSONL actualizado...")
    with open(JSONL_TMP, "w", encoding="utf-8") as f:
        for p in productos.values():
            f.write(json.dumps(p, ensure_ascii=False) + "\n")

    JSONL_TMP.replace(JSONL_FILE)
    log("✅ ¡Precios actualizados!")

if __name__ == "__main__":
    t0 = time.time()
    main()
    elapsed = time.time() - t0
    log(f"Tiempo total: {format_elapsed(elapsed)}")
    