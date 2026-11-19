import json
import asyncio
import random
import time
from pathlib import Path
from playwright.async_api import async_playwright

# --- CONFIGURACIÓN ---
BASE_DIR = Path(__file__).resolve().parent.parent
JSONL_FILE = BASE_DIR / "VEA" / "vea_catalogo_v4.jsonl"

# Vamos a probar con 40 productos al azar que tengan stock
CANTIDAD_PRUEBAS = 40
CONCURRENCIA_MAXIMA = 32

async def scrape_price(browser, url):
    page = await browser.new_page()
    # Bloqueamos imágenes para que sea rápido
    await page.route("**/*", lambda route: route.abort() 
        if route.request.resource_type in ["image", "stylesheet", "font", "media"] 
        else route.continue_())
    
    try:
        await page.goto(url, wait_until="domcontentloaded", timeout=8000)
        await page.wait_for_selector("#priceContainer", timeout=4000)
        await page.locator("#priceContainer").first.inner_text()
        return True # Éxito
    except Exception:
        return False # Fallo (bloqueo, timeout, o no cargó)
    finally:
        await page.close()

async def test_concurrency(concurrency, urls):
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        sem = asyncio.Semaphore(concurrency)
        
        exitos = 0
        fallos = 0
        t0 = time.time()
        
        async def limited_task(url):
            nonlocal exitos, fallos
            async with sem:
                success = await scrape_price(browser, url)
                if success: exitos += 1
                else: fallos += 1
                
        tasks = [limited_task(url) for url in urls]
        await asyncio.gather(*tasks)
        
        duracion = time.time() - t0
        await browser.close()
        
        return exitos, fallos, duracion

def main():
    print("Leyendo catálogo para buscar productos de prueba...")
    urls = []
    with open(JSONL_FILE, "r", encoding="utf-8") as f:
        for line in f:
            p = json.loads(line)
            if p.get("available") is True and p.get("link"):
                urls.append(p["link"])
                
    random.shuffle(urls)
    urls_prueba = urls[:CANTIDAD_PRUEBAS]
    
    print(f"Se probarán {CANTIDAD_PRUEBAS} productos.")
    print(f"{'Pestañas':<10} | {'Éxitos':<8} | {'Fallos':<8} | {'Tasa Éxito':<12} | {'Tiempo':<8}")
    print("-" * 60)
    
    concurrencia = 2
    mejor_concurrencia = 2
    
    while concurrencia <= CONCURRENCIA_MAXIMA:
        exitos, fallos, duracion = asyncio.run(test_concurrency(concurrencia, urls_prueba))
        
        tasa_exito = (exitos / CANTIDAD_PRUEBAS) * 100
        
        print(f"{concurrencia:<10} | {exitos:<8} | {fallos:<8} | {tasa_exito:>5.1f}%       | {duracion:>5.1f}s")
        
        # Si la tasa de éxito es alta, guardamos esta configuración y duplicamos
        if tasa_exito >= 80.0:
            mejor_concurrencia = concurrencia
            concurrencia *= 2
            time.sleep(3) # Pausa para que VEA no se enoje
        else:
            print(f"\n🛑 Límite encontrado. VEA empezó a bloquear o dar timeout con {concurrencia} pestañas.")
            break
            
    print(f"\n✅ La concurrencia óptima recomendada es: {mejor_concurrencia} pestañas.")

if __name__ == "__main__":
    main()