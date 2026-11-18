from playwright.sync_api import sync_playwright
import time

URL = "https://www.vea.com.ar/tostador-ilko-121001-aluminio-negro-y-plateado/p"

def run():
    with sync_playwright() as p:
        # Abrimos el navegador invisible
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        
        print(f"Abriendo {URL}...")
        page.goto(URL, wait_until="networkidle", timeout=30000)
        
        # Esperamos a que el div del precio aparezca
        try:
            page.wait_for_selector("#priceContainer", timeout=10000)
            # 🔥 USAMOS .first PARA AGARRAR SOLO EL PRECIO PRINCIPAL
            precio_texto = page.locator("#priceContainer").first.inner_text()
            print(f"\n✅ ¡Precio encontrado!: {precio_texto}")
        except Exception as e:
            print(f"\n❌ No se encontró el precio: {e}")
            
        browser.close()

if __name__ == "__main__":
    run()