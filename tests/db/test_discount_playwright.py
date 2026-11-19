import asyncio
import re
import json
from pathlib import Path
from playwright.async_api import async_playwright

# --- CONFIGURACIÓN ---
BASE_DIR = Path(__file__).resolve().parent.parent
JSONL_FILE = BASE_DIR / "VEA" / "vea_catalogo_v4.jsonl"

# Buscamos el Tostador en nuestro JSONL
PRODUCTO_BUSCAR = "Tostador Manual Aluminio 1 Un Ilko"
pid = None
precio_original = None
url_producto = None

with open(JSONL_FILE, "r", encoding="utf-8") as f:
    for line in f:
        p = json.loads(line)
        if PRODUCTO_BUSCAR in p["name"]:
            pid = p["id"]
            precio_original = p.get("price")
            url_producto = p.get("link")
            break

if not url_producto:
    print(f"❌ No se encontró el producto '{PRODUCTO_BUSCAR}' en el JSONL.")
    exit()

async def run():
    print(f"1. Producto encontrado: {PRODUCTO_BUSCAR}")
    print(f"   ID: {pid}")
    print(f"   Precio de Lista (JSONL): ${precio_original}")
    print(f"   URL: {url_producto}\n")
    
    print("2. Abriendo Playwright para extraer el precio real...")
    
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page()
        
        # Bloqueamos imágenes y CSS para que vuele
        await page.route("**/*", lambda route: route.abort() 
            if route.request.resource_type in ["image", "stylesheet", "font", "media"] 
            else route.continue_())
            
        try:
            await page.goto(url_producto, wait_until="domcontentloaded", timeout=10000)
            await page.wait_for_selector("#priceContainer", timeout=5000)
            
            # Extraemos el texto (ej: "$8.994")
            precio_texto = await page.locator("#priceContainer").first.inner_text()
            
            # Limpiamos el texto para convertirlo a número
            precio_limpio_str = re.sub(r'[^\d]', '', precio_texto)
            precio_final = float(precio_limpio_str)
            
            print(f"3. ¡Precio extraído de la web!: {precio_texto} (${precio_final})\n")
            
            # Calculamos el descuento
            if precio_original and precio_final < precio_original:
                descuento_pesos = precio_original - precio_final
                porcentaje = (descuento_pesos / precio_original) * 100
                
                print("=======================================")
                print("✅ ¡DESCUENTO ENCONTRADO CON ÉXITO!")
                print("=======================================")
                print(f"Precio Lista:  ${precio_original}")
                print(f"Precio Final:  ${precio_final}")
                print(f"Descuento:     ${descuento_pesos:.2f} (-{porcentaje:.1f}%)")
                print("=======================================")
            elif precio_final == precio_original:
                print("⚠️ El precio de la web es igual al del JSONL. No hay descuento hoy.")
            else:
                print("⚠️ El precio de la web es MÁS CARO que el del JSONL. (Revisar)")
                
        except Exception as e:
            print(f"❌ Error al extraer el precio: {e}")
            
        finally:
            await browser.close()

if __name__ == "__main__":
    asyncio.run(run())