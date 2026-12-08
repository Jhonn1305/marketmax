"""Prueba la vista Exclusivos en la pagina real: destilda supers y verifica."""
import asyncio
import sys

sys.stdout.reconfigure(encoding="utf-8")
URL = "http://127.0.0.1:3000/"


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

        await pg.goto(URL, wait_until="domcontentloaded", timeout=60000)
        await pg.wait_for_timeout(5000)

        # Activar la vista Exclusivos.
        await pg.evaluate("""() => {
            const b = [...document.querySelectorAll('button')]
                .find(x => x.textContent.trim() === 'Exclusivos');
            if (b) b.click();
        }""")
        await pg.wait_for_timeout(3000)

        async def estado(etiqueta):
            n = await pg.evaluate("""() => {
                const trs = [...document.querySelectorAll('#rows tr')];
                let multi = 0, uno = 0;
                for (const tr of trs) {
                    // Los links de super que aparecen en la fila.
                    const links = tr.querySelectorAll('a.link-super').length;
                    if (links > 1) multi++; else uno++;
                }
                return {filas: trs.length, multi, uno,
                        texto: (document.querySelector('#rows').innerText.match(
                          /[\\d.]+\\s+resultado/i) || [''])[0]};
            }""")
            print(f"  {etiqueta:<26} filas={n['filas']:<3} "
                  f"con 2+ supers={n['multi']:<3} con 1={n['uno']}")
            return n

        print("--- Exclusivos, todos tildados ---")
        await estado("todos")

        # Destildar todo menos VEA.
        await pg.evaluate("""() => {
            for (const s of ['coto', 'jumbo', 'carrefour', 'atomo']) {
                const cb = document.querySelector(`input[onchange*="'${s}'"]`);
                if (cb && cb.checked) { cb.checked = false; cb.dispatchEvent(new Event('change')); }
            }
        }""")
        await pg.wait_for_timeout(3500)
        print("--- Exclusivos, solo VEA ---")
        r = await estado("solo VEA")

        print("\nerrores:", errs[:3] if errs else "(ninguno)")
        await b.close()


asyncio.run(main())
