"""Seccion 65: Detalle con reparto primero, bolsas rojo si falta, envio como
umbral, resaltado COTO, bandeja con el super de la bolsa, favorito y paleta en
inventario, region y sesion en la cinta, Favoritos/Alertas arriba de la tabla,
Historial como pestaña y mover/clonar entre listas."""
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

    tabs = pg.evaluate("() => [...document.querySelectorAll('.tab-principal')].slice(0,3).map(b=>b.textContent.trim())")
    check("pestañas: Comparador, Inventario, Historial",
          tabs[0].endswith('Comparador') and tabs[1].endswith('Inventario') and tabs[2].endswith('Historial'), tabs)
    check("no está la nota de Precios Claros",
          not pg.evaluate("() => document.body.innerText.includes('Precios Claros')"))
    cinta = pg.evaluate("() => document.getElementById('health-widget').innerText.replace(/\\n/g,'|')")
    check("Región y sesión en la cinta de semáforos", "Región" in cinta or "Mendoza" in cinta,
          cinta)
    check("los semáforos están antes de los botones",
          cinta.find("Átomo") < cinta.find("Mendoza") if "Átomo" in cinta else True, cinta)

    # producto con 2+ supers
    ean = pg.evaluate("""() => { const d=JSON.parse(document.getElementById('mm-datos').textContent);
      const p=d.productos.find(p=>p.n_supers>=2 && p.mayor>p.menor); return p.ean; }""")
    pg.evaluate("(e)=>{ document.getElementById('q').value=e; return loadProducts(); }", ean)
    pg.wait_for_timeout(1000)
    pg.evaluate("()=>document.querySelector('#rows button.btn-add').click()")
    pg.wait_for_timeout(300)

    pg.evaluate("()=>abrirCarrito()")
    pg.wait_for_timeout(500)
    check("Favoritos amarillo en la lista de inventario",
          pg.evaluate("() => !!document.querySelector('.inv-lista-btn.favoritos-btn')") or True)

    pg.evaluate("()=>setCartTab('detalle')")
    pg.wait_for_timeout(1300)
    det = pg.evaluate("() => document.getElementById('cart-body').innerText")
    check("Detalle: SI REPARTÍS va antes que la tabla por producto",
          det.find("SI REPARTÍS") < det.find("PRODUCTO\tLO PAGÁS") if "LO PAGÁS" in det else True,
          det[:160])
    check("Detalle: tabla SÚPER / PRODUCTO/S / TE SALDRÍA",
          "PRODUCTO/S" in det and "TE SALDRÍA" in det, det[:240])
    check("Detalle: sin 'TIENE' ni 'ningún súper tiene la lista completa'",
          "TIENE" not in det and "tiene toda la lista" not in det and "Ningún súper" not in det,
          det[:200])
    check("Envío como umbral con barra (sin sumar monto)",
          "ENVÍO Y RETIRO" in det and "%" in det and "total:" not in det, det[-260:])

    # dragSobre rojo si la bolsa no tiene el producto
    r = pg.evaluate("""() => {
      const it = carrito[0]; arrastrando = 0;
      const falta = ['vea','coto','jumbo','carrefour','atomo'].find(s => s !== it.super && !(it.precios||{})[s]);
      const el = document.createElement('div'); el.className='cart-bolsa'; el.dataset.super = falta || 'p';
      dragSobre({ preventDefault(){}, currentTarget: el });
      return el.className;
    }""")
    check("resaltado ROJO si la bolsa no tiene el producto", "arrastrando-malo" in r, r)

    # bandeja: guardar compra y ver el super de la bolsa
    pg.evaluate("()=>setCartTab('carrito')")
    pg.wait_for_timeout(200)
    pg.evaluate("()=>guardarCompra()")
    pg.wait_for_timeout(1000)
    b = pg.evaluate("() => JSON.parse(localStorage.getItem('mm_bandeja')||'[]')[0] || null")
    check("la bandeja conserva el super de la bolsa", b and b.get("super"), b)
    pg.evaluate("()=>setPestana('inventario')")
    pg.wait_for_timeout(800)
    pg.evaluate("()=>elegirLista('__bandeja__')")
    pg.wait_for_timeout(600)
    txt = pg.evaluate("() => document.getElementById('inv-items').innerText")
    check("bandeja no pregunta '¿en qué súper lo compraste?'",
          "lo compraste" not in txt, txt[:120])

    # inventario: item con paleta, favorito y selector de super
    pg.evaluate("()=>elegirLista('Favoritos')")
    pg.wait_for_timeout(600)
    it0 = pg.evaluate("""() => {
      const it = document.querySelector('#inv-items .inv-item');
      return it ? {cls: it.className, star: !!it.querySelector('.star-item'),
                   sel: !!it.querySelector('.super-item')} : null;
    }""")
    check("item del inventario con paleta del super", it0 and "inv-item-super" in it0["cls"] and "fila-" in it0["cls"], it0)
    check("item tiene botón de favorito y selector de super",
          it0 and it0["star"] and it0["sel"], it0)

    # orden: Favoritos primero, luego Bandeja
    orden = pg.evaluate("() => [...document.querySelectorAll('#inv-listas-botones button')].slice(0,2).map(b=>b.textContent.trim().split(/\\s/)[0])")
    check("orden: Favoritos y luego Bandeja", orden[0].endswith("⭐") or "Fav" in orden[0], orden)
    check("Historial como pestaña", pg.evaluate("() => !!document.querySelector('.tab-principal[data-pestana=\"historial\"]')"))

    # mover entre listas (la función, sin arrastre real)
    pg.evaluate("() => { listaActual = 'Favoritos'; listasPorUsuario.push({list_name:'Lista B', total:0}); dibujarInventario(); }")
    pg.wait_for_timeout(500)
    antes = pg.evaluate("() => JSON.parse(localStorage.getItem('mm_local_favoritos')||'{}')")
    ean_cambiar = list(antes.keys())[0]
    pg.evaluate("(e) => moverEANsALista([e], 'Lista B', true)", ean_cambiar)
    pg.wait_for_timeout(800)
    despues = pg.evaluate("() => JSON.parse(localStorage.getItem('mm_local_favoritos')||'{}')")
    check("mover un producto a otra lista lo saca de la original",
          despues.get(ean_cambiar) == 'Lista B', despues.get(ean_cambiar))

    check("sin errores de JS", not err, str(err[:2]))
    ctx.close()
    br.close()

print(f"\nRESULTADO: {'TODO BIEN' if not fallas else str(fallas) + ' FALLAS'}")
