"""Monitor file://: grandes cambios, filtros y paneles que ya existían."""
import json
from pathlib import Path

from playwright.sync_api import sync_playwright

RAIZ = Path(__file__).resolve().parents[1]
H = RAIZ / "monitor" / "monitor.html"


def main():
    with sync_playwright() as pw:
        br = pw.chromium.launch()
        pg = br.new_page(viewport={"width": 1400, "height": 950})
        errores, pedidos = [], []
        pg.on("pageerror", lambda e: errores.append(str(e)))
        pg.on("request", lambda r: pedidos.append(r.url) if not r.url.startswith("file:") else None)
        pg.add_init_script("localStorage.clear();")
        pg.clock.install(time=__import__("datetime").datetime.now().astimezone())
        pg.goto(H.as_uri(), wait_until="domcontentloaded")
        pg.wait_for_timeout(200)
        assert pg.url.startswith("file:///"), pg.url
        assert pg.locator("#grandes h2").inner_text().startswith("Grandes cambios")

        def tabla():
            return pg.locator("#lista-grandes tr[data-super]").evaluate_all(
                "trs => trs.map(tr => ({super:tr.dataset.super, dia:tr.dataset.dia, "
                "variacion:Number(tr.lastElementChild.textContent.trim().replace('%',''))}))")

        def esperadas(limite):
            lista = [(c["despues"] / c["antes"] - 1) * 100 for c in datos["cambios"]
                      if c["antes"] > 0 and c["despues"] > 0 and abs(c["despues"] / c["antes"] - 1) * 100 >= limite]
            return len(lista), max(abs(x) for x in lista) if lista else 0

        datos = json.loads(pg.evaluate("JSON.stringify(D)"))
        pg.reload(wait_until="domcontentloaded")
        historial = (RAIZ / "monitor" / "cambios.jsonl").read_text(encoding="utf-8").splitlines()
        assert len(datos["cambios"]) >= 89 and len(datos["cambios"]) == len(historial), len(historial)
        fuente = [{k: c[k] for k in c if not k.startswith("_")} for c in datos["cambios"]]
        assert fuente == [json.loads(lin) for lin in historial if lin.strip()]
        assert all(c.get("_nombre") for c in datos["cambios"])
        assert pg.locator("#umbral").input_value() == "50"
        assert not [u for u in pedidos if not u.endswith("/monitor/cambios.jsonl")], pedidos
        filas = tabla()
        n, mayor = esperadas(50)
        assert len(filas) == n and n > 0, (len(filas), n)
        assert abs(abs(filas[0]["variacion"]) - mayor) < 0.051, (filas[0], mayor)
        assert [abs(f["variacion"]) for f in filas] == sorted([abs(f["variacion"]) for f in filas], reverse=True)
        n35, _ = esperadas(35)
        if any(c["despues"] < c["antes"] for c in datos["cambios"] if c["antes"] > 0 and c["despues"] > 0):
            pg.locator("#umbral").fill("35")
            assert len(tabla()) == n35 and any(c["variacion"] < 0 for c in tabla())
        for valor in ("10", "", "0", "10000", "-5"):
            pg.locator("#umbral").fill(valor)
            n, _ = esperadas(float(valor)) if valor not in ("", "0", "-5") else (0, 0)
            assert len(tabla()) == n, (valor, len(tabla()), n)
            assert pg.locator("#umbral").evaluate("campo => campo.matches(':invalid')") == (valor in ("0", "-5")), valor
        pg.locator("#umbral").fill("50")
        assert pg.locator("#umbral").evaluate("campo => campo.matches(':valid')")
        original = len(tabla())

        # Navegación por teclado: conserva el detalle para un súper y un día.
        pg.locator("#lista-grandes tr[data-super]").first.focus()
        pg.keyboard.press("Enter")
        elegida = tabla()[0]
        detalle = pg.locator("#salida h2").all_inner_texts()
        assert len(detalle) == 1 and detalle[0].startswith(datos["nombre"][elegida["super"]]), detalle
        assert pg.locator("#d1").input_value() == elegida["dia"] and pg.locator("#d2").input_value() == elegida["dia"]
        otro = next(f for f in tabla() if f["super"] != elegida["super"] and f["dia"] != elegida["dia"])
        pg.locator(f'#lista-grandes tr[data-super="{otro["super"]}"][data-dia="{otro["dia"]}"]').first.click()
        detalle = pg.locator("#salida h2").all_inner_texts()
        assert len(detalle) == 1 and detalle[0].startswith(datos["nombre"][otro["super"]]), detalle
        assert pg.locator("#d1").input_value() == otro["dia"] and pg.locator("#d2").input_value() == otro["dia"]
        pg.locator("#ver-todos-supers").click()
        assert len(pg.locator("#salida h2").all_inner_texts()) > 1
        pg.locator('button[data-dias="30"]').click()
        assert len(tabla()) == original
        assert pg.locator("#salida h2").count() == 5
        assert not errores, errores
        assert pg.locator("table.heat tr").count() == 25
        assert pg.locator("tr[data-ean]").count() > 0
        assert pg.locator("#nsepa").inner_text() == f'{len(datos["sepa"])} productos'
        assert not pedidos, pedidos
        print(f"OK: file local, {len(datos['cambios'])} cambios, {original} grandes >=50%; {len(datos['sepa'])} SEPA; filtros teclado/ratón, umbral, subas y bajas; sin errores ni red")
        br.close()


if __name__ == "__main__":
    main()
