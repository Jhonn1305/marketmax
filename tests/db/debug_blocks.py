import asyncio
import json
import sys
from pathlib import Path
from playwright.async_api import async_playwright

BASE_DIR = Path(__file__).resolve().parent.parent
JSONL_FILE = BASE_DIR / "VEA" / "vea_catalogo_v4.jsonl"
SESSION_FILE = BASE_DIR / "VEA" / "vea_session.json"
ERROR_DIR = BASE_DIR / "debug_errors"

if not ERROR_DIR.exists():
    ERROR_DIR.mkdir()

async def main():
    # Tomamos 10 productos de prueba
    urls = []
    with open(JSONL_FILE, "r", encoding="utf-8") as f:
        for line in f:
            p = json.loads(line)
            if p.get("available") is True and p.get("link"):
                urls.append((p["id"], p["link"]))
            if len(urls) >= 10:
                break

    print(f"Probando {len(urls)} productos...")

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=False) # VISIBLE para ver qué pasa
        storage = str(SESSION_FILE) if SESSION_FILE.exists() else None
        context = await browser.new_context(
            viewport={'width': 1200, 'height': 800},
            storage_state=storage
        )
        
        page = await context.new_page()

        for i, (pid, url) in enumerate(urls):
            print(f"\n[{i+1}/10] Analizando ID: {pid}...")
            try:
                # Usamos 'commit' para ser rápidos
                response = await page.goto(url, wait_until="commit", timeout=10000)
                status = response.status if response else "Sin Respuesta"
                print(f"   Status HTTP: {status}")
                
                if status in [403, 429]:
                    print(f"   🚫 BLOQUEO HTTP {status}")
                    await page.screenshot(path=ERROR_DIR / f"error_{pid}_http.png")
                    continue

                # Esperar al popup o al precio
                try:
                    selector = "div#priceContainer, div[class*='sellingPriceValue']"
                    await page.wait_for_selector(selector, state="attached", timeout=5000)
                    print(f"   ✅ Precio cargado.")
                except Exception as e:
                    print(f"   ❌ TIMEOUT esperando el precio. Guardando evidencia...")
                    
                    html = await page.content()
                    (ERROR_DIR / f"error_{pid}.html").write_text(html, encoding="utf-8")
                    await page.screenshot(path=ERROR_DIR / f"error_{pid}.png")
                    
                    # Revisar si hay Akamai
                    if "Akamai" in html or "Access Denied" in html:
                        print(f"   🚨 ¡Firma de Akamai detectada en el HTML!")
                    else:
                        print(f"   ⚠️ El HTML no tiene firma de Akamai. Puede ser un popup o un error de carga.")

            except Exception as e:
                print(f"   💥 Error crítico de navegación: {e}")
                await page.screenshot(path=ERROR_DIR / f"error_{pid}_crash.png")
            
            await asyncio.sleep(2) # Pausa entre productos

        await browser.close()

if __name__ == "__main__":
    asyncio.run(main())