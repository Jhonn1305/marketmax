from playwright.sync_api import sync_playwright

PRODS = [
    ("7500435204026", "Maquina Afeitar Venus Intima Esp Area 1"),
    ("7798184583022", "Limpiador Concentrado Multimax Vidrios"),
]

with sync_playwright() as pw:
    b = pw.chromium.launch()
    p = b.new_page(viewport={"width": 1400, "height": 900})
    errores = []
    p.on("console", lambda m: errores.append(m.text) if m.type == "error" else None)
    p.add_init_script("localStorage.setItem('marketmax_invitado','1')")
    p.goto("http://127.0.0.1:3000/", wait_until="networkidle")
    p.wait_for_selector("#q")

    for ean, nombre in PRODS:
        p.evaluate("([e,n]) => agregarAlCarrito(e, n, 0, '{}')", [ean, nombre])
        p.wait_for_timeout(400)

    p.evaluate("abrirCarrito()")
    p.wait_for_timeout(3500)

    corte = p.evaluate("""() => {
      const body = document.getElementById('cart-body');
      const br = body.getBoundingClientRect();
      const malos = [];
      body.querySelectorAll('td, div, table').forEach(el => {
        const r = el.getBoundingClientRect();
        if (r.width > 0 && r.right > br.right + 0.5) {
          malos.push({ tag: el.tagName, texto: el.textContent.trim().slice(0, 24),
                       right: Math.round(r.right), limite: Math.round(br.right) });
        }
      });
      const tab = body.querySelector('table');
      return {
        hayTabla: !!tab,
        anchoTabla: tab ? Math.round(tab.getBoundingClientRect().width) : 0,
        anchoBody: Math.round(br.width),
        scrollHorizontal: body.scrollWidth > body.clientWidth,
        desbordados: malos.slice(0, 8)
      };
    }""")
    print(corte)

    box = p.evaluate("() => { const b = document.getElementById('cart-body'); const r = b.getBoundingClientRect(); return {x: r.x, y: r.y, w: r.width}; }")
    p.screenshot(path=r"D:\Escritorio\MARKETMAX\tests\revision\carrito_tabla.png",
                 clip={"x": box["x"], "y": box["y"], "width": int(box["w"]), "height": 500})
    print("errores:", errores or "ninguno")
    b.close()
