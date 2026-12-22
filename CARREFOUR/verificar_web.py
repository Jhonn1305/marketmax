"""Verificacion del catalogo de Carrefour contra lo que muestra la web.

POR QUE EXISTE (2/12/2026):
El catalogo guardo $1.887,30 para el Nestle 90g mientras la web mostraba
$3.465,00. La causa: pedir el catalogo con la cookie `vtex_segment` armada con
el regionId de Mendoza devuelve, para ALGUNOS productos, un precio distinto del
que muestra la web.

El HTML de la ficha es la unica fuente que dice lo mismo que ve el cliente.

DOS PROBLEMAS TECNICOS, y los dos importan:
  1. El precio NO viene en el HTML crudo: lo pinta JavaScript. Hay que abrir la
     pagina con un navegador (Playwright). `urllib` no alcanza.
  2. El precio viene PARTIDO EN SPANS (lo encontro el usuario con el inspector):

        <span class="...sellingPriceValue" data-highlight-name="...">
          <span class="...currencyCode">$</span>
          <span class="...currencyInteger">3</span>
          <span class="...currencyGroup">.</span>
          <span class="...currencyInteger">465</span>
          <span class="...currencyDecimal">,</span>
          <span class="...currencyFraction">00</span>
        </span>

     O sea que buscar `$ 3.465,00` como texto plano NO encuentra nada. Aca se
     leen los spans en orden y se arma el numero.
"""
import asyncio
import sys

# El string que arma el precio desde los spans. Se ejecuta EN LA PAGINA.
LEER_PRECIO_JS = r"""() => {
    function armar(cont) {
        if (!cont) return null;
        let entero = '', fraccion = '';
        for (const s of cont.querySelectorAll('span')) {
            const c = (s.className || '').toString();
            const v = (s.textContent || '').trim();
            if (/currencyInteger|currencyGroup/.test(c)) entero += v;
            else if (/currencyFraction/.test(c)) fraccion = v;
        }
        if (!entero) return null;
        // los grupos de miles vienen como "." sueltos: se mantienen
        return entero + (fraccion ? ',' + fraccion : '');
    }
    const venta = document.querySelector('[class*="sellingPriceValue"]');
    const lista = document.querySelector('[class*="listPriceValue"]');
    return {
        venta: venta ? (venta.innerText || '').trim() : null,
        venta_piezas: armar(venta),
        lista: lista ? (lista.innerText || '').trim() : null,
        lista_piezas: armar(lista),
        tiene_lista: !!document.querySelector('[class*="hasListPrice"]'),
    };
}"""


def a_numero(txt):
    """'3.465,00' -> 3465.0 (formato argentino)."""
    if not txt:
        return None
    s = "".join(ch for ch in str(txt) if ch.isdigit() or ch in ",.")
    if not s:
        return None
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    else:
        s = s.replace(".", "")
    try:
        return float(s)
    except ValueError:
        return None


async def _leer_uno(ctx, link):
    pg = await ctx.new_page()
    try:
        await pg.goto(link, wait_until="domcontentloaded", timeout=60000)
        await pg.wait_for_timeout(3500)
        return await pg.evaluate(LEER_PRECIO_JS)
    except Exception as e:
        return {"error": f"{type(e).__name__}: {e}"}
    finally:
        await pg.close()


async def verificar_async(filas, muestra=20, log=print):
    """Abre una muestra de fichas y compara el precio con el del catalogo.

    Devuelve (ok, distintos, sin_dato, detalle). `detalle` son las tuplas
    (ean, nombre, precio_catalogo, precio_web) de los que NO coinciden.
    """
    from playwright.async_api import async_playwright

    if len(filas) > muestra:
        # un producto cada tanto, para que la muestra cubra todo el catalogo
        paso = len(filas) // muestra
        filas = filas[::paso][:muestra]

    ok = dif = sin = 0
    detalle = []
    log(f"Verificando {len(filas)} fichas contra la web (navegador)...")

    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        ctx = await b.new_context(
            locale="es-AR",
            timezone_id="America/Argentina/Buenos_Aires",
            user_agent=("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                        "AppleWebKit/537.36 (KHTML, like Gecko) "
                        "Chrome/120.0.0.0 Safari/537.36"),
        )
        for i, f in enumerate(filas, 1):
            if not f.get("link"):
                continue
            r = await _leer_uno(ctx, f["link"])
            if not r or r.get("error") or not r.get("venta_piezas"):
                sin += 1
                continue
            web = a_numero(r["venta_piezas"])
            if web is None:
                sin += 1
                continue
            cat = f.get("price")
            if cat and abs(web - float(cat)) < 0.02:
                ok += 1
            else:
                dif += 1
                detalle.append((f.get("ean"), (f.get("name") or "")[:40],
                                cat, web))
                log(f"  [DIF] {(f.get('name') or '')[:38]:38} "
                    f"catalogo={cat} web={web}")
            if i % 5 == 0:
                log(f"    {i}/{len(filas)}")
        await ctx.close()
        await b.close()

    log(f"Verificacion web: {ok} coinciden, {dif} distintos, {sin} sin dato")
    return ok, dif, sin, detalle


def verificar(filas, muestra=20, log=print):
    """Version sincrona de `verificar_async`."""
    return asyncio.run(verificar_async(filas, muestra=muestra, log=log))


if __name__ == "__main__":
    import json
    from pathlib import Path

    ruta = Path(r"D:\Escritorio\Workstation\MARKETMAX\CARREFOUR\carrefour_catalogo_v1.jsonl")
    filas = []
    for ln in open(ruta, encoding="utf-8"):
        d = json.loads(ln)
        if d.get("link") and d.get("price"):
            filas.append(d)
    ok, dif, sin, det = verificar(filas, muestra=int(sys.argv[1])
                                  if len(sys.argv) > 1 else 20)
    print(f"\nRESULTADO: {ok} bien | {dif} mal | {sin} sin dato")
    for e, n, c, w in det:
        print(f"  {e} {n:40} catalogo={c} web={w}")
