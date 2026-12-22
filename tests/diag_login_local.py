"""Reproduce el 'undefined' en el botón de sesión."""
from pathlib import Path

from playwright.sync_api import sync_playwright

H = Path(r"D:\Escritorio\Workstation\MARKETMAX\dist\paquete\MarketMax.html")

with sync_playwright() as pw:
    br = pw.chromium.launch()
    ctx = br.new_context(viewport={"width": 1400, "height": 900})
    pg = ctx.new_page()
    err = []
    pg.on("pageerror", lambda e: err.append(str(e)))
    pg.add_init_script("try{localStorage.setItem('marketmax_localidad','Mendoza Capital')}catch(e){}")
    pg.goto(H.as_uri(), wait_until="networkidle")
    pg.wait_for_timeout(2500)
    pg.evaluate("() => { for (const x of document.querySelectorAll('dialog[open]')) x.close(); }")

    # Lo que contesta el adaptador a un login
    r = pg.evaluate("""async () => {
        const res = await fetch('/api/login', {method:'POST',
            headers:{'Content-Type':'application/json'},
            body: JSON.stringify({username:'juanserra', password:'x', recordar:true})});
        return {status: res.status, body: await res.json()};
    }""")
    print("respuesta de /api/login:", r)
    print("  ¿trae token?   ", "token" in r["body"])
    print("  ¿trae username?", "username" in r["body"])

    # Simular lo que hace submitAuth con esa respuesta
    sim = pg.evaluate("""async () => {
        const res = await fetch('/api/login', {method:'POST',
            headers:{'Content-Type':'application/json'},
            body: JSON.stringify({username:'juanserra', password:'x', recordar:true})});
        const data = await res.json();
        if (!res.ok) return {guardaria: false, motivo: 'res.ok es false'};
        localStorage.setItem('marketmax_user', data.username);
        return {guardaria: true, guardado: String(localStorage.getItem('marketmax_user'))};
    }""")
    print("\nlo que haría submitAuth:", sim)

    # Y el botón
    btn = pg.evaluate("""() => {
        const b = document.getElementById('auth-btn');
        return b ? b.textContent.trim() : null;
    }""")
    print("texto del botón justo después:", repr(btn))
    print("errores JS:", err[:2])
    ctx.close()
    br.close()
