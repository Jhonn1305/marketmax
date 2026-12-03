"""Sonda 5: DEFINITIVA. Que precio ve un cliente de Mendoza en la ficha.

Se abre la ficha con el navegador, se elige la sucursal de Mendoza como
cualquier persona haria, y se lee el precio de la PANTALLA. Despues se compara
con:
  - la simulacion de carrito con CP 5501 (4194 / 1887.30)
  - la simulacion sin CP                    (7700 / 3465)
  - el catalogo sc=1                        (3465)

Si la pantalla dice 3465, nuestra base esta mal.
Si dice 1887.30, nuestra base esta bien y es la web la que muestra otra cosa
hasta que elegis la sucursal.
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
            geolocation={"latitude": -32.8895, "longitude": -68.8458},  # Godoy Cruz
            permissions=["geolocation"],
            user_agent=("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                        "AppleWebKit/537.36 (KHTML, like Gecko) "
                        "Chrome/120.0.0.0 Safari/537.36"),
        )
        pg = await ctx.new_page()
        print("abriendo ficha...")
        await pg.goto(URL, wait_until="domcontentloaded", timeout=90000)
        await pg.wait_for_timeout(12000)

        async def precio():
            return await pg.evaluate("""() => {
                const t = document.body.innerText;
                // los tres numeros de la ficha
                const m = t.match(/\\$\\s*([\\d.]+,\\d\\d)\\s*\\n?\\s*c\\/u/);
                const m2 = t.match(/\\$\\s*([\\d.]+,\\d\\d)\\s*\\n?\\s*\\n?\\s*Precio sin Impuestos/);
                const cont = document.querySelector('[class*="sellingPrice"], [class*="price"]');
                return {
                    con_descuento: m ? m[1] : null,
                    tachado: m2 ? m2[1] : null,
                    bloque: cont ? cont.innerText.slice(0, 120) : null
                };
            }""")

        print("\n" + "=" * 74)
        print("A) SIN ELEGIR SUCURSAL (lo que ve alguien de afuera)")
        print("=" * 74)
        p1 = await precio()
        print(f"   con descuento: $ {p1['con_descuento']}")
        print(f"   sin descuento: $ {p1['tachado']}")

        # ---- elegir metodo de entrega ----
        print("\n" + "=" * 74)
        print("B) ELIGIENDO ENTREGA EN MENDOZA (CP 5501)")
        print("=" * 74)
        abierto = await pg.evaluate("""() => {
            const els = [...document.querySelectorAll('button, a, div')]
              .filter(e => /m[eé]todo de entrega|Disponibilidad de entrega|c[oó]digo postal/i
                            .test((e.innerText||'').slice(0,60)));
            if (els.length) { els[0].click(); return els[0].innerText.slice(0,50); }
            return null;
        }""")
        print(f"   click en: {abierto}")
        await pg.wait_for_timeout(3000)

        # buscar el input de codigo postal
        puesto = await pg.evaluate("""() => {
            const ins = [...document.querySelectorAll('input')]
              .filter(i => /postal|c[oó]digo|cp/i.test((i.placeholder||'') + (i.name||'') + (i.id||'')));
            if (!ins.length) return {ok:false, inputs: [...document.querySelectorAll('input')].map(i => i.placeholder||i.name).slice(0,6)};
            const i = ins[0];
            i.focus();
            i.value = '5501';
            i.dispatchEvent(new Event('input', {bubbles:true}));
            i.dispatchEvent(new Event('change', {bubbles:true}));
            return {ok:true, placeholder: i.placeholder};
        }""")
        print(f"   input de CP: {json.dumps(puesto, ensure_ascii=False)}")
        await pg.wait_for_timeout(1500)
        # Enter para confirmar
        await pg.keyboard.press("Enter")
        await pg.wait_for_timeout(6000)

        p2 = await precio()
        print(f"\n   con descuento: $ {p2['con_descuento']}")
        print(f"   sin descuento: $ {p2['tachado']}")

        # ---- comparar tambien con lo que dice el texto de entrega ----
        txt = await pg.evaluate("() => document.body.innerText.slice(0, 1200)")
        for kw in ("Mendoza", "5501", "Godoy", "sucursal", "Sucursal", "retiro", "Retiro"):
            if kw in txt:
                print(f"   la pagina menciona {kw!r}")

        await pg.screenshot(path=r"D:\Escritorio\MARKETMAX\tests\revision\84_ficha_mendoza.png")
        await ctx.close()
        await b.close()

    print("\n" + "=" * 74)
    print("CONCLUSION")
    print("=" * 74)
    print(f"   web sin sucursal : {p1['con_descuento']}")
    print(f"   web con 5501     : {p2['con_descuento']}")
    print(f"   carrito CP 5501  : 1.887,30   <- lo que guardamos")
    print(f"   carrito sin CP   : 3.465,00")


asyncio.run(main())
