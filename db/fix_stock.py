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

H_CON_COOKIE = {"User-Agent": "Mozilla/5.0", "Accept": "application/json", "Cookie": f"vtex_segment={SEGMENT_COOKIE}"}

def ts(): return datetime.now().strftime("%H:%M:%S")
def log(msg): print(f"[{ts()}] {msg}", flush=True)

def print_progress(iteration, total, prefix='', length=40):
    percent = f"{100 * (iteration / float(total)):.1f}"
    filled = int(length * iteration // total)
    bar = '#' * filled + '-' * (length - filled)
    sys.stdout.write(f'\r{prefix} |{bar}| {percent}%')
    sys.stdout.flush()
    if iteration == total: sys.stdout.write('\n')

def fetch_real_stock(pid):
    url = f"{CS}?fq=productId:{pid}&sc={SALES_CHANNEL}"
    avail = False
    try:
        with urlopen(Request(url, headers=H_CON_COOKIE), timeout=10) as r:
            data = json.loads(r.read())
            if data:
                for item in data[0].get("items", []):
                    for s in item.get("sellers", []):
                        if str(s.get("sellerId")) == "1":
                            if s.get("commertialOffer", {}).get("IsAvailable") is True:
                                avail = True
    except Exception:
        pass
    return pid, avail

def main():
    log("Leyendo catálogo base...")
    productos = {}
    with open(JSONL_FILE, "r", encoding="utf-8") as f:
        for line in f:
            p = json.loads(line)
            productos[p["id"]] = p

    all_ids = list(productos.keys())
    total = len(all_ids)
    
    log(f"Verificando stock real CON COOKIE para {total} productos...")

    MAX_WORKERS = 30
    procesados = 0

    with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        futuros = {executor.submit(fetch_real_stock, pid): pid for pid in all_ids}
        
        for futuro in concurrent.futures.as_completed(futuros):
            pid, avail = futuro.result()
            procesados += 1
            
            if pid in productos:
                productos[pid]["available"] = avail
                
            if procesados % 50 == 0 or procesados == total:
                print_progress(procesados, total, prefix='Progreso:', length=40)

    log("Escribiendo archivo JSONL actualizado...")
    with open(JSONL_TMP, "w", encoding="utf-8") as f:
        for p in productos.values():
            f.write(json.dumps(p, ensure_ascii=False) + "\n")

    JSONL_TMP.replace(JSONL_FILE)
    log("✅ ¡Stock corregido con la verdad regional!")

if __name__ == "__main__":
    main()