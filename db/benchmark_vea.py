import asyncio
import json
import time
import random
import sys
from pathlib import Path
from playwright.async_api import async_playwright

BASE_DIR = Path(__file__).resolve().parent.parent
JSONL_FILE = BASE_DIR / "VEA" / "vea_catalogo_v4.jsonl"

# 🔥 CONFIGURACIÓN DEL BENCHMARK
PRODUCTOS_POR_PRUEBA = 100 # Cuántos productos procesar por cada nivel de workers
NIVELES_WORKERS = [5, 10, 20, 30, 50] # Iremos subiendo progresivamente
PAUSA_ENTRE_PRUEBAS = 15 # Segundos de descanso para no saturar VEA

async def restart_browser(playwright_instance):
    return await playwright_instance.chromium.launch(
        headless=True,
        args=[
            '--disable-gpu', '--disable-dev-shm-usage', '--no-sandbox',
            '--disable-blink-features=AutomationControlled', '--blink-settings=imagesEnabled=false',
            '--js-flags=--max-old-space-size=256', '--disable-extensions', '--disable-background-networking'
        ]
    )

async def scrape_price(page, url):
    try:
        # 🔥 LA MÁXIMA VELOCIDAD POSIBLE
        await page.goto(url, wait_until="commit", timeout=4000)
        await page.wait_for_selector("#priceContainer", state="attached", timeout=2000)
        
        # Extracción por JavaScript (cero transferencia de HTML a Python)
        precios_js = await page.evaluate("""
            () => {
                const el = document.querySelector('#priceContainer');
                if (!el) return [];
                let parent = el.parentElement.parentElement.parentElement;
                let text = parent ? parent.innerText : el.innerText;
                let matches = text.match(/\\$([0-9.,]+)/g);
                if (!matches) return [];
                return matches.map(m => parseFloat(m.replace('$', '').replace(/\\./g, '').replace(',', '.')));
            }
        """)
        
        if len(precios_js) >= 1:
            return min(precios_js)
    except Exception:
        pass
    return None

async def run_test(num_workers, urls):
    print(f"\n🚀 PROBANDO CON {num_workers} WORKERS...")
    
    async with async_playwright() as p:
        browser = await restart_browser(p)
        context = await browser.new_context(
            viewport={'width': 800, 'height': 600},
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        )
        
        async def block_resources(route):
            if route.request.resource_type in ["image", "stylesheet", "font", "media", "texttrack", "object", "websocket"]:
                await route.abort()
            elif any(x in route.request.url for x in ["google-analytics", "facebook", "googletagmanager"]):
                await route.abort()
            else:
                await route.continue_()
                
        await context.route("**/*", block_resources)
        
        exitos = 0
        fallos = 0
        queue = asyncio.Queue()
        for url in urls:
            queue.put_nowait(url)

        inicio = time.time()

        async def worker():
            nonlocal exitos, fallos
            page = await context.new_page()
            while True:
                try:
                    url = queue.get_nowait()
                except asyncio.QueueEmpty:
                    break
                
                precio = await scrape_price(page, url)
                if precio is not None:
                    exitos += 1
                else:
                    fallos += 1
            await page.close()

        workers = [asyncio.create_task(worker()) for _ in range(num_workers)]
        await asyncio.gather(*workers)
        
        elapsed = time.time() - inicio
        await context.close()
        await browser.close()

        # Métricas
        total = len(urls)
        tasa_exito = (exitos / total) * 100
        rr = exitos / elapsed # Retrieve Rate (Productos por segundo)
        
        print(f"⏱️ Tiempo: {elapsed:.2f} segundos")
        print(f"📊 Tasa de Éxito: {tasa_exito:.1f}% ({exitos}/{total})")
        print(f"⚡ Retrieve Rate (RR): {rr:.2f} productos/segundo")
        print(f"❌ Fallos: {fallos}")
        
        return tasa_exito, rr

async def main():
    print("Leyendo catálogo...")
    urls = []
    with open(JSONL_FILE, "r", encoding="utf-8") as f:
        for line in f:
            p = json.loads(line)
            if p.get("available") is True and p.get("link"):
                urls.append(p["link"])
    
    # Tomamos una muestra aleatoria
    random.shuffle(urls)
    sample_urls = urls[:PRODUCTOS_POR_PRUEBA]
    
    print(f"Muestra de {len(sample_urls)} productos lista.")
    print("⚠️ NOTA: No estamos usando login, solo la sesión anónima (IP directa).")
    
    resultados = {}
    
    for workers in NIVELES_WORKERS:
        tasa_exito, rr = await run_test(workers, sample_urls)
        resultados[workers] = {"exito": tasa_exito, "rr": rr}
        
        print(f"⏳ Esperando {PAUSA_ENTRE_PRUEBAS}s para enfriar VEA...")
        await asyncio.sleep(PAUSA_ENTRE_PRUEBAS)

    print("\n" + "="*50)
    print("🏆 RESUMEN FINAL DEL BENCHMARK")
    print("="*50)
    print(f"{'Workers':<10} | {'Éxito (%)':<12} | {'RR (prod/s)':<15}")
    print("-" * 45)
    for w in NIVELES_WORKERS:
        res = resultados[w]
        print(f"{w:<10} | {res['exito']:>8.1f}%   | {res['rr']:>10.2f} /s")
    print("="*50)

if __name__ == "__main__":
    asyncio.run(main())