"""Seccion 64: panel del carrito con pestañas verticales, Detalle, bolsas,
bandeja en inventario, historial, y exportar alertas."""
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

    # 1. El tab principal se llama "Comparador".
    check("tab principal = Comparador",
          "Comparador" in pg.evaluate("() => document.querySelector('.tab-principal').textContent"))

    # 2. Producto con precios distintos en 2+ supers.
    ean = pg.evaluate("""() => {
      const d = JSON.parse(document.getElementById('mm-datos').textContent);
      const p = d.productos.find(p => p.n_supers >= 2 && p.mayor > p.menor);
      return p.ean;
    }""")
    pg.evaluate("(ean) => { document.getElementById('q').value = ean; return loadProducts(); }", ean)
    pg.wait_for_timeout(1200)
    pg.evaluate("() => document.querySelector('#rows button.btn-add').click()")
    pg.wait_for_timeout(300)

    # 3. BUG: al abrir el carrito siempre se ve la pestaña Carrito.
    pg.evaluate("() => abrirCarrito()")
    pg.wait_for_timeout(500)
    check("al abrir el carrito se ve la pestaña Carrito",
          pg.evaluate("() => cartTab") == "carrito"
          and pg.evaluate("() => document.querySelector('.cart-tab.active').dataset.cartTab") == "carrito")

    # 4. Las bolsas: el producto viene en la bolsa del super mas barato.
    it = pg.evaluate("() => ({super: carrito[0].super, precio: carrito[0].precio, precios: carrito[0].precios})")
    check("el item trae su bolsa (super)", bool(it.get("super")), it)
    check("hay bolsa pintada", pg.evaluate("() => !!document.querySelector('.cart-bolsa')"))
    # 5. Transferir a la bolsa del super mas caro -> toma ESE precio.
    caro = max(it["precios"], key=lambda k: it["precios"][k])
    pg.evaluate("(s) => moverABolsa(0, s)", caro)
    pg.wait_for_timeout(300)
    it2 = pg.evaluate("() => ({super: carrito[0].super, precio: carrito[0].precio})")
    check("transferir a otra bolsa toma el precio de esa bolsa",
          it2["super"] == caro and it2["precio"] == it["precios"][caro], (it2, caro))

    # 6. Pestaña Detalle: tabla + "en qué súper me conviene".
    pg.evaluate("() => setCartTab('detalle')")
    pg.wait_for_timeout(1200)
    det = pg.evaluate("() => document.getElementById('cart-body').innerText")
    check("Detalle tiene la tabla", "LO PAGÁS" in det and "AHORRO" in det, det[:120])
    # Seccion 65: el titulo quedo en "SI REPARTÍS LA COMPRA" + tabla
    # SÚPER / PRODUCTO/S / TE SALDRÍA (ya no "¿en qué súper me conviene?").
    check("Detalle tiene el reparto y la tabla por super",
          "SI REPARTÍS" in det.upper() and "TE SALDRÍA" in det, det[:200])
    check("Detalle avisa mejor en otro super",
          "mejor en" in det, det[:200])

    # 7. Guardar compra -> carrito vacío, bandeja en inventario, historial.
    pg.evaluate("() => setCartTab('carrito')")
    pg.wait_for_timeout(200)
    pg.evaluate("() => guardarCompra()")
    pg.wait_for_timeout(1000)
    check("tras guardar sigue en la pestaña Carrito",
          pg.evaluate("() => cartTab") == "carrito")
    pg.evaluate("() => setPestana('inventario')")
    pg.wait_for_timeout(800)
    check("la bandeja es una lista del inventario",
          pg.evaluate("() => !!document.getElementById('inv-btn-bandeja')"))
    pg.evaluate("() => elegirLista('__bandeja__')")
    pg.wait_for_timeout(600)
    check("la bandeja tiene el producto",
          pg.evaluate("() => document.querySelectorAll('#inv-items .inv-item').length") > 0)
    pg.evaluate("() => abrirHistorialCompras()")
    pg.wait_for_timeout(600)
    # Seccion 65: el historial paso de ventana a PESTAÑA principal.
    check("el historial es una pestaña principal",
          pg.evaluate("() => document.getElementById('pestana-historial').style.display") != "none")

    # 8. Exportar alertas para Telegram.
    pg.evaluate("() => { for (const x of document.querySelectorAll('dialog[open]')) x.close(); }")
    pg.evaluate("() => abrirAlertas()")
    pg.wait_for_timeout(600)
    check("en modo local aparece 'Exportar alertas'",
          pg.evaluate("() => document.getElementById('alertas-exportar').style.display") == "block")

    check("sin errores de JS", not err, str(err[:2]))
    ctx.close()
    br.close()

print(f"\nRESULTADO: {'TODO BIEN' if not fallas else str(fallas) + ' FALLAS'}")
