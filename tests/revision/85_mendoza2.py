"""Sonda 6: el precio de la ficha para un cliente de Mendoza, de la forma real.

La sonda anterior no encontro el input de codigo postal porque el modal de
"metodo de entrega" no esta montado hasta que se hace clic en el lugar correcto.
Aca se busca el boton por su texto exacto, se espera el campo y se carga 5501.
Despues se relee el precio.

Si el precio NO cambia con la sucursal, entonces 3465 es el precio publico y
nuestro 1887.30 viene de la tabla de precios del carrito, que NO es lo que ve
el cliente.
"""
import asyncio
import json

URL = "https://www.carrefour.com.ar/nestle-chocolate-con-mani-90-grs-679742/p"


async def main():
    from playwright.async_api import async_playwright

    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        ctx = await b.new_context(
            locale="es-AR",
            timezone_id="America/Argentina/Buenos_Aires",
            user_agent=("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                        "AppleWebKit/537.36 (KHTML, like Gecko) "
                        "Chrome/120.0.0.0 Safari/537.36"),
        )
        pg = await ctx.new_page()
        await pg.goto(URL, wait_until="domcontentloaded", timeout=90000)
        await pg.wait_for_timeout(10000)

        async def leer():
            return await pg.evaluate("""() => {
                const t = document.body.innerText;
                const m = t.match(/\\$\\s*([\\d.]+,\\d\\d)\\s*\\nc\\/u/);
                const m2 = t.match(/\\$\\s*([\\d.]+,\\d\\d)\\s*\\nPrecio sin Impuestos/);
                return {cu: m ? m[1] : null, tachado: m2 ? m2[1] : null};
            }""")

        base = await leer()
        print(f"ANTES: c/u={base['cu']}  tachado={base['tachado']}")

        # abrir el modal de entrega buscando el texto exacto
        abierto = await pg.evaluate("""() => {
            const todos = [...document.querySelectorAll('button, a, div, span')];
            const el = todos.find(e => /ELEGÍ TU MÉTODO DE ENTREGA/i.test(e.innerText || '')
                                        && (e.innerText||'').length < 60);
            if (el) { el.click(); return el.innerText.trim().slice(0,40); }
            return null;
        }""")
        print(f"modal: {abierto}")
        await pg.wait_for_timeout(4000)

        # que aparecio en pantalla
        txt = await pg.evaluate("""() => {
            const t = document.body.innerText;
            const i = t.search(/c[oó]digo postal|Ingres[aá] tu|Sucursal|entrega/i);
            return i >= 0 ? t.slice(i, i + 400) : t.slice(0, 400);
        }""")
        print("\nlo que muestra el modal:")
        print(txt[:400])

        # inputs presentes AHORA
        ins = await pg.evaluate("""() => [...document.querySelectorAll('input')].map(i => ({
            ph: i.placeholder || '', name: i.name || '', id: i.id || '',
            tipo: i.type, visible: i.getBoundingClientRect().width > 0
        }))""")
        print(f"\ninputs ({len(ins)}):")
        for i in ins:
            if i["visible"]:
                print(f"   visible: ph='{i['ph'][:40]}' name='{i['name'][:20]}' id='{i['id'][:20]}'")

        # intentar el input visible que no sea el buscador
        hecho = await pg.evaluate("""() => {
            const cand = [...document.querySelectorAll('input')].filter(i => {
                const r = i.getBoundingClientRect();
                if (r.width === 0) return false;
                return !/busc/i.test(i.placeholder || '');
            });
            if (!cand.length) return {ok: false};
            const i = cand[0];
            i.focus();
            i.value = '5501';
            i.dispatchEvent(new Event('input', {bubbles: true}));
            i.dispatchEvent(new Event('change', {bubbles: true}));
            return {ok: true, ph: i.placeholder, name: i.name, id: i.id};
        }""")
        print(f"\ncargando 5501: {json.dumps(hecho, ensure_ascii=False)}")
        await pg.wait_for_timeout(2000)
        await pg.keyboard.press("Enter")
        await pg.wait_for_timeout(3000)

        # puede aparecer una lista de sucursales: elegir la primera
        elig = await pg.evaluate("""() => {
            const items = [...document.querySelectorAll('li, button, div, label')]
              .filter(e => /carrefour|hiper|market|sucursal|godoy|mendoza/i
                            .test((e.innerText||'').slice(0,80)) && (e.innerText||'').length < 120);
            if (items.length) { items[0].click(); return items[0].innerText.trim().slice(0,70); }
            return null;
        }""")
        print(f"sucursal elegida: {elig}")
        await pg.wait_for_timeout(8000)

        despues = await leer()
        print(f"\nDESPUES: c/u={despues['cu']}  tachado={despues['tachado']}")

        txt2 = await pg.evaluate("() => document.body.innerText.slice(0, 900)")
        for kw in ("Mendoza", "5501", "Godoy", "0029", "retiro", "Retiro", "Entrega"):
            if kw in txt2:
                print(f"   ahora menciona {kw!r}")

        await pg.screenshot(path=r"D:\Escritorio\MARKETMAX\tests\revision\85_mendoza2.png")
        await ctx.close()
        await b.close()

    print("\n" + "=" * 70)
    if base["cu"] == despues["cu"]:
        print(f"  El precio NO cambia al elegir sucursal: siempre {base['cu']}.")
        print("  => El precio publico es 3.465 y nuestro 1.887,30 es incorrecto.")
    else:
        print(f"  El precio SI cambia: {base['cu']} -> {despues['cu']}.")
        print("  => 1.887,30 podria ser el correcto para Mendoza.")


asyncio.run(main())
