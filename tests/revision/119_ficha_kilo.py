"""Sonda 40: ¿`sellingPrice` es precio por KILO o por TROZO?

En la sonda 118 se vio:
    Papa cepillada x kg.   catalogo 2.049,00   carrito selling 614,70   um 0.3
    614,70 / 2.049,00 = 0,3 = unitMultiplier

Dos explicaciones posibles:
  (a) sellingPrice es el precio de UN TROZO de 0,3 kg  -> para tener el precio
      por kilo hay que DIVIDIR por unitMultiplier
  (b) sellingPrice ya es por kilo, y el catalogo (2.049) es el que esta mal

Como lo unico que ve el cliente es la ficha, se abre la ficha de papa con el
navegador y se mira TANTO el bloque de precio como el texto alrededor
("precio por kg", "x kg", "3.465").

Se imprimen los TEXTOS crudos para no adivinar.
"""
import asyncio

CASOS = [
    ("papa", "https://www.carrefour.com.ar/papa-cepillada-x-kg-742770/p"),
    ("cebolla", "https://www.carrefour.com.ar/cebolla-x-kg-742793/p"),
    ("banana", "https://www.carrefour.com.ar/banana-seleccion-x-kg-742043/p"),
    ("queso cremoso La Paulina",
     "https://www.carrefour.com.ar/queso-cremoso-la-paulina-x-kg-739568/p"),
    ("leche (control)", "https://www.carrefour.com.ar/"
                        "leche-la-serenisima-liviana-1-1l-720720/p"),
    ("nestle (control)", "https://www.carrefour.com.ar/"
                         "nestle-chocolate-con-mani-90-grs-679742/p"),
]

JS = r"""() => {
    const q = s => document.querySelector(s);
    const t = n => n ? (n.innerText || '').replace(/\s+/g, ' ').trim() : null;
    const venta = q('[class*="sellingPriceValue"]');
    // texto del contenedor de precio mas un poco de contexto
    const cont = venta ? venta.closest('div') : null;
    const padre = cont ? (cont.parentElement || cont) : null;
    // buscar en toda la ficha cualquier mencion de kg / por kilo
    const body = document.body.innerText || '';
    const m = body.match(/[^\n]*\b(por kg|por kilo|\/kg|x kg|kilo)\b[^\n]*/gi) || [];
    // el bloque de cantidad (si hay input de 0,3 kg)
    const inputs = [...document.querySelectorAll('input')]
        .map(i => i.value).filter(v => v && /\d/.test(v)).slice(0, 6);
    return {
        venta: t(venta),
        lista: t(q('[class*="listPriceValue"]')),
        contenedor: t(cont),
        padre: padre ? t(padre).slice(0, 220) : null,
        menciones: m.slice(0, 6),
        inputs: inputs,
    };
}"""


async def main():
    from playwright.async_api import async_playwright
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        pg = await b.new_page()
        for etiqueta, url in CASOS:
            try:
                await pg.goto(url, wait_until="domcontentloaded", timeout=90000)
                try:
                    await pg.wait_for_selector('[class*="sellingPriceValue"]',
                                               timeout=20000)
                except Exception:  # noqa: BLE001
                    pass
                r = await pg.evaluate(JS)
            except Exception as e:  # noqa: BLE001
                print(f"\n{etiqueta}: FAIL {type(e).__name__} {str(e)[:90]}")
                continue
            print("\n" + "=" * 78)
            print(f"{etiqueta}   {url.rsplit('/', 2)[0][-40:]}")
            print("=" * 78)
            print(f"  venta        : {r['venta']!r}")
            print(f"  lista        : {r['lista']!r}")
            print(f"  contenedor   : {r['contenedor']!r}")
            print(f"  padre        : {r['padre']!r}")
            print(f"  menciones kg : {r['menciones']}")
            print(f"  inputs       : {r['inputs']}")
        await b.close()


asyncio.run(main())
