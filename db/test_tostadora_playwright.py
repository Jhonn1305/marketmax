import asyncio
import json
import re
from pathlib import Path
from playwright.async_api import async_playwright

BASE_DIR = Path(__file__).resolve().parent.parent
JSONL_FILE = BASE_DIR / "VEA" / "vea_catalogo_v4.jsonl"

async def main():
    tostador = None
    with open(JSONL_FILE, "r", encoding="utf-8") as f:
        for line in f:
            p = json.loads(line)
            if "Tostador Manual Aluminio 1 Un Ilko" in p.get("name", ""):
                tostador = p
                break

    url = tostador["link"]
    print(f"1. Producto: {tostador['name']}\n")

    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=True,
            args=['--disable-gpu', '--disable-dev-shm-usage', '--no-sandbox', '--blink-settings=imagesEnabled=false']
        )
        context = await browser.new_context(viewport={'width': 800, 'height': 600})
        await context.route("**/*", lambda route: route.abort() 
            if route.request.resource_type in ["image", "stylesheet", "font", "media"] 
            else route.continue_())
            
        page = await context.new_page()

        try:
            print("2. Navegando a la página...")
            await page.goto(url, wait_until="domcontentloaded", timeout=10000)
            await page.wait_for_selector("#priceContainer", timeout=5000)

            # 🔥 LA SOLUCIÓN: Capturamos el texto de TODA la columna derecha donde está el precio
            # Subimos 3 niveles desde el #priceContainer para agarrar todo el bloque
            price_block = page.locator("#priceContainer").locator("xpath=../../..")
            texto_completo = await price_block.inner_text()
            
            print(f"\n--- Texto crudo del bloque de precios ---")
            print(texto_completo)
            print("-----------------------------------------\n")

            # Extraemos todos los números que tengan formato de precio ($XX.XXX,XX)
            precios_encontrados = re.findall(r'\$([0-9.,]+)', texto_completo)
            
            # Limpiamos los formatos: "11.242,5" -> 11242.5
            precios_float = []
            for p_str in precios_encontrados:
                limpio = p_str.replace(".", "").replace(",", ".")
                try:
                    precios_float.append(float(limpio))
                except:
                    pass

            print(f"Precios detectados en el bloque: {precios_float}")

            if len(precios_float) >= 2:
                # El más bajo es el de venta, el más alto es el de lista
                precio_venta = min(precios_float)
                precio_lista = max(precios_float)
                
                print(f"\n=== RESULTADO FINAL ===")
                print(f"Precio de Venta (Web):  ${precio_venta}")
                print(f"Precio de Lista (Web):  ${precio_lista}")
                
                if precio_lista > precio_venta:
                    descuento_pesos = precio_lista - precio_venta
                    porcentaje = int((descuento_pesos / precio_lista) * 100)
                    print(f"✅ ¡Descuento del -{porcentaje}% detectado!")
            else:
                print("⚠️ No se encontraron suficientes precios en el bloque.")

        except Exception as e:
            print(f"❌ Error: {e}")
            
        finally:
            await browser.close()

if __name__ == "__main__":
    asyncio.run(main())