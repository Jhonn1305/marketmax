import asyncio
import json
import os
import sys
from datetime import datetime
from pathlib import Path
from playwright.async_api import async_playwright

BASE_DIR = Path(__file__).resolve().parent.parent
JSONL_FILE = BASE_DIR / "VEA" / "vea_catalogo_v4.jsonl"
SESSION_FILE = BASE_DIR / "VEA" / "vea_session.json"

def ts(): return datetime.now().strftime("%H:%M:%S")

async def main():
    print("1. Buscando un producto de prueba en el JSONL...")
    url_prueba = None
    with open(JSONL_FILE, "r", encoding="utf-8") as f:
        for line in f:
            p = json.loads(line)
            if p.get("available") is True and p.get("link"):
                url_prueba = p["link"]
                print(f"   Producto elegido: {p['name']}")
                print(f"   URL: {url_prueba}")
                break

    if not url_prueba:
        print("❌ No se encontró ningún producto.")
        return

    print("\n2. Lanzando Playwright en modo VISIBLE...")
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=False)
        
        storage = str(SESSION_FILE) if SESSION_FILE.exists() else None
        print(f"3. Usando sesión guardada: {'SÍ' if storage else 'NO'}")
        
        context = await browser.new_context(
            viewport={'width': 1200, 'height': 800},
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            storage_state=storage
        )
        
        page = await context.new_page()
        
        print("4. Navegando a la página...")
        try:
            response = await page.goto(url_prueba, wait_until="domcontentloaded", timeout=15000)
            print(f"   ✅ HTTP Status: {response.status if response else 'Desconocido'}")
            
            # 🔥 PASO 1: CERRAR EL POPUP DE SUSCRIPCIÓN
            print("5. Buscando popup de suscripción...")
            try:
                # Buscamos el botón "Ahora no" o cualquier botón de cierre común
                btn_cerrar = page.locator('button:has-text("Ahora no")').first
                if await btn_cerrar.is_visible(timeout=2000):
                    print("   ⚠️ Popup detectado. Haciendo clic en 'Ahora no'...")
                    await btn_cerrar.click()
                    await asyncio.sleep(1) # Le damos 1s a React para reaccionar
                else:
                    print("   ✅ No hay popup visible.")
            except Exception:
                print("   ✅ No se detectó popup (o tardó demasiado en aparecer).")

            # 🔥 PASO 2: ESPERAR A QUE EL PRECIO SE RENDERICE
            print("6. Esperando a que el precio aparezca en el DOM...")
            # Usamos un selector múltiple por si #priceContainer falla
            selector = "div#priceContainer, div[class*='sellingPriceValue']"
            
            try:
                await page.wait_for_selector(selector, state="attached", timeout=5000)
                print("   ✅ Selector de precio encontrado.")
            except Exception:
                print("   ❌ El selector sigue sin aparecer después de cerrar el popup.")

            # 🔥 PASO 3: EXTRAER CON JAVASCRIPT
            print("7. Extrayendo precios...")
            precios_js = await page.evaluate("""
                () => {
                    // Buscamos el contenedor del precio o su clase de respaldo
                    const el = document.querySelector('#priceContainer') || document.querySelector('[class*="sellingPriceValue"]');
                    if (!el) return [];
                    
                    // Subimos 3 niveles para capturar precio de lista y de venta juntos
                    let parent = el.parentElement.parentElement.parentElement;
                    let text = parent ? parent.innerText : el.innerText;
                    
                    // Buscamos todos los $XX.XXX,XX
                    let matches = text.match(/\\$([0-9.,]+)/g);
                    if (!matches) return [];
                    
                    // Convertimos a números flotantes
                    return matches.map(m => parseFloat(m.replace('$', '').replace(/\\./g, '').replace(',', '.')));
                }
            """)
            
            if precios_js:
                print(f"   🎉 ¡Precios extraídos!: {precios_js}")
                print(f"   👉 Precio de venta (min): ${min(precios_js)}")
            else:
                print("   ❌ No se encontraron números de precio en el bloque extraído.")

            print("\n8. Tomando captura de pantalla...")
            screenshot_path = BASE_DIR / "debug_vea_screenshot.png"
            await page.screenshot(path=screenshot_path)
            print(f"   📸 Captura guardada en: {screenshot_path}")
            
            print("\n   (Dejando el navegador abierto 10 segundos para inspección...)")
            await asyncio.sleep(10)
            
        except Exception as e:
            print(f"\n❌ Error crítico en Playwright: {e}")
            
        finally:
            await browser.close()

if __name__ == "__main__":
    asyncio.run(main())