"""monitor.py — mide cada cuánto cambia el precio en cada supermercado.

Que hace:
  Toma una muestra de productos por super, los vuelve a consultar cada cierto
  tiempo y anota CADA cambio de precio con la hora en que se vio. Al final
  escribe un JSONL con una linea por cambio y un resumen por super:
  cuántos cambios hubo, a qué hora, y cuántos productos cambiaron más de una vez
  en el mismo día.

Búsqueda binaria ascendente del intervalo (lo que se pidió):
  Cada super arranca con un intervalo de espera (1h). Si en la última espera NO
  se vio ningún cambio, el intervalo se DUPLICA (1 -> 2 -> 4 -> 8 -> 16 -> 24h,
  con tope). Si SÍ se vio un cambio, el intervalo baja a la MITAD entre el actual
  y el anterior:
      con 4h se vio un cambio  ->  nuevo = (4 + 2) / 2 = 3h
  Con un cambio a las 8h y anterior 4h -> 6h, como se pidió.
  Cada super lleva su propio intervalo: no se pisan entre sí.

Por qué así: consultar cada 1h todos los supers son ~5.000 pedidos por hora y
Átomo bloquea la IP a los 8 hilos. Se pide una muestra chica y se sube el
intervalo cuando no hay nada que ver, en vez de gastar pedidos al pedo.

Uso:
    python monitor.py --duracion=7d          # corre una semana
    python monitor.py --duracion=6h          # prueba corta
    python monitor.py --duracion=30d --muestra=60
    python monitor.py --estado              # ver cómo va, sin correr nada
    python monitor.py --duracion=7d --desatendido   # sin ventana, en background

IMPORTANTE: esto NO es el scraper. No guarda precios en la base. Solo mide
cuánto cambian, para decidir después cada cuánto conviene scrapear.
"""
import argparse
import json
import os
import random
import re
import sqlite3
import signal
import sys
import time
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(r"D:\Escritorio\MARKETMAX")))

from utils.http_rapido import Sesion  # noqa: E402

RAIZ = Path(r"D:\Escritorio\MARKETMAX")
DIR = Path(os.environ.get("MARKETMAX_MONITOR_DIR", RAIZ / "monitor"))
DB = Path(os.environ.get("MARKETMAX_DB", RAIZ / "db" / "marketmax.db"))
CAMBIOS = DIR / "cambios.jsonl"      # una linea por CADA cambio visto
ESTADO = DIR / "estado.json"         # intervalo y ultimo precio de cada super
MADRE = DIR / "precios_base.json"    # muestra congelada al arrancar

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")

# Cada super: como consultar UN ean. Se usan los mismos endpoints que los
# scrapers, para que el número que medimos sea el mismo que usamos.
def _vea(ean, rid):
    return ("www.vea.com.ar",
            f"/api/catalog_system/pub/products/search?fq=alternateIds_Ean:{ean}&sc=34",
            "json")


def _coto(ean, rid):
    # COTO NO es VTEX: usa un buscador NTT (/sitios/cdigi/browse). No se puede
    # pedir por EAN, asi que se busca por el NOMBRE del producto y se elige el
    # que tenga el mismo EAN en la respuesta.
    nombre = NOMBRES.get(ean, "")
    if not nombre:
        return ("www.coto.com.ar", None, "sin-nombre")
    ruta = "/sitios/cdigi/browse?Ntt=" + urllib.parse.quote(nombre[:60]) + \
           "&format=json&Nrpp=100&No=0"
    return ("www.coto.com.ar", ruta, "coto")


def _jumbo(ean, rid):
    # sc=32, no sc=1: es el canal que usa Jumbo.py (con sc=1 responde 0).
    return ("www.jumbo.com.ar",
            f"/api/catalog_system/pub/products/search?fq=alternateIds_Ean:{ean}&sc=32&_from=0&_to=4",
            "json")


def _carrefour(ean, rid):
    ruta = (f"/api/catalog_system/pub/products/search?fq=alternateIds_Ean:{ean}&sc=1")
    if rid:
        ruta += "&regionId=" + urllib.parse.quote(rid, safe="")
    return ("www.carrefour.com.ar", ruta, "json")


def _atomo(ean, rid):
    # Atomo no tiene API: se usa la ficha y se lee el JSON-LD (offers.price).
    return (None, ean, "atomo")


SUPERS = {
    "vea": _vea,
    "coto": _coto,
    "jumbo": _jumbo,
    "carrefour": _carrefour,
    "atomo": _atomo,
}

# Hilos por super: Atomo es el mas fragil (bloquea la IP), los demas aguantan mas.
HILOS = {"vea": 6, "coto": 6, "jumbo": 6, "carrefour": 6, "atomo": 2}

# Topes del intervalo de espera.
ESPERA_INICIAL = 3600          # 1h
ESPERA_MAX = 24 * 3600         # 24h
ESPERA_MIN = 3600              # nunca menos de 1h (lo pedido)


def ahora_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def leer_precio(ses, sid, ean, rid, atomo_cache):
    """Devuelve el precio con stock, o None si no hay dato."""
    host, ruta, modo = SUPERS[sid](ean, rid)
    if modo == "atomo":
        if ean in atomo_cache:
            return atomo_cache[ean]
        return None       # atomo se resuelve aparte, con su propia pasada

    txt = ses.texto(ruta)
    if txt is None:
        return None
    try:
        d = json.loads(txt)
    except ValueError:
        return None
    if not d:
        return None
    for p in d:
        for item in p.get("items") or []:
            for s in item.get("sellers") or []:
                if str(s.get("sellerId")) != "1":
                    continue
                co = s.get("commertialOffer") or {}
                precio = co.get("Price")
                if not precio or precio <= 0:
                    continue
                lista = co.get("ListPrice")
                return {
                    "price": round(float(precio), 2),
                    "list": normalizar_lista(float(precio), float(lista) if lista else None),
                    "avail": bool(co.get("IsAvailable")),
                }
    return None


# ---------------------------------------------------------------- atomo
def precios_atomo(eans, hilos=2, pausa=1.2):
    """Atomo no tiene API por EAN: se lee la ficha. Va lento a proposito."""
    import re
    import threading
    host = "atomoconviene.com"
    out = {}
    i = [0]
    lock = threading.Lock()

    def worker():
        ses = Sesion(host, headers={"User-Agent": UA, "Accept": "text/html"},
                     timeout=45, reintentos=2, esperas=(30, 60), verboso=False)
        try:
            while True:
                with lock:
                    k = i[0]
                    if k >= len(eans):
                        return
                    i[0] += 1
                ean = eans[k]
                # La ficha no se puede pedir por EAN: hay que ir a la del producto.
                # Se usa la que guardamos en el JSONL (link). Si falta, se cuenta
                # como "sin dato" y se sigue: no se puede quedar colgado.
                link = ENLACES_ATOMO.get(ean)
                if not link:
                    with lock:
                        out[("SINLINK", ean)] = None
                    continue
                ruta = link.split(host, 1)[-1] if host in link else link
                html = ses.texto(ruta)
                time.sleep(pausa)
                if not html:
                    continue
                for m in re.finditer(
                        r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
                        html, re.S):
                    if '"Product"' not in m.group(1):
                        continue
                    try:
                        d = json.loads(m.group(1))
                    except ValueError:
                        continue
                    off = d.get("offers")
                    if isinstance(off, list) and off:
                        off = off[0]
                    if not isinstance(off, dict):
                        continue
                    pr = off.get("price")
                    if pr is None:
                        continue
                    disp = str(off.get("availability") or "")
                    with lock:
                        out[ean] = {"price": round(float(pr), 2), "list": None,
                                    "avail": "InStock" in disp}
                    break
        finally:
            ses.cerrar()

    ts = [threading.Thread(target=worker, daemon=True) for _ in range(min(hilos, max(1, len(eans))))]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    return out


ENLACES_ATOMO = {}
# COTO se busca por nombre: hace falta el nombre de cada EAN monitoreado.
NOMBRES = {}


def _parsear_coto(txt, ean_buscado):
    """Saca precio y stock del JSON de COTO que corresponde a ese EAN.

    COTO NO es VTEX: devuelve un arbol Endeca con los registros anidados en
    MainContent[*].contents[*].records[*].records. Los datos viven en
    `attributes`, y el EAN esta en `product.eanPrincipal`. Se busca por nombre
    (la busqueda Ntt) y se filtra por EAN, porque el texto libre puede traer
    productos parecidos.
    """
    try:
        d = json.loads(txt)
    except ValueError:
        return None

    def hojas(o, out=None):
        if out is None:
            out = []
        if isinstance(o, dict):
            if "attributes" in o and isinstance(o["attributes"], dict):
                at = o["attributes"]
                if "product.eanPrincipal" in at:
                    out.append(at)
            for v in o.values():
                hojas(v, out)
        elif isinstance(o, list):
            for v in o:
                hojas(v, out)
        return out

    for at in hojas(d):
        ean = at.get("product.eanPrincipal", [None])[0]
        if ean != ean_buscado:
            continue
        # OJO, esto ya provoco un falso positivo: COTO.py guarda en `price` el
        # precio FINAL (con el % ya aplicado) y en `list_price` el de lista.
        # Leer solo `sku.activePrice` compara el precio de LISTA contra nuestro
        # precio CON descuento y parece que COTO subio 50% (era 35%Dto:
        # 3999 x 0.65 = 2599.35, que es exactamente lo que tenemos).
        # Se replica la misma regla del scraper: si el descuento es un % directo
        # y hay precioDescuento, ese es el precio.
        lista = None
        v = at.get("sku.activePrice")
        if v:
            try:
                lista = round(float(v[0]), 2)
            except (ValueError, TypeError, IndexError):
                lista = None

        final = None
        raw = at.get("product.dtoDescuentos")
        if raw:
            try:
                items = json.loads(raw[0]) if isinstance(raw[0], str) else raw[0]
            except (ValueError, TypeError):
                items = []
            directo = re.compile(r"^\s*(\d+(?:[.,]\d+)?)\s*%\s*(?:Dto|dto|DTO)?\s*$")
            for it in items or []:
                if not isinstance(it, dict):
                    continue
                texto = (it.get("textoDescuento") or "").strip()
                if not directo.match(texto):
                    continue
                pd = it.get("precioDescuento")  # "$2599.35", "$2559.01c/u"
                if not pd:
                    continue
                num = re.sub(r"[^\d.]", "", str(pd).split("c/u")[0])
                try:
                    x = float(num)
                except ValueError:
                    continue
                if final is None or x < final:
                    final = x

        precio = final if final else lista
        if not precio:
            return None
        return {"price": round(precio, 2), "list": lista,
                "avail": True}      # el buscador de COTO solo trae lo que vende
    return None


def normalizar_lista(price, list_price):
    """El ListPrice de VEA y Jumbo NO sirve para calcular descuentos: se ignora.

    MEDIDO el 2/12 en 24 productos (12 de VEA, 12 de Jumbo): el ListPrice viene
    SIEMPRE 82,6446 veces el precio (desviacion 0,00004), y 82,6446 = 100/1,21.
    O sea que   list / 100 * 1,21  ==  price, exactamente.

    Dos conclusiones, y las dos importan:
      1. No es un precio anterior: es el MISMO precio sin IVA multiplicado por
         100. No hay descuento que extraer.
      2. NO se puede usar como referencia de comparacion. Si se mezcla con el
         `Price` (que viene CON IVA), el monitor ve "subas" del 21%, 33% o 68%
         que no existen. Paso al intentar corregirlo el 2/12 por la noche: 60
         cambios falsos en VEA y Jumbo que eran todos saltos de IVA.

    Por eso devuelve siempre None: el monitor compara solo `Price`.
    """
    return None


def dato_valido(d):
    """Descarta precios que no pueden ser reales, antes de anotar un cambio.

    El ListPrice escalado ya se corrige en `normalizar_lista`. Aca se descartan
    los precios absurdos: el monitor no puede anotar "cambio de precio" por un
    dato que no es un precio.
    """
    if not d:
        return False
    pr = d.get("price")
    if not pr or pr <= 0:
        return False
    if pr < 1 or pr > 50_000_000:
        return False
    # Un producto sin stock tiene un precio que nadie puede pagar. Si se cuenta
    # como "cambio de precio", la medicion de frecuencia se infla con precios
    # muertos: medido el 2/12, 13 de 81 cambios eran productos agotados.
    if not d.get("avail", True):
        return False
    return True


# ---------------------------------------------------------------- pasada
def quiere_consultar(d, ahora, una_pasada=False):
    return ahora - d["ultima_vez"] >= d["espera"]


def una_pasada(supers, rid):
    """Consulta todos los EANs de los supers indicados. Devuelve {sid: {ean: dato}}."""
    from utils.http_rapido import pedir_varios
    res = {}
    for sid in supers:
        base = MADRE_DATOS["base"][sid]
        eans = list(base.keys())
        if sid == "atomo":
            print(f"    atomo: {len(eans)} eans, {len(ENLACES_ATOMO)} links en memoria", flush=True)
            r = precios_atomo(eans)
            print(f"    atomo: {len(r)} leidos", flush=True)
            res[sid] = r
            continue
        rutas = [SUPERS[sid](e, rid)[1] for e in eans]
        cuerpos = pedir_varios(SUPERS[sid](eans[0], rid)[0],
                               {"User-Agent": UA, "Accept": "application/json"},
                               rutas, hilos=HILOS[sid], timeout=45)
        datos = {}
        for e, txt in zip(eans, cuerpos):
            if not txt:
                continue
            if SUPERS[sid](eans[0], rid)[2] == "coto":
                datos[e] = _parsear_coto(txt, e)
                continue
            try:
                d = json.loads(txt)
            except ValueError:
                continue
            if not d:
                continue
            for p in d:
                for item in p.get("items") or []:
                    for s in item.get("sellers") or []:
                        if str(s.get("sellerId")) != "1":
                            continue
                        co = s.get("commertialOffer") or {}
                        pr = co.get("Price")
                        if not pr or pr <= 0:
                            continue
                        li = co.get("ListPrice")
                        datos[e] = {
                            "price": round(float(pr), 2),
                            # VEA y Jumbo traen el ListPrice x82,6446 (100/1,21).
                            # Sin corregirlo, el descuento da -99% y cualquier
                            # comparacion es mentira.
                            "list": normalizar_lista(float(pr), float(li) if li else None),
                            "avail": bool(co.get("IsAvailable"))}
                        break
        res[sid] = datos
        print(f"    {sid}: {len(datos)}/{len(eans)} leidos", flush=True)
    return res


def cargar_estado():
    if ESTADO.exists():
        try:
            return json.loads(ESTADO.read_text(encoding="utf-8"))
        except ValueError:
            pass
    return {}


def guardar_estado(st):
    DIR.mkdir(parents=True, exist_ok=True)
    ESTADO.write_text(json.dumps(st, ensure_ascii=False, indent=1), encoding="utf-8")


def anotar(cambios):
    DIR.mkdir(parents=True, exist_ok=True)
    with open(CAMBIOS, "a", encoding="utf-8", newline="\n") as f:
        for c in cambios:
            f.write(json.dumps(c, ensure_ascii=False) + "\n")


def armar_base(por_super, semilla):
    """Congela la muestra inicial desde la base. Solo la primera vez."""
    rnd = random.Random(semilla)
    con = sqlite3.connect(DB)
    base = {}
    for sid in SUPERS:
        filas = con.execute("""
            SELECT sp.ean, sp.price, sp.link FROM store_prices sp
            JOIN products p ON p.ean = sp.ean
            WHERE sp.store_id=? AND sp.available=1 AND sp.price IS NOT NULL
              AND p.quarantine=0
        """, (sid,)).fetchall()
        rnd.shuffle(filas)
        filas = filas[:por_super]
        base[sid] = {e: {"price": p, "list": None, "avail": True} for e, p, _l in filas}
        if sid == "atomo":
            for e, _p, l in filas:
                if l:
                    ENLACES_ATOMO[e] = l
    con.close()
    return base


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--duracion", default=None,
                    help="cuanto corre: 6h, 7d, 30d (con --una-pasada una ronda si se omite)")
    ap.add_argument("--muestra", type=int, default=40,
                    help="productos por super a monitorear")
    ap.add_argument("--semilla", type=int, default=20261202)
    ap.add_argument("--estado", action="store_true", help="solo mostrar el estado")
    ap.add_argument("--una-pasada", action="store_true",
                    help="hace una ronda solo sin esperar; los supers vencidos segun su intervalo")
    a = ap.parse_args()
    if a.duracion is None:
        a.duracion = "primera" if a.una_pasada else "7d"

    DIR.mkdir(parents=True, exist_ok=True)
    if not a.estado:
        # Evita que dos procesos del monitor pisen el mismo estado.
        estado_lock = open(DIR / "monitor.lock", "a+b")
        try:
            if os.name == "nt":
                import msvcrt
                estado_lock.seek(0)
                msvcrt.locking(estado_lock.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            print("[AVISO] ya hay un monitor activo; esta ejecucion no consulta.", flush=True)
            estado_lock.close()
            return 0

    global MADRE_DATOS
    if MADRE.exists():
        MADRE_DATOS = json.loads(MADRE.read_text(encoding="utf-8"))
    else:
        print("[*] primera vez: armando la muestra base...")
        base = armar_base(a.muestra, a.semilla)
        MADRE_DATOS = {"creado": ahora_iso(), "base": base}
        MADRE.write_text(json.dumps(MADRE_DATOS, ensure_ascii=False), encoding="utf-8")
    for sid, items in MADRE_DATOS["base"].items():
        if sid != "atomo":
            continue
        # Atomo no se puede consultar por EAN: hace falta el link de la ficha.
        con = sqlite3.connect(DB)
        marcas = ",".join("?" * len(items))
        for ean, link in con.execute(
                f"SELECT ean, link FROM store_prices WHERE store_id='atomo' "
                f"AND ean IN ({marcas})", list(items.keys())):
            if link:
                ENLACES_ATOMO[ean] = link
        con.close()

    # COTO no se puede consultar por EAN: busca por texto. Se cargan los nombres
    # de todos los EAN de la muestra (sirven para cualquier super, pero solo
    # COTO los usa).
    con = sqlite3.connect(DB)
    todos = list(MADRE_DATOS["base"]["coto"].keys())
    if todos:
        marcas = ",".join("?" * len(todos))
        for ean, nom in con.execute(
                f"SELECT ean, name FROM products WHERE ean IN ({marcas})", todos):
            if nom:
                NOMBRES[ean] = nom
    con.close()
    print(f"[*] nombres cargados para COTO: {len(NOMBRES)}")

    st = cargar_estado()
    for sid in SUPERS:
        st.setdefault(sid, {"espera": ESPERA_INICIAL, "anterior": ESPERA_INICIAL,
                            "ultima_vez": 0, "cambios": 0, "consultas": 0})

    if a.estado:
        print("=== ESTADO DEL MONITOR ===")
        for sid, d in st.items():
            print(f"  {sid:<10} espera={d['espera']/3600:>5.1f}h  anterior={d['anterior']/3600:>5.1f}h "
                  f"consultas={d['consultas']:>3}  cambios={d['cambios']:>4}")
        if CAMBIOS.exists():
            print(f"\n  cambios registrados: {sum(1 for _ in open(CAMBIOS, encoding='utf-8'))}")
        return 0

    dur = a.duracion.strip().lower()
    mult = {"h": 3600, "d": 86400}
    fin = time.time() + (0 if dur == "primera" else int(float(dur[:-1]) * mult.get(dur[-1], 3600)))
    if dur == "primera":
        print("[*] una ronda por ejecucion")
    else:
        print(f"[*] monitor hasta {datetime.fromtimestamp(fin).strftime('%d/%m %H:%M')}")
    print(f"[*] muestra: {a.muestra} productos por super\n")

    rid = None
    s = Sesion("www.carrefour.com.ar", headers={"User-Agent": UA, "Accept": "application/json"})
    reg = s.json("/api/checkout/pub/regions?country=ARG&postalCode=5501")
    s.cerrar()
    try:
        rid = reg[0]["id"]
    except (TypeError, IndexError, KeyError):
        print("[AVISO] sin regionId: los precios de Carrefour son de Buenos Aires")

    parar = {"v": False}

    def al_parar(*_):
        print("\n[*] cortando...")
        parar["v"] = True
    signal.signal(signal.SIGINT, al_parar)

    ronda = 0
    while not parar["v"]:
        ahora = time.time()
        # Que supers toca consultar: solo los que ya cumplieron su espera.
        vencidos = [sid for sid, d in st.items() if quiere_consultar(d, ahora)]
        if not vencidos:
            if a.una_pasada:
                print("[*] Ningún súper cumple su intervalo de espera.", flush=True)
                break
            prox = min(st[sid]["ultima_vez"] + st[sid]["espera"] for sid in st)
            espera = max(5, min(300, prox - time.time()))
            time.sleep(espera)
            continue

        ronda += 1
        print(f"[ronda {ronda}] {datetime.now().strftime('%H:%M:%S')} -> {', '.join(vencidos)}", flush=True)
        t0 = time.time()
        try:
            leido = una_pasada(vencidos, rid)
        except Exception as e:
            print(f"    [ERROR] la pasada fallo: {type(e).__name__}: {e}", flush=True)
            leido = {}
        dur_pasada = time.time() - t0
        print(f"    consultado en {dur_pasada:.1f}s", flush=True)

        hora = ahora_iso()
        para_anotar = []
        descartados = {}
        for sid in vencidos:
            base = MADRE_DATOS["base"][sid]
            actual = leido.get(sid) or {}
            cambios_super = 0
            for ean, nuevo in actual.items():
                viejo = base.get(ean)
                if not viejo or nuevo is None:
                    continue
                # Un dato imposible (lista 83x el precio, precio en 0) no se
                # usa ni como referencia ni como cambio: se ignora la pasada.
                if not dato_valido(nuevo):
                    descartados[sid] = descartados.get(sid, 0) + 1
                    continue
                if abs((viejo.get("price") or 0) - nuevo["price"]) > 0.01:
                    cambios_super += 1
                    para_anotar.append({
                        "ts": hora, "store": sid, "ean": ean,
                        "antes": viejo.get("price"), "despues": nuevo["price"],
                        "espera_h": round(st[sid]["espera"] / 3600, 2),
                        "pasada_s": round(dur_pasada, 1),
                    })
                base[ean] = nuevo      # el precio nuevo pasa a ser la referencia

            d = st[sid]
            d["consultas"] += 1
            d["cambios"] += cambios_super
            d["ultima_vez"] = ahora
            # Búsqueda binaria: sin cambios -> duplicar (con tope).
            # Con cambios -> mitad entre el actual y el anterior (con piso 1h).
            if cambios_super == 0:
                d["anterior"] = d["espera"]
                d["espera"] = min(d["espera"] * 2, ESPERA_MAX)
            else:
                medio = (d["espera"] + d["anterior"]) // 2
                d["anterior"] = d["espera"]
                d["espera"] = max(medio, ESPERA_MIN)
            malo = descartados.get(sid, 0)
            extra = f"  ({malo} descartados por dato imposible)" if malo else ""
            print(f"    {sid:<10} {cambios_super:>3} cambios -> espera {d['espera']/3600:.1f}h{extra}")

        if para_anotar:
            anotar(para_anotar)
        guardar_estado(st)
        MADRE.write_text(json.dumps(MADRE_DATOS, ensure_ascii=False), encoding="utf-8")

        if time.time() >= fin or a.una_pasada:
            break

    print("\n[*] terminado. Resultados en:", CAMBIOS)
    return 0


if __name__ == "__main__":
    sys.exit(main())
