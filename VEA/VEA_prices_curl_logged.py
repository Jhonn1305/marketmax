"""VEA_prices_curl_logged.py — scraper rápido (curl_cffi + sesión logueada).

Extrae precio final + descuento del SSR, sin navegador.
Confirmado por test_curl_logged.py: el HTML estático trae el descuento.

Uso:
  python VEA_prices_curl_logged.py --test 142027    # 1 producto
  python VEA_prices_curl_logged.py --all            # todo el catálogo
"""
import json
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path
from curl_cffi import requests

BASE_DIR = Path(__file__).resolve().parent.parent
SESSION_FILE = BASE_DIR / "VEA" / "vea_session.json"
JSONL_FILE = BASE_DIR / "VEA" / "vea_catalogo_v4.jsonl"
JSONL_TMP = BASE_DIR / "VEA" / "vea_catalogo_v4.tmp"

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
MAX_WORKERS = 6   # arrancá conservador; si no bloquea, subí a 10-12

def ts(): return datetime.now().strftime("%H:%M:%S")
def log(m): print(f"[{ts()}] {m}", flush=True)

def cargar_cookies():
    if not SESSION_FILE.exists():
        log("❌ No existe vea_session.json. Logueate primero.")
        sys.exit(1)
    state = json.loads(SESSION_FILE.read_text(encoding="utf-8"))
    cookies = state.get("cookies", [])
    vea = [c for c in cookies if "vea.com.ar" in c.get("domain", "")]
    nombres = [c["name"] for c in vea]
    log(f"🍪 {len(vea)} cookies | Login: {'SÍ' if 'VtexIdclientAutCookie' in nombres else 'NO'}")
    if "VtexIdclientAutCookie" not in nombres:
        log("⚠️ Sesión NO logueada — el descuento va a salir desactualizado.")
    return "; ".join(f"{c['name']}={c['value']}" for c in vea)

def extraer_precio(html):
    # Solo "price"/"Price" (excluye "ListPrice", que es el sin-impuestos con decimal corrido)
    nums = re.findall(r'"price"\s*:\s*"?([0-9]+(?:\.[0-9]+)?)"?', html, re.IGNORECASE)
    precios = sorted(set(float(x) for x in nums if float(x) > 100))
    if len(precios) >= 2:
        venta, lista = precios[0], precios[-1]
        desc = f"-{int(round((lista - venta) / lista * 100))}%" if lista > venta else None
        return venta, lista, desc
    if len(precios) == 1:
        return precios[0], precios[0], None
    return None, None, None

def fetch_one(pid, url, cookies):
    try:
        r = requests.get(url, impersonate="chrome", headers={
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "es-AR,es;q=0.9",
            "Cookie": cookies,
            "User-Agent": UA,
        }, timeout=25)
        if r.status_code != 200:
            return pid, None, None, None
        return (pid,) + extraer_precio(r.text)
    except Exception:
        return pid, None, None, None

def cargar_todo():
    productos = {}
    with open(JSONL_FILE, encoding="utf-8") as f:
        for line in f:
            try:
                p = json.loads(line)
                productos[p["id"]] = p
            except Exception:
                continue
    return productos

def modo_test(pid, cookies):
    productos = cargar_todo()
    prod = productos.get(pid)
    if not prod:
        log(f"❌ No encontré el id {pid}")
        return
    log(f"Producto: {prod['name']} (precio actual en JSONL: ${prod.get('price')})")
    _, venta, lista, desc = fetch_one(pid, prod["link"], cookies)
    if venta is None:
        log("❌ No se pudo extraer precio.")
        return
    log(f"✅ Venta: ${venta:,.2f} | Lista: ${lista:,.2f} | Descuento: {desc or 'ninguno'}")

def modo_all(cookies):
    productos = cargar_todo()
    a_procesar = [pid for pid, p in productos.items() if p.get("available") is True and p.get("link")]
    total = len(a_procesar)
    log(f"Productos con stock a procesar: {total}")

    ok = fail = sin_desc = 0
    inicio = time.time()

    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as ex:
        futuros = {ex.submit(fetch_one, pid, productos[pid]["link"], cookies): pid for pid in a_procesar}
        for i, fut in enumerate(as_completed(futuros), 1):
            pid, venta, lista, desc = fut.result()
            if venta is not None:
                productos[pid]["price"] = venta
                productos[pid]["list_price"] = lista
                productos[pid]["discount"] = desc
                ok += 1
                if desc is None:
                    sin_desc += 1
            else:
                fail += 1
            if i % 200 == 0 or i == total:
                t = time.time() - inicio
                rate = i / t if t > 0 else 0
                eta = (total - i) / rate if rate > 0 else 0
                log(f"{i}/{total} | ✓{ok} ✗{fail} | {rate:.1f} prod/s | ETA {int(eta//60)}m {int(eta%60)}s")

    with open(JSONL_TMP, "w", encoding="utf-8") as f:
        for p in productos.values():
            f.write(json.dumps(p, ensure_ascii=False) + "\n")
    JSONL_TMP.replace(JSONL_FILE)
    log(f"✅ Listo. ✓{ok} ✗{fail} (sin descuento: {sin_desc})")
    log("Corré: python db\\load.py  y reiniciá Node.")

if __name__ == "__main__":
    cookies = cargar_cookies()
    if len(sys.argv) >= 3 and sys.argv[1] == "--test":
        modo_test(sys.argv[2], cookies)
    elif len(sys.argv) >= 2 and sys.argv[1] == "--all":
        modo_all(cookies)
    else:
        print("Uso:\n  python VEA_prices_curl_logged.py --test <id>\n  python VEA_prices_curl_logged.py --all")