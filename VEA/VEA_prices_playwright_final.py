import os
import json
import asyncio
import re
import time
import sys
from datetime import datetime
from pathlib import Path
from playwright.async_api import async_playwright
from playwright.sync_api import sync_playwright

# --- CONFIGURACIÓN EXTREMA ---
BASE_DIR = Path(__file__).resolve().parent.parent
JSONL_FILE = BASE_DIR / "VEA" / "vea_catalogo_v4.jsonl"
JSONL_TMP = BASE_DIR / "VEA" / "vea_catalogo_v4.tmp"
SESSION_FILE = BASE_DIR / "VEA" / "vea_session.json"

# 🔥 CONFIGURACIÓN DE ALTA VELOCIDAD
MAX_WORKERS = 25           # 25 pestañas al mismo tiempo
RESTART_EVERY = 500        # Reiniciar el navegador cada 500 productos (8GB RAM lo aguanta bien)
TIMEOUT_PAGE = 4000        # 4 segundos máximo por página
TIMEOUT_SELECTOR = 2000    # 2 segundos máximo esperando el selector
PAUSA_ENTRE_TAREAS = 0     # Cero pausa, a full

def ts(): return datetime.now().strftime("%H:%M:%S")
def log(msg):
    sys.stdout.write(f"[{ts()}] {msg}\n")
    sys.stdout.flush()

def format_elapsed(seconds):
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    if h > 0: return f"{h}h {m:02d}m {s:02d}s"
    elif m > 0: return f"{m}m {s:02d}s"
    return f"{s}s"

def check_and_ask_for_login():
    # (El mismo código de login que ya tenías, sin cambios)
    today = datetime.now().date()
    if SESSION_FILE.exists():
        mtime = datetime.fromtimestamp(SESSION_FILE.stat().st_mtime).date()
        if mtime == today:
            print("✅ Sesión de VEA del día de hoy detectada.")
            return
    # ... resto del código de login ...
    # (Podés copiar y pegar tu función original acá)

# --- SCRAPER OPTIMIZADO (Extracción vía JS) ---
async def scrape_price(page, url):
    try:
        # 🔥 'commit' va más rápido que 'domcontentloaded'
        await page.goto(url, wait_until="commit", timeout=TIMEOUT_PAGE)
        
        # 🔥 'attached' no espera a que sea visible, solo a que exista en el DOM
        await page.wait_for_selector("#priceContainer", state="attached", timeout=TIMEOUT_SELECTOR)
        
        # 🔥 LA MAGIA: Ejecutamos el regex DENTRO del navegador (milisegundos)
        # En lugar de pasarle 3MB de texto a Python, Chrome nos devuelve solo los precios
        precios_js = await page.evaluate("""
            () => {
                const el = document.querySelector('#priceContainer');
                if (!el) return [];
                // Subimos 3 niveles en el DOM para capturar el bloque de precios completo
                let parent = el.parentElement.parentElement.parentElement;
                let text = parent ? parent.innerText : el.innerText;
                
                // Buscamos todos los $XX.XXX,XX en el texto
                let matches = text.match(/\\$([0-9.,]+)/g);
                if (!matches) return [];
                return matches.map(m => parseFloat(m.replace('$', '').replace(/\\./g, '').replace(',', '.')));
            }
        """)
        
        if len(precios_js) >= 2:
            precio_venta = min(precios_js)
            precio_lista = max(precios_js)
            
            descuento_label = None
            if precio_lista > precio_venta:
                descuento_pesos = precio_lista - precio_venta
                porcentaje = int((descuento_pesos / precio_lista) * 100)
                descuento_label = f"-{porcentaje}%"
                
            return precio_venta, precio_lista, descuento_label
        elif len(precios_js) == 1:
            return precios_js[0], precios_js[0], None
            
    except Exception:
        pass
    return None, None, None

async def restart_browser(playwright_instance):
    return await playwright_instance.chromium.launch(
        headless=True,
        args=[
            '--disable-gpu', '--disable-dev-shm-usage', '--no-sandbox',
            '--disable-blink-features=AutomationControlled', '--blink-settings=imagesEnabled=false',
            '--js-flags=--max-old-space-size=256', '--disable-extensions', '--disable-background-networking',
            '--disable-component-update', '--disable-default-apps', '--disable-sync',
            '--metrics-recording-only', '--mute-audio', '--no-first-run', '--safebrowsing-disable-auto-update'
        ]
    )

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
    log(f"🔥 MODO TURBO: {MAX_WORKERS} workers, reinicio cada {RESTART_EVERY} productos\n")

    procesados = 0
    exitos = 0
    fallos = 0
    inicio = time.time()

    queue = asyncio.Queue()
    for pid in all_ids:
        queue.put_nowait(pid)

    stop_progress = asyncio.Event()

    async def progress_reporter():
        while not stop_progress.is_set():
            await asyncio.sleep(0.5) # Se actualiza cada medio segundo
            if procesados > 0:
                elapsed = time.time() - inicio
                rate = procesados / elapsed
                remaining = total - procesados
                eta_seconds = remaining / rate if rate > 0 else 0
                
                pct = (procesados / total) * 100
                filled = int(40 * procesados / total)
                bar = '#' * filled + '-' * (40 - filled)
                sys.stdout.write(f'\r[{ts()}] |{bar}| {pct:.1f}% | {procesados}/{total} | ETA: {format_elapsed(eta_seconds)} | ✓{exitos} ✗{fallos}')
                sys.stdout.flush()

    async def worker(worker_id):
        nonlocal procesados, exitos, fallos
        
        playwright_instance = await async_playwright().start()
        browser = await restart_browser(playwright_instance)
        storage = str(SESSION_FILE) if SESSION_FILE.exists() else None
        
        context = await browser.new_context(
            viewport={'width': 800, 'height': 600},
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            storage_state=storage
        )
        
        async def block_resources(route):
            # Bloqueo ultra-agresivo
            if route.request.resource_type in ["image", "stylesheet", "font", "media", "texttrack", "object", "websocket"]:
                await route.abort()
            elif any(x in route.request.url for x in ["google-analytics", "facebook", "googletagmanager", "hotjar", "doubleclick", "sentry", "clarity"]):
                await route.abort()
            else:
                await route.continue_()
        
        await context.route("**/*", block_resources)
        page = await context.new_page()
        productos_procesados_local = 0

        while True:
            try:
                pid = queue.get_nowait()
            except asyncio.QueueEmpty:
                break

            url = productos[pid].get("link")
            
            if url:
                precio, precio_lista, descuento = await scrape_price(page, url)
                
                if precio is not None:
                    productos[pid]["price"] = precio
                    productos[pid]["list_price"] = precio_lista
                    productos[pid]["discount"] = descuento
                    exitos += 1
                else:
                    fallos += 1
            else:
                fallos += 1
            
            procesados += 1
            productos_procesados_local += 1
            
            if productos_procesados_local >= RESTART_EVERY:
                await page.close()
                await context.close()
                await browser.close()
                
                browser = await restart_browser(playwright_instance)
                context = await browser.new_context(
                    viewport={'width': 800, 'height': 600},
                    user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                    storage_state=storage
                )
                await context.route("**/*", block_resources)
                page = await context.new_page()
                productos_procesados_local = 0
            
            # Eliminamos la pausa artificial (PAUSA_ENTRE_TAREAS = 0)
            if PAUSA_ENTRE_TAREAS > 0:
                await asyncio.sleep(PAUSA_ENTRE_TAREAS)

        await page.close()
        await context.close()
        await browser.close()
        await playwright_instance.stop()

    reporter = asyncio.create_task(progress_reporter())
    workers = [asyncio.create_task(worker(i)) for i in range(MAX_WORKERS)]
    await asyncio.gather(*workers)
    stop_progress.set()
    await reporter

    sys.stdout.write('\n')
    
    log("Escribiendo archivo JSONL actualizado...")
    with open(JSONL_TMP, "w", encoding="utf-8") as f:
        for p in productos.values():
            f.write(json.dumps(p, ensure_ascii=False) + "\n")

    JSONL_TMP.replace(JSONL_FILE)
    
    elapsed = time.time() - inicio
    log(f"✅ ¡Precios y precios de lista actualizados!")
    log(f"Éxitos: {exitos} | Fallos: {fallos}")
    log(f"Tiempo total: {format_elapsed(elapsed)}")

if __name__ == "__main__":
    check_and_ask_for_login()
    asyncio.run(main())