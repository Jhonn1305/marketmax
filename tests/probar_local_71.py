"""Seccion 71: el paquete puede SUBIR sus alertas al Worker (file://).

No toca red: intercepta el POST al Worker y comprueba que el cuerpo lleva el
codigo de acceso del perfil y sus alertas. Tambien que sin URL de Worker el
boton avisa y no rompe la pagina.
"""
import re
from pathlib import Path

from playwright.sync_api import sync_playwright

H = Path(r"D:\Escritorio\MARKETMAX\dist\paquete\MarketMax.html")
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

    # ---------- 1. Tal cual sale el paquete: sin URL del Worker ----------
    ctx = br.new_context(viewport={"width": 1400, "height": 900})
    pg = ctx.new_page()
    err = []
    pg.on("pageerror", lambda e: err.append(str(e)))
    pg.on("dialog", lambda d: d.accept())
    pg.goto(H.as_uri(), wait_until="networkidle")
    pg.wait_for_timeout(2000)
    pg.evaluate("() => { for (const x of document.querySelectorAll('dialog[open]')) x.close(); }")

    datos = pg.evaluate("""() => { const d = JSON.parse(document
        .getElementById('mm-datos').textContent);
        return {accesos: Object.keys(d.accesos || {}), worker: d.alertas_worker_url}; }""")
    check("el paquete trae el acceso del perfil", "raderlycampos" in datos["accesos"], datos)
    check("el paquete no trae URL de Worker (falta configurarla)",
          datos["worker"] is None, datos["worker"])

    pg.evaluate("""() => {
        localStorage.setItem('mm_local_alertas', JSON.stringify(['7790001','7790002']));
    }""")
    pg.reload(wait_until="networkidle")
    pg.wait_for_timeout(1500)
    pg.evaluate("() => { for (const x of document.querySelectorAll('dialog[open]')) x.close(); }")
    pg.evaluate("() => abrirAlertas()")
    pg.wait_for_timeout(500)
    vis = pg.evaluate("() => getComputedStyle(document.getElementById('alertas-exportar')).display")
    check("el bloque de subir aparece en el paquete", vis != "none", vis)
    check("el boton de subir existe",
          pg.evaluate("() => !!document.getElementById('alertas-subir-btn')"))

    pg.evaluate("() => subirAlertasTelegram()")
    pg.wait_for_timeout(500)
    txt = pg.evaluate("() => document.getElementById('alertas-subir-resultado').textContent")
    check("sin URL de Worker avisa", "URL" in txt or "no trae" in txt.lower(), txt)
    check("sin errores de pagina (sin URL)", not err, err[:3])
    ctx.close()

    # ---------- 2. Paquete con URL del Worker (se le inyecta el dato) ----------
    html = H.read_text(encoding="utf-8")
    # El `<script id="mm-datos">` tiene el JSON. Se agrega la URL al JSON
    # embebido, igual que haria build_paquete con worker_url.txt.
    m = re.search(r'(<script[^>]*id="mm-datos"[^>]*>)(.*?)(</script>)', html, re.S)
    assert m, "no esta mm-datos"
    import json as _json
    d = _json.loads(m.group(2))
    d["alertas_worker_url"] = "https://worker.example/alertas"
    html2 = html[:m.start(2)] + _json.dumps(d, ensure_ascii=False, separators=(",", ":")) + html[m.end(2):]
    tmp = Path(r"D:\Escritorio\MARKETMAX\tests\_mm_worker.html")
    tmp.write_text(html2, encoding="utf-8")

    ctx = br.new_context(viewport={"width": 1400, "height": 900})
    pg = ctx.new_page()
    err2 = []
    pg.on("pageerror", lambda e: err2.append(str(e)))
    pg.on("dialog", lambda d: d.accept())
    enviados = []

    def atender(route):
        req = route.request
        import json
        enviados.append(json.loads(req.post_data or "{}"))
        route.fulfill(status=200, content_type="application/json",
                      body='{"ok":true,"usuario":"raderlycampos","alertas":2}')

    pg.route("https://worker.example/**", atender)
    pg.goto(tmp.as_uri(), wait_until="networkidle")
    pg.wait_for_timeout(1500)
    pg.evaluate("() => { for (const x of document.querySelectorAll('dialog[open]')) x.close(); }")
    pg.evaluate("() => localStorage.setItem('mm_local_alertas', JSON.stringify(['7790001','7790002']))")
    pg.reload(wait_until="networkidle")
    pg.wait_for_timeout(1500)
    pg.evaluate("() => { for (const x of document.querySelectorAll('dialog[open]')) x.close(); }")
    pg.evaluate("() => abrirAlertas()")
    pg.wait_for_timeout(400)
    pg.evaluate("() => subirAlertasTelegram()")
    pg.wait_for_timeout(800)

    txt2 = pg.evaluate("() => document.getElementById('alertas-subir-resultado').textContent")
    check("con URL de Worker sube", "Subidas" in txt2, txt2)
    check("mando al Worker", len(enviados) == 1, enviados)
    if enviados:
        c = enviados[0]
        check("el cuerpo lleva el codigo del perfil",
              isinstance(c.get("codigo"), str) and c["codigo"].startswith("raderlycampos-"), c.get("codigo"))
        check("el cuerpo lleva las 2 alertas",
              c.get("alertas") == ["7790001", "7790002"], c.get("alertas"))
    check("sin errores de pagina (con URL)", not err2, err2[:3])
    ctx.close()
    br.close()
    try:
        tmp.unlink()
    except OSError:
        pass

print(f"\nRESULTADO: {'TODO BIEN' if not fallas else str(fallas) + ' FALLAS'}")
