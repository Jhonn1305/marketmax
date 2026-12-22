"""Seccion 63: switch de comparaciones, carrito/bandeja local, lista del
inventario y nombre del local, con el paquete abierto como archivo (file://)."""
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
    dial = []
    pg.on("dialog", lambda d: (dial.append((d.type, d.message)), d.accept()))
    pg.add_init_script("try{localStorage.setItem('marketmax_localidad','Mendoza Capital')}catch(e){}")
    pg.goto(H.as_uri(), wait_until="networkidle")
    pg.wait_for_timeout(2500)
    pg.evaluate("() => { for (const x of document.querySelectorAll('dialog[open]')) x.close(); }")

    # 0. La sesion se siembra en file:// (antes el script de arranque salia por
    #    el hostname "" y no hacia nada).
    ses = pg.evaluate("""() => ({u: localStorage.getItem('marketmax_user'),
        t: localStorage.getItem('marketmax_token')})""")
    check("sesion sembrada en file://", ses["u"] and ses["u"] != "local", ses)
    check("los favoritos del perfil se sembraron",
          pg.evaluate("() => Object.keys(JSON.parse(localStorage.getItem('mm_local_favoritos')||'{}')).length") > 0)

    # 1. Lista del inventario se abre (el onclick tenia comillas dobles rotas).
    pg.evaluate("() => setPestana('inventario')")
    pg.wait_for_timeout(1200)
    nbot = pg.evaluate("() => document.querySelectorAll('#inv-listas-botones button').length")
    check("hay botones de lista", nbot > 0, nbot)
    if nbot:
        pg.evaluate("() => document.querySelector('#inv-listas-botones button').click()")
        pg.wait_for_timeout(800)
        items = pg.evaluate("() => document.querySelectorAll('#inv-items .inv-item').length")
        check("la lista muestra sus items", items > 0, items)

    # 2. Comparaciones apagadas: un manual en COTO no aparece en la fila.
    r = pg.evaluate("""async () => {
      const lm = await fetch('/api/location', {method:'POST', headers:{'Content-Type':'application/json'},
        body: JSON.stringify({nombre:'Oscar David'})}).then(r=>r.json());
      const mp = await fetch('/api/manual_product', {method:'POST', headers:{'Content-Type':'application/json'},
        body: JSON.stringify({name:'Producto Prueba Z', brand:'M', supermarket:lm.id, price:'2222',
                              fecha:'2026-12-14'})}).then(r=>r.json());
      await fetch('/api/manual_config', {method:'PUT', headers:{'Content-Type':'application/json'},
        body: JSON.stringify({en_comparaciones:false})});
      const prods = await fetch('/api/products?q=Producto%20Prueba%20Z&limit=5').then(r=>r.json());
      const row = (prods.rows || [])[0] || null;
      return {lm, mp, row};
    }""")
    row = r.get("row") or {}
    print("   con comparaciones apagado, prices:", row.get("prices"), "winner:", row.get("winner"))
    check("con comparaciones apagado el precio manual NO se muestra",
          r["lm"]["id"] not in (row.get("prices") or {}), row.get("prices"))
    # la fila en la tabla no tiene color de COTO ni Diferencia
    pg.evaluate("""async () => {
      document.getElementById('q').value = 'Producto Prueba Z'; await loadProducts();
    }""")
    pg.wait_for_timeout(1200)
    fila = pg.evaluate("""() => { const tr=document.querySelector('#rows tr'); if(!tr) return null;
      const td=tr.querySelectorAll('td');
      return {clase: tr.className, menor: td[2].innerText.trim(), dif: td[5].innerText.trim()}; }""")
    print("   fila:", fila)
    check("sin comparaciones no pinta el color del super",
          fila and ("fila-" + r["lm"]["id"]) not in fila["clase"], fila)
    # prender de nuevo
    pg.evaluate("""async () => {
      await fetch('/api/manual_config', {method:'PUT', headers:{'Content-Type':'application/json'},
        body: JSON.stringify({en_comparaciones:true})});
    }""")
    pg.evaluate("""async () => {
      document.getElementById('q').value = 'Producto Prueba Z'; await loadProducts();
    }""")
    pg.wait_for_timeout(1000)
    fila2 = pg.evaluate("""() => { const tr=document.querySelector('#rows tr'); if(!tr) return null;
      const td=tr.querySelectorAll('td');
      return {clase: tr.className, menor: td[2].innerText.trim()}; }""")
    print("   fila con comparaciones:", fila2)
    check("con comparaciones prendido vuelve el precio manual",
          fila2 and "2.222" in fila2["menor"], fila2)

    # 3. El nombre del local en la leyenda (antes salia loc_xxxx).
    pg.evaluate("() => refrescarSupersCargados()")
    pg.wait_for_timeout(800)
    ley = pg.evaluate("() => document.getElementById('leyenda').innerText")
    check("el local nuevo se llama Oscar David", "Oscar David" in ley, ley[:200])

    # 4. Carrito: guardar compra sin prompt -> bandeja, carrito vacio.
    pg.evaluate("() => setPestana('comparar')")
    pg.wait_for_timeout(600)
    pg.evaluate("() => { const b=document.querySelector('#rows button.btn-add'); if (b) b.click(); }")
    pg.wait_for_timeout(400)
    pg.evaluate("() => abrirCarrito()")
    pg.wait_for_timeout(600)
    dial.clear()
    pg.evaluate("() => guardarCompra()")
    pg.wait_for_timeout(1200)
    check("guardar compra no da 'Failed to fetch'",
          not any("Failed" in m for _, m in dial), dial)
    check("el carrito queda vacio", pg.evaluate("() => carrito.length") == 0)
    band = pg.evaluate("() => JSON.parse(localStorage.getItem('mm_bandeja')||'[]')")
    check("el producto pasa a la bandeja", len(band) > 0, band)
    check("la pestaña queda en Carrito (vacio)", pg.evaluate("() => cartTab") == "carrito")
    # La bandeja es una lista del inventario
    check("la bandeja es lista del inventario",
          pg.evaluate("() => !!document.getElementById('inv-btn-bandeja')"))

    # 5. El gráfico: switch de precio manual aparece si el producto tiene manual.
    ean = r["mp"].get("ean")
    if ean:
        pg.evaluate("() => { for (const x of document.querySelectorAll('dialog[open]')) x.close(); }")
        pg.evaluate("""(ean) => openDetails(ean, 'Producto Prueba Z')""", ean)
        pg.wait_for_timeout(1200)
        sw = pg.evaluate("() => document.getElementById('switch-historico-manual').style.display")
        check("el switch de precio manual aparece", sw != "none", sw)

    check("sin errores de JS", not err, str(err[:2]))
    ctx.close()
    br.close()

print(f"\nRESULTADO: {'TODO BIEN' if not fallas else str(fallas) + ' FALLAS'}")
