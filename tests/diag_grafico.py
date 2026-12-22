"""Los gráficos: ¿abren con datos? Se hace clic en "Ver más" como ella."""
from pathlib import Path

from playwright.sync_api import sync_playwright

HTML = Path(r"D:\Escritorio\Workstation\MARKETMAX\dist\paquete\MarketMax.html")

with sync_playwright() as pw:
    br = pw.chromium.launch()
    pg = br.new_page(viewport={"width": 1500, "height": 1100})
    err = []
    pg.on("pageerror", lambda e: err.append(str(e)))
    pg.add_init_script("try{localStorage.setItem('marketmax_localidad','Mendoza Capital')}catch(e){}")
    pg.goto(HTML.as_uri(), wait_until="networkidle")
    pg.wait_for_timeout(3500)
    pg.evaluate("() => { for (const x of document.querySelectorAll('dialog[open]')) x.close(); }")
    pg.wait_for_timeout(1000)

    # 1. La ruta del historial, tal como la pide la página
    ean = pg.evaluate("""async () => {
        const d = await (await fetch('/api/products?vista=diff&limit=1')).json();
        return (d.rows || [{}])[0].ean;
    }""")
    hist = pg.evaluate("async (e) => await (await fetch('/api/history/' + e)).json()", ean)
    links = pg.evaluate("async (e) => await (await fetch('/api/product_links/' + e)).json()", ean)
    print(f"historial de {ean}: {hist}")
    print(f"links: {links}")

    # 2. Abrir el modal del gráfico como lo hace ella
    pg.locator("text=Ver más").first.click()
    pg.wait_for_timeout(2500)
    estado = pg.evaluate("""() => {
        const c = document.querySelector('canvas');
        const modal = document.querySelector('dialog[open]') || document.querySelector('.modal[style*="block"]');
        return {
            hay_canvas: !!c,
            canvas_visible: c ? (c.offsetWidth > 0 && c.offsetHeight > 0) : false,
            texto_modal: modal ? (modal.innerText || '').replace(/\\s+/g,' ').slice(0, 200) : null,
            canvas_pixeles: c ? (() => { try {
                const ctx = c.getContext('2d');
                const d = ctx.getImageData(0, 0, c.width, c.height).data;
                let pintados = 0;
                for (let i = 3; i < d.length; i += 4) if (d[i] > 0) pintados++;
                return pintados;
            } catch (e) { return 'no accesible: ' + e.message; } })() : null,
        };
    }""")
    print("\n=== el gráfico ===")
    for k, v in estado.items():
        print(f"  {k}: {v}")
    print("\nerrores JS:", err[:3])
    br.close()
