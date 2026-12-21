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
from carrito import precios as precios_carrito  # noqa: E402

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

# Verificacion contra la ficha de la web (ver verificar_web.py).
# 12 fichas en una corrida normal (~15 s); 40 con --verificar.
MUESTRA_WEB = 12
MUESTRA_WEB_GRANDE = 40
# Aviso si mas de este % de las fichas no coincide con el catalogo.
# Medido el 2/12: con la cookie de region 1 de 58 (1,7%) distinto.
UMBRAL_DIFERENCIA_WEB = 10
# Si fallan mas de este % de las paginas del catalogo, se aborta. Por debajo se
# guarda el resto: los productos que falten quedan sin stock en la base.
MAX_FALLIDAS_PCT = 2.0
MAX_WORKERS = 16         # medido sin un solo challenge ni error
MIN_LINEAS = 1000        # si trae menos, se considera fallido y no se guarda

# Si el carrito da un precio menor a la MITAD del catalogo y no trae priceTag
# que lo explique, se descarta. Medido: los 3 desplomes grandes eran falsos
# (44x, 42x, 9x) y la ficha mostraba el precio del catalogo.
# OJO: la Sidra Dada (2,4x) pasa el filtro y queda mal, pero su carrito SI
# traia priceTag: es doble descuento, no precio de liquidacion. Ver carrito.py.
UMBRAL_DESPLOME = 2.0

# vtex_segment de la sucursal **Carrefour Maxi Godoy Cruz** (carrefourar0059).
# Solo se usa para leer `IsAvailable`: con la sucursal elegida, la API coincide
# con el boton de compra de la ficha. El precio NO se toma de aca.
# Si Godoy Cruz cambia de region, hay que volver a sacar la cookie del
# navegador (F12 > Application > Cookies > vtex_segment).
COOKIE_SUCURSAL = (
    "eyJjYW1wYWlnbnMiOm51bGwsImNoYW5uZWwiOiIxIiwicHJpY2VUYWJsZXMiOm51bGwsInJlZ2lv"
    "bklkIjoiVTFjalkyRnljbVZtYjNWeVlYSXdNRFU1TzJOaGNuSmxabTkxY21GeU1EZzVPUT09IiwidXRt"
    "X2NhbXBhaWduIjpudWxsLCJ1dG1fc291cmNlIjpudWxsLCJ1dG1pX2NhbXBhaWduIjpudWxsLCJj"
    "dXJyZW5jeUNvZGUiOiJBUlMiLCJjdXJyZW5jeVN5bWJvbCI6IiQiLCJjb3VudHJ5Q29kZSI6IkFS"
    "RyIsImN1bHR1cmVJbmZvIjoiZXMtQVIiLCJhZG1pbl9jdWx0dXJlSW5mbyI6ImVzLUFSIiwiY2hh"
    "bm5lbFByaXZhY3kiOiJwdWJsaWMiLCJmYWNldHMiOiJkZWxpdmVyeVpvbmVzSGFzaD05NTBkMTA4"
    "NDk3MmM5NDMwMDE2ODc0MGQ4NjM1NDcwOTtwaWNrdXBQb2ludHNIYXNoPTMyOTljZTUzOWRhNzYx"
    "MWRmNTU5MDU1MDAzZWIyOGQ2O2NvdW50cnk9QVJHO2Nvb3JkaW5hdGVzPS02OC44NDc0NzcyLCAt"
    "MzIuOTIyNDcwNTsifQ")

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
    """Cabeceras para pedir el catalogo CON la region de Mendoza.

    ┌─ POR QUE NO SE USA PARA EL CATALOGO (medido el 2/12/2026) ─────────────┐
    │ Con esta cookie, la API devuelve precios que NO son los de la web.     │
    │                                                                        │
    │ Nestle 90g:  sin cookie -> 3465,00   con cookie -> 1.887,30            │
    │ Clight 12g:  sin cookie -> 1063,00   con cookie -> 1063,00  (web 531)  │
    │ Esencia coco: sin cookie -> 1702,00  con cookie -> 1.021,20  (web 1702)│
    │ Suavizante:  sin cookie -> 2400,00   con cookie -> 2.509,00  (web 1560)│
    │                                                                        │
    │ En 3 de 4 casos la cookie ALEJA el precio de lo que muestra la web.    │
    │ Ademas el `regionId` de Mendoza son 9 sucursales juntas y VTEX toma el  │
    │ MAS BARATO de cualquiera: aislando cada sucursal, solo               │
    │ `carrefourar0029` (Hiper Mendoza Azul) devuelve el 1.887,30; las otras │
    │ 8 devuelven 7.700.                                                     │
    │                                                                        │
    │ Ese precio de 2.029 es el que ve un cliente SOLO si eligio ese hiper.  │
    │ La web publica, sin elegir sucursal, muestra el otro. Entre mostrar el │
    │ precio de la web y el de una sucursal puntual, se muestra el de la web.│
    └────────────────────────────────────────────────────────────────────────┘

    Se deja la funcion porque `verificar_web.py` y las sondas la usan para
    comparar. Devuelve las cabeceras con la cookie, NO se aplican al catalogo.
    """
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


# ---------------------------------------------------------------- sucursal
def disponibilidad_sucursal(eans, ses, log=log):
    """IsAvailable REAL de la sucursal elegida, en paralelo. {ean: bool}.

    ┌─ POR QUE HACE FALTA (medido el 4/12/2026) ─────────────────────────────┐
    │ El catalogo SIN cookie dice que casi todo tiene stock, y miente:       │
    │ el Nestle Semi Amargo 25g lo da disponible cuando en la sucursal de    │
    │ Godoy Cruz la ficha muestra el boton de compra reemplazado por "No     │
    │ Disponible".                                                           │
    │                                                                        │
    │ Con la cookie de la sucursal, la MISMA consulta cambia:                │
    │     Nestle Semi Amargo :  IsAvailable=False   Price=2.209,00           │
    │     Nestle 90g         :  IsAvailable=True    Price=3.465,00           │
    │                                                                        │
    │ Sobre 1.500 productos: el 34,5% cambia de disponibilidad (509 pasan a  │
    │ sin stock, 8 al reves). No es un detalle.                              │
    │                                                                        │
    │ LA COOKIE SE USA SOLO PARA ESTO. El PRECIO sigue saliendo del carrito  │
    │ (`sellingPrice`), porque la cookie tambien lo cambia en el 19% de los  │
    │ productos y a veces para peor.                                         │
    └────────────────────────────────────────────────────────────────────────┘
    """
    cab = dict(ses.headers)
    cab["Cookie"] = f"vtex_segment={COOKIE_SUCURSAL}"
    rutas = [f"{CS}?fq=alternateIds_Ean:{e}&sc={SC}" for e in eans]
    cuerpos = pedir_varios(HOST, cab, rutas, hilos=MAX_WORKERS, timeout=60)
    out = {}
    for ean, cuerpo in zip(eans, cuerpos):
        if not cuerpo:
            continue
        try:
            datos = json.loads(cuerpo)
        except (TypeError, ValueError):
            continue
        for p in datos:
            for it in p.get("items") or []:
                for s in it.get("sellers") or []:
                    if str(s.get("sellerId")) != "1":
                        continue
                    co = s.get("commertialOffer") or {}
                    out[ean] = bool(co.get("IsAvailable"))
                    break
    log(f"sucursal: {len(out)}/{len(eans)} con disponibilidad real")
    return out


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
        # `price` de aca es solo un valor provisorio: ~35% de los productos
        # tiene oferta y este catalogo sin cookie NO la ve. El precio real lo
        # pisa `aplicar_carrito()`. El `discount` de aca tampoco sirve.
        "price": precio,
        "list_price": lista,
        "discount": descuento,
        # Las condicionales van a texto: la web tampoco las mete en el precio.
        # (Medido el 3/12: la web SI aplica el 3x2 al precio de la ficha, pero
        # el precio final lo pone el carrito, no este catalogo.)
        "promociones": _teasers(co),
        "ean": ean,
        "available": disp,
        # Multiplicador que usa el carrito para los productos por kilo. Se
        # conserva para dividir `sellingPrice`; en el JSONL queda 1.
        "_um": _idioma(p.get("items")),
        "unit_multiplier": 1,
        "link": p.get("link"),
        "image_url": _imagen(p),
    }


def _imagen(p):
    """URL remota si la API de la tienda la publica. No baja el archivo."""
    for key in ("images", "medias", "media"):
        lista = p.get(key) or []
        if not isinstance(lista, list):
            lista = [lista]
        for x in lista:
            if isinstance(x, str) and x.startswith("http"):
                return x
            if isinstance(x, dict):
                for k in ("imageUrl", "url", "src", "path"):
                    v = x.get(k)
                    if isinstance(v, str) and v.startswith("http"):
                        return v
    for item in p.get("items") or []:
        for im in item.get("images") or []:
            if isinstance(im, dict) and isinstance(im.get("imageUrl"), str) and im["imageUrl"].startswith("http"):
                return im["imageUrl"]
    return None


def _idioma(items):
    """El `unitMultiplier` del primer item que sirva para dividir el precio."""
    for it in items or []:
        um = it.get("unitMultiplier")
        if um and float(um) > 0:
            return float(um)
    return 1.0


# ---------------------------------------------------------------- carrito
def aplicar_carrito(filas, ses=None, max_fallidas=25.0, log=log):
    """Pisa precio y stock con lo que da el carrito. Devuelve (ok, sin_stock).

    POR QUE (medido el 3/12/2026): el catalogo sin cookie de sucursal no ve
    NINGUNA oferta. Contra 20 fichas de productos con promo, el catalogo acerto
    0 y el carrito 18. El `sellingPrice` del carrito trae la promo aplicada,
    incluso las condicionales (2do al 70%, 3x2), que es lo que muestra la web.

    En cambio el STOCK: el `IsAvailable` del catalogo y el `quantity` del
    carrito NO coinciden y hay que usar los dos.

    ┌─ EL STOCK NECESITA LAS DOS FUENTES (medido el 4/12/2026) ───────────────┐
    │ Parecia que el carrito era mas confiable que el catalogo. No lo es.     │
    │ Se abrieron 15 fichas de productos donde las dos fuentes discrepaban:   │
    │                                                                        │
    │   la API acerto   : 15 de 15                                          │
    │   el carrito acerto: 0 de 15                                          │
    │                                                                        │
    │ El carrito acepta hasta 50 unidades de productos AGOTADOS cuando la     │
    │ validacion de stock no se disparo en ese lote. El `quantity` no         │
    │ significa "hay N": significa "no me freno". De 20.854 productos,        │
    │ **4.170** el carrito los dejo entrar y la ficha dice "No Disponible".   │
    │                                                                        │
    │ Regla final: hay stock solo si la API dice disponible Y el carrito no   │
    │ lo rechaza. El carrito puede QUITAR stock, nunca agregarlo.              │
    └────────────────────────────────────────────────────────────────────────┘

    Lo que se conserva del catalogo: nombre, marca, categoria, EAN, link y los
    teasers. Precio y lista salen del carrito; la disponibilidad, de las dos.

    EL FILTRO DE 2x (medido el 3/12/2026). El carrito a veces devuelve un
    precio de liquidacion que la ficha NO muestra. De 17.122 productos
    disponibles, 5 bajaron mas de 2x, y los 3 grandes resultaron falsos:

        Mantecol 3,4 kg      API/ficha $108.990   carrito $2.490   (44x)
        Queso bocconcino     API/ficha $  7.385   carrito $  174   (42x)
        Abrelatas premium    API/ficha $ 12.990   carrito $1.490   (9x)

    Los tres vienen SIN priceTags: el carrito no declara ningun descuento, solo
    miente. Si el precio del carrito es menos de la mitad del catalogo y no hay
    priceTag que lo explique, se descarta y se usa el del catalogo.
    """
    skus = [f["sku"] for f in filas if f.get("sku")]
    datos = precios_carrito(skus, UA, log=log)
    if not datos:
        return False, 0

    pct_sin = 100.0 * (len(skus) - len(datos)) / max(1, len(skus))
    if pct_sin > max_fallidas:
        log(f"[AVISO] el carrito no trajo {pct_sin:.0f}% de los productos "
            f"(umbral {max_fallidas}%). Se deja el precio del catalogo, que "
            f"NO lleva ofertas: el JSONL va a quedar viejo en los descuentos.")
        return False, 0

    puestos = rechazados = sin_api = 0
    sucursal = {}
    if ses is not None:
        eans = [f["ean"] for f in filas if f.get("ean")]
        sucursal = disponibilidad_sucursal(eans, ses, log=log)

    for f in filas:
        d = datos.get(f.get("sku"))
        if not d:
            f["available"] = False     # no entro al carrito: no hay stock
            continue
        # Disponibilidad de la SUCURSAL: es la que manda. El primer chequeo es
        # el catalogo general (que es optimista) y el que decide es la cookie.
        s = sucursal.get(f.get("ean"))
        if not f.get("available") or s is False:
            sin_api += 1
            f["available"] = False
            continue
        base = f.get("price") or 0
        # Si el carrito tira menos de la mitad y no trae un priceTag que lo
        # explique, es el precio de liquidacion: se queda el del catalogo.
        if base and d["price"] * UMBRAL_DESPLOME < base and not d.get("descuento"):
            rechazados += 1
            f["available"] = True
            continue
        if d["price"] != f.get("price"):
            puestos += 1
        f["price"] = d["price"]
        f["list_price"] = d["list_price"]
        f["discount"] = _pct(d["list_price"], d["price"])
        # `available` ya es True: se llego hasta aca solo si el catalogo
        # lo daba por disponible.

    sin = sum(1 for f in filas if not f["available"])
    log(f"carrito: {puestos} precios corregidos, {sin} sin stock "
        f"({rechazados} desplomes descartados, {sin_api} los dio por "
        f"agotados el catalogo)")
    return True, sin


def _pct(lista, precio):
    """'7700.0' y '3465.0' -> '-55%' (el mismo formato que ya usa el catalogo)."""
    if not lista or not precio or lista <= precio:
        return None
    p = round((1 - precio / lista) * 100)
    return f"-{p}%" if 0 < p < 100 else None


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
    # Una pagina sola no puede tirar un barrido de 861. Se reintenta aparte y
    # solo se aborta si falla una porcion grande (red caida, bloqueo).
    # Medido el 2/12: fallaba 1 de 861 y el catalogo entero se perdia; el mismo
    # barrido al reintentar funcionaba. Es transitorio, no un bloqueo.
    if fallidas:
        log(f"  {fallidas} paginas fallaron: reintentando...")
        faltan = [i for i, c in enumerate(cuerpos) if not c]
        nuevos = pedir_varios(HOST, ses.headers, [tareas[i] for i in faltan],
                              hilos=min(4, MAX_WORKERS), timeout=90)
        recuperadas = 0
        for i, cuerpo in zip(faltan, nuevos):
            if cuerpo:
                cuerpos[i] = cuerpo
                recuperadas += 1
        fallidas = sum(1 for c in cuerpos if not c)
        log(f"  recuperadas {recuperadas}; quedan {fallidas}")

    if fallidas:
        pct = 100.0 * fallidas / max(1, len(tareas))
        if pct > MAX_FALLIDAS_PCT:
            return None, (f"{fallidas} de {len(tareas)} paginas ({pct:.1f}%) no se "
                          f"pudieron descargar. No se guarda un catalogo incompleto.")
        log(f"  [AVISO] {fallidas} paginas ({pct:.1f}%) quedaron afuera. "
            f"Se guarda el resto: esos productos se marcan sin stock al cargar.")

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
        # OJO: la region se consulta para informar cuantas sucursales hay, pero
        # NO se usa en la cookie del catalogo. Ver la nota de `cabeceras()`.
        # (Hasta el 2/12 se hacia `ses.headers.update(cabeceras(region))`.)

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

        # Precio y stock REALES desde el carrito. Sin esto, los ~35% de
        # productos con oferta quedan con el precio de lista y el stock miente.
        ok_carrito, _sin = aplicar_carrito(filas, ses=ses)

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
        # Con el carrito, el catalogo de la API da el precio de LISTA (~35% de
        # los productos tienen oferta que solo el carrito ve), asi que la
        # comparacion directa ya no vale. Lo que se controla es lo que importa:
        # que el precio que se guarda sea <= al de la API, nunca mayor.
        if ok_carrito:
            for f in [x for x in filas if x["available"]][:3]:
                ruta = _url([f"alternateIds_Ean:{f['ean']}"], 0, 4)
                d = ses.json(ruta)
                rep = slim(d[0]) if d else None
                api = (rep or {}).get("price")
                if not api:
                    log(f"  [CONTROL] {f['ean']} no se pudo reconsultar")
                elif f["price"] <= api * 1.005:
                    margen = f"$ {api:,.0f}" if abs(f["price"] - api) > 0.02 else "igual"
                    log(f"  [CONTROL] {f['name'][:36]:36} ${f['price']:,.2f} "
                        f"(catalogo {margen}) OK")
                else:
                    log(f"  [CONTROL][DIF] {f['name'][:36]:36} "
                        f"carrito={f['price']} > api={api}")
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

    # --- verificacion contra lo que MUESTRA la web ---
    # Corre SIEMPRE (no solo con --verificar): es la unica forma de saber que el
    # catalogo coincide con lo que ve el cliente. Con --verificar se agranda la
    # muestra. Cuesta ~1 s por ficha, asi que 12 fichas son ~15 s.
    muestra_web = MUESTRA_WEB_GRANDE if args.verificar else MUESTRA_WEB
    try:
        import verificar_web
        ok, dif, sin, detalle = verificar_web.verificar(filas, muestra=muestra_web, log=log)
        pct = 100.0 * dif / max(1, ok + dif)
        if pct > UMBRAL_DIFERENCIA_WEB:
            log(f"[AVISO] {pct:.0f}% de las fichas muestran otro precio que el "
                f"catalogo (umbral {UMBRAL_DIFERENCIA_WEB}%).")
            log("        El catalogo YA se guardo; revisar los casos de arriba.")
        else:
            log(f"Coincidencia con la web: {100 - pct:.0f}%")
    except Exception as e:  # noqa: BLE001
        log(f"[AVISO] no se pudo verificar contra la web: {type(e).__name__}: {e}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
