"""Prueba el carrito completo en la pagina con los dos productos del usuario."""
import asyncio
import sys

sys.stdout.reconfigure(encoding="utf-8")
URL = "http://127.0.0.1:3000/"
EANS = ["7500435204026", "7798184583022"]


async def main():
    from playwright.async_api import async_playwright
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        ctx = await b.new_context(viewport={"width": 1500, "height": 1000})
        await ctx.add_init_script(
            "localStorage.setItem('marketmax_invitado','1')")
        pg = await ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)

        await pg.goto(URL, wait_until="domcontentloaded", timeout=60000)
        await pg.wait_for_timeout(5000)

        # Calcular en la pagina, con el mismo endpoint que usa el carrito.
        detalle = await pg.evaluate("""async (eans) => {
            const res = await fetch('/api/cart/calcular', {
                method: 'POST', headers: {'Content-Type':'application/json'},
                body: JSON.stringify({items: eans.map(e => ({ean: e}))})
            });
            return res.json();
        }""", EANS)

        print("detalle recibido:", len(detalle.get("detalle", [])), "productos")
        for it in detalle.get("detalle", []):
            print(f"  {it['ean']}: paga {it['precio_compra']} en {it['unidad_compra']}"
                  f" | ahorro {it['ahorro']}")

        # Armar el carrito con los datos reales.
        nombres = {"7500435204026": "Maquina Afeitar Venus Intima",
                   "7798184583022": "Limpiador Concentrado Multimax Vidrios"}
        items = [{"ean": it["ean"], "nombre": nombres[it["ean"]],
                  "precio": it["precio_compra"], "links": {}, "cantidad": 1,
                  "promo": None, "verificado": None, "motivo": None}
                 for it in detalle["detalle"] if "precio_compra" in it]

        await pg.evaluate("(items) => localStorage.setItem('mm_carrito', JSON.stringify(items))",
                          items)
        await pg.reload(wait_until="domcontentloaded")
        await pg.wait_for_timeout(5000)
        await pg.evaluate("() => abrirCarrito()")
        await pg.wait_for_timeout(3500)

        texto = await pg.evaluate(
            "() => document.getElementById('cart-foot').innerText")
        print("\n--- pie del carrito ---")
        print(texto)

        await pg.screenshot(path=r"D:\Escritorio\MARKETMAX\tests\revision\carrito.png")
        print("\nerrores:", errs[:4] if errs else "(ninguno)")
        await b.close()


asyncio.run(main())
