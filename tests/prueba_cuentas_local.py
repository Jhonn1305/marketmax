"""Prueba real del paquete local: EXE + HTTP loopback + Chromium + JSON."""
import hashlib
import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import time
import zipfile
from pathlib import Path

from playwright.sync_api import sync_playwright

RAIZ = Path(__file__).resolve().parents[1]
CLIENTE = RAIZ / "cliente" / "marketmax.py"
EXE = RAIZ / "dist" / "MarketMax.exe"
PUBLICO = RAIZ / "dist" / "marketmax-paquete.zip"
if not PUBLICO.exists():
    PUBLICO = Path(r"D:\Escritorio\Workstation\MARKETMAX\dist\marketmax-paquete.zip")
BASE = RAIZ.parent / "marketmax-prueba-ejecucion"
CARPETA = BASE / "paquete"
MOVIDA = BASE / "paquete-movido"

spec = importlib.util.spec_from_file_location("marketmax_cliente", CLIENTE)
mm = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mm)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def zip_publico_limpio(datos):
    crudo = json.dumps(datos, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return crudo


def armar_zip_publico(publico_original, datos):
    with zipfile.ZipFile(publico_original) as z:
        version = json.loads(z.read("version.json"))
    pagina = (RAIZ / "app" / "public" / "index.html").read_bytes()
    adaptador = (RAIZ / "app" / "public" / "modo-local.js").read_bytes()
    version["app_version"] = "prueba-cuentas-1"
    salida = io.BytesIO()
    with zipfile.ZipFile(salida, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("datos.json", zip_publico_limpio(datos))
        z.writestr("version.json", json.dumps(version, ensure_ascii=False))
        z.writestr("index.html", pagina)
        z.writestr("modo-local.js", adaptador)
    return salida.getvalue()


def crear_fixture():
    if BASE.exists():
        shutil.rmtree(BASE)
    CARPETA.mkdir(parents=True)
    with zipfile.ZipFile(PUBLICO) as z:
        datos = json.loads(z.read("datos.json"))
    for k in mm.PRIVADOS:
        datos.pop(k, None)
    datos["fecha_datos"] = "2026-12-17"
    datos["generado"] = "2026-12-17T12:00:00Z"
    zip_bytes = armar_zip_publico(PUBLICO, datos)
    mm.HTML = CARPETA / "MarketMax.html"
    mm.VERSION = CARPETA / "version.json"
    mm.instalar_publico(zip_bytes)
    shutil.copy2(EXE, CARPETA / "MarketMax.exe")

    eans = [p["ean"] for p in datos["productos"][:12]]
    cuentas = {"version": 1, "accounts": {}, "sessions": {}}
    estados = {}
    for i, nombre in enumerate(("cuenta_ana", "cuenta_bruno", "cuenta_carla")):
        locales = [{"id": "loc_prueba_" + str(i), "nombre": "Local Prueba " + str(i),
                    "color": "#336699", "en_compra": True}]
        item = {
            "ean": eans[i], "nombre": "Producto ficticio " + str(i),
            "precio": 100 + i, "cantidad": 1 + i, "super": "vea",
            "verificado": None, "motivo": None,
        }
        estado = {
            "favoritos": {eans[i]: "Favoritos",
                          eans[i + 4]: "Lista propia " + str(i)},
            "alertas": [eans[i + 1]],
            "listas_vacias": ["Lista vacia " + str(i)],
            "inv_super": {eans[i + 2]: "vea"},
            "carrito": [dict(item)],
            "compras": [{
                "id": "compra_" + str(i), "store_id": "vea",
                "fecha": "2026-12-16", "total": 100 + i, "ahorro": 0,
                "creado_en": "2026-12-16T12:00:00Z", "items": [dict(item)],
            }],
            "bandeja": [{
                "ean": eans[i + 3], "nombre": "Bandeja ficticia " + str(i),
                "cantidad": 1, "precio": 200 + i, "super": "vea",
                "compra": "compra_" + str(i), "precios": None,
                "agregado": "2026-12-16T12:00:00Z",
            }],
            "manuales": [{
                "store_id": "loc_prueba_" + str(i), "producto_ean": eans[i + 5],
                "price": 300 + i, "nombre": "Manual ficticio " + str(i),
                "marca": "Marca ficticia", "creado": "2026-12-16T12:00:00Z",
            }],
            "locales": locales,
            "config": {"en_rankings": True, "en_comparaciones": True,
                       "ocultos": bool(i % 2)},
        }
        estados[nombre] = estado
        clave = mm.nueva_clave("Clave-ficticia-" + nombre, nombre)
        cuentas["accounts"][nombre] = {**clave, "estado": estado}
    (CARPETA / "cuentas.json").write_text(
        json.dumps(cuentas, ensure_ascii=False, indent=1), encoding="utf-8")
    return datos, eans, estados


def iniciar_exe(carpeta):
    carpeta = Path(carpeta)
    proc = subprocess.Popen(
        [str(carpeta / "MarketMax.exe"), "--no-abrir", "--sin-red"],
        cwd=str(carpeta), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, encoding="utf-8", errors="replace")
    limite = time.time() + 30
    url = None
    while time.time() < limite:
        linea = proc.stdout.readline()
        if not linea:
            if proc.poll() is not None:
                break
            time.sleep(0.05)
            continue
        if linea.strip().startswith("http://127.0.0.1:"):
            url = linea.strip()
            break
    if not url:
        proc.terminate()
        raise RuntimeError("MarketMax.exe no anunció la dirección local")
    proc._mm_carpeta = carpeta
    return proc, url


def cerrar_exe(proc):
    if proc:
        carpeta = getattr(proc, "_mm_carpeta", None)
        if carpeta:
            exe = str((carpeta / "MarketMax.exe").resolve()).replace("'", "''")
            guion = ("Get-CimInstance Win32_Process -Filter \"Name='MarketMax.exe'\" | "
                     "Where-Object { $_.ExecutablePath -ieq '" + exe + "' } | "
                     "ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }")
            subprocess.run(["powershell", "-NoProfile", "-Command", guion],
                           capture_output=True, timeout=30)
        if proc.poll() is None:
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True)
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=10)


def esperar(pagina, expr, timeout=10000):
    pagina.wait_for_function(expr, timeout=timeout)


def login(pagina, usuario, clave, bien=True):
    esperar(pagina, "() => document.getElementById('auth-user')")
    if not pagina.evaluate("() => document.getElementById('auth-modal').open"):
        pagina.evaluate("() => openAuth('')")
    pagina.fill("#auth-user", usuario)
    pagina.fill("#auth-pass", clave)
    pagina.click("#auth-form button[type=submit]")
    if bien:
        pagina.wait_for_function(
            "u => typeof currentUser === 'function' && currentUser().toLowerCase() === u.toLowerCase()",
            arg=usuario, timeout=10000)
        esperar(pagina, "() => typeof watchlistCache !== 'undefined'")
        pagina.wait_for_timeout(250)
    else:
        pagina.wait_for_timeout(600)


def salir(pagina):
    if pagina.evaluate("() => !!currentUser()"):
        pagina.evaluate("() => logout()")
        esperar(pagina, "() => typeof currentUser !== 'function' || !currentUser()")
        esperar(pagina, "() => typeof currentUser === 'function'")


def snapshot(pagina):
    return pagina.evaluate("""async () => {
      const j = async (u) => { const r = await fetch(u); return r.ok ? r.json() : {status:r.status}; };
      return {
        favoritos: await j('/api/watchlist'),
        alertas: await j('/api/alertas'),
        compras: await j('/api/cart'),
        bandeja: await j('/api/bandeja'),
        locales: await j('/api/location'),
        manuales: await j('/api/manual_product'),
        config: await j('/api/manual_config'),
        listas_vacias: MM_CUENTA.leer('listas_vacias', []),
        inv_super: MM_CUENTA.leer('inv_super', {}),
        carrito: MM_CUENTA.leer('carrito', []),
      };
    }""")


def canon(valor):
    return json.dumps(valor, ensure_ascii=False, sort_keys=True)


def main():
    datos, eans, estados = crear_fixture()
    cuenta_path = CARPETA / "cuentas.json"
    proc = None
    try:
        with sync_playwright() as p:
            navegador = p.chromium.launch()
            proc, url = iniciar_exe(CARPETA)
            ctx = navegador.new_context()
            ctx.add_init_script("try{localStorage.setItem('marketmax_localidad','Mendoza Capital')}catch(e){}")
            pagina = ctx.new_page()
            errores = []
            pagina.on("pageerror", lambda e: errores.append(str(e)))
            pagina.goto(url, wait_until="networkidle")
            esperar(pagina, "() => typeof currentUser === 'function'")
            assert pagina.evaluate("() => currentUser()") == "", "entrada inicial no es invitado"
            assert pagina.evaluate("() => document.getElementById('auth-modal').open"), "no pidió ingreso"
            pagina.evaluate("() => closeAuth()")
            pagina.wait_for_timeout(150)

            # Invitado: nada privado, ni por pantalla ni por API.
            hash_antes = sha(cuenta_path)
            invitado = pagina.evaluate("""async () => {
              const get = async (u, o) => {
                const r = await fetch(u, o); let b = null;
                try { b = await r.json(); } catch (e) {}
                return {status:r.status, body:b};
              };
              const en = await get('/api/watchlist');
              const cart = await get('/api/cart', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({items:[{ean:'x',cantidad:1,precio:1}]})});
              const band = await get('/api/bandeja');
              setPestana('inventario');
              const inv = {open: document.getElementById('auth-modal').open,
                           visible: document.getElementById('pestana-inventario').style.display,
                           pestana: pestanaActual};
              closeAuth();
              setPestana('historial');
              const hist = {open: document.getElementById('auth-modal').open,
                            visible: document.getElementById('pestana-historial').style.display,
                            pestana: pestanaActual};
              closeAuth();
              carrito = [{ean:'x', nombre:'Prueba', precio:1, cantidad:1}];
              let aviso = '';
              window.alert = (m) => { aviso = String(m); };
              await guardarCompra();
              const items = carrito.length;
              carrito = []; guardarCarrito();
              return {en, cart, band, inv, hist, aviso, items};
            }""")
            assert invitado["en"]["status"] == 401, invitado
            assert invitado["cart"]["status"] == 401, invitado
            assert invitado["band"]["status"] == 401, invitado
            assert invitado["inv"]["open"] and invitado["inv"]["pestana"] == "comparar" and invitado["inv"]["visible"] == "none", invitado
            assert invitado["hist"]["open"] and invitado["hist"]["pestana"] == "comparar" and invitado["hist"]["visible"] == "none", invitado
            assert "iniciar sesión" in invitado["aviso"] and invitado["items"] == 1, invitado
            assert sha(cuenta_path) == hash_antes, "el invitado modificó cuentas.json"
            assert not pagina.evaluate("() => JSON.stringify(localStorage).includes('Lista propia')"), "dato privado en localStorage"
            print("OK invitado sin datos privados ni compra guardada")

            # Login incorrecto: sigue invitado; después cada cuenta ve solo lo suyo.
            login(pagina, "cuenta_ana", "clave-incorrecta", bien=False)
            assert pagina.evaluate("() => currentUser()") == "", "un fallo abrió una cuenta"
            assert pagina.evaluate("() => !localStorage.getItem('marketmax_token')"), "un fallo dejó token"
            esperos = {}
            for i, (nombre, clave) in enumerate((
                    ("cuenta_ana", "Clave-ficticia-cuenta_ana"),
                    ("cuenta_bruno", "Clave-ficticia-cuenta_bruno"),
                    ("cuenta_carla", "Clave-ficticia-cuenta_carla"))):
                login(pagina, nombre, clave)
                mut = pagina.evaluate("""async ({ean}) => {
                  const r = await fetch('/api/watchlist', {method:'POST', headers:{'Content-Type':'application/json'},
                    body:JSON.stringify({ean, list_name:'Lista agregada'})});
                  const lr = await fetch('/api/location', {method:'POST', headers:{'Content-Type':'application/json'},
                    body:JSON.stringify({nombre:'Local agregado'})});
                  const lj = await lr.json();
                  const mr = await fetch('/api/manual_product', {method:'POST', headers:{'Content-Type':'application/json'},
                    body:JSON.stringify({supermarket:lj.id, name:'Manual agregado', brand:'Prueba', price:88})});
                  const ar = await fetch('/api/alertas', {method:'POST', headers:{'Content-Type':'application/json'},
                    body:JSON.stringify({ean})});
                  await MM_CUENTA.guardar('inv_super', Object.assign({}, MM_CUENTA.leer('inv_super', {}), {[ean]:'coto'}));
                  carrito = [{ean:ean, nombre:'Compra nueva', precio:77, cantidad:1, super:'vea', verificado:null, motivo:null}];
                  await MM_CUENTA.guardar('carrito', carrito);
                  await guardarCompra();
                  carrito = [{ean:ean, nombre:'Carrito vivo', precio:55, cantidad:1, super:'coto'}];
                  await MM_CUENTA.guardar('carrito', carrito);
                  return {status:r.status, local:lr.status, manual:mr.status, alerta:ar.status};
                }""", {"ean": eans[8 + i]})
                assert mut["status"] == 200, (nombre, mut)
                assert mut["local"] == 200 and mut["manual"] == 200 and mut["alerta"] == 200, (nombre, mut)
                pagina.wait_for_timeout(150)
                st = snapshot(pagina)
                esperos[nombre] = st
                assert len(st["favoritos"]) == 3, (nombre, st["favoritos"])
                assert len(st["compras"]) == 2 and len(st["bandeja"]) >= 1, nombre
                assert st["listas_vacias"] == ["Lista vacia " + str(list(estados).index(nombre))], st["listas_vacias"]
                assert len(st["locales"]["locales"]) == 2 and len(st["manuales"]["productos"]) == 2, nombre
                assert len(st["carrito"]) == 1 and st["inv_super"], nombre
                claves = pagina.evaluate("() => Object.keys(localStorage)")
                assert not any(k != "mm_carrito_invitado" and k.startswith(("mm_local_", "mm_bandeja", "mm_carrito", "marketmax_listas_vacias", "mm_inv_super")) for k in claves), claves
                # Un intento fallido estando dentro no cambia la sesión ni la cuenta.
                mal = pagina.evaluate("""async (u) => {
                  const r = await fetch('/api/login', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({username:u,password:'mala'})});
                  return {status:r.status, user:currentUser()};
                }""", "cuenta_bruno" if nombre != "cuenta_bruno" else "cuenta_carla")
                assert mal["status"] == 401 and mal["user"] == nombre, (nombre, mal)
                print("OK cuenta aislada:", nombre)
                salir(pagina)
            assert canon(esperos["cuenta_ana"]) != canon(esperos["cuenta_bruno"]), "cuentas iguales"
            assert canon(esperos["cuenta_ana"]) != canon(esperos["cuenta_carla"]), "cuentas iguales"
            assert not errores, errores
            ctx.close()

            # Cerrar navegador y EXE, mover carpeta y reabrir desde el .exe propio.
            cerrar_exe(proc)
            proc = None
            shutil.move(str(CARPETA), str(MOVIDA))
            proc, url2 = iniciar_exe(MOVIDA)
            ctx = navegador.new_context()
            ctx.add_init_script("try{localStorage.setItem('marketmax_localidad','Mendoza Capital')}catch(e){}")
            pagina = ctx.new_page()
            pagina.on("pageerror", lambda e: errores.append(str(e)))
            pagina.goto(url2, wait_until="networkidle")
            assert (MOVIDA / "cuentas.json").exists()
            for nombre, clave in (("cuenta_ana", "Clave-ficticia-cuenta_ana"),
                                  ("cuenta_bruno", "Clave-ficticia-cuenta_bruno"),
                                  ("cuenta_carla", "Clave-ficticia-cuenta_carla")):
                login(pagina, nombre, clave)
                assert canon(snapshot(pagina)) == canon(esperos[nombre]), "no sobrevivió " + nombre
                salir(pagina)
            print("OK cierre, movimiento de carpeta y reapertura con datos intactos")

            # Actualización de catálogo: reemplaza HTML/version, nunca cuentas.json.
            hash_cuentas = sha(MOVIDA / "cuentas.json")
            datos2 = dict(datos)
            datos2["fecha_datos"] = "2026-12-18"
            datos2["generado"] = "2026-12-18T12:00:00Z"
            zip2 = armar_zip_publico(PUBLICO, datos2)
            mm.HTML = MOVIDA / "MarketMax.html"
            mm.VERSION = MOVIDA / "version.json"
            mm.instalar_publico(zip2, "2026-12-18T13:00:00Z")
            assert sha(MOVIDA / "cuentas.json") == hash_cuentas, "la actualización tocó cuentas"
            pagina.reload(wait_until="networkidle")
            login(pagina, "cuenta_ana", "Clave-ficticia-cuenta_ana")
            assert pagina.evaluate("() => (JSON.parse(document.getElementById('mm-datos').textContent).fecha_datos)") == "2026-12-18"
            assert mm.limpiar_datos_publicos(json.loads(pagina.evaluate("() => document.getElementById('mm-datos').textContent"))).get("perfiles") is None
            assert canon(snapshot(pagina)) == canon(esperos["cuenta_ana"]), "la actualización cambió datos de cuenta"
            print("OK actualización de catálogo sin tocar cuentas")

            # Cambio de contraseña desde Configuración, con la cuenta ficticia.
            nueva = "Clave-nueva-ficticia-ana"
            pagina.evaluate("() => openManualModal()")
            esperar(pagina, "() => document.getElementById('manual-modal').open")
            pagina.click("button[data-tab-manual='config']")
            esperar(pagina, "() => !document.getElementById('manual-panel-config').hidden")
            assert pagina.is_visible("#pass-cambiar-btn")
            pagina.fill("#pass-actual", "clave-que-no-es")
            pagina.fill("#pass-nueva", nueva)
            pagina.fill("#pass-nueva2", nueva)
            pagina.click("#pass-cambiar-btn")
            esperar(pagina, "() => document.getElementById('pass-resultado').textContent.includes('actual no es correcta')")
            assert pagina.evaluate("() => currentUser()") == "cuenta_ana"
            pagina.fill("#pass-actual", "Clave-ficticia-cuenta_ana")
            pagina.fill("#pass-nueva", nueva)
            pagina.fill("#pass-nueva2", nueva)
            pagina.once("dialog", lambda d: d.accept())
            pagina.click("#pass-cambiar-btn")
            esperar(pagina, "() => typeof currentUser === 'function' && !currentUser()")
            login(pagina, "cuenta_ana", "Clave-ficticia-cuenta_ana", bien=False)
            assert pagina.evaluate("() => currentUser()") == "", "la contraseña vieja siguió entrando"
            login(pagina, "cuenta_ana", nueva)
            assert canon(snapshot(pagina)) == canon(esperos["cuenta_ana"]), "el cambio alteró datos"
            print("OK cambio de contraseña desde Configuración")
            ctx.close()
            cerrar_exe(proc)
            proc = None

            proc, url3 = iniciar_exe(MOVIDA)
            ctx = navegador.new_context()
            ctx.add_init_script("try{localStorage.setItem('marketmax_localidad','Mendoza Capital')}catch(e){}")
            pagina = ctx.new_page()
            pagina.goto(url3, wait_until="networkidle")
            login(pagina, "cuenta_ana", nueva)
            assert canon(snapshot(pagina)) == canon(esperos["cuenta_ana"]), "la contraseña nueva no sobrevivió"
            print("OK contraseña nueva tras cierre y reapertura")
            ctx.close()
            navegador.close()
        cerrar_exe(proc)
        proc = None
        print("PRUEBA_REAL_OK", MOVIDA)
        return 0
    finally:
        cerrar_exe(proc)


if __name__ == "__main__":
    sys.exit(main())
