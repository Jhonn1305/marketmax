# captura_teaser.py
import asyncio
from pathlib import Path
from playwright.async_api import async_playwright

BASE_DIR = Path(__file__).resolve().parent
SESSION_FILE = BASE_DIR / "VEA" / "vea_session.json"
URL = "https://www.vea.com.ar/tostador-ilko-121001-aluminio-negro-y-plateado/p"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
KEYS = ("teaser", "promotional", "art coccion", "ofertas", "-25", "PercentualDiscount")

async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        ctx = await browser.new_context(user_agent=UA, storage_state=str(SESSION_FILE))
        page = await ctx.new_page()
        hits = []
        def on_resp(r):
            if r.request.resource_type not in ("xhr", "fetch"):
                return
            async def grab():
                try:
                    b = (await r.body()).decode("utf-8", "replace")
                    if any(k in b.lower() for k in KEYS):
                        hits.append((r.url, b[:600]))
                except Exception:
                    pass
            asyncio.create_task(grab())
        page.on("response", on_resp)
        await page.goto(URL, wait_until="domcontentloaded", timeout=30000)
        await page.wait_for_selector("#priceContainer", timeout=10000)
        await asyncio.sleep(5)
        print(f"\n=== {len(hits)} XHR con la regla ===")
        for u, b in hits:
            print(f"\nURL: {u}\nBODY: {b}")
        await browser.close()

asyncio.run(main())