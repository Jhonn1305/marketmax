"""Prueba aislada: restaurarFavoritos rechaza archivos que no son respaldo."""
import json
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:3000"
D = Path(r"D:\Escritorio\Workstation\MARKETMAX\tests\descargas")
D.mkdir(parents=True, exist_ok=True)

casos = {
    "no_json": ("nojson.json", "esto no es json {{{"),
    "sin_formato": ("sinformato.json", json.dumps({"listas": [{"ean": "1"}]})),
    "formato_ajeno": ("ajeno.json", json.dumps({"formato": "otra-cosa", "listas": []})),
    "vacio": ("vacio.json", json.dumps({"formato": "marketmax-respaldo",
                                        "version": 1, "listas": [], "alertas": []})),
}

with sync_playwright() as pw:
    nav = pw.chromium.launch()
    pg = nav.new_context().new_page()
    msgs = []
    pg.on("dialog", lambda d: (msgs.append(d.message), d.accept()))
    pg.goto(BASE, wait_until="domcontentloaded")
    time.sleep(2)
    pg.evaluate("""() => {
        localStorage.setItem('marketmax_localidad','Mendoza Capital');
        for (const id of ['localidad-modal','auth-modal']) {
            const m=document.getElementById(id); if(m&&m.open)m.close();
        }
    }""")

    fallas = 0
    for nombre, (arch, contenido) in casos.items():
        ruta = D / arch
        ruta.write_text(contenido, encoding="utf-8")
        antes = len(msgs)
        # Se dispara el handler como lo hace el input file, con un File real.
        pg.evaluate("""async (txt) => {
            const f = new File([txt], 'x.json', {type:'application/json'});
            const inp = document.getElementById('respaldo-file');
            const dt = new DataTransfer();
            dt.items.add(f);
            inp.files = dt.files;
            await restaurarFavoritos(inp);
        }""", contenido)
        time.sleep(0.6)
        nuevos = msgs[antes:]
        ok = len(nuevos) > 0
        print(f"  {'OK   ' if ok else 'FALLA'} {nombre:16} -> {nuevos[:1]}")
        if not ok:
            fallas += 1

    nav.close()

print(f"\nRESULTADO: {len(casos) - fallas} OK, {fallas} fallas")
