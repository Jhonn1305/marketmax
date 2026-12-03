"""Sonda 48: los precios que se desplomaron, contra la ficha real.

El primer barrido con carrito dejo avisos de "cambio de precio mas de 5x":
    Queso bocconcino Wapi 160 g.        $7.385 -> $174   (42x)
    Mantecol almendras bajo sodio 3.4   $108.990 -> $2.490 (44x)
    Abrelatas premium acero inoxidable  $12.990 -> $1.490 (9x)

En el carrito los tres vienen SIN priceTags y sin descuento: el carrito dice
que cuestan eso. Antes de dar el numero por bueno hay que ver la ficha, porque
un precio 42 veces mas barato tambien puede ser un precio viejo o de una
presentacion distinta.

Se abre la ficha de cada uno y se compara con el precio nuevo y con el viejo.
"""
import asyncio
import json

CASOS = [
    ("Queso bocconcino Wapi 160 g.", 174.0, 7385.0),
    ("Mantecol almendras bajo sodio 3.4 kg.", 2490.0, 108990.0),
    ("Abrelatas premium acero inoxidable", 1490.0, 12990.0),
    ("Flor artificial Carrefour Home orquídea", 3990.0, 700.0),
    ("Pack x 2 servilleta Tex Home jacquard bordada", 11690.0, 2000.0),
]

JS = r"""() => {
    const t = n => n ? (n.innerText || '').replace(/\s+/g, ' ').trim() : null;
    const v = document.querySelector('[class*="sellingPriceValue"]');
    return {
        venta: t(v),
        lista: t(document.querySelector('[class*="listPriceValue"]')),
        titulo: t(document.querySelector('h1')),
        agotado: /sin stock|agotado|no disponible/i.test(
            (document.body.innerText || '').slice(0, 4000)),
    };
}"""


def a_num(t):
    if not t:
        return None
    s = t.split("-")[0]
    s = "".join(c for c in s if c.isdigit() or c in ",.")
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    return float(s) if s else None


async def main():
    from playwright.async_api import async_playwright
    filas = [json.loads(l) for l in
             open(r"D:\Escritorio\MARKETMAX\CARREFOUR\carrefour_catalogo_v1.jsonl",
                  encoding="utf-8")]
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        pg = await b.new_page()
        for nombre, nuevo, viejo in CASOS:
            f = next((x for x in filas if x.get("name") == nombre), None)
            if not f or not f.get("link"):
                print(f"\n{nombre}: no esta en el JSONL")
                continue
            try:
                await pg.goto(f["link"], wait_until="domcontentloaded", timeout=90000)
                try:
                    await pg.wait_for_selector('[class*="sellingPriceValue"]',
                                               timeout=15000)
                except Exception:  # noqa: BLE001
                    pass
                r = await pg.evaluate(JS)
            except Exception as e:  # noqa: BLE001
                print(f"\n{nombre}: FAIL {type(e).__name__}")
                continue
            wn = a_num(r.get("venta"))
            print("\n" + "=" * 74)
            print(f"{nombre}")
            print("=" * 74)
            print(f"  precio viejo (JSONL anterior) : ${viejo:>12,.2f}")
            print(f"  precio nuevo (carrito)        : ${nuevo:>12,.2f}")
            print(f"  FICHA de la web               : ${wn or 0:>12,.2f}   {r.get('venta')!r}")
            print(f"  lista en la ficha             : {r.get('lista')!r}")
            print(f"  dice agotado/sin stock        : {r.get('agotado')}")
            if wn is not None:
                ok = "COINCIDE con el carrito" if abs(wn - nuevo) < 0.02 else \
                     ("coincide con el VIEJO" if abs(wn - viejo) < 0.02 else "NINGUNO")
                print(f"  verdicto                      : {ok}")
        await b.close()


asyncio.run(main())
