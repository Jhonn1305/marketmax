"""Mide cuanto tarda tildar favorito y agregar al carrito."""
import asyncio
import sys

sys.stdout.reconfigure(encoding="utf-8")
URL = "http://127.0.0.1:3000/"

# Se mide DENTRO de la pagina, con MutationObserver, para no depender del
# tiempo de ida y vuelta de Playwright (que agregaria ~10 ms de ruido).
MEDIR = """
(accion) => new Promise((resolve) => {
  const fila = document.querySelector('#rows tr');
  if (!fila) return resolve(null);
  const star = fila.querySelector('.star');
  const btn = fila.querySelector('button.btn-add');
  const el = accion === 'favorito' ? star : btn;
  if (!el) return resolve(null);
  const antes = accion === 'favorito'
    ? star.classList.contains('active')
    : btn.classList.contains('en-carrito');
  const t0 = performance.now();
  const obs = new MutationObserver(() => {
    const ahora = accion === 'favorito'
      ? star.classList.contains('active')
      : btn.classList.contains('en-carrito');
    if (ahora !== antes) {
      obs.disconnect();
      resolve(performance.now() - t0);
    }
  });
  obs.observe(fila, { attributes: true, subtree: true, childList: true,
                      characterData: true });
  el.click();
  setTimeout(() => { obs.disconnect(); resolve(-1); }, 6000);
})
"""


async def main():
    from playwright.async_api import async_playwright
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        ctx = await b.new_context(viewport={"width": 1500, "height": 900})
        await ctx.add_init_script(
            "localStorage.setItem('marketmax_invitado','1')")
        pg = await ctx.new_page()
        await pg.goto(URL, wait_until="domcontentloaded", timeout=60000)
        await pg.wait_for_timeout(5000)

        # Usuario de prueba para que los favoritos toquen el servidor de verdad.
        r = await pg.evaluate("""async () => {
            const u = 'medir_' + Date.now();
            const body = JSON.stringify({username: u, password: 'medir123456'});
            const H = {'Content-Type': 'application/json'};
            let res = await fetch('/api/register', {method:'POST', headers:H, body});
            if (!res.ok) res = await fetch('/api/login', {method:'POST', headers:H, body});
            const d = await res.json();
            if (d.token) localStorage.setItem('marketmax_token', d.token);
            return d.token ? 'ok' : JSON.stringify(d);
        }""")
        print("login:", r)
        await pg.reload(wait_until="domcontentloaded")
        await pg.wait_for_timeout(6000)

        for accion in ["favorito", "carrito"]:
            tiempos = []
            for _ in range(5):
                t = await pg.evaluate(MEDIR, accion)
                if isinstance(t, (int, float)) and t >= 0:
                    tiempos.append(t)
                await pg.wait_for_timeout(700)
            if tiempos:
                prom = sum(tiempos) / len(tiempos)
                print(f"{accion:<10} " + ", ".join(f"{x:.0f}ms" for x in tiempos)
                      + f"   promedio {prom:.0f} ms")
            else:
                print(f"{accion:<10} no cambio nunca (revisar)")


asyncio.run(main())
