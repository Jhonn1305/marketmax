"""Sonda 11: por que la web muestra menos que la API del catalogo.

La verificacion encontro ratios exactos que se repiten:
    catalogo / web = 20/13 = 1.5385  (la web es 35% menos)
    catalogo / web = 1.5            (la web es 33,3% menos)

Eso no es un error de parseo: son descuentos. La pregunta es QUE descuento
aplica la web que la API del catalogo no da.

Se abre una de esas fichas en el navegador y se lee:
  - el precio de venta (sellingPriceValue)
  - el precio de lista (listPriceValue)
  - el data-highlight-name (que promo dice aplicar)
  - el JSON-LD
Y se compara con la API.
"""
import asyncio
import json
import sys

sys.path.insert(0, r"D:\Escritorio\MARKETMAX\CARREFOUR")
sys.path.insert(0, r"D:\Escritorio\MARKETMAX")

import Carrefour as C                     # noqa: E402
from utils.http_rapido import Sesion      # noqa: E402

# los que la verificacion marco como distintos
CASOS = [
    ("Chocolate con almendras Cadbury 82 g.", 7439.0),
    ("Cerveza rubia 1890 Quilmes lata 710 ml", 3725.0),
    ("Vino tinso Malbec Santa Julia uno box", 29800.0),
]

LEER = r"""() => {
    const q = s => document.querySelector(s);
    const venta = q('[class*="sellingPriceValue"]');
    const lista = q('[class*="listPriceValue"]');
    const hl = venta ? venta.getAttribute('data-highlight-name') : null;
    // descuentos / promos visibles
    const promos = [];
    for (const el of document.querySelectorAll('[class*="highlight"], [class*="teaser"], [class*="Promotion"]')) {
        const t = (el.innerText || '').replace(/\s+/g,' ').trim();
        if (t && t.length < 90) promos.push(t);
    }
    // JSON-LD
    let ld = null;
    for (const s of document.querySelectorAll('script[type="application/ld+json"]')) {
        try {
            const d = JSON.parse(s.textContent);
            if (JSON.stringify(d).includes('"price"')) {
                const of = d.offers || (d['@graph'] || []).map(x => x.offers).filter(Boolean)[0];
                if (of) ld = {price: of.price, low: of.lowPrice, high: of.highPrice};
            }
        } catch(e) {}
    }
    return {
        venta: venta ? venta.innerText.replace(/\s+/g,' ').trim() : null,
        lista: lista ? lista.innerText.replace(/\s+/g,' ').trim() : null,
        highlight: hl,
        promos: [...new Set(promos)].slice(0, 8),
        jsonld: ld,
    };
}"""


def nombre_a_fila(nombre):
    """Busca en el JSONL la fila cuyo nombre empieza parecido."""
    mejor = None
    for ln in open(r"D:\Escritorio\MARKETMAX\CARREFOUR\carrefour_catalogo_v1.jsonl",
                   encoding="utf-8"):
        d = json.loads(ln)
        n = (d.get("name") or "").lower()
        if n.startswith(nombre.lower()[:22]):
            mejor = d
            break
    return mejor


def api_precio(ean, con_region=None):
    cab = {"User-Agent": C.UA, "Accept": "application/json"}
    if con_region:
        cab = C.cabeceras(con_region)
    s = Sesion(C.HOST, headers=cab, timeout=60, verboso=False)
    t = s.texto(C._url([f"alternateIds_Ean:{ean}"], 0, 49))
    s.cerrar()
    if not t:
        return None
    try:
        d = json.loads(t)
    except ValueError:
        return None
    if not d:
        return None
    for it in d[0]["items"]:
        for sl in it["sellers"]:
            if str(sl.get("sellerId")) != "1":
                continue
            co = sl["commertialOffer"]
            return (co.get("Price"), co.get("ListPrice"),
                    [x.get("Name") for x in (co.get("Teasers") or []) if x],
                    [x.get("Name") for x in (co.get("PromotionTeasers") or []) if x])
    return None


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
        for nombre, precio_cat in CASOS:
            f = nombre_a_fila(nombre)
            if not f:
                print(f"\n[{nombre}] no encontrado en el JSONL")
                continue
            print("\n" + "=" * 78)
            print(f"{f['name'][:60]}")
            print(f"  EAN {f['ean']} | catalogo={f.get('price')} "
                  f"list={f.get('list_price')} dto={f.get('discount')}")
            print("=" * 78)

            api = api_precio(f["ean"])
            print(f"  API sin cookie : Price={api[0]} List={api[1]}")
            print(f"     teasers={api[2]} promos={api[3]}")

            pg = await ctx.new_page()
            await pg.goto(f["link"], wait_until="domcontentloaded", timeout=60000)
            await pg.wait_for_timeout(4000)
            r = await pg.evaluate(LEER)
            print(f"  WEB             : venta={r['venta']} lista={r['lista']}")
            print(f"     highlight={r['highlight']}")
            print(f"     jsonld={r['jsonld']}")
            print(f"     promos visibles={r['promos']}")
            await pg.close()
        await ctx.close()
        await b.close()


asyncio.run(main())
