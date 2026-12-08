"""Verifica que el boton Home sea una silueta de casa negra (SVG), no un emoji."""
from playwright.sync_api import sync_playwright

with sync_playwright() as pw:
    b = pw.chromium.launch()
    p = b.new_page(viewport={"width": 1400, "height": 800})
    errores = []
    p.on("console", lambda m: errores.append(m.text) if m.type == "error" else None)
    p.add_init_script("localStorage.setItem('marketmax_invitado','1')")
    p.goto("http://127.0.0.1:3000/", wait_until="networkidle")
    p.wait_for_selector("#home-btn")

    datos = p.evaluate("""() => {
      const btn = document.getElementById('home-btn');
      const svg = btn.querySelector('svg');
      const path = svg.querySelector('path');
      const r = svg.getBoundingClientRect();
      return {
        texto: btn.textContent.trim(),
        haySvg: !!svg,
        anchoSvg: Math.round(r.width),
        altoSvg: Math.round(r.height),
        fill: getComputedStyle(path).fill,
        deshabilitado: btn.disabled,
        ariaLabel: btn.getAttribute('aria-label')
      };
    }""")
    print(datos)
    p.screenshot(path=r"D:\Escritorio\MARKETMAX\tests\revision\home_negro_inicio.png",
                 clip={"x": 0, "y": 0, "width": 700, "height": 150})

    p.fill("#q", "caramelos mogul")
    p.press("#q", "Enter")
    p.wait_for_timeout(1500)
    p.screenshot(path=r"D:\Escritorio\MARKETMAX\tests\revision\home_negro_on.png",
                 clip={"x": 0, "y": 0, "width": 700, "height": 150})
    print("deshabilitado tras buscar:", p.evaluate("document.getElementById('home-btn').disabled"))
    print("filas:", p.evaluate("document.querySelectorAll('tbody tr').length"))
    print("errores:", errores or "ninguno")
    b.close()
