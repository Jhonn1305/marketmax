"""Sonda 50: los 5 precios que bajaron mas de 2x, contra la ficha real.

De la sonda 49: de 17.122 productos DISPONIBLES, solo 5 bajaron mas de 2x.

   43.8x  Mantecol almendras bajo sodio 3.4 kg.   108.990 -> 2.490
   42.4x  Queso bocconcino Wapi 160 g.             7.385 ->   174
    8.7x  Abrelatas premium acero inoxidable     12.990 -> 1.490
    4.0x  Lazandor de dardos shell shock        39.990 -> 9.900
    2.4x  Sidra Dada 750 ml                     10.500 -> 4.406

Los 3 primeros ya se confirmaron falsos (la ficha muestra el precio de la API).
Faltan los 2 ultimos, que el scraper no avisaba porque el umbral era 5x.

Se abre la ficha de los 5 y se mira el precio, la lista y si dice agotado.
"""
import asyncio
import json

NOMBRES = [
    "Mantecol almendras bajo sodio 3.4 kg.",
    "Queso bocconcino Wapi 160 g.",
    "Abrelatas premium acero inoxidable",
    "Lazandor de dardos shell shock x-6 Lanard",
    "Sidra Dadá en botella 750 ml",
]

JS = r"""() => {
    const t = n => n ? (n.innerText || '').replace(/\s+/g, ' ').trim() : null;
    const v = document.querySelector('[class*="sellingPriceValue"]');
    const cuerpo = (document.body.innerText || '').slice(0, 5000);
    return {
        venta: t(v),
        lista: t(document.querySelector('[class*="listPriceValue"]')),
        titulo: t(document.querySelector('h1')),
        agotado: /sin stock|agotado|no disponible|no se encuentra/i.test(cuerpo),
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
    filas = [json.loads(l) for l in
             open(r"D:\Escritorio\MARKETMAX\CARREFOUR\carrefour_catalogo_v1.jsonl",
                  encoding="utf-8")]
    por_nombre = {f.get("name"): f for f in filas}
    sos = json.load(open(r"D:\Escritorio\MARKETMAX\tests\revision\sospechosos.json",
                         encoding="utf-8"))
    por_ean = {s["ean"]: s for s in sos}

    async with async_playwright_start() as pg_ctx:
        pg = pg_ctx
        for nombre in NOMBRES:
            f = por_nombre.get(nombre)
            if not f:
                print(f"\n{nombre}: NO ESTA en el JSONL")
                continue
            s = por_ean.get(f["ean"])
            if not s:
                print(f"\n{nombre}: no esta en sospechosos.json")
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
            api = s["api"]
            carrito = s["carrito"]
            print("\n" + "=" * 74)
            print(f"{nombre}   ({s['ratio']:.1f}x)")
            print("=" * 74)
            print(f"  API (catalogo) : ${api:>12,.2f}")
            print(f"  carrito        : ${carrito:>12,.2f}")
            print(f"  FICHA          : ${wn or 0:>12,.2f}   {r.get('venta')!r}")
            print(f"  lista en ficha : {r.get('lista')!r}")
            print(f"  agotado        : {r.get('agotado')}")
            if wn is not None:
                if abs(wn - api) < 0.02:
                    v = "la ficha muestra la API -> carrito MIENTE"
                elif abs(wn - carrito) < 0.02:
                    v = "la ficha muestra el CARRITO -> es real"
                else:
                    v = "no coincide con ninguno"
                print(f"  VERDICTO       : {v}")
        await pg.close()


class async_playwright_start:
    """Abre y cierra playwright sin dejar el `async with` en dos niveles."""

    def __init__(self):
        self.pw = None
        self.br = None
        self.pg = None

    async def __aenter__(self):
        from playwright.async_api import async_playwright
        self.pw = await async_playwright().start()
        self.br = await self.pw.chromium.launch()
        self.pg = await self.br.new_page()
        return self.pg

    async def __aexit__(self, *a):
        if self.br:
            await self.br.close()
        if self.pw:
            await self.pw.stop()


asyncio.run(main())
