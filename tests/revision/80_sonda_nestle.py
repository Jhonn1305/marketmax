"""Sonda: de donde sale el precio del producto Nestle 90g en Carrefour.

Abre la pagina real con un navegador, intercepta TODAS las respuestas que
traigan precios y compara:
  - lo que se ve en pantalla
  - el JSON-LD
  - la API del catalogo (lo que usa el scraper)
  - la API del "intelligent search" (la que usa el buscador de la web)
  - la API de precios por region/sucursal

La idea es encontrar el 1887.3 que tenemos guardado.
"""
import asyncio
import json
import re

URL = "https://www.carrefour.com.ar/nestle-chocolate-con-mani-90-grs-679742/p"
EAN = "7613287529497"
BUSCADO = 1887.3


async def main():
    from playwright.async_api import async_playwright

    async with async_playwright() as pw:
        b = await pw.chromium.launch(args=["--disable-blink-features=AutomationControlled"])
        ctx = await b.new_context(
            locale="es-AR",
            timezone_id="America/Argentina/Buenos_Aires",
            viewport={"width": 1400, "height": 1000},
            user_agent=("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                        "AppleWebKit/537.36 (KHTML, like Gecko) "
                        "Chrome/120.0.0.0 Safari/537.36"),
        )
        pg = await ctx.new_page()

        capturas = []

        async def guardar(r):
            if r.request.resource_type not in ("xhr", "fetch", "document"):
                return
            u = r.url
            if not any(k in u.lower() for k in
                       ("product", "price", "offer", "region", "seller", "search")):
                return
            try:
                cuerpo = await r.text()
            except Exception:
                return
            if str(BUSCADO) in cuerpo:
                capturas.append(("ENCONTRE 1887.3", u, cuerpo))
            elif "price" in cuerpo.lower() or "Price" in cuerpo:
                capturas.append(("tiene precios", u, cuerpo))

        pg.on("response", guardar)

        print("abriendo la pagina...")
        await pg.goto(URL, wait_until="domcontentloaded", timeout=90000)
        await pg.wait_for_timeout(12000)

        # ---- 1) que se ve en pantalla ----
        print("\n" + "=" * 70)
        print("1) LO QUE SE VE EN LA PANTALLA")
        print("=" * 70)
        vis = await pg.evaluate("""() => {
            const t = document.body.innerText;
            const i = t.indexOf('sin descuento');
            return i > 0 ? t.slice(Math.max(0, i-300), i+300) : t.slice(0, 800);
        }""")
        print(vis[:700])

        # ---- 2) los elementos que muestran precio ----
        print("\n" + "=" * 70)
        print("2) ELEMENTOS CON PRECIO EN EL DOM")
        print("=" * 70)
        els = await pg.evaluate("""() => {
            const out = [];
            const vistos = new Set();
            for (const el of document.querySelectorAll('*')) {
                if (el.children.length) continue;   // solo hojas
                const t = (el.textContent || '').trim();
                if (!/\\$\\s*[\\d.]+/.test(t) || t.length > 60) continue;
                if (vistos.has(t)) continue;
                vistos.add(t);
                const cs = getComputedStyle(el);
                const r = el.getBoundingClientRect();
                out.push({
                    texto: t,
                    tag: el.tagName.toLowerCase(),
                    clase: (el.className || '').toString().slice(0, 70),
                    id: el.id || '',
                    visible: r.width > 0 && r.height > 0,
                    data: [...el.attributes].filter(a => a.name.startsWith('data-'))
                            .map(a => a.name + '=' + a.value).slice(0, 4)
                });
            }
            return out;
        }""")
        for e in els[:25]:
            print(f"  {e['texto'][:40]:<42} <{e['tag']} class='{e['clase'][:30]}' "
                  f"id='{e['id'][:14]}'> vis={e['visible']} {e['data']}")

        # ---- 3) JSON-LD ----
        print("\n" + "=" * 70)
        print("3) JSON-LD")
        print("=" * 70)
        ld = await pg.evaluate("""() => {
            const out = [];
            for (const s of document.querySelectorAll('script[type="application/ld+json"]')) {
                try {
                    const d = JSON.parse(s.textContent);
                    if (JSON.stringify(d).includes('7770') || d['@type'] === 'Product') out.push(d);
                } catch(e){}
            }
            return out;
        }""")
        for d in ld:
            off = d.get("offers")
            if isinstance(off, dict):
                print(f"  Product/Offer: price={off.get('price')} "
                      f"low={off.get('lowPrice')} high={off.get('highPrice')} "
                      f"currency={off.get('priceCurrency')} avail={off.get('availability')}")
            elif isinstance(off, list):
                for o in off[:4]:
                    print(f"  Offer: price={o.get('price')} avail={o.get('availability')}")

        # ---- 4) las respuestas que traen el numero ----
        print("\n" + "=" * 70)
        print("4) RESPUESTAS QUE TRAEN 1887.3 O PRECIOS")
        print("=" * 70)
        encontrado = [c for c in capturas if c[0] == "ENCONTRE 1887.3"]
        print(f"respuestas con 1887.3: {len(encontrado)}")
        for etq, u, cuerpo in encontrado[:5]:
            print(f"\n  >>> {u[:110]}")
            i = cuerpo.find(str(BUSCADO))
            print(f"      contexto: ...{cuerpo[max(0,i-260):i+120]}...")

        print(f"\nrespuestas con precios (no necesariamente el buscado): "
              f"{len(capturas) - len(encontrado)}")
        for etq, u, cuerpo in capturas[:14]:
            if etq == "ENCONTRE 1887.3":
                continue
            print(f"  {u[:115]}")
            for m in list(re.finditer(r'"(?:Price|price|sellingPrice|listPrice)"\s*:\s*([\d.]+)', cuerpo))[:4]:
                print(f"       {m.group(0)[:50]}")

        await pg.screenshot(path=r"D:\Escritorio\MARKETMAX\tests\revision\80_ficha.png",
                            full_page=False)
        await ctx.close()
        await b.close()


asyncio.run(main())
