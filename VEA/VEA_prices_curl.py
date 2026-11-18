import json
import re
import time
import sys
import subprocess
import concurrent.futures
import ctypes
from datetime import datetime
from pathlib import Path
from curl_cffi import requests

# --- LÓGICA DE ADMINISTRADOR ---
def is_admin():
    try:
        return ctypes.windll.shell32.IsUserAnAdmin()
    except Exception:
        return False

if not is_admin():
    print("Solicitando permisos de administrador...")
    params = " ".join([f'"{arg}"' for arg in sys.argv])
    ctypes.windll.shell32.ShellExecuteW(None, "runas", sys.executable, params, None, 1)
    sys.exit()

def set_defender_cpu_limit(limit=20):
    """Limita el uso de CPU de Defender al porcentaje indicado. Si limit=None, restaura a 50."""
    if sys.platform != "win32": return True
    
    # Si limit es None, usamos 50 (el valor por defecto de Windows)
    val = 50 if limit is None else limit
    cmd = f'Set-MpPreference -ScanAvgCPULoadFactor {val}'
    
    try:
        res = subprocess.run(["powershell", "-NoProfile", "-Command", cmd], 
                             capture_output=True, text=True, check=False)
        return res.returncode == 0
    except Exception:
        return False

# --- CONFIGURACIÓN ---
BASE_DIR = Path(__file__).resolve().parent.parent
CFG = json.loads((BASE_DIR / "config.json").read_text(encoding="utf-8"))
SEGMENT_COOKIE = CFG.get("vea_segment_cookie", "")

JSONL_FILE = BASE_DIR / "VEA" / "vea_catalogo_v4.jsonl"
JSONL_TMP = BASE_DIR / "VEA" / "vea_catalogo_v4.tmp"

MAX_WORKERS = 200 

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

# --- LÓGICA DE WINDOWS DEFENDER ---
def set_defender_exclusion(enable=True):
    if sys.platform != "win32": return True
    action = "Add-MpPreference" if enable else "Remove-MpPreference"
    proj_path = str(BASE_DIR)
    py_path = sys.executable 
    cmd_proj = f'{action} -ExclusionPath "{proj_path}"'
    cmd_proc = f'{action} -ExclusionProcess "{py_path}"'
    try:
        for cmd in [cmd_proj, cmd_proc]:
            subprocess.run(["powershell", "-NoProfile", "-Command", cmd], capture_output=True, text=True, check=False)
        return True
    except Exception:
        return False

# --- SCRAPER (NUEVA LÓGICA ROBUSTA) ---
def fetch_real_price_and_discount(pid, url, session):
    if not url:
        return None, None
        
    try:
        response = session.get(
            url, 
            headers={"Accept-Language": "es-AR,es;q=0.9", "Cookie": f"vtex_segment={SEGMENT_COOKIE}"},
            timeout=15
        )
        
        html = response.text
        
        # 🔥 TRUCO: Buscamos el bloque JSON exacto de ESTE producto usando su ID
        # Buscamos el ID del producto, y luego los precios que le siguen
        pattern = r'"productId"\s*:\s*"' + str(pid) + r'".*?"Price"\s*:\s*([0-9.]+).*?"ListPrice"\s*:\s*([0-9.]+)'
        match = re.search(pattern, html, re.DOTALL)
        
        if match:
            price = float(match.group(1))
            list_price = float(match.group(2))
            
            # Si el ListPrice es mayor al Price, calculamos el descuento matemáticamente
            discount_label = None
            if list_price > price and list_price > 0:
                descuento_pesos = list_price - price
                porcentaje = int((descuento_pesos / list_price) * 100)
                discount_label = f"-{porcentaje}%"
            
            return price, discount_label
            
    except Exception:
        pass
    return None, None

def process_product(pid, url, original_price, original_discount):
    with requests.Session(impersonate="chrome") as session:
        new_price, new_discount = fetch_real_price_and_discount(pid, url, session)
        if new_price:
            return pid, new_price, new_discount
        return pid, original_price, original_discount

def main():
    if not JSONL_FILE.exists():
        log("❌ No se encontró el archivo JSONL.")
        return

    log("Leyendo catálogo base...")
    productos = {}
    with open(JSONL_FILE, "r", encoding="utf-8") as f:
        for line in f:
            p = json.loads(line)
            if p.get("available") is True:
                productos[p["id"]] = p

    total = len(productos)
    log(f"Total de productos CON STOCK: {total}")
    log(f"Iniciando curl_cffi con {MAX_WORKERS} hilos concurrentes...")

    t0 = time.time()
    procesados = 0

    with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        futuros = {
            executor.submit(process_product, pid, p.get("link"), p.get("price"), p.get("discount")): pid 
            for pid, p in productos.items()
        }
        
        for futuro in concurrent.futures.as_completed(futuros):
            pid, new_price, new_discount = futuro.result()
            procesados += 1
            
            if pid in productos:
                if new_price:
                    productos[pid]["price"] = new_price
                # Si encontramos un descuento, lo guardamos. Si no, dejamos el anterior.
                if new_discount:
                    productos[pid]["discount"] = new_discount
                elif new_price:
                    # Si el precio cambió y el descuento nuevo es None, borramos el viejo
                    productos[pid]["discount"] = None
                
            if procesados % 100 == 0 or procesados == total:
                print_progress(procesados, total, prefix='Progreso:', length=40)

    log("\nEscribiendo archivo JSONL actualizado...")
    with open(JSONL_TMP, "w", encoding="utf-8") as f:
        for p in productos.values():
            f.write(json.dumps(p, ensure_ascii=False) + "\n")

    JSONL_TMP.replace(JSONL_FILE)
    log("✅ ¡Precios y descuentos actualizados!")
    log(f"Tiempo total: {format_elapsed(time.time() - t0)}")

if __name__ == "__main__":
    # 1. Aplicar límites temporales
    excl_ok = set_defender_exclusion(enable=True)
    cpu_ok = set_defender_cpu_limit(limit=20) # Limitamos al 20%
    
    if excl_ok and cpu_ok:
        log("🛡️ Defender: Exclusiones aplicadas y CPU limitada al 20%.")
    elif excl_ok:
        log("🛡️ Defender: Exclusiones aplicadas (no se pudo limitar CPU).")

    try:
        main()
    except KeyboardInterrupt:
        log("\n🛑 Proceso cancelado.")
    finally:
        # 3. Limpiar todo
        if excl_ok:
            set_defender_exclusion(enable=False)
        if cpu_ok:
            set_defender_cpu_limit(limit=None) # Restaura al 50%
        log("🧹 Defender: Configuración restaurada. Sistema protegido.")