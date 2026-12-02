"""Carrefour.py - Catalogo + promociones de Carrefour Argentina (VTEX).

Este scraper sigue la metodologia que se establecio con VEA, COTO y Jumbo:
primero MEDIR cada limite del sitio, despues programar. Todo lo que sigue esta
medido el 1/12/2026 con las sondas de tests/carrefour/. Lo que se supuso y
estaba mal, tambien queda anotado.

=== LO QUE SE MIDIO ===

1. ES VTEX, PERO NO IGUAL A LOS OTROS.
   - `sc`: acepta vacio, sc=1 y sc=3 (107.794 / 107.773 productos). sc=2 y
     sc=4 dan 400. Se usa sc=1, que es el canal por defecto de la web.
   - NO existe `/_v/search-promotions` (da 404 con cualquier seller, con
     urllib y con curl_cffi). Ese endpoint es de VEA y Jumbo, no de todos los
     VTEX. **Las promos se sacan del propio catalogo** (ver punto 4).
   - Tope de paginacion: **2.550 productos por consulta**, igual que Jumbo.
     Ultimo `_from` que responde es 2500; desde 2550 da 400. Y el header
     `resources` SIGUE informando el total real aunque ya se paso el tope,
     asi que no sirve para calcular cuantas paginas pedir.
   - Tamano de pagina: **50 maximo**. Con `_to=99` devuelve 400.

2. CLOUDFLARE: NO ES UN PROBLEMA (medido el 1/12/2026).
   La documentacion vieja decia que hacia falta `curl_cffi impersonate="chrome"`
   y que esto era el riesgo del proyecto. Se probo:
     - urllib devuelve lo MISMO que curl_cffi (mismos bytes)
     - `cf_clearance` NO hace falta (sin la cookie tambien responde)
     - 60 paginas seguidas con 1, 4, 8, 16 y 24 hilos: **CERO challenges**
   O sea que hoy se scrapea sin camuflaje. PERO el riesgo sigue existiendo: si
   algun dia cloudflare aprieta, esto empieza a devolver HTML en vez de JSON.
   Por eso `_parece_challenge()` lo detecta y el scraper FALLA en vez de
   guardar basura. El catalogo anterior queda intacto.

3. LA SUCURSAL CAMBIA EL PRECIO (es lo importante).
   Carrefour tiene una sucursal por region. Sin el `regionId` de Mendoza,
   devuelve los precios de Buenos Aires. Con el `regionId` correcto, los precios
   de Mendoza. Medido:
       Leche Serenisima   BA $1970   MZA $1970  (lista 3030 vs 3190)
       Banana             BA $2299   MZA $3599
       Pure de tomate     BA $7469   MZA $6000
   El `regionId` de Mendoza se obtiene de VTEX, no de una cookie:
       /api/checkout/pub/regions?country=ARG&postalCode=5501
   y decodificado es `SW#carrefourar0029;...` (Hiper Mendoza Azul y otros).
   NO hace falta iniciar sesion ni cookie de sesion: alcanza con armar el
   `vtex_segment` con ese regionId.

4. LAS PROMOS VIENEN EN EL CATALOGO. Hay DOS tipos, y NO se suman igual:
   a) DESCUENTO REAL (aplica a cualquiera): `ListPrice` > `Price`.
      Es el precio tachado que se ve en la web:
          $ 3.059,70   c/u       <- Price
          $ 3.290,00             <- ListPrice (el "antes")
      Se guarda como `discount` ("-7%"). Afecta el precio: si.
   b) DESCUENTO CONDICIONAL: `commertialOffer.PromotionTeasers` (o `Teasers`).
      Casi todos son "Tarjeta Carrefour 15%" / "20% Off Martes" y traen
      `RestrictionsBins` (los BIN de la tarjeta). Otros son "2do al 70%",
      "4x2", "3x2" con cantidad minima. **NO estan incluidos en `Price`**:
      se verifico que `PriceWithoutDiscount == Price` siempre, o sea que el
      precio de gondola no lleva el descuento del teaser aplicado.
      Se guardan como TEXTO (igual que los 3x2 de COTO), sin tocar el precio.

   Ademas se baja el listado completo de promociones activas (2.492 el 1/12)
   via GraphQL, para tener el catalogo de reglas aunque no den los SKUs:
       POST /_v/private/graphql/v1  operationName=getAllPromotionsAndTaxes
   Esa llamada usa una persistedQuery (hash fijo), asi que se repite con
   urllib. Se guarda en `carrefour_promociones.jsonl` como referencia.

5. UNIDADES (para no comparar peras con manzanas).
   `Price` viene en **pesos** (no centavos). Verificado con 3 fuentes: el
   catalogo, el JSON-LD de la ficha y el precio que muestra la web coinciden.
   `unitMultiplier` != 1 (0.5 en banana, 0.2 en queso) NO es un divisor: la
   banana dice "x kg" y `measurementUnit=kg`, asi que `Price` ya esta por kilo.
   Se normaliza `unit_multiplier = 1` igual que hacen VEA y Jumbo.

6. ES UN MARKETPLACE. Solo se guardan los productos que vende **Carrefour**
   (`sellerId == "1"`). Medido el 2/12: de 24.957 productos con precio, 8.466
   (34%) los vende SOLO un tercero (68 vendedores: Producteca*, lilus584,
   universopinturerias, FJAUS_*, TecnoB...). Se descartan porque sus precios,
   envios y garantias no son los de Carrefour. Ver la nota en `_oferta()`.

=== VERIFICACION (4 capas) ===
  1. Al terminar se comprueba que el JSONL tenga una cantidad minima de lineas
     y que el descuento calculado no sea absurdo.
  2. Se vuelve a pedir una muestra de EANs y se compara precio contra lo que
     acaba de quedar en el JSONL.
  3. `--verificar` compara N productos contra el JSON-LD de la ficha (lo que ve
     el usuario en la web). Si no coincide, avisa.
  4. Se detecta un challenge de Cloudflare y se aborta sin guardar nada.

=== USO ===
    python CARREFOUR\\Carrefour.py                # catalogo + promos
    python CARREFOUR\\Carrefour.py --solo-catalogo
    python CARREFOUR\\Carrefour.py --verificar    # control extra contra la web
"""
import argparse
import base64
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "utils"))
from http_rapido import Sesion, pedir_varios, totales  # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

BASE_DIR = Path(__file__).resolve().parent.parent
OUT_DIR = Path(__file__).resolve().parent
OUT = OUT_DIR / "carrefour_catalogo_v1.jsonl"
OUT_PROMOS = OUT_DIR / "carrefour_promociones.jsonl"

HOST = "www.carrefour.com.ar"
CS = "/api/catalog_system/pub/products/search"
TREE = "/api/catalog_system/pub/category/tree/3"
REGIONS = "/api/checkout/pub/regions"
GRAPHQL = "/_v/private/graphql/v1"

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")

SC = "1"                 # canal por defecto de la web (sc=2 y sc=4 dan 400)
CP_MENDOZA = "5501"      # Godoy Cruz
PAGINA = 50              # maximo que acepta el endpoint
TOPE_PRODUCTOS = 2550    # ultimo _from que responde es 2500
MAX_WORKERS = 16         # medido sin un solo challenge ni error
MIN_LINEAS = 1000        # si trae menos, se considera fallido y no se guarda

# La categoria de prueba de VTEX: existe en el arbol pero no tiene productos.
CATEGORIAS_BASURA = {"test category"}

# Hash de la persistedQuery de getAllPromotionsAndTaxes, capturado del sitio.
# Si Carrefour la cambia, la llamada devuelve error y el scraper sigue sin
# promos (no rompe el catalogo).
PROMOS_QUERY = {
    "operationName": "getAllPromotionsAndTaxes",
    "variables": {},
    "extensions": {"persistedQuery": {
        "version": 1,
        "sha256Hash": "8e7064c7b89f4acc40fd03e9b06228557a8b508bda6525dac476e23b1c5a1c07",
        "sender": "valtech.carrefourar-product-highlights@0.x",
        "provider": "valtech.carrefourar-product-highlights@0.x",
    }},
}
BINDING = "ecd0c46c-3b2a-4fe1-aae0-6080b7240f9b"

SENALES_CHALLENGE = ("just a moment", "cf-chl", "turnstile", "attention required",
                     "challenge-platform", "<!doctype html", "<html")

def log(m):
    print(f"[{datetime.now():%H:%M:%S}] {m}", flush=True)


# ---------------------------------------------------------------- segmento
def region_de_mendoza(ses):
    """Pide a VTEX la region de un codigo postal de Mendoza.

    Devuelve (regionId, [(sellerId, nombre)]). Es la forma correcta de obtener
    la sucursal: NO hace falta cookie de sesion (se probo y es lo mismo).
    """
    d = ses.json(f"{REGIONS}?country=ARG&postalCode={CP_MENDOZA}")
    if not isinstance(d, list) or not d:
        return None, []
    region = d[0].get("id")
    sellers = [(s.get("id"), s.get("name")) for s in (d[0].get("sellers") or [])]
    return region, sellers


def segmento_cookie(region_id):
    """Arma el vtex_segment. Es base64 plano (no JWT), igual que VEA y Jumbo."""
    return base64.b64encode(json.dumps({
        "channel": SC, "regionId": region_id, "currencyCode": "ARS",
        "currencySymbol": "$", "countryCode": "ARG", "cultureInfo": "es-AR",
        "channelPrivacy": "public",
    }).encode()).decode()


def cabeceras(region_id):
    return {
        "User-Agent": UA,
        "Accept": "application/json",
        "Cookie": f"vtex_segment={segmento_cookie(region_id)}",
    }


# ---------------------------------------------------------------- URLs
def _url(fqs, desde=0, hasta=PAGINA - 1):
    p = [f"_from={desde}", f"_to={hasta}", f"sc={SC}"]
    p += ["fq=" + urllib.parse.quote(f, safe=":[]") for f in fqs]
    return CS + "?" + "&".join(p)


def parece_challenge(txt):
    """True si lo que volvio es una pagina de Cloudflare en vez de JSON."""
    if not txt:
        return False
    cabeza = txt.lstrip()[:300].lower()
    return any(s in cabeza for s in SENALES_CHALLENGE)


# ---------------------------------------------------------------- parseo
def _oferta(item):
    """Precio y stock del seller CARREFOUR (sellerId == "1").

    OJO, esto es importante: Carrefour es un **marketplace**. Ademas del seller
    1 (CARREFOUR) hay ~68 vendedores externos (Producteca*, lilus584,
    universopinturerias, FJAUS_*, TecnoB...) que publican en la misma tienda.

    Medido el 2/12: de 24.957 productos con precio, **8.466 (34%) solo los
    vende un marketplace**, y Carrefour no los tiene. Si se mezclan, se compara
    el precio de un tercero como si fuera de Carrefour, y la fila se pinta de
    azul por un producto que Carrefour no vende.

    VEA y Jumbo ya filtran por sellerId == "1"; Carrefour ahora tambien.
    Las condiciones de esos vendedores (envio, stock, garantia) tampoco son las
    de Carrefour, asi que no son comparables aunque el precio se parezca.

    Con el regionId de Mendoza, `IsAvailable` es real (sin region devuelve
    True y AvailableQuantity=99999 para todo).
    """
    for s in item.get("sellers") or []:
        if str(s.get("sellerId")) != "1":
            continue
        co = s.get("commertialOffer") or {}
        precio = co.get("Price")
        if precio and precio > 0:
            lista = co.get("ListPrice")
            return (float(precio),
                    float(lista) if lista and lista > precio else None,
                    bool(co.get("IsAvailable")),
                    co)
    return None, None, False, None


def _teasers(co):
    """Texto de las promos condicionales (no cambian el precio)."""
    if not co:
        return []
    crudos = co.get("PromotionTeasers") or co.get("Teasers") or []
    out = []
    for t in crudos:
        if not isinstance(t, dict):
            continue
        nombre = t.get("Name") or t.get("<Name>k__BackingField")
        if not nombre:
            continue
        nombre = " ".join(str(nombre).split())
        if nombre and nombre not in out:
            out.append(nombre)
    return out


def _ean(p):
    for item in p.get("items") or []:
        e = (item.get("ean") or "").strip()
        if e and e.isdigit() and 8 <= len(e) <= 14:
            return e
    return None


def _sku(p):
    for item in p.get("items") or []:
        if item.get("itemId"):
            return str(item["itemId"])
    return None


def slim(p):
    """Convierte un producto de VTEX al formato del proyecto."""
    ean = _ean(p)
    if not ean:
        return None

    precio = lista = None
    disp = False
    co = None
    for item in p.get("items") or []:
        pr, lp, av, offer = _oferta(item)
        if pr is None:
            continue
        # preferimos el disponible; entre iguales, el mas barato
        if precio is None or (av, -pr) > (disp, -precio):
            precio, lista, disp, co = pr, lp, av, offer

    if precio is None:
        return None

    # Descuento REAL: solo si ListPrice > Price (precio tachado).
    descuento = None
    if lista and lista > precio:
        pct = round((1 - precio / lista) * 100)
        if 0 < pct < 100:
            descuento = f"-{pct}%"
        else:
            lista = None

    categorias = p.get("categories") or []
    return {
        "id": p.get("productId"),
        "sku": _sku(p),
        "name": " ".join(str(p.get("productName") or "").split()),
        "brand": " ".join(str(p.get("brand") or "").split()),
        "cats": [list(categorias)] if categorias else [],
        "price": precio,
        "list_price": lista,
        "discount": descuento,
        # Las condicionales van a texto: la web tampoco las mete en el precio.
        "promociones": _teasers(co),
        "ean": ean,
        "available": disp,
        # Ver punto 5 de la cabecera: el multiplier de VTEX no divide el
        # precio; la banana dice "x kg" y viene por kilo. Se normaliza a 1.
        "unit_multiplier": 1,
        "link": p.get("link"),
    }


# ---------------------------------------------------------------- plan
def planificar(ses, etiqueta, limite=2):
    """Arma la lista de consultas (fq) que cubren el catalogo completo.

    Para cada categoria de nivel 1 pregunta el total. Si entra en el tope, se
    pide entera. Si no, se parte por rango de precio; el header `resources` NO
    sirve despues del tope, asi que los tramos se encadenan hasta que uno entra.
    """
    arbol = ses.json(TREE) or []
    cats = [(c.get("id"), c.get("name")) for c in arbol
            if c.get("id") and str(c.get("name") or "").strip().lower() not in CATEGORIAS_BASURA]
    log(f"{len(cats)} categorias de nivel 1 (sin la categoria de prueba)")

    fqs_cat = [([f"C:{cid}"], nombre) for cid, nombre in cats]
    ts = totales(HOST, ses.headers, [_url(f, 0, 4) for f, _ in fqs_cat],
                 hilos=MAX_WORKERS, timeout=45)

    consultas = []   # (fqs, total)
    for (fqs, nombre), t in zip(fqs_cat, ts):
        if t <= 0:
            continue
        if t <= TOPE_PRODUCTOS:
            consultas.append((fqs, t))
            continue
        # Categoria grande: partir por tramos de precio.
        tramos = [(1, 500), (500, 1000), (1000, 2000), (2000, 3500), (3500, 5000),
                  (5000, 8000), (8000, 12000), (12000, 20000), (20000, 40000),
                  (40000, 100000), (100000, 500000), (500000, 99999999)]
        pend = [(fqs + [f"P:[{lo} TO {hi}]"]) for lo, hi in tramos]
        for _ in range(5):   # niveles de subdivision por tramo
            tts = totales(HOST, ses.headers, [_url(f, 0, 4) for f in pend],
                          hilos=MAX_WORKERS, timeout=45)
            siguiente = []
            for f, t2 in zip(pend, tts):
                if t2 <= 0:
                    continue
                if t2 <= TOPE_PRODUCTOS:
                    consultas.append((f, t2))
                elif len(f) < 4:
                    # subdividir el tramo de precio al medio
                    import re
                    m = re.search(r"P:\[(\d+) TO (\d+)\]", f[-1])
                    if m:
                        lo, hi = int(m.group(1)), int(m.group(2))
                        medio = lo + (hi - lo) // 2
                        siguiente.append(f[:-1] + [f"P:[{lo} TO {medio}]"])
                        siguiente.append(f[:-1] + [f"P:[{medio} TO {hi}]"])
                else:
                    log(f"  [AVISO] {nombre}: no se puede partir mas ({t2})")
            if not siguiente:
                break
            pend = siguiente
        log(f"  {nombre}: {t} -> {sum(1 for f, _ in consultas if f[0] == fqs[0])} consultas")

    total_teorico = sum(t for _, t in consultas)
    log(f"{len(consultas)} consultas, {total_teorico} productos en teoria")
    return consultas


# ---------------------------------------------------------------- fase A
def descargar_catalogo(ses):
    """Baja todo el catalogo. Devuelve las filas u (None, motivo) si fallo."""
    consultas = planificar(ses, "catalogo")

    tareas = []
    for fqs, t in consultas:
        for desde in range(0, min(t, TOPE_PRODUCTOS), PAGINA):
            tareas.append(_url(fqs, desde, desde + PAGINA - 1))
    log(f"{len(tareas)} paginas a descargar con {MAX_WORKERS} hilos")

    t0 = time.time()
    cuerpos = pedir_varios(HOST, ses.headers, tareas, hilos=MAX_WORKERS, timeout=60)
    log(f"descargadas en {time.time() - t0:.1f}s")

    # Capa 1 de verificacion: un challenge de Cloudflare se detecta ACA.
    challenges = sum(1 for c in cuerpos if parece_challenge(c))
    if challenges:
        return None, (f"Cloudflare devolvio {challenges} challenges de {len(tareas)} "
                      f"paginas. No se guarda nada.")

    fallidas = sum(1 for c in cuerpos if not c)
    if fallidas:
        return None, (f"{fallidas} de {len(tareas)} paginas no se pudieron descargar. "
                      f"No se guarda un catalogo incompleto.")

    filas = []
    vistos = set()
    descartados_sin_ean = 0
    for cuerpo in cuerpos:
        try:
            datos = json.loads(cuerpo)
        except (TypeError, ValueError):
            continue
        for prod in datos:
            item = slim(prod)
            if not item:
                descartados_sin_ean += 1
                # Las Gift Cards y servicios no tienen EAN: se descartan.
                continue
            if item["ean"] in vistos:
                continue
            vistos.add(item["ean"])
            filas.append(item)

    log(f"{len(filas)} productos unicos ({descartados_sin_ean} descartados sin EAN)")
    return filas, None


# ---------------------------------------------------------------- promos
def descargar_promos(ses):
    """Baja el listado de promociones activas via GraphQL.

    No da los SKUs, solo las reglas. Sirve como referencia y para saber
    cuantas promos hay activas y de que tipo. Si falla, NO rompe el catalogo.
    """
    qs = ("?workspace=master&maxAge=long&appsEtag=remove&domain=store"
          f"&locale=es-AR&__bindingId={BINDING}")
    headers = dict(ses.headers)
    headers["Content-Type"] = "application/json"
    req = urllib.request.Request(
        f"https://{HOST}{GRAPHQL}{qs}", data=json.dumps(PROMOS_QUERY).encode(),
        headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            d = json.loads(r.read() or b"{}")
    except Exception as e:
        log(f"[AVISO] no se pudieron bajar las promociones: {type(e).__name__}")
        return []

    nodo = (d.get("data") or {}).get("getAllPromotionsAndTaxes") or {}
    lista = nodo.get("data") or []
    return [p for p in lista if isinstance(p, dict) and p.get("name")]


def clasificar_promo(nombre):
    """Etiqueta una promo por su nombre. Solo para estadistica."""
    n = (nombre or "").lower()
    if "tarjeta" in n:
        return "medio_pago"
    for k, v in (("4x2", "4x2"), ("3x2", "3x2"), ("2x1", "2x1"),
                 ("2do al", "2do"), ("exclusivo online", "online")):
        if k in n:
            return v
    return "otra"


# ---------------------------------------------------------------- verificar
def verificar_contra_web(ses, filas, n=6):
    """Capa 3: compara N productos del JSONL contra el JSON-LD de la ficha.

    El JSON-LD es lo que usa Google y lo que la web muestra. Si el precio de la
    API y el de la ficha no coinciden, algo se rompio.
    """
    import re
    muestra = [f for f in filas if f.get("link") and f.get("price")][:n]
    if not muestra:
        return
    log(f"Verificando {len(muestra)} productos contra la web...")
    ok = malos = 0
    for f in muestra:
        try:
            req = urllib.request.Request(f["link"], headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=45) as r:
                html = r.read().decode("utf-8", "replace")
        except Exception:
            continue
        m = re.search(r'"@type"\s*:\s*"Product".{0,2000}?"price"\s*:\s*"?([\d.,]+)"?',
                      html, re.S)
        if not m:
            continue
        try:
            web = float(m.group(1).replace(".", "").replace(",", "."))
        except ValueError:
            continue
        if abs(web - f["price"]) < 0.02:
            ok += 1
        else:
            malos += 1
            log(f"  [DIF] {f['name'][:40]:40} api={f['price']} web={web}")
    log(f"Verificacion: {ok} coinciden, {malos} distintos")
    return ok, malos


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description="Catalogo + promos de Carrefour")
    ap.add_argument("--solo-catalogo", action="store_true",
                    help="no bajar el listado de promociones")
    ap.add_argument("--verificar", action="store_true",
                    help="comparar ademas contra la web (mas lento)")
    args = ap.parse_args()

    t0 = time.time()
    ses = Sesion(HOST, headers={"User-Agent": UA, "Accept": "application/json"},
                 timeout=60, verboso=False)
    try:
        # --- region de Mendoza ---
        region, sellers = region_de_mendoza(ses)
        if not region:
            log("[FALLO] no se pudo obtener la region de Mendoza")
            return 1
        nombres = [n for _i, n in sellers if n]
        log(f"Region Mendoza: {len(sellers)} sucursales")
        for s in nombres[:6]:
            log(f"   - {s}")
        ses.headers.update(cabeceras(region))

        # --- catalogo ---
        filas, error = descargar_catalogo(ses)
        if error:
            log(f"[FALLO] {error}")
            log("        El catalogo anterior NO se toco.")
            return 1

        # Capa 1: sanidad de los datos antes de guardar.
        if len(filas) < MIN_LINEAS:
            log(f"[FALLO] solo {len(filas)} productos (minimo {MIN_LINEAS}). "
                f"No se guarda.")
            return 1
        disponibles = sum(1 for f in filas if f["available"])
        con_dto = sum(1 for f in filas if f["discount"])
        con_cond = sum(1 for f in filas if f["promociones"])
        # Control de unidades: si el precio viniera en centavos, TODO daria
        # >100x el valor real y el minimo seria enorme. Si viniera en otra
        # escala, el maximo seria absurdo. El catalogo real va de $10 (un
        # berro) a $20.000.000 (un sommier), asi que ese es el rango plausible.
        absurdos = sum(1 for f in filas if f["price"] and not (1 <= f["price"] <= 1e8))
        baratos = sum(1 for f in filas if f["price"] and f["price"] < 100)
        log(f"{len(filas)} productos | {disponibles} con stock | "
            f"{con_dto} con descuento real | {con_cond} con promo condicional")
        log(f"precios: min=${min(f['price'] for f in filas if f['price']):,.0f} "
            f"max=${max(f['price'] for f in filas if f['price']):,.0f} "
            f"({baratos} por debajo de $100: son verduras)")
        if absurdos > len(filas) * 0.01:
            log(f"[FALLO] {absurdos} productos con precio absurdo (>1%). "
                f"Sospecha de unidades mal interpretadas.")
            return 1
        if disponibles == 0:
            log("[FALLO] ningun producto con stock: la region no se aplico.")
            return 1
        if disponibles < len(filas) * 0.3:
            log(f"[AVISO] solo {disponibles} de {len(filas)} con stock. "
                f"Revisar si la region de Mendoza se aplico bien.")

        # Capa extra: detectar errores de UNIDADES contra el JSONL anterior.
        # Carrefour tiene promos rotativas, asi que un precio que cambia es
        # normal (medido el 2/12: 9.3% de los productos cambia entre corrida y
        # corrida, y 1.200 pierden la promo porque vencio). Lo que NO es normal
        # es un precio que se multiplica o divide por ~10/100: eso es un error
        # de escala y hay que frenar antes de ensuciar la base.
        previo = {}
        if OUT.exists():
            try:
                with OUT.open(encoding="utf-8") as f:
                    for linea in f:
                        if linea.strip():
                            o = json.loads(linea)
                            previo[o.get("ean")] = o
            except (ValueError, OSError):
                previo = {}
        if previo:
            raros = []
            for fila in filas:
                a = previo.get(fila["ean"])
                if not a or not a.get("price") or not fila.get("price"):
                    continue
                ratio = max(a["price"], fila["price"]) / min(a["price"], fila["price"])
                if ratio > 5:
                    raros.append((fila["name"][:40], a["price"], fila["price"], ratio))
            if raros:
                log(f"[AVISO] {len(raros)} productos cambiaron de precio mas de 5x:")
                for nom, pa, pb, r in raros[:5]:
                    log(f"         {nom}: ${pa:,.0f} -> ${pb:,.0f} ({r:.0f}x)")
                if len(raros) > len(filas) * 0.02:
                    log("[FALLO] mas del 2% de los precios cambio mas de 5x. "
                        "Sospecha de error de unidades. No se guarda.")
                    return 1

        # Capa 2: se vuelve a pedir un EAN y se compara contra lo que se va a
        # guardar. Detecta que el catalogo haya cambiado entre medio o que el
        # parseo lea el campo equivocado.
        control = [f for f in filas if f["available"]][:3]
        for f in control:
            ruta = _url([f"alternateIds_Ean:{f['ean']}"], 0, 4)
            d = ses.json(ruta)
            if not d:
                log(f"  [CONTROL] {f['ean']} no se pudo reconsultar")
                continue
            rep = slim(d[0])
            if rep and abs((rep["price"] or 0) - f["price"]) < 0.02:
                log(f"  [CONTROL] {f['name'][:36]:36} ${f['price']} OK")
            else:
                log(f"  [CONTROL][DIF] {f['name'][:36]:36} jsonl={f['price']} "
                    f"api={(rep or {}).get('price')}")
    finally:
        ses.cerrar()

    # --- promociones ---
    promos_bajadas = []
    if not args.solo_catalogo:
        ses2 = Sesion(HOST, headers={"User-Agent": UA, "Accept": "application/json"},
                      timeout=60, verboso=False)
        try:
            ses2.headers.update(cabeceras(region))
            promos_bajadas = descargar_promos(ses2)
        finally:
            ses2.cerrar()
        if promos_bajadas:
            tipos = Counter(clasificar_promo(p.get("name")) for p in promos_bajadas)
            log(f"{len(promos_bajadas)} promociones activas: {dict(tipos.most_common())}")
            with OUT_PROMOS.open("w", encoding="utf-8") as f:
                for p in promos_bajadas:
                    f.write(json.dumps({
                        "id": p.get("idCalculatorConfiguration"),
                        "name": " ".join(str(p.get("name") or "").split()),
                        "tipo": clasificar_promo(p.get("name")),
                    }, ensure_ascii=False) + "\n")
            log(f"guardadas en {OUT_PROMOS.name}")

    # --- guardar (unica escritura al JSONL buena) ---
    tmp = OUT.with_suffix(".jsonl.parcial")
    with tmp.open("w", encoding="utf-8") as f:
        for fila in filas:
            f.write(json.dumps(fila, ensure_ascii=False) + "\n")
    tmp.replace(OUT)
    log(f"FINAL: {len(filas)} productos en {OUT.name} ({time.time() - t0:.0f}s)")

    if args.verificar:
        ses3 = Sesion(HOST, headers={"User-Agent": UA}, timeout=60, verboso=False)
        try:
            verificar_contra_web(ses3, filas)
        finally:
            ses3.cerrar()

    return 0


if __name__ == "__main__":
    sys.exit(main())
