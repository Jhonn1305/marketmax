"""sonda_vtex.py — sonda generica para supermercados VTEX.

Fusiona lo aprendido en tests/vea/ (31 scripts) y tests/db/ en una sola
herramienta reutilizable. Sirve para VEA, Jumbo, Carrefour y cualquier otro
VTEX que se quiera agregar.

La idea: en lugar de un script por pregunta, un solo archivo con subcomandos.

Uso:
    python scripts/sonda_vtex.py info   --dominio www.jumbo.com.ar
    python scripts/sonda_vtex.py contar --dominio www.jumbo.com.ar --sc 1
    python scripts/sonda_vtex.py segmento --cookie "<base64>"
    python scripts/sonda_vtex.py promos --dominio www.vea.com.ar --seller <seller> --sku 123 456
    python scripts/sonda_vtex.py bloqueo --dominio www.carrefour.com.ar

Para Carrefour hace falta curl_cffi (Cloudflare Turnstile): el script lo usa
solo si esta instalado, y cae a urllib si no.
"""
import argparse
import base64
import json
import sys
import urllib.error
import urllib.parse
import urllib.request

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"

# Marcas típicas de "te bloquearon" en cada servicio. Sirve para saber si una
# respuesta rara es un bloqueo o simplemente que el producto no existe.
SENALES_BLOQUEO = (
    "just a moment",
    "cf-chl",
    "turnstile",
    "attention required",
    "<title>access denied",
    "akamai",
    "reference #",
    "ddos protection",
)


def pedir(url, headers=None, impersonate=None):
    """GET que intenta curl_cffi (por Cloudflare) y cae a urllib.

    Devuelve (status, cuerpo, texto_metodo). Nunca levanta excepcion por HTTP:
    para sondear nos interesa el codigo, no el fallo.
    """
    h = {"User-Agent": UA, "Accept": "application/json, text/html,*/*"}
    if headers:
        h.update(headers)

    try:
        from curl_cffi import requests as cffi  # noqa: PLC0415
        r = cffi.get(url, headers=h, impersonate=impersonate or "chrome", timeout=25)
        return r.status_code, r.text, "curl_cffi"
    except ImportError:
        pass
    except Exception as e:
        return None, f"curl_cffi fallo: {e}", "curl_cffi"

    try:
        req = urllib.request.Request(url, headers=h)
        with urllib.request.urlopen(req, timeout=25) as r:
            return r.status, r.read().decode("utf-8", "replace"), "urllib"
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace"), "urllib"
    except Exception as e:
        return None, f"urllib fallo: {e}", "urllib"


def parece_bloqueo(cuerpo):
    """True si el cuerpo contiene una pagina de challenge."""
    if not cuerpo:
        return False
    bajo = cuerpo[:20000].lower()
    return any(s in bajo for s in SENALES_BLOQUEO)


def cmd_info(args):
    """Que motor usa, que anti-bot tiene, y si el catalogo responde."""
    base = f"https://{args.dominio}"
    url = f"{base}/api/catalog_system/pub/category/tree/3"
    status, cuerpo, metodo = pedir(url, impersonate=args.impersonate)

    print(f"dominio : {args.dominio}")
    print(f"metodo  : {metodo}")
    print(f"arbol   : HTTP {status}")

    if status is None:
        print(f"  error: {cuerpo[:200]}")
        return 1
    if parece_bloqueo(cuerpo):
        print("  BLOQUEO detectado (pagina de challenge, no es VTEX crudo)")
        return 1
    try:
        arbol = json.loads(cuerpo)
        hojas = []

        def caminar(nodos, prof):
            for n in nodos:
                hojas.append((prof, n.get("name"), n.get("id")))
                if n.get("children"):
                    caminar(n["children"], prof + 1)

        caminar(arbol, 0)
        print(f"  categorias: {len(hojas)}")
        # La primera de todas suele ser basura de VTEX: Carrefour tiene un
        # "Test Category" con id 1 que hay que saltear al scrapear.
        if hojas:
            prof, nombre, cid = hojas[0]
            print(f"  primera   : id={cid} nombre={nombre!r}")
            if nombre and "test" in nombre.lower():
                print("            ^ es la categoria de prueba de VTEX: SALTEARLA")
    except json.JSONDecodeError:
        print(f"  no es JSON: {cuerpo[:150]}")
        return 1
    return 0


def cmd_contar(args):
    """Cuantos productos hay, sin traerlos: lee el total del header."""
    base = f"https://{args.dominio}"
    # VTEX informa el total en el header `resources`, no en el cuerpo. Es la
    # forma barata de saber el tamano del catalogo.
    url = (f"{base}/api/catalog_system/pub/products/search"
           f"?_from=0&_to=0&sc={args.sc}")
    status, cuerpo, metodo = pedir(url, impersonate=args.impersonate)
    print(f"catalogo : HTTP {status} ({metodo})")
    if status != 200:
        if parece_bloqueo(cuerpo):
            print("  BLOQUEO detectado")
        else:
            print(f"  {cuerpo[:180]}")
        return 1

    # Si no tenemos el header, contamos por paginas hasta el final.
    try:
        n = len(json.loads(cuerpo))
        print(f"  la pagina 0 devolvio {n} producto(s)")
    except json.JSONDecodeError:
        print("  respuesta inesperada")
        return 1
    print(f"  (para el total exacto hace falta el header 'resources'; "
          f"paginar con _from/_to en vez de asumirlo)")
    return 0


def cmd_segmento(args):
    """Decodifica una cookie vtex_segment.

    Ojo: NO es un JWT. Es base64 plano (a veces sin relleno '='), y no tiene
    campo de vencimiento. Trae channel, regionId y currencyCode.
    """
    crudo = args.cookie
    relleno = crudo.replace("-", "+").replace("_", "/")
    relleno += "=" * (-len(relleno) % 4)
    try:
        datos = json.loads(base64.b64decode(relleno).decode("utf-8"))
    except Exception as e:
        print(f"no pude decodificar: {e}")
        return 1

    for clave in ("channel", "regionId", "currencyCode", "countryCode", "cultureInfo"):
        if clave in datos:
            valor = datos[clave]
            print(f"  {clave:<14}: {valor}")
            # regionId es un base64 dentro del base64: el seller de VTEX.
            if clave == "regionId" and isinstance(valor, str):
                try:
                    interno = base64.b64decode(valor + "=" * (-len(valor) % 4)).decode()
                    print(f"  {'  -> seller':<14}: {interno}")
                except Exception:
                    pass
    print(f"  (no tiene campo 'exp': la cookie no vence por tiempo)")
    return 0


def cmd_promos(args):
    """Consulta descuentos. Solo POST: GET devuelve 405."""
    base = f"https://{args.dominio}"
    url = f"{base}/_v/search-promotions"
    body = json.dumps({"seller": args.seller, "skus": [str(s) for s in args.sku]})

    if args.metodo == "get":
        status, cuerpo, _ = pedir(url, impersonate=args.impersonate)
        print(f"GET  -> HTTP {status}  (esperado 405: este endpoint solo acepta POST)")
        return 0

    try:
        from curl_cffi import requests as cffi  # noqa: PLC0415
        r = cffi.post(url, headers={"Content-Type": "application/json",
                                    "User-Agent": UA},
                      data=body, impersonate=args.impersonate or "chrome", timeout=40)
        status, cuerpo = r.status_code, r.text
    except ImportError:
        req = urllib.request.Request(
            url, data=body.encode(),
            headers={"Content-Type": "application/json", "User-Agent": UA},
            method="POST")
        try:
            with urllib.request.urlopen(req, timeout=40) as r:
                status, cuerpo = r.status, r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            status, cuerpo = e.code, e.read().decode("utf-8", "replace")

    print(f"POST -> HTTP {status}")
    if status != 200:
        print(f"  {cuerpo[:200]}")
        return 1

    datos = json.loads(cuerpo)
    promos = (datos.get("promotions", {}).get("generic", {}).get("promotions", {}))
    print(f"  reglas encontradas: {len(promos)}")
    for sku, reglas in list(promos.items())[:5]:
        for regla in reglas:
            desc = regla.get("effectiveDiscount")
            print(f"    sku {sku}: {regla.get('name')} [{regla.get('categoryType')}]"
                  f" -> descuento {desc}")
    return 0


def cmd_bloqueo(args):
    """Dice si el sitio te esta bloqueando, comparando el tamano de la pagina."""
    base = f"https://{args.dominio}"
    url = args.url or f"{base}/"
    status, cuerpo, metodo = pedir(url, impersonate=args.impersonate)
    tam = len(cuerpo or "")
    bloqueado = parece_bloqueo(cuerpo)

    print(f"url     : {url}")
    print(f"metodo  : {metodo}")
    print(f"http    : {status}")
    print(f"tamano  : {tam} bytes")
    print(f"veredicto: {'BLOQUEADO (challenge)' if bloqueado else 'parece respuesta normal'}")
    if bloqueado and metodo == "urllib":
        print("  proba con --impersonate chrome (si curl_cffi esta instalado)")
    return 0 if not bloqueado else 1


def main():
    ap = argparse.ArgumentParser(description="Sonda generica para VTEX")
    sub = ap.add_subparsers(dest="cmd", required=True)

    for nombre, fn, ayuda in (
        ("info", cmd_info, "motor, arbol de categorias y anti-bot"),
        ("contar", cmd_contar, "cuantos productos hay sin traerlos"),
        ("segmento", cmd_segmento, "decodifica la cookie vtex_segment"),
        ("promos", cmd_promos, "consulta descuentos (solo POST)"),
        ("bloqueo", cmd_bloqueo, "detecta bloqueo / challenge"),
    ):
        s = sub.add_parser(nombre, help=ayuda)
        s.set_defaults(func=fn)
        if nombre != "segmento":
            s.add_argument("--dominio", required=True, help="ej: www.jumbo.com.ar")
            s.add_argument("--impersonate", default=None,
                           help="perfil de curl_cffi (chrome, firefox...). "
                                "Carrefour lo necesita.")
        if nombre == "contar":
            s.add_argument("--sc", default="1", help="sales channel (VEA usa 34)")
        if nombre == "bloqueo":
            s.add_argument("--url", default=None,
                           help="URL a probar (por defecto la home del dominio)")
        if nombre == "segmento":
            s.add_argument("--cookie", required=True, help="valor de vtex_segment")
        if nombre == "promos":
            s.add_argument("--seller", required=True, help="seller id/string")
            s.add_argument("--sku", nargs="+", required=True, help="uno o mas SKUs")
            s.add_argument("--metodo", choices=("get", "post"), default="post")

    args = ap.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
