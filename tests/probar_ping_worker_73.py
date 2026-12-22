"""Seccion 73: "Probar Telegram" del paquete ahora va al Worker (/probar)."""
import json
import re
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
    llamadas = []

    def atender(route):
        req = route.request
        llamadas.append({"url": req.url, "body": json.loads(req.post_data or "{}")})
        route.fulfill(status=200, content_type="application/json",
                      body='{"ok":true,"pong":true,"chat":"1448333475"}')

    pg.route("https://marketmax-alertas.juanserracam1305.workers.dev/probar", atender)
    pg.goto(H.as_uri(), wait_until="networkidle")
    pg.wait_for_timeout(2000)
    pg.evaluate("() => { for (const x of document.querySelectorAll('dialog[open]')) x.close(); }")

    r = pg.evaluate("""async () => {
      const res = await fetch('/api/telegram/ping');
      const d = await res.json().catch(() => ({}));
      return {status: res.status, d};
    }""")
    check("ping responde ok", r["status"] == 200 and r["d"].get("ok") is True, r)
    check("fue al Worker /probar (no al tunel de la PC)", len(llamadas) == 1, llamadas)
    if llamadas:
        b = llamadas[0]["body"]
        check("manda el codigo del perfil", str(b.get("codigo", "")).split("-")[0] in ("juanserra", "raderlycampos"), b)
    check("sin errores de JS", not err, err[:2])
    ctx.close()
    br.close()

print(f"\nRESULTADO: {'TODO BIEN' if not fallas else str(fallas) + ' FALLAS'}")
