"""Prueba del respaldo de favoritos en el navegador real (servidor + modo local).

No toca la base: usa una cuenta de prueba y la borra al final.
"""
import json
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:3000"
USER = f"prueba_respaldo_{int(time.time())}"
PASS = "probando123"
DESCARGAS = Path(r"D:\Escritorio\Workstation\MARKETMAX\tests\descargas")
DESCARGAS.mkdir(parents=True, exist_ok=True)

OK = FAIL = 0


def chequear(nombre, cond, detalle=""):
    global OK, FAIL
    if cond:
        OK += 1
        print(f"  OK    {nombre}")
    else:
        FAIL += 1
        print(f"  FALLA {nombre}   {detalle}")


with sync_playwright() as pw:
    nav = pw.chromium.launch()
    ctx = nav.new_context(accept_downloads=True)
    pg = ctx.new_page()
    errores = []
    msgs = []          # mensajes de alert()/confirm()
    pg.on("console", lambda m: errores.append(m.text) if m.type == "error" else None)
    pg.on("pageerror", lambda e: errores.append(str(e)))
    pg.on("dialog", lambda d: (msgs.append(d.message), d.accept()))

    print("=== 1. Crear cuenta y agregar un favorito ===")
    # EAN reales de la base: con EAN inventados el nombre queda null y la
    # prueba "guarda el nombre" falla por datos, no por codigo.
    import sqlite3 as _sq
    _c = _sq.connect(r"D:\Escritorio\Workstation\MARKETMAX\db\marketmax.db")
    REALES = [r[0] for r in _c.execute(
        "SELECT ean FROM products WHERE name IS NOT NULL AND brand IS NOT NULL LIMIT 2")]
    _c.close()
    print("    EAN de prueba:", REALES)
    pg.goto(BASE, wait_until="domcontentloaded")
    time.sleep(2)
    # La primera visita abre el modal de localidad antes de nada: se cierra.
    pg.evaluate("""() => {
        localStorage.setItem('marketmax_localidad', 'Mendoza Capital');
        const m = document.getElementById('localidad-modal');
        if (m && m.open) m.close();
    }""")
    pg.evaluate("""(u) => fetch('/api/register', {
        method:'POST', headers:{'Content-Type':'application/json'},
        body: JSON.stringify({username: u, password: 'probando123'})
    }).then(r => r.json()).then(d => { localStorage.setItem('marketmax_token', d.token || ''); })""", USER)
    time.sleep(1)
    tok = pg.evaluate("() => localStorage.getItem('marketmax_token')")
    chequear("cuenta creada con token", bool(tok), str(tok)[:30])

    # Agregar 2 favoritos por API (mas confiable que buscar en la tabla)
    r = pg.evaluate("""async (eans) => {
        const t = localStorage.getItem('marketmax_token');
        const h = { 'Content-Type':'application/json', 'Authorization':'Bearer ' + t };
        const a = await fetch('/api/watchlist', {method:'POST', headers:h,
            body: JSON.stringify({ean: eans[0], list_name:'Favoritos'})});
        const b = await fetch('/api/watchlist', {method:'POST', headers:h,
            body: JSON.stringify({ean: eans[1], list_name:'Compras'})});
        return [a.status, b.status];
    }""", REALES)
    chequear("2 favoritos agregados", all(x == 200 for x in r), str(r))

    print("\n=== 2. Descargar el respaldo ===")
    pg.reload(wait_until="domcontentloaded")
    time.sleep(2)
    # En la primera visita se abre solo el modal de localidad: cerrarlo.
    pg.evaluate("""() => {
        localStorage.setItem('marketmax_localidad', 'Mendoza Capital');
        const m = document.getElementById('localidad-modal');
        if (m && m.open) m.close();
    }""")
    time.sleep(0.5)
    # Queda la sesion: se inyecta el token directo (mas estable que el form).
    pg.evaluate("(t) => localStorage.setItem('marketmax_token', t)", tok)
    pg.reload(wait_until="domcontentloaded")
    time.sleep(2)
    pg.evaluate("""() => {
        const m = document.getElementById('localidad-modal');
        if (m && m.open) m.close();
    }""")
    chequear("hay sesión iniciada",
             "prueba_respaldo" in pg.inner_text("#auth-btn"),
             pg.inner_text("#auth-btn"))

    # Cerrar cualquier dialogo que haya quedado abierto (auth/localidad).
    pg.evaluate("""() => {
        for (const id of ['auth-modal', 'localidad-modal']) {
            const m = document.getElementById(id);
            if (m && m.open) m.close();
        }
    }""")
    time.sleep(0.5)
    pg.click("text=📋 Inventario")

    with pg.expect_download(timeout=15000) as info:
        pg.click("text=💾 Respaldo")
    dl = info.value
    destino = DESCARGAS / dl.suggested_filename
    dl.save_as(destino)
    chequear("bajó un archivo", destino.exists(), str(destino))
    chequear("el nombre tiene la fecha", destino.name.startswith("marketmax-respaldo-"),
             destino.name)

    datos = json.loads(destino.read_text(encoding="utf-8"))
    chequear("formato correcto", datos.get("formato") == "marketmax-respaldo",
             str(datos.get("formato")))
    chequear("2 listas en el respaldo", len(datos.get("listas", [])) == 2,
             str(len(datos.get("listas", []))))
    nombres = {l["list_name"] for l in datos.get("listas", [])}
    chequear("estan las dos listas", nombres == {"Favoritos", "Compras"}, str(nombres))
    chequear("guarda el nombre del producto (para leerlo)",
             any(l.get("name") for l in datos["listas"]))
    print("    archivo:", json.dumps(datos, ensure_ascii=False)[:260])

    print("\n=== 3. Borrar los favoritos y restaurar ===")
    pg.evaluate("""async (eans) => {
        const t = localStorage.getItem('marketmax_token');
        const h = { 'Authorization':'Bearer ' + t };
        await fetch('/api/watchlist/' + eans[0] + '?list_name=Favoritos', {method:'DELETE', headers:h});
        await fetch('/api/watchlist/' + eans[1] + '?list_name=Compras', {method:'DELETE', headers:h});
    }""", REALES)
    time.sleep(1)
    quedan = pg.evaluate("""async () => {
        const t = localStorage.getItem('marketmax_token');
        const r = await fetch('/api/watchlist', {headers:{'Authorization':'Bearer ' + t}});
        return (await r.json()).length;
    }""")
    chequear("favoritos borrados", quedan == 0, str(quedan))

    pg.on("dialog", lambda d: (msgs.append(d.message), d.accept()))
    pg.on("dialog", lambda d: (msgs.append(d.message), d.accept()))
    pg.set_input_files("#respaldo-file", str(destino))
    # La restauracion hace un POST por favorito, en serie. Hay que esperar a que
    # termine el ULTIMO, no un tiempo fijo: con 3 s todavia iba por el primero.
    for _ in range(60):
        time.sleep(0.5)
        n = pg.evaluate("""async () => {
            const t = localStorage.getItem('marketmax_token');
            const r = await fetch('/api/watchlist', {headers:{'Authorization':'Bearer ' + t}});
            return (await r.json()).length;
        }""")
        if n >= 2:
            break
    vuelven = pg.evaluate("""async () => {
        const t = localStorage.getItem('marketmax_token');
        const r = await fetch('/api/watchlist', {headers:{'Authorization':'Bearer ' + t}});
        const d = await r.json();
        return d.map(x => x.list_name).sort();
    }""")
    print("    mensajes:", msgs[-2:])
    chequear("se restauraron los 2", len(vuelven) == 2, str(vuelven))
    chequear("cada uno en su lista", vuelven == ["Compras", "Favoritos"], str(vuelven))

    print("\n=== 4. Rechaza un archivo que no es respaldo ===")
    # Se llama al handler directo: `set_input_files` con el MISMO input no
    # siempre vuelve a disparar `change`, y eso hacia fallar la prueba por el
    # arnés, no por el codigo. Los 4 casos de rechazo estan en
    # tests\probar_respaldo_rechazos.py.
    msgs.clear()
    pg.evaluate("""async () => {
        const inp = document.getElementById('respaldo-file');
        const dt = new DataTransfer();
        dt.items.add(new File(['{"hola":"mundo"}'], 'falso.json',
                              {type:'application/json'}));
        inp.files = dt.files;
        await restaurarFavoritos(inp);
    }""")
    time.sleep(1)
    chequear("avisa que no es un respaldo",
             any("no es un respaldo" in m for m in msgs), str(msgs[-1:]))

    print("\n=== 5. Errores de consola ===")
    reales = [e for e in errores if "favicon" not in e.lower()]
    chequear("sin errores de JS", not reales, str(reales[:3]))

    ctx.close()
    nav.close()

# Borrar la cuenta de prueba
sys.path.insert(0, r"D:\Escritorio\Workstation\MARKETMAX\app")
import sqlite3
con = sqlite3.connect(r"D:\Escritorio\Workstation\MARKETMAX\db\marketmax.db")
uid = con.execute("SELECT id FROM users WHERE username = ?", (USER,)).fetchone()
if uid:
    con.execute("DELETE FROM watchlist WHERE user_id = ?", (uid[0],))
    con.execute("DELETE FROM notificaciones WHERE user_id = ?", (uid[0],))
    con.execute("DELETE FROM sessions WHERE user_id = ?", (uid[0],))
    con.execute("DELETE FROM users WHERE id = ?", (uid[0],))
    con.commit()
    print(f"\n(limpieza: cuenta {USER} borrada)")
con.close()

print(f"\nRESULTADO: {OK} OK, {FAIL} fallas")
sys.exit(1 if FAIL else 0)
