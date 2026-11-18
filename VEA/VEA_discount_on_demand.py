"""VEA_discount_on_demand.py — Opción C (temporal).

Obtiene el precio FINAL con descuento de UN producto en vivo (Playwright
+ sesión logueada) y actualiza SQLite.

Uso:
  python VEA_discount_on_demand.py <id_o_ean>
  python VEA_discount_on_demand.py 142027          # por productId
  python VEA_discount_on_demand.py 7791696011113   # por EAN
"""
import asyncio
import json
import re
import sqlite3
import sys
from datetime import datetime
from pathlib import Path
from playwright.async_api import async_playwright

BASE_DIR = Path(__file__).resolve().parent.parent
JSONL_FILE = BASE_DIR / "VEA" / "vea_catalogo_v4.jsonl"
SESSION_FILE = BASE_DIR / "VEA" / "vea_session.json"
DB_FILE = BASE_DIR / "db" / "marketmax.db"

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")

async def get_live_price(url):
    if not SESSION_FILE.exists():
        print("⚠️ No hay vea_session.json — corré save_vea_session.py primero.")
        return None, None
    state = json.loads(SESSION_FILE.read_text(encoding="utf-8"))
    nombres = [c["name"] for c in state.get("cookies", [])]
    if "VtexIdclientAutCookie" not in nombres:
        print("⚠️ La sesión NO está logueada — corré save_vea_session.py y logueate.")
        return None, None

    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=True,
            args=["--blink-settings=imagesEnabled=false", "--disable-gpu"],
        )
        context = await browser.new_context(
            viewport={"width": 800, "height": 600},
            user_agent=UA,
            storage_state=str(SESSION_FILE),
        )
        await context.route(
            "**/*",
            lambda r: r.abort() if r.request.resource_type in ["image", "stylesheet", "font", "media"] else r.continue_(),
        )
        page = await context.new_page()
        try:
            await page.goto(url, wait_until="domcontentloaded", timeout=15000)

            # Cerrar popup de suscripción si aparece
            try:
                btn = page.locator('button:has-text("Ahora no")').first
                if await btn.is_visible(timeout=1500):
                    await btn.click()
                    await asyncio.sleep(0.5)
            except Exception:
                pass

            await page.wait_for_selector("#priceContainer", state="attached", timeout=10000)
            bloque = page.locator("#priceContainer").locator("xpath=../../..")
            texto = await bloque.inner_text()

            vals = []
            for s in re.findall(r"\$([0-9.,]+)", texto):
                limpio = s.replace(".", "").replace(",", ".")
                try:
                    vals.append(float(limpio))
                except Exception:
                    pass

            if len(vals) >= 2:
                venta, lista = min(vals), max(vals)
                desc = None
                if lista > venta:
                    desc = f"-{int((lista - venta) / lista * 100)}%"
                return venta, desc
            elif len(vals) == 1:
                return vals[0], None
        except Exception as e:
            print(f"  Error: {e}")
        finally:
            await browser.close()
    return None, None

def main():
    if len(sys.argv) < 2:
        print("Uso: python VEA_discount_on_demand.py <id_o_ean>")
        return
    arg = sys.argv[1]

    producto = None
    with open(JSONL_FILE, encoding="utf-8") as f:
        for line in f:
            p = json.loads(line)
            if p.get("id") == arg or p.get("ean") == arg:
                producto = p
                break

    if not producto:
        print(f"❌ No encontré '{arg}' en vea_catalogo_v4.jsonl")
        return

    ean = producto.get("ean")
    if not ean:
        print("❌ El producto no tiene EAN, no puedo actualizar la DB.")
        return

    print(f"Producto: {producto['name']}")
    print(f"Precio actual en DB: ${producto.get('price')}")
    print("Consultando precio vivo...")

    venta, desc = asyncio.run(get_live_price(producto["link"]))
    if venta is None:
        print("❌ No se pudo obtener el precio (¿sesión vencida?).")
        return

    print(f"✅ Precio vivo: ${venta:,.2f} | Descuento: {desc or 'sin descuento'}")

    con = sqlite3.connect(DB_FILE)
    con.execute(
        "UPDATE products SET vea_price=?, vea_discount=?, updated_at=? WHERE ean=?",
        (venta, desc, datetime.now().isoformat(timespec="seconds"), ean),
    )
    con.commit()
    con.close()
    print("✅ DB actualizada. Reiniciá Node para verlo en la página.")

if __name__ == "__main__":
    main()