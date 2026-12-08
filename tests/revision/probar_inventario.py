from playwright.sync_api import sync_playwright
import json, urllib.request

def api(m, r, token=None, c=None):
    d = json.dumps(c).encode() if c is not None else None
    q = urllib.request.Request("http://127.0.0.1:3000" + r, data=d, method=m)
    q.add_header("Content-Type", "application/json")
    if token: q.add_header("Authorization", "Bearer " + token)
    with urllib.request.urlopen(q, timeout=60) as x: return json.load(x)

codigo = None
for l in open(r"D:\Escritorio\MARKETMAX\para_raderlycampos\config.txt", encoding="utf-8", errors="replace"):
    if l.strip().upper().startswith("ACCESO="): codigo = l.split("=",1)[1].strip()
tok = api("POST", "/api/acceso", c={"codigo": codigo})["token"]

with sync_playwright() as pw:
    b = pw.chromium.launch()
    p = b.new_page(viewport={"width": 1500, "height": 950})
    errs = []
    p.on("pageerror", lambda e: errs.append(str(e)))
    p.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    p.add_init_script(f"localStorage.setItem('marketmax_token', {json.dumps(tok)});localStorage.setItem('marketmax_invitado','1');")
    p.goto("http://127.0.0.1:3000/", wait_until="networkidle")
    p.wait_for_selector("#rows tr .btn-add", timeout=20000)

    p.click('[data-pestana="inventario"]')
    p.wait_for_timeout(2500)
    info = p.evaluate("""() => ({
      compararVisible: document.getElementById('panel-comparar').style.display !== 'none',
      invVisible: document.getElementById('pestana-inventario').style.display !== 'none',
      listas: [...document.querySelectorAll('.inv-lista-btn')].map(b => b.innerText.replace(/\\n/g,' ')),
      titulo: document.getElementById('inv-titulo-lista').innerText,
      items: document.querySelectorAll('#inv-items .inv-item').length,
      cuenta: document.getElementById('inv-cuenta').innerText
    })""")
    print(json.dumps(info, ensure_ascii=False, indent=1))
    p.screenshot(path=r"D:\Escritorio\MARKETMAX\tests\revision\inventario.png")
    print("errores:", errs or "ninguno")
    b.close()
