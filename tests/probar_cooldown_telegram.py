"""Seccion 74: el boton "Probar Telegram" tiene cooldown de 60 s con ruedita."""
import json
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
        llamadas.append(1)
        route.fulfill(status=200, content_type="application/json",
                      body='{"ok":true,"pong":true,"chat":"1"}')

    pg.route("https://marketmax-alertas.juanserracam1305.workers.dev/probar", atender)
    pg.goto(H.as_uri(), wait_until="networkidle")
    pg.wait_for_timeout(1500)
    pg.evaluate("() => { for (const x of document.querySelectorAll('dialog[open]')) x.close(); }")
    pg.evaluate("() => { localStorage.removeItem('mm_tg_cooldown_hasta'); }")
    pg.evaluate("() => openManualModal()")
    pg.wait_for_timeout(400)
    pg.evaluate("() => setTabManual('config')")
    pg.wait_for_timeout(400)

    check("la ruedita arranca oculta",
          pg.evaluate("() => getComputedStyle(document.getElementById('tg-ping-rueda')).display") == "none")

    pg.evaluate("() => probarTelegram()")
    pg.wait_for_timeout(900)
    check("el boton queda deshabilitado", pg.evaluate("() => document.getElementById('tg-ping-btn').disabled"))
    check("la ruedita aparece",
          pg.evaluate("() => getComputedStyle(document.getElementById('tg-ping-rueda')).display") != "none")
    check("muestra los segundos",
          "s" in pg.evaluate("() => document.getElementById('tg-ping-espera').textContent"))
    check("llamo una vez", len(llamadas) == 1, llamadas)

    # segundo clic no llama
    pg.evaluate("() => probarTelegram()")
    pg.wait_for_timeout(300)
    check("segundo clic no llama (cooldown)", len(llamadas) == 1, llamadas)

    # forzar el vencimiento -> se habilita y la rueda desaparece
    pg.evaluate("() => { localStorage.setItem('mm_tg_cooldown_hasta', String(Date.now() + 1500)); }")
    pg.wait_for_timeout(2300)
    pg.evaluate("() => pintarCooldownTelegram()")
    check("al vencer se habilita", not pg.evaluate("() => document.getElementById('tg-ping-btn').disabled"))
    check("la ruedita se va",
          pg.evaluate("() => getComputedStyle(document.getElementById('tg-ping-rueda')).display") == "none")
    check("sin errores de JS", not err, err[:2])
    ctx.close()
    br.close()

print(f"\nRESULTADO: {'TODO BIEN' if not fallas else str(fallas) + ' FALLAS'}")
