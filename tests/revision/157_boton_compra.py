"""Sonda 70: el BOTON de compra como senal de disponibilidad.

Idea del usuario: la ficha no muestra "No Disponible" como texto suelto, sino
COMO BOTON. Si hay boton clickeable -> se puede comprar. Si hay un rectangulo
gris con el texto -> no.

Se buscan las dos variantes en el DOM:
  - un <button> con texto "Agregar" (o similar) -> comprable
  - un elemento gris con "No disponible"        -> agotado

Y se compara el HTML de un producto que SI tiene boton contra el Nestle Semi
Amargo, para ver la diferencia exacta en el codigo.

Casos:
  1. Nestle Semi Amargo 25g (el reportado, el usuario lo ve "No Disponible")
  2. Un producto con stock conocido (control)
  3. Varios productos del grupo "API dice NO" para ver si el boton coincide
"""
import asyncio
import json

CASOS = [
    ("Nestle Semi Amargo 25g (reportado)",
     "https://www.carrefour.com.ar/nestle-chocolate-semiamargo-25-grs-764049/p"),
    ("Nestle 90g (sabemos que tiene stock)",
     "https://www.carrefour.com.ar/nestle-chocolate-con-mani-90-grs-679742/p"),
    ("Leche Serenisima 1L (control)",
     "https://www.carrefour.com.ar/leche-la-serenisima-liviana-1-1l-720720/p"),
    ("Mantecol 3.4kg (el del desplome)",
     "https://www.carrefour.com.ar/mantecol-almendras-bajo-sodio-3-4-kg-708932/p"),
]

JS = r"""() => {
    const out = {};

    // 1) todos los botones con su texto y si estan deshabilitados
    const btns = [...document.querySelectorAll('button')].map(b => ({
        txt: (b.innerText || '').replace(/\s+/g, ' ').trim(),
        disabled: b.disabled,
        aria: b.getAttribute('aria-label') || '',
        cls: (b.className || '').toString().slice(0, 80),
        // un boton real responde a pointer events
        cursor: getComputedStyle(b).cursor,
    })).filter(b => b.txt || b.aria);
    out.botones = btns.slice(0, 25);

    // 2) elementos que digan "no disponible"
    const todos = [...document.querySelectorAll('div, span, button, p')];
    const nodisp = todos.filter(e => {
        const t = (e.innerText || '').replace(/\s+/g, ' ').trim();
        return /^no disponible$/i.test(t);
    }).map(e => ({
        tag: e.tagName,
        cls: (e.className || '').toString().slice(0, 90),
        cursor: getComputedStyle(e).cursor,
        bg: getComputedStyle(e).backgroundColor,
        disabled: e.disabled === true,
        aria: e.getAttribute('aria-disabled'),
    }));
    out.noDisponible = nodisp.slice(0, 5);

    // 3) elementos que digan "agregar"
    const agre = todos.filter(e => {
        const t = (e.innerText || '').replace(/\s+/g, ' ').trim();
        return /^agregar$/i.test(t);
    }).map(e => ({
        tag: e.tagName,
        cls: (e.className || '').toString().slice(0, 90),
        cursor: getComputedStyle(e).cursor,
        bg: getComputedStyle(e).backgroundColor,
        disabled: e.disabled === true,
    }));
    out.agregar = agre.slice(0, 5);

    out.precio = (() => {
        const v = document.querySelector('[class*="sellingPriceValue"]');
        return v ? (v.innerText || '').replace(/\s+/g, ' ').trim() : null;
    })();

    return out;
}"""


async def main():
    from playwright.async_api import async_playwright
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        pg = await b.new_page()
        for etiqueta, url in CASOS:
            print("\n" + "=" * 78)
            print(etiqueta)
            print(url)
            print("=" * 78)
            try:
                await pg.goto(url, wait_until="domcontentloaded", timeout=90000)
                await pg.wait_for_timeout(5000)
                r = await pg.evaluate(JS)
            except Exception as e:  # noqa: BLE001
                print(f"  FAIL {type(e).__name__}: {str(e)[:100]}")
                continue

            print(f"  precio ficha: {r.get('precio')!r}")
            print(f"\n  BOTONES ({len(r.get('botones') or [])}):")
            for bt in r.get("botones") or []:
                marca = []
                if bt["disabled"]:
                    marca.append("DISABLED")
                if bt["cursor"] not in ("pointer", "auto", ""):
                    marca.append(f"cursor={bt['cursor']}")
                print(f"    {bt['txt'][:42]!r:<44} "
                      f"{' '.join(marca)} | {bt['cls'][:42]}")

            if r.get("agregar"):
                print("\n  elementos 'Agregar':")
                for a in r["agregar"]:
                    print(f"    {a['tag']} cursor={a['cursor']} "
                          f"bg={a['bg']} disabled={a['disabled']}")
                    print(f"      cls={a['cls'][:70]}")

            if r.get("noDisponible"):
                print("\n  elementos 'No disponible':")
                for a in r["noDisponible"]:
                    print(f"    {a['tag']} cursor={a['cursor']} "
                          f"bg={a['bg']} disabled={a['disabled']} "
                          f"aria={a['aria']}")
                    print(f"      cls={a['cls'][:70]}")
            else:
                print("\n  NO hay elemento 'No disponible'")

        await b.close()


asyncio.run(main())
