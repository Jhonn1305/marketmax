"""Verifica favoritos, carrito y que el SKU ya no aparezca."""
import asyncio
import sys

sys.stdout.reconfigure(encoding="utf-8")
URL = "http://127.0.0.1:3000/"


async def main():
    from playwright.async_api import async_playwright
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        ctx = await b.new_context(viewport={"width": 1500, "height": 900})
        await ctx.add_init_script(
            "localStorage.setItem('marketmax_invitado','1')")
        pg = await ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)

        await pg.goto(URL, wait_until="domcontentloaded", timeout=60000)
        await pg.wait_for_timeout(5000)
        r = await pg.evaluate("""async () => {
            const u = 'verif_' + Date.now();
            const body = JSON.stringify({username: u, password: 'verif123456'});
            const H = {'Content-Type': 'application/json'};
            let res = await fetch('/api/register', {method:'POST', headers:H, body});
            if (!res.ok) res = await fetch('/api/login', {method:'POST', headers:H, body});
            const d = await res.json();
            if (d.token) localStorage.setItem('marketmax_token', d.token);
            return d.token ? 'ok' : JSON.stringify(d);
        }""")
        print("login:", r)
        await pg.reload(wait_until="domcontentloaded")
        await pg.wait_for_timeout(6000)

        # --- SKU no presente ---
        txt = await pg.evaluate(
            "() => document.body.innerText.length ? document.body.innerText : ''")
        print("SKU en la pagina:", "SI (mal)" if "SKU " in txt else "no aparece (bien)")

        # --- Favorito: ida y vuelta ---
        print("\n--- favoritos ---")
        for i in range(2):
            estado = await pg.evaluate("""() => new Promise(res => {
                const s = document.querySelector('#rows .star');
                const antes = s.classList.contains('active');
                s.click();
                setTimeout(() => res({
                    activo: s.classList.contains('active'),
                    antes,
                    enLista: watchlistCache.includes(s.dataset.estrella)
                }), 900);
            })""")
            print(f"  clic {i+1}: antes={estado['antes']} ahora={estado['activo']} "
                  f"en lista={estado['enLista']}")

        # El servidor se entera?
        n = await pg.evaluate("""async () => {
            const r = await fetch('/api/watchlist', { headers: authHeaders() });
            const d = await r.json();
            return Array.isArray(d) ? d.length : 'error';
        }""")
        print(f"  el servidor tiene {n} favoritos")

        # --- Carrito ---
        print("\n--- carrito ---")
        for i in range(2):
            est = await pg.evaluate("""() => new Promise(res => {
                const b = document.querySelector('#rows button.btn-add');
                const antes = b.classList.contains('en-carrito');
                b.click();
                setTimeout(() => res({
                    enCarrito: b.classList.contains('en-carrito'),
                    antes,
                    cantidad: carrito.length
                }), 400);
            })""")
            print(f"  clic {i+1}: antes={est['antes']} ahora={est['enCarrito']} "
                  f"carrito={est['cantidad']}")

        print("\nerrores:", errs[:4] if errs else "(ninguno)")
        await b.close()


asyncio.run(main())
