"""benchmark_workers_vea.py — Encuentra el techo real de workers."""
import json
import time
from pathlib import Path
from urllib.parse import quote, urlencode
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from concurrent.futures import ThreadPoolExecutor

BASE_DIR = Path(__file__).resolve().parent
CFG = json.loads((BASE_DIR / "config.json").read_text(encoding="utf-8"))
SEGMENT_COOKIE = CFG.get("vea_segment_cookie", "")
SALES_CHANNEL = CFG.get("vea_salesChannel", "34")
REGION_ID = CFG.get("vea_regionId", "")

CS = "https://www.vea.com.ar/api/catalog_system/pub/products/search"

H = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}
if SEGMENT_COOKIE:
    H["Cookie"] = f"vtex_segment={SEGMENT_COOKIE}"

# Usamos una categoría grande como segmento de prueba
CAT_FQ = "C:/1/"  # Almacén
TOTAL_PAGES = 51

def fetch_page(page, cat_fq):
    params = [f"_from={page*50}", f"_to={page*50+49}"]
    if SALES_CHANNEL: params.append(f"sc={SALES_CHANNEL}")
    if REGION_ID: params.append(f"regionId={quote(REGION_ID, safe='')}")
    params.append("fq=" + quote(cat_fq, safe=''))
    url = CS + "?" + "&".join(params)
    try:
        with urlopen(Request(url, headers=H), timeout=15) as r:
            data = json.loads(r.read())
            return len(data) if data else 0, "ok"
    except HTTPError as e:
        return 0, f"HTTP{e.code}"
    except Exception as e:
        return 0, type(e).__name__

def test_workers(workers):
    """Testea con N workers. Devuelve (éxitos, errores, tiempo, detalles)."""
    t0 = time.time()
    exitos = 0
    errores = 0
    detalles = {}
    
    def task(page):
        return fetch_page(page, CAT_FQ)
    
    with ThreadPoolExecutor(max_workers=workers) as ex:
        results = list(ex.map(task, range(TOTAL_PAGES)))
    
    for count, status in results:
        if status == "ok" and count > 0:
            exitos += 1
        else:
            errores += 1
            detalles[status] = detalles.get(status, 0) + 1
    
    return exitos, errores, time.time() - t0, detalles

def main():
    print("="*65)
    print(f"🏆 BENCHMARK: {TOTAL_PAGES} páginas × 50 = 2550 productos")
    print("="*65)
    
    # FASE 1: Exponencial para encontrar techo
    print("\n📈 FASE 1: Exponencial (1, 2, 4, 8, 16, 32, 64, 128)")
    niveles = [1, 2, 4, 8, 16, 32, 64, 128]
    ultimo_ok = None
    techo = None
    
    for w in niveles:
        exitos, errores, t, detalles = test_workers(w)
        wr = (exitos / TOTAL_PAGES) * 100
        err_str = f" errs:{detalles}" if detalles else ""
        print(f"  {w:>3} workers → {exitos:>2}/{TOTAL_PAGES} ok ({wr:.0f}%) | {t:.2f}s | {exitos/t:.1f} pág/s{err_str}")
        
        if wr == 100.0 and not detalles:
            ultimo_ok = w
        else:
            techo = w
            print(f"  🛑 Techo detectado en {w} workers. Buscando el exacto...")
            break
    
    # FASE 2: Binaria entre último OK y techo
    if techo and ultimo_ok and techo - ultimo_ok > 1:
        print(f"\n🎯 FASE 2: Binaria entre {ultimo_ok} y {techo}")
        bajo, alto = ultimo_ok, techo
        while alto - bajo > 1:
            medio = (bajo + alto) // 2
            exitos, errores, t, detalles = test_workers(medio)
            wr = (exitos / TOTAL_PAGES) * 100
            print(f"  {medio:>3} workers → {exitos:>2}/{TOTAL_PAGES} ok ({wr:.0f}%) | {t:.2f}s")
            if wr == 100.0 and not detalles:
                bajo = medio
            else:
                alto = medio
        print(f"\n🏆 WORKERS ÓPTIMOS: {bajo}")
    elif ultimo_ok:
        print(f"\n🏆 WORKERS ÓPTIMOS: {ultimo_ok} (llegó al máximo de la lista sin fallar)")
    else:
        print(f"\n⚠️ Ningún nivel de workers dio 100% de éxito.")

if __name__ == "__main__":
    main()