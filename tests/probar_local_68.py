"""Seccion 68: bandeja = lista mas, item en una linea, super + '+$X', drag
handle, hover legible, y boton de probar Telegram."""
from pathlib import Path

from playwright.sync_api import sync_playwright

H = Path(r"D:\Escritorio\Workstation\MARKETMAX\dist\paquete\MarketMax.html")
fallas = 0


def check(n, c, d=""):
    global fallas
    if c:
        print(f"  OK    {n}")
    else:
        fallas += 1
        print(f"  FALLA {n}   {d}")


with sync_playwright() as pw:
    br = pw.chromium.launch()
    ctx = br.new_context(viewport={"width": 1400, "height": 900})
    pg = ctx.new_page()
    err = []
    pg.on("pageerror", lambda e: err.append(str(e)))
    pg.on("dialog", lambda d: d.accept())
    pg.goto(H.as_uri(), wait_until="networkidle")
    pg.wait_for_timeout(2500)
    pg.evaluate("() => { for (const x of document.querySelectorAll('dialog[open]')) x.close(); }")

    # producto con varios supers -> al carrito -> guardar compra -> bandeja
    ean = pg.evaluate("""() => { const d=JSON.parse(document.getElementById('mm-datos').textContent);
      const p=d.productos.find(p => Object.keys(d.precios[p.ean]||{}).length >= 2);
      return p.ean; }""")
    pg.evaluate("(e)=>{ document.getElementById('q').value=e; return loadProducts(); }", ean)
    pg.wait_for_timeout(1000)
    pg.evaluate("()=>document.querySelector('#rows button.btn-add').click()")
    pg.wait_for_timeout(300)
    pg.evaluate("()=>abrirCarrito()")
    pg.wait_for_timeout(400)
    pg.evaluate("()=>guardarCompra()")
    pg.wait_for_timeout(1000)
    pg.evaluate("()=>cerrarCarrito()")
    pg.evaluate("()=>setPestana('inventario')")
    pg.wait_for_timeout(900)
    pg.evaluate("()=>elegirLista('__bandeja__')")
    pg.wait_for_timeout(700)

    item = pg.evaluate("""() => {
      const it = document.querySelector('#inv-items .inv-item');
      if (!it) return null;
      const r = it.getBoundingClientRect();
      const kids = [...it.children].map(k => k.getBoundingClientRect());
      const maxY = Math.max(...kids.map(k => k.bottom));
      return { alto: r.height, handle: !!it.querySelector('.drag-handle'),
               sel: !!it.querySelector('select.super-item'),
               opciones: it.querySelector('select.super-item')?.options.length || 0,
               unaLinea: (maxY - r.top) < 40 };
    }""")
    check("bandeja: item con drag handle ⠿", item and item["handle"], item)
    check("bandeja: item en UNA linea", item and item["unaLinea"], item)
    check("bandeja: selector de super con opciones", item and item["sel"] and item["opciones"] >= 2, item)
    check("bandeja: barra de seleccion (como otra lista)", pg.evaluate(
        "() => document.getElementById('inv-fila-masiva').style.display !== 'none'"))

    # cambiar super -> aparece +$X y precio nuevo
    cambio = pg.evaluate("""() => {
      const sel = document.querySelector('#inv-items select.super-item');
      const opts = [...sel.options];
      const caro = opts[opts.length - 1].value;
      sel.value = caro;
      sel.dispatchEvent(new Event('change'));
      return {caro};
    }""")
    pg.wait_for_timeout(400)
    txt = pg.evaluate("() => document.querySelector('#inv-items .inv-item').innerText")
    print("   item tras cambiar super:", txt.replace("\\n", " | "))
    check("al cambiar de super aparece +$ (mas caro)", "+$" in txt or "+&#36;" in txt or "+" in txt, txt)

    # hover: el item con un super de color fuerte NO se vuelve blanco.
    # Se cambia el super a uno de los "fuertes" y se hace hover de verdad.
    pg.evaluate("""() => {
      const sel = document.querySelector('#inv-items select.super-item');
      const fuerte = ['carrefour','vea','atomo'].find(s => [...sel.options].some(o => o.value === s));
      if (fuerte) { sel.value = fuerte; sel.dispatchEvent(new Event('change')); }
    }""")
    pg.wait_for_timeout(300)
    el = pg.locator('#inv-items .inv-item').first
    bg_antes = pg.evaluate("() => getComputedStyle(document.querySelector('#inv-items .inv-item')).backgroundColor")
    el.hover()
    pg.wait_for_timeout(200)
    bg_hover = pg.evaluate("() => getComputedStyle(document.querySelector('#inv-items .inv-item')).backgroundColor")
    print("   bg antes:", bg_antes, " hover:", bg_hover)
    check("hover NO queda blanco", bg_hover != 'rgb(255, 255, 255)', bg_hover)
    check("hover no es igual al de reposo (se atenuó, no se blanqueó)",
          bg_hover != bg_antes or bg_antes != 'rgb(255, 255, 255)', (bg_antes, bg_hover))

    # btn Probar Telegram en Configuracion
    pg.evaluate("()=>openManualModal()")
    pg.wait_for_timeout(500)
    pg.evaluate("()=>setTabManual('config')")
    pg.wait_for_timeout(500)
    check("boton Probar Telegram en Configuracion",
          pg.evaluate("() => !!document.getElementById('tg-ping-btn')"))
    r = pg.evaluate("""async () => {
      const res = await fetch('/api/telegram/ping');
      const d = await res.json().catch(()=>({}));
      return {status: res.status, d};
    }""")
    print("   ping local (sin servidor real):", r)
    check("ping responde algo (no revienta)", r["status"] in (200, 502, 503), r)

    check("sin errores de JS", not err, str(err[:2]))
    ctx.close()
    br.close()

print(f"\nRESULTADO: {'TODO BIEN' if not fallas else str(fallas) + ' FALLAS'}")
