import asyncio
import json
import time
import sys
from pathlib import Path
from playwright.async_api import async_playwright

BASE_DIR = Path(__file__).resolve().parent.parent
JSONL_FILE = BASE_DIR / "VEA" / "vea_catalogo_v4.jsonl"
SESSION_FILE = BASE_DIR / "VEA" / "vea_session.json"

async def main():
    urls = []
    with open(JSONL_FILE, "r", encoding="utf-8") as f:
        for line in f:
            p = json.loads(line)
            if p.get("available") is True and p.get("link"):
                urls.append(p["link"])
            if len(urls) >= 20:
                break

    print(f"Diagnóstico con {len(urls)} productos secuenciales (1 worker).\n")
    tiempos = []
    fallos = 0

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True, args=['--blink-settings=imagesEnabled=false'])
        context = await browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            storage_state=str(SESSION_FILE) if SESSION_FILE.exists() else None
        )
        await context.route("**/*", lambda r: r.abort() if r.request.resource_type in ["image","stylesheet","font","media"] else r.continue_())
        page = await context.new_page()

        for i, url in enumerate(urls):
            t0 = time.time()
            try:
                await page.goto(url, wait_until="commit", timeout=20000)
                t_goto = time.time() - t0
                
                # Cerrar popup si existe
                try:
                    btn = page.locator('button:has-text("Ahora no")').first
                    if await btn.is_visible(timeout=800):
                        await btn.click()
                except:
                    pass
                
                selector = "div#priceContainer, div[class*='sellingPriceValue']"
                await page.wait_for_selector(selector, state="attached", timeout=20000)
                t_total = time.time() - t0
                
                tiempos.append((t_goto, t_total))
                print(f"  [{i+1:2d}/20] goto: {t_goto*1000:5.0f}ms | precio: {t_total*1000:5.0f}ms")
            except Exception as e:
                fallos += 1
                print(f"  [{i+1:2d}/20] ❌ FALLO: {type(e).__name__}")

        await browser.close()

    if tiempos:
        gotos = [t[0] for t in tiempos]
        totals = [t[1] for t in tiempos]
        print("\n" + "="*55)
        print("📊 RESULTADOS DEL DIAGNÓSTICO")
        print("="*55)
        print(f"Éxitos: {len(tiempos)}/20 | Fallos: {fallos}")
        print(f"goto     → min:{min(gotos)*1000:.0f}ms  avg:{sum(gotos)/len(gotos)*1000:.0f}ms  max:{max(gotos)*1000:.0f}ms")
        print(f"precio   → min:{min(totals)*1000:.0f}ms  avg:{sum(totals)/len(totals)*1000:.0f}ms  max:{max(totals)*1000:.0f}ms")
        print("="*55)
        print("\n💡 Recomendación de timeouts:")
        print(f"  Timeout página:   {int(max(gotos)*1500)}ms (1.5x el máximo medido)")
        print(f"  Timeout selector: {int(max(totals)*1300)}ms (1.3x el máximo medido)")
        print("\nSi avg es mucho mayor que min, la red o Akamai están lentos.")

if __name__ == "__main__":
    asyncio.run(main())