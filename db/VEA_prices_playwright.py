import json
import asyncio
import re
import time
import sys
from datetime import datetime
from pathlib import Path
from importlib import import_module

try:
    async_playwright = import_module("playwright.async_api").async_playwright
except ImportError as exc:
    raise RuntimeError(
        "Playwright is required. Install it with 'python -m pip install playwright'."
    ) from exc

# --- CONFIGURACIÓN ---
BASE_DIR = Path(__file__).resolve().parent.parent
JSONL_FILE = BASE_DIR / "VEA" / "vea_catalogo_v4.jsonl"
JSONL_TMP = BASE_DIR / "VEA" / "vea_catalogo_v4.tmp"

MAX_WORKERS = 2          # Límite de pestañas concurrentes
MAX_REINTENTOS = 3       # Intentos por producto
CHUNK_SIZE = 20          # Tamaño del lote
RESTART_EVERY = 100      # Reiniciar el navegador entero cada 100 productos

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

def print_progress(iteration, total, prefix='', length=30):
    percent = f"{100 * (iteration / float(total)):.1f}"
    filled = int(length * iteration // total)
    bar = '#' * filled + '-' * (length - filled)
    sys.stdout.write(f'\r{prefix} |{bar}| {percent}%')
    sys.stdout.flush()
    if iteration == total: sys.stdout.write('\n')

# --- SCRAPER ---
async def scrape_price(page, url):
    try:
        await page.goto(url, wait_until="domcontentloaded", timeout=10000)
        await page.wait_for_selector("#priceContainer", timeout=4000)
        precio_texto = await page.locator("#priceContainer").first.inner_text()
        
        limpio = precio_texto.replace("$", "").strip().replace(".", "").replace(",", ".")
        if limpio:
            return float(limpio)
    except Exception:
        pass
    return None

async def process_chunk(browser, chunk_productos, productos_dict):
    queue = asyncio.Queue()
    for pid in chunk_productos:
        queue.put_nowait((pid, 0))
        
    stats = {"exitos": 0, "fallos": 0, "procesados": 0}
    lock = asyncio.Lock()

    # Creamos un contexto aislado (comparte cookies y memoria, pero luego se destruye)
    context = await browser.new_context(
        viewport={'width': 800, 'height': 600},
        user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    )

    async def worker(worker_id):
        while True:
            try:
                pid, intentos = queue.get_nowait()
            except asyncio.QueueEmpty:
                break

            url = productos_dict[pid].get("link")
            if not url:
                async with lock:
                    stats["procesados"] += 1
                    stats["fallos"] += 1
                queue.task_done()
                continue

            # 🔥 TU IDEA IMPLEMENTADA: Abrimos una pestaña nueva para este producto
            page = await context.new_page()
            
            # Bloqueo agresivo dentro de la pestaña
            await page.route("**/*", lambda route: route.abort() 
                if route.request.resource_type in ["image", "stylesheet", "font", "media", "texttrack", "object"] 
                or "google-analytics" in route.request.url
                or "facebook" in route.request.url
                else route.continue_())

            try:
                new_price = await scrape_price(page, url)
                
                if new_price is not None:
                    productos_dict[pid]["price"] = new_price
                    async with lock:
                        stats["exitos"] += 1
                        stats["procesados"] += 1
                else:
                    intentos += 1
                    if intentos < MAX_REINTENTOS:
                        await asyncio.sleep(1)
                        queue.put_nowait((pid, intentos))
                    else:
                        async with lock:
                            stats["fallos"] += 1
                            stats["procesados"] += 1
            finally:
                # 🔥 LA PESTAÑA MUERE AQUÍ (Éxito o Fallo)
                await page.close()
                queue.task_done()

    # Lanzamos los workers
    workers = [asyncio.create_task(worker(i)) for i in range(MAX_WORKERS)]
    await asyncio.gather(*workers)
    
    # Cerramos el contexto para limpiar todo
    await context.close() 
    return stats

async def main():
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

    all_ids = list(productos.keys())
    total = len(all_ids)
    log(f"Total de productos CON STOCK: {total}")
    log(f"Lotes de {CHUNK_SIZE}. Pestañas nacerán y morirán por producto.")

    t0 = time.time()
    total_exitos = 0
    total_fallos = 0
    productos_desde_reinicio = 0
    browser = None
    playwright_instance = None

    for i in range(0, total, CHUNK_SIZE):
        if browser is None:
            if playwright_instance:
                await playwright_instance.stop()
            playwright_instance = await async_playwright().start()
            
            browser = await playwright_instance.chromium.launch(
                headless=True,
                args=[
                    '--disable-gpu',
                    '--disable-dev-shm-usage',
                    '--no-sandbox',
                    '--blink-settings=imagesEnabled=false',
                    '--js-flags="--max-old-space-size=512"'
                ]
            )

        chunk = all_ids[i:i + CHUNK_SIZE]
        lote_num = (i // CHUNK_SIZE) + 1
        total_lotes = (total + CHUNK_SIZE - 1) // CHUNK_SIZE

        log(f"\n--- LOTE {lote_num}/{total_lotes} ({len(chunk)} productos) ---")
        
        stats = await process_chunk(browser, chunk, productos)
        
        tasa_exito = (stats["exitos"] / len(chunk)) * 100
        total_exitos += stats["exitos"]
        total_fallos += stats["fallos"]
        productos_desde_reinicio += len(chunk)
        
        log(f"Lote {lote_num}: Éxitos: {stats['exitos']} | Fallos: {stats['fallos']} | Tasa: {tasa_exito:.1f}%")
        print_progress(total_exitos + total_fallos, total, prefix='Global:', length=40)
        
        # Reinicio del navegador entero (Doble seguridad)
        if productos_desde_reinicio >= RESTART_EVERY:
            log("♻️ Reiniciando navegador completo para liberar memoria RAM...")
            await browser.close()
            browser = None
            productos_desde_reinicio = 0

        if tasa_exito < 50.0:
            log(f"⚠️ Tasa baja ({tasa_exito:.1f}%). Pausando 15s...")
            await asyncio.sleep(15)
        else:
            await asyncio.sleep(2)

    if browser:
        await browser.close()
    if playwright_instance:
        await playwright_instance.stop()

    log("\nEscribiendo archivo JSONL actualizado...")
    with open(JSONL_TMP, "w", encoding="utf-8") as f:
        for p in productos.values():
            f.write(json.dumps(p, ensure_ascii=False) + "\n")

    JSONL_TMP.replace(JSONL_FILE)
    log("✅ ¡Precios finales actualizados!")
    log(f"RESUMEN: Éxitos: {total_exitos} | Fallos: {total_fallos}")
    log(f"Tiempo total: {format_elapsed(time.time() - t0)}")

if __name__ == "__main__":
    asyncio.run(main())