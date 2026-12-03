"""Sonda 46: la promo condicional TAMBIEN aplica con 1 unidad; la ficha dice?

La sonda 124 mostro que el 85% de los productos "mas baratos" tienen a la vez
`priceTags` y `Teasers` (promos condicionales tipo "2do al 70%", "3x2").

La pregunta que define todo: cuando el carrito aplica esa promo, ¿la FICHA
muestra el mismo precio?
  - si la ficha lo muestra  -> el descuento es real y el carrito sirve
  - si la ficha NO lo muestra -> el carrito adelanta algo que la góndola no da

Se abren 20 fichas de productos con promo condicional que el carrito baja, y
se clasifica. Se guardan los textos crudos de la ficha para no adivinar.
"""
import asyncio
import json
import random

FICHERO = "carrito_descuentos.json"
JS = r"""() => {
    const t = n => n ? (n.innerText || '').replace(/\s+/g, ' ').trim() : null;
    const venta = document.querySelector('[class*="sellingPriceValue"]');
    if (!venta) return null;
    const cont = venta.closest('div');
    const padre = cont ? (cont.parentElement || cont) : null;
    const promo = [...document.querySelectorAll(
        '[class*="promotion"], [class*="Promotion"], [class*="discount"], [class*="Discount"], [class*="teaser"], [class*="Teaser"]')]
        .map(t).filter(Boolean).slice(0, 8);
    return {
        venta: t(venta),
        lista: t(document.querySelector('[class*="listPriceValue"]')),
        padre: padre ? t(padre).slice(0, 240) : null,
        promo: promo,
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


baja = json.load(open(FICHERO, encoding="utf-8"))
con_promo = [x for x in baja if x.get("teasers")]
print(f"{len(baja)} mas baratos, de esos {len(con_promo)} con promo condicional")

random.seed(77)
muestra = random.sample(con_promo, min(20, len(con_promo)))


async def main():
    from playwright.async_api import async_playwright
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        pg = await b.new_page()
        out = {}
        for x in muestra:
            try:
                await pg.goto(x["link"], wait_until="domcontentloaded", timeout=90000)
                try:
                    await pg.wait_for_selector('[class*="sellingPriceValue"]',
                                               timeout=15000)
                except Exception:  # noqa: BLE001
                    pass
                out[x["sku"]] = await pg.evaluate(JS)
            except Exception as e:  # noqa: BLE001
                out[x["sku"]] = {"error": type(e).__name__}
        await b.close()
    return out


web = asyncio.run(main())

print("\n" + "=" * 78)
print("¿LA FICHA MUESTRA EL DESCUENTO QUE APLICO EL CARRITO?")
print("=" * 78)
print(f"  {'producto':<30} {'catalogo':>10} {'carrito':>10} {'WEB':>10}  quien")
print("  " + "-" * 84)
vc = vk = nin = 0
detalle = []
for x in muestra:
    r = web.get(x["sku"]) or {}
    wn = a_num(r.get("venta"))
    marca = "sin dato"
    if wn is not None:
        okc = abs(x["cat"] - wn) < 0.02
        okcr = abs(x["sell"] - wn) < 0.02
        if okc and okcr:
            marca = "los dos"
        elif okcr:
            marca, vc = "CARRITO", vc + 1
        elif okc:
            marca, vk = "CATALOGO", vk + 1
        else:
            marca, nin = "NINGUNO", nin + 1
    detalle.append((x, r, wn, marca))
    print(f"  {str(x['nombre'])[:30]:<30} {x['cat']:>10,.2f} {x['sell']:>10,.2f} "
          f"{(wn or 0):>10,.2f}  {marca}")

print(f"\n  CARRITO {vc} | CATALOGO {vk} | NINGUNO {nin} | LOS DOS "
      f"{len(muestra)-vc-vk-nin}")
print("\n  detalle de las que NO coinciden:")
for x, r, wn, marca in detalle:
    if marca in ("CARRITO", "LOS DOS"):
        continue
    print(f"\n   {x['nombre'][:50]}")
    print(f"     promo condicional: {x['teasers'][:1]}")
    print(f"     cat {x['cat']:,.2f} | carrito {x['sell']:,.2f} | web {wn}")
    print(f"     promo ficha      : {r.get('promo')}")
    print(f"     padre            : {r.get('padre')}")
