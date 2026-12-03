"""Sonda 17: encontrar la sucursal "MAXI San Martin 169, Mendoza" de verdad.

Lo que ya se sabe:
  - `regions?postalCode=5501` devuelve 9 sellers, con nombres que no son todos
    de Mendoza ("Market Mar del Plata II", "Market Hurlingham").
  - Ninguno dice "San Martin 169".
  - El stock del carrito depende del codigo postal (33 en 5501, 50 en 1043).

La web tiene un selector de sucursal. Hay que ver QUE pide cuando el usuario
elige "MAXI San Martin 169". Se abre la pagina con el navegador, se abre el
selector de metodo de entrega, y se capturan las llamadas.

Y si el selector trae la lista de sucursales, se busca la de San Martin.
"""
import asyncio
import json
import re

URL = "https://www.carrefour.com.ar/"


async def main():
    from playwright.async_api import async_playwright

    capturas = []

    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        ctx = await b.new_context(
            locale="es-AR",
            timezone_id="America/Argentina/Buenos_Aires",
            geolocation={"latitude": -32.8895, "longitude": -68.8458},
            permissions=["geolocation"],
            user_agent=("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                        "AppleWebKit/537.36 (KHTML, like Gecko) "
                        "Chrome/120.0.0.0 Safari/537.36"),
        )
        pg = await ctx.new_page()

        async def guardar(r):
            u = r.url
            if not any(k in u.lower() for k in
                       ("region", "pickup", "seller", "store", "sucursal",
                        "shipping", "logistics", "checkout")):
                return
            try:
                cuerpo = await r.text()
            except Exception:
                return
            capturas.append((r.request.method, u, cuerpo))

        pg.on("response", guardar)
        await pg.goto(URL, wait_until="domcontentloaded", timeout=90000)
        await pg.wait_for_timeout(10000)

        # abrir el selector de entrega
        abierto = await pg.evaluate("""() => {
            const el = [...document.querySelectorAll('button,a,div,span')]
              .find(e => /ELEGÍ TU MÉTODO DE ENTREGA|método de entrega/i
                          .test((e.innerText||'')) && (e.innerText||'').length < 70);
            if (el) { el.click(); return el.innerText.trim().slice(0,50); }
            return null;
        }""")
        print(f"selector: {abierto}")
        await pg.wait_for_timeout(4000)

        # texto del modal / panel
        txt = await pg.evaluate("""() => {
            const t = document.body.innerText;
            const i = t.search(/c[oó]digo postal|sucursal|retiro|Entrega/i);
            return i >= 0 ? t.slice(i, i + 800) : t.slice(0, 800);
        }""")
        print("\n--- lo que muestra ---")
        print(txt[:700])

        # buscar la sucursal en el DOM
        hallado = await pg.evaluate("""() => {
            const out = [];
            for (const el of document.querySelectorAll('*')) {
                const t = (el.innerText || '');
                if (/San Mart[ií]n/i.test(t) && t.length < 200 && el.children.length === 0) {
                    out.push({tag: el.tagName, txt: t.slice(0, 120),
                              cls: (el.className||'').toString().slice(0,60)});
                }
            }
            return out.slice(0, 10);
        }""")
        print(f"\n--- elementos que dicen 'San Martin' ({len(hallado)}) ---")
        for h in hallado:
            print(f"  <{h['tag']} class='{h['cls']}'> {h['txt']!r}")

        print(f"\n--- llamadas capturadas ({len(capturas)}) ---")
        vistos = set()
        for m, u, c in capturas:
            k = u.split("?")[0]
            if k in vistos:
                continue
            vistos.add(k)
            tiene_san = "San Mart" in c or "san-martin" in u.lower()
            print(f"  {m} {u[:95]}")
            if "San Mart" in c:
                i = c.find("San Mart")
                print(f"     >>> {c[max(0,i-200):i+250]}")
            elif tiene_san:
                print("     >>> la URL menciona san-martin")

        # guardar todas las respuestas con nombres de sucursal
        for m, u, c in capturas:
            if "carrefourar" in c and len(c) > 500:
                with open(r"D:\Escritorio\MARKETMAX\tests\revision\_resp_sucursales.json",
                          "w", encoding="utf-8") as f:
                    json.dump({"url": u, "cuerpo": c[:200000]}, f, ensure_ascii=False)
                print(f"\n  guardada respuesta de {u[:80]}")
                break

        await ctx.close()
        await b.close()


asyncio.run(main())
