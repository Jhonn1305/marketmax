"""El Vaso: precio 4x3 en la tabla y descuento solo al cumplir la condicion."""
import asyncio
import sys

sys.stdout.reconfigure(encoding="utf-8")
URL = "http://127.0.0.1:3000/"
EAN = "7891155669333"


async def main():
    from playwright.async_api import async_playwright
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        ctx = await b.new_context(viewport={"width": 1600, "height": 1000})
        await ctx.add_init_script(
            "localStorage.setItem('marketmax_invitado','1')")
        pg = await ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)

        await pg.goto(URL, wait_until="domcontentloaded", timeout=60000)
        await pg.wait_for_timeout(5000)
        await pg.evaluate("() => localStorage.removeItem('mm_carrito')")
        await pg.reload(wait_until="domcontentloaded")
        await pg.wait_for_timeout(5000)

        # 1. La fila en la tabla.
        await pg.type("#q", "vaso valencia", delay=40)
        await pg.wait_for_timeout(3500)
        fila = await pg.evaluate("""() => {
            const tr = document.querySelector('#rows tr');
            if (!tr) return null;
            const tds = [...tr.querySelectorAll('td')];
            return {
                nombre: tr.querySelector('.col-producto')?.innerText.split('\\n')[0],
                precio: tds[2]?.innerText,
                promoGuardada: promoPorEan['""" + EAN + """'] || null,
            };
        }""")
        print("=== fila en la tabla ===")
        print(f"  {fila}")

        # 2. Agregar 1 unidad al carrito.
        print("\n=== carrito con 1 unidad ===")
        r = await pg.evaluate("""async (ean) => {
            carrito = [{ ean, nombre: 'Vaso T/l Valencia 395 Ml', precio: 6790,
                         links: {}, cantidad: 1, promo: promoPorEan[ean] || null,
                         verificado: null, motivo: null }];
            guardarCarrito();
            abrirCarrito();
            await new Promise(r => setTimeout(r, 2500));
            const body = document.getElementById('cart-body').innerText;
            const foot = document.getElementById('cart-foot').innerText;
            return {body, foot: foot.split('\\n').slice(0, 12).join(' | ')};
        }""", EAN)
        print("  body:", r["body"][:200].replace("\n", " | "))
        print("  foot:", r["foot"][:300])

        # 3. Cambiar a 4 unidades.
        print("\n=== carrito con 4 unidades ===")
        r4 = await pg.evaluate("""async (ean) => {
            carrito[0].cantidad = 4;
            guardarCarrito();
            renderCarrito();
            await new Promise(r => setTimeout(r, 2500));
            const body = document.getElementById('cart-body').innerText;
            const foot = document.getElementById('cart-foot').innerText;
            return {body, foot};
        }""", EAN)
        print("  body:", r4["body"][:260].replace("\n", " | "))
        print("  foot:", r4["foot"][:420].replace("\n", " | "))

        await pg.screenshot(path=r"D:\Escritorio\MARKETMAX\tests\revision\carrito_4x3.png")
        print("\nerrores:", errs[:4] if errs else "(ninguno)")
        await b.close()


asyncio.run(main())
