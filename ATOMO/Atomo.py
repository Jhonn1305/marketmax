"""Atomo.py — scraper de Átomo (atomoconviene.com, PrestaShop).

Que hace distinto a los otros tres:
  - El LISTADO ya trae todo (EAN, precio, stock, nombre, link). No hace falta
    pedir la ficha de cada producto: solo 1 de cada N para verificar.
  - Va con 4 hilos y pausa entre pedidos. MEDIDO: 8 hilos hacen que el sitio
    corte el puerto 443 para nuestra IP por 19 minutos. 4 es el optimo
    (0.92 pag/s); 6 se cuelga.
  - Los productos agotados vienen CON precio. Hay que descartar el precio:
    si se guarda, infla los comparables y ensucia el historial. Es el mismo
    bug que nos dejo 18.406 filas con precio muerto en Carrefour.

Uso:
    python Atomo.py                 # barrido completo
    python Atomo.py --verificar     # ademas revisa una muestra contra la ficha
    python Atomo.py --solo-catalogo # no re-verifica, escribe directo
"""
import json
import re
import sys
import threading
import time
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from utils.http_rapido import Sesion  # noqa: E402
from utils.http_proxy_tunel import SesionTunel, hay_tunel  # noqa: E402
from utils.http_worker import SesionWorker, hay_worker  # noqa: E402

BASE_DIR = Path(__file__).resolve().parent
SALIDA = BASE_DIR / "atomo_catalogo_v1.jsonl"
SALIDA_TMP = BASE_DIR / "atomo_catalogo_v1.jsonl.tmp"
# Un bloqueo de IP obliga a cortar. En vez de tirar lo recorrido, se guarda aca
# y la proxima corrida retoma donde quedo (con --continuar).
PARCIAL = BASE_DIR / "atomo_parcial.jsonl"
ESTADO = BASE_DIR / "atomo_estado.json"

HOST = "atomoconviene.com"
BASE = "/atomo-ecommerce"

# 4 hilos: medido. 8 bloquea la IP (19 min), 6 se cuelga.
HILOS = 2
# Pausa por hilo entre pedidos: el sitio no aguanta rafagas.
PAUSA = 1.20
TIMEOUT = 45
# El sitio tarda hasta 22s en la categoria grande. Reintentos LARGOS: insistir
# rapido alarga el bloqueo en vez de resolverlo.
ESPERAS = (30, 60, 90)

# Una categoria puede traer productos de sus subcategorias: al recorrer solo
# las 13 raices se cubre todo sin repetir. `ofertas` es un filtro sobre el
# resto: no aporta EAN nuevos salvo los que ya estan en su categoria real,
# pero se recorre igual por si algo esta SOLO en ofertas.
CATEGORIAS_FIJAS = [
    (833, "ofertas"),
    (3, "almacen"),
    (81, "bebidas"),
    (226, "lacteos-fiambres"),
    (883, "suplementos-y-dietetica"),
    (300, "carnes-y-congelados"),
    (473, "sin-tacc"),
    (83, "perfumeria"),
    (85, "limpieza"),
    (82, "mundo-bebe"),
    (88, "mascotas"),
    (315, "hogar-bazar"),
    (306, "modanino-y-libreria"),
]

POR_PAGINA = 100        # el sitio corta en 100; pedir mas no devuelve mas
MIN_PRODUCTOS = 500     # por debajo de esto el barrido fallo y NO se guarda


# ---------------------------------------------------------------- parseo

def precio_ar(t):
    """'1.234.567,89 $' -> 1234567.89. Formato argentino: punto = miles.

    Probado contra 8 casos del sitio: '7.500,00 $' -> 7500, '848,00 $' -> 848.
    No se usa float() directo porque '1.234' seria 1.234 y en Argentina es 1234.
    """
    if t is None:
        return None
    s = re.sub(r"[^\d,.\-]", "", str(t).replace("\xa0", " ").strip())
    if not s:
        return None
    if "," in s:                      # la coma es el decimal
        s = s.replace(".", "").replace(",", ".")
    else:                             # solo puntos: son miles
        s = s.replace(".", "")
    try:
        v = float(s)
        return v if v > 0 else None
    except ValueError:
        return None


def _limpio(s):
    return " ".join(str(s).split()) if s else None


def url_utilizable(link):
    """Codifica el path para que el link funcione en un navegador.

    PrestaShop genera URLs con caracteres que NO son validos en una URL sin
    codificar: 'nø1' (U+00F8), 'ordi¤e' por 'ordiñe'. Son 28 de 3.411. Tal cual
    vienen, el navegador los manda distintos y el producto no abre.
    Con quote() el link queda valido y sigue apuntando al mismo producto.
    """
    if not link:
        return link
    partes = urllib.parse.urlsplit(link)
    ruta = urllib.parse.quote(partes.path, safe="/-_.~")
    return urllib.parse.urlunsplit(
        (partes.scheme, partes.netloc, ruta, partes.query, partes.fragment))


def parsear_article(a):
    """Saca los datos de un <article class="product-miniature">.

    Devuelve None si no se puede, NUNCA un dict a medias: un producto sin EAN o
    sin precio no entra a la base, porque despues cruza mal con los otros supers.
    """
    m = re.search(r'href="(https://atomoconviene\.com/atomo-ecommerce/[^"]+\.html)', a)
    if not m:
        return None
    link = m.group(1)

    # El EAN va al final de la URL. Verificado: coincide con gtin13 de la ficha 6/6.
    e = re.search(r"-(\d{8,14})\.html$", link)
    if not e:
        return None
    ean = e.group(1)

    idp = re.search(r'data-id-product="(\d+)"', a)
    nom = re.search(r'class="h3 product-title"[^>]*><a[^>]*>([^<]+)</a>', a)
    pr = re.search(r'<span class="price"[^>]*>([^<]+)</span>', a)
    # PrestaShop deja el src real en data-full-size-image-url y usa espacios
    # alrededor del '='. El regex viejo solo aceptaba data-src="..." y terminaba
    # agarrando un logo/default de un <img> posterior (foto equivocada).
    img = re.search(r'<img[^>]+data-full-size-image-url\s*=\s*"([^"]+)"', a, re.I)
    if not img:
        img = re.search(r'<img[^>]+(?:data-src|src)\s*=\s*"([^"]+)"', a, re.I)
    image_url = img.group(1).replace("&amp;", "&") if img else None
    if isinstance(image_url, str) and image_url.startswith("//"):
        image_url = "https:" + image_url
    if isinstance(image_url, str) and not image_url.startswith("http"):
        image_url = None
    if isinstance(image_url, str) and any(x in image_url.lower() for x in (
            "default-home", "/modules/productlabel/", "/img/logo", "/img/pixel", "no-image")):
        image_url = None

    # STOCK. Tres estados, y el orden importa:
    #   data-stock="12"  -> hay 12
    #   data-stock="0"   -> agotado
    #   sin atributo     -> agotado; el texto dice "Fuera de stock"
    st = re.search(r'data-stock="(\d+)"', a)
    if st:
        stock = int(st.group(1))
    else:
        stock = 0
    # Si el texto lo contradice, gana el texto: es lo que ve el cliente.
    if re.search(r"Fuera de stock|Sin stock|Agotado", a, re.I):
        stock = 0

    precio = precio_ar(pr.group(1)) if pr else None

    # SIN STOCK -> SIN PRECIO. Aunque el listado muestre un numero, ese precio
    # no se puede pagar. Guardarlo fue el bug de Carrefour (18.406 filas).
    if stock <= 0:
        precio = None

    return {
        "id": idp.group(1) if idp else None,
        "ean": ean,
        "name": _limpio(nom.group(1)) if nom else None,
        "brand": None,                 # el listado no la trae; la ficha si
        "cats": [],
        "price": precio,
        "list_price": None,            # el listado no muestra precio tachado
        "discount": None,              # idem: no hay % calculable
        "available": stock > 0,
        "stock": stock,
        "unit_multiplier": 1,          # se vende por unidad, no por kg
        "link": url_utilizable(link),
        "image_url": image_url,
    }


def paginas_de(pagina1):
    """Lee 'Mostrando 1-100 de 1534 articulo(s)' y devuelve cuantas paginas hay."""
    m = re.search(r"Mostrando\s+1-(\d+)\s+de\s+(\d+)\s+art", pagina1, re.I)
    if not m:
        return 1
    total = int(m.group(2))
    return max(1, (total + POR_PAGINA - 1) // POR_PAGINA)


def articles_de(html):
    return re.findall(
        r'<article[^>]*class="[^"]*product-miniature[^"]*"[^>]*>.*?</article>',
        html, re.S)


# ---------------------------------------------------------------- barrido

class Barrido:
    def __init__(self, hilos=HILOS, pausa=PAUSA, verboso=True):
        self.hilos = hilos
        self.pausa = pausa
        self.verboso = verboso
        self.lock = threading.Lock()
        self.hechos = 0
        self.total_pasos = 0
        self.productos = {}        # ean -> dict (dedup)
        self.actuales = 0
        self.errores = 0
        self.cortes = 0            # fallos de conexion seguidos
        self.abortado = False
        # Progreso por categoría, para retomar en la página exacta (sección 58).
        self.progreso = {}         # slug -> {"ultima": n, "total": m}
        self.terminadas = []       # slugs que llegaron a la última página

    def sesion(self):
        cabeceras = {
            "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                           "AppleWebKit/537.36 (KHTML, like Gecko) "
                           "Chrome/120.0 Safari/537.36"),
            "Accept": "text/html,application/xhtml+xml",
            "Accept-Language": "es-AR,es;q=0.9",
        }
        # TÚNEL DE CASA. Desde GitHub Actions el sitio bloquea la IP del
        # datacenter (corta el puerto 443 por 3 a 19 min). Si hay un túnel
        # configurado, el pedido sale por la PC de casa y Átomo lo deja pasar.
        # Sin túnel, esto hace exactamente lo mismo que antes: va directo.
        # Ver utils/http_proxy_tunel.py y utils/TUNEL_ATOMO.md.
        # PRIMERO el Worker de Cloudflare (seccion 81): no depende de la PC.
        # Si no hay Worker, el tunel de casa; si no, directo.
        if hay_worker():
            if self.verboso and not getattr(self, "_aviso_worker", False):
                self._aviso_worker = True
                print("    [worker] usando el proxy de Cloudflare para Átomo")
            return SesionWorker(HOST, headers=cabeceras, timeout=TIMEOUT,
                                reintentos=3, esperas=ESPERAS, verboso=False)
        if hay_tunel():
            if self.verboso and not getattr(self, "_aviso_tunel", False):
                self._aviso_tunel = True
                print("    [tunel] usando el proxy de casa para Átomo")
            return SesionTunel(HOST, headers=cabeceras, timeout=TIMEOUT,
                               reintentos=3, esperas=ESPERAS, verboso=False)
        return Sesion(HOST, headers=cabeceras, timeout=TIMEOUT,
                      reintentos=3, esperas=ESPERAS, verboso=False)

    def _avisar(self, msg):
        if self.verboso:
            with self.lock:
                print(msg, flush=True)

    def pedir(self, ses, ruta):
        """Pide una pagina. Distingue 'fallo normal' de 'nos bloquearon'."""
        t = ses.texto(ruta)
        if t is not None:
            with self.lock:
                self.cortes = 0
            return t
        with self.lock:
            self.errores += 1
            self.cortes += 1
            cortes = self.cortes
        # 3 fallos seguidos sin recuperar = nos cortaron la IP. Seguir solo
        # alarga el bloqueo (medido: 19 minutos), asi que se aborta y se
        # retoma con el checkpoint.
        if cortes >= 3:
            with self.lock:
                if not self.abortado:
                    self.abortado = True
                    print("\n[ABORTO] 3 fallos seguidos: el sitio nos corto la IP.",
                          flush=True)
        return None

    def leer_categoria(self, ses, cid, slug):
        """Devuelve la lista de articulos de una categoria, todas sus paginas.

        Si se está retomando y esta categoría quedó a medias, arranca en la
        página siguiente a la última que se bajó: esas páginas ya están en el
        parcial y volver a pedirlas sólo gasta pedidos (y acerca el bloqueo).
        """
        desde = (getattr(self, "desde_pagina", None) or {}).get(slug, 0)

        primera = self.pedir(ses, f"{BASE}/{cid}-{slug}")
        if primera is None:
            return []
        arts = articles_de(primera)
        n_pag = paginas_de(primera)
        self.anotar_paginas(slug, 1, n_pag)

        for p in range(2, n_pag + 1):
            if self.abortado:
                break
            if p <= desde:
                continue          # ya la tenemos del intento anterior
            time.sleep(self.pausa)
            html = self.pedir(ses, f"{BASE}/{cid}-{slug}?page={p}")
            if html is None:
                continue
            arts += articles_de(html)
            self.anotar_paginas(slug, p, n_pag)
            self.guardar_progreso_incremental()
        return arts

    def anotar_paginas(self, slug, pagina, total):
        """Deja anotado hasta qué PÁGINA llegó en esta categoría.

        POR QUÉ ADEMÁS DE "CATEGORÍA HECHA" (sección 58)
          `guardar_parcial` sólo marca la categoría cuando la terminó ENTERA.
          Si el corte llega a mitad de una categoría grande (almacén tiene
          ~120 páginas), al retomar se vuelve a empezar esa categoría desde la
          página 1: se repiten hasta 120 pedidos que ya estaban hechos.
          Con esto, `--continuar` arranca esa categoría en la página siguiente.
        """
        with self.lock:
            self.progreso[slug] = {"ultima": pagina, "total": total}
            if pagina >= total:
                self.terminadas.append(slug)

    def guardar_progreso_incremental(self):
        """Escribe el avance a disco CADA PÁGINA, no sólo al final.

        Es un archivo chico y se reescribe en cada página. Cuesta ~1 ms y evita
        perder hasta 120 pedidos si el proceso muere de golpe (OOM, corte de luz,
        el runner que se queda sin tiempo).
        """
        try:
            ESTADO.write_text(json.dumps({
                "terminadas": sorted(set(self.terminadas)),
                "progreso": self.progreso,
                "productos": len(self.productos),
                "actualizado": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            }, ensure_ascii=False, indent=1), encoding="utf-8")
        except OSError:
            pass

    def correr(self):
        t0 = time.time()
        # 1) Categorias: se usan las fijas (ya extraidas del menu, data-depth=0).
        #    Se podria re-leer la home, pero si la home falla no hay barrido.
        cats = CATEGORIAS_FIJAS

        # --continuar: retomar las categorias que la corrida anterior no termino.
        hechas = set()
        desde_pagina = {}
        parcial_ok = False
        if "--continuar" in sys.argv and ESTADO.exists():
            try:
                est = json.loads(ESTADO.read_text(encoding="utf-8"))
                # Se aceptan las dos formas: `hechas` (estado viejo, por
                # categoría) y `terminadas` + `progreso` (nuevo, por página).
                hechas = set(est.get("hechas", [])) | set(est.get("terminadas", []))
                for slug, pr in (est.get("progreso") or {}).items():
                    if slug not in hechas and pr.get("ultima"):
                        desde_pagina[slug] = pr["ultima"]
                if PARCIAL.exists():
                    with open(PARCIAL, "r", encoding="utf-8") as f:
                        for ln in f:
                            try:
                                d = json.loads(ln)
                            except ValueError:
                                continue
                            if d.get("ean"):
                                self.productos[d["ean"]] = d
                    parcial_ok = True
                    self._avisar(f"[*] retomando: {len(hechas)} categorias hechas, "
                                 f"{len(self.productos)} productos del parcial, "
                                 f"{len(desde_pagina)} a medio recorrer")
            except (ValueError, OSError):
                self._avisar("[*] estado ilegible, se arranca de cero")

        # OJO: si se retoma leyendo el parcial, NO se puede arrancar una
        # categoría a medias: las páginas que se saltean no vuelven a aportar
        # sus productos a `arts`, y esa categoría se juzgaría "vacía" y no se
        # tacharía nunca. Se recorre completa: los EAN ya están en
        # `self.productos` y salen deduplicados igual.
        if desde_pagina and not parcial_ok:
            self._avisar("[!] hay progreso por pagina pero no hay parcial: "
                         "se recorren las categorias completas")
            desde_pagina = {}

        cats = [(c, s) for c, s in cats if s not in hechas]
        self._avisar(f"[*] {len(cats)} categorias a recorrer, {self.hilos} hilos")
        for slug, desde in desde_pagina.items():
            self._avisar(f"    {slug}: se retoma desde la pagina {desde + 1}")
        self.desde_pagina = desde_pagina

        # 2) Repartir las categorias entre los hilos.
        i = [0]
        ilock = threading.Lock()
        terminadas = []
        tlock = threading.Lock()

        def worker():
            ses = self.sesion()
            try:
                while not self.abortado:
                    with ilock:
                        k = i[0]
                        if k >= len(cats):
                            return
                        i[0] += 1
                    cid, slug = cats[k]
                    arts = self.leer_categoria(ses, cid, slug)
                    nuevos = 0
                    with self.lock:
                        for a in arts:
                            d = parsear_article(a)
                            if d and d["ean"] not in self.productos:
                                self.productos[d["ean"]] = d
                                nuevos += 1
                        self.hechos += 1
                        h = self.hechos
                    # Solo se marca como hecha si trajo algo. Si volvio vacia
                    # por un fallo, no puede quedar tachada: se reintenta.
                    if arts and not self.abortado:
                        with tlock:
                            terminadas.append(slug)
                    self._avisar(f"    [{h:>2}/{len(cats)}] {slug:<26} +{nuevos:>4} nuevos")
            finally:
                ses.cerrar()

        ts = [threading.Thread(target=worker, daemon=True) for _ in range(self.hilos)]
        for t in ts:
            t.start()
        for t in ts:
            t.join()

        # 3) Guardar el avance, SIEMPRE (tambien si se aborto). Asi el trabajo
        #    hecho no se pierde cuando el sitio corta la IP.
        self.guardar_parcial(hechas | set(terminadas))

        dur = time.time() - t0
        self._avisar(f"[*] barrido en {dur:.1f}s")
        return list(self.productos.values()), dur

    def guardar_parcial(self, hechas):
        if not self.productos:
            return
        try:
            with open(PARCIAL, "w", encoding="utf-8", newline="\n") as f:
                for p in self.productos.values():
                    f.write(json.dumps(p, ensure_ascii=False) + "\n")
            # Se escriben las DOS formas para que un `--continuar` de una
            # version anterior (que sólo lee `hechas`) siga funcionando.
            ESTADO.write_text(json.dumps(
                {"hechas": sorted(hechas),
                 "terminadas": sorted(set(self.terminadas)),
                 "progreso": self.progreso,
                 "productos": len(self.productos),
                 "actualizado": datetime.now(timezone.utc).isoformat(timespec="seconds")},
                ensure_ascii=False, indent=1), encoding="utf-8")
        except OSError:
            pass


# ---------------------------------------------------------------- verificacion

def verificar_muestra(productos, cada=20):
    """Compara 1 de cada `cada` productos contra el JSON-LD de su ficha.

    Esta es la red de seguridad del 'no pedimos todas las fichas': si el
    listado empieza a mentir, esto lo detecta antes de guardar.
    """
    print(f"\n[*] verificando 1 de cada {cada} contra la ficha...")
    # También por el túnel si está: la ficha vive en el mismo sitio.
    if hay_worker():
        ses = SesionWorker(HOST, headers={"User-Agent": "Mozilla/5.0",
                                          "Accept": "text/html"},
                           timeout=TIMEOUT, reintentos=2, esperas=(10, 30),
                           verboso=False)
    elif hay_tunel():
        ses = SesionTunel(HOST, headers={"User-Agent": "Mozilla/5.0",
                                         "Accept": "text/html"},
                          timeout=TIMEOUT, reintentos=2, esperas=(10, 30),
                          verboso=False)
    else:
        ses = Sesion(HOST, headers={"User-Agent": "Mozilla/5.0",
                                    "Accept": "text/html"},
                     timeout=TIMEOUT, reintentos=2, esperas=(10, 30), verboso=False)
    muestra = productos[::cada]
    ok = mal = sin_ficha = 0
    detalles = []

    for p in muestra:
        # El link ya viene codificado (ver url_utilizable), asi que se puede
        # pedir tal cual: http.client solo acepta ASCII en la ruta.
        ruta = p["link"].split("atomoconviene.com", 1)[1]
        html = ses.texto(ruta)
        time.sleep(0.15)
        if html is None:
            sin_ficha += 1
            continue
        # Precio autoritativo: offers.price del JSON-LD. NO el primer span.price:
        # la ficha tiene ademas precios de cuotas (12.347 para un producto de 1.990).
        pj = None
        for m in re.finditer(r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
                             html, re.S):
            if '"Product"' not in m.group(1):
                continue
            try:
                d = json.loads(m.group(1))
            except ValueError:
                continue
            off = d.get("offers")
            if isinstance(off, dict) and off.get("price") is not None:
                pj = float(off["price"])
            elif isinstance(off, list) and off and off[0].get("price") is not None:
                pj = float(off[0]["price"])
            break
        if pj is None:
            sin_ficha += 1
            continue
        if p["price"] is None:          # agotado: no hay precio que comparar
            if pj and p["stock"] <= 0:
                ok += 1
            continue
        if abs(pj - p["price"]) < 0.01:
            ok += 1
        else:
            mal += 1
            if len(detalles) < 8:
                detalles.append(f"{p['ean']}: listado {p['price']} vs ficha {pj}")
    ses.cerrar()

    print(f"    coinciden {ok} | difieren {mal} | sin dato {sin_ficha}")
    for d in detalles:
        print("      ", d)
    return ok, mal, sin_ficha


def guardia_precios(productos):
    """Si hay un JSONL anterior, compara: un cambio >5x es error de unidades."""
    if not SALIDA.exists():
        print("[*] sin JSONL anterior: no hay con que comparar")
        return True
    prev = {}
    with open(SALIDA, "r", encoding="utf-8") as f:
        for ln in f:
            try:
                d = json.loads(ln)
            except ValueError:
                continue
            if d.get("price"):
                prev[d["ean"]] = d["price"]
    cambios = graves = 0
    for p in productos:
        a = prev.get(p["ean"])
        b = p["price"]
        if not a or not b:
            continue
        cambios += 1
        r = max(a, b) / min(a, b)
        if r > 5:
            graves += 1
    if not cambios:
        print("[*] guardia: ningun producto en comun con el JSONL anterior")
        return True
    pct = 100.0 * graves / cambios
    print(f"[*] guardia: {cambios} precios comparados, {graves} cambiaron >5x ({pct:.1f}%)")
    if pct > 2:
        print("[ABORTO] mas del 2% cambio >5x: error de unidades o de parseo.")
        return False
    return True


# ---------------------------------------------------------------- main

def main():
    verificar = "--verificar" in sys.argv
    solo = "--solo-catalogo" in sys.argv
    if solo:
        verificar = False

    print("=== ATOMO ===")
    print(f"host: https://{HOST}{BASE}")
    t0 = time.time()

    b = Barrido()
    productos, dur = b.correr()

    con_precio = sum(1 for p in productos if p["price"])
    con_stock = sum(1 for p in productos if p["available"])
    print(f"\n[*] productos: {len(productos)} "
          f"(con stock {con_stock}, con precio {con_precio})")
    print(f"[*] errores HTTP: {b.errores}")

    if b.abortado:
        pend = []
        if ESTADO.exists():
            try:
                est = json.loads(ESTADO.read_text(encoding="utf-8"))
                hechas = set(est.get("hechas", []))
                pend = [s for _, s in CATEGORIAS_FIJAS if s not in hechas]
            except (ValueError, OSError):
                pass
        print(f"[!] Cortado por bloqueo. Se guardaron {len(productos)} productos "
              f"en {PARCIAL.name}.")
        if pend:
            print(f"[!] Faltan: {', '.join(pend)}")
        print("[!] Esperar ~20 min y correr:  Atomo.py --continuar")
        return 2
    if len(productos) < MIN_PRODUCTOS:
        print(f"[ABORTO] solo {len(productos)} productos (minimo {MIN_PRODUCTOS}).")
        return 3

    if not guardia_precios(productos):
        return 4

    if verificar:
        ok, mal, sin = verificar_muestra(productos)
        if mal > 0 and mal > (ok + mal) * 0.01:
            print("[ABORTO] mas del 1% de la muestra no coincide con la ficha.")
            return 5

    # Escribir: primero a .tmp y despues renombrar. Si se corta a mitad de
    # escritura, el JSONL bueno anterior queda intacto.
    ahora = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with open(SALIDA_TMP, "w", encoding="utf-8", newline="\n") as f:
        for p in productos:
            p = dict(p)
            p["fuente"] = "atomo"
            p["scraped_at"] = ahora
            f.write(json.dumps(p, ensure_ascii=False) + "\n")
    SALIDA_TMP.replace(SALIDA)
    # Barrido completo: el parcial ya no sirve.
    for f in (PARCIAL, ESTADO):
        try:
            f.unlink()
        except OSError:
            pass

    print(f"\n[OK] {len(productos)} productos -> {SALIDA.name}")
    print(f"[OK] total {time.time() - t0:.1f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
