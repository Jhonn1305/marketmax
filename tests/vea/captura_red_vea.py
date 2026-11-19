"""captura_red_vea.py — captura los XHR del PDP y encuentra cuál devuelve $11.242,5 (-25%).

Corré con Playwright: carga el Tostador y registra toda respuesta xhr/fetch que contenga
"11242". Si alguna la contiene, ese endpoint es la fuente del descuento y lo replicamos
con curl_cffi. Si ninguna, el -25% se calcula 100% client-side y solo Playwright lo ve.

OJO: BASE_DIR usa .parent (este script va en la RAIZ de MARKETMAX, junto a config.json).
"""
import asyncio
import json
from pathlib import Path
from playwright.async_api import async_playwright

BASE_DIR = Path(__file__).resolve().parent
SESSION_FILE = BASE_DIR / "VEA" / "vea_session.json"
URL = "https://www.vea.com.ar/tostador-ilko-121001-aluminio-negro-y-plateado/p"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")

async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True, args=["--blink-settings=imagesEnabled=false"])
        context = await browser.new_context(
            viewport={"width": 800, "height": 600},
            user_agent=UA,
            storage_state=str(SESSION_FILE) if SESSION_FILE.exists() else None,
        )
        page = await context.new_page()

        hits = []
        def on_response(resp):
            if resp.request.resource_type not in ("xhr", "fetch"):
                return
            url = resp.url
            if any(x in url for x in ["google", "facebook", "hotjar", "doubleclick", "sentry", "clarity", "tiktok"]):
                return
            async def grab():
                try:
                    body = (await resp.body()).decode("utf-8", "replace")
                    if "11242" in body or "11.242" in body:
                        hits.append((url, body[:500]))
                except Exception:
                    pass
            asyncio.create_task(grab())

        page.on("response", on_response)
        await page.goto(URL, wait_until="domcontentloaded", timeout=30000)
        try:
            await page.wait_for_selector("#priceContainer", timeout=10000)
        except Exception:
            pass
        await asyncio.sleep(4)  # dejar correr los XHR tardios

        print(f"\n=== {len(hits)} respuestas con '11242' ===")
        for url, body in hits:
            print(f"\nURL: {url}")
            print(f"Body: {body}")

        try:
            precio = await page.locator("#priceContainer").inner_text()
            print(f"\nPrecio visible en el DOM: {precio}")
        except Exception:
            pass

        await browser.close()

asyncio.run(main())
