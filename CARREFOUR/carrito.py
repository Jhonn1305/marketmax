"""carrito.py - el precio y el stock REALES de Carrefour, desde el carrito.

POR QUE EXISTE (medido el 2 y 3/12/2026)
El catalogo de Carrefour no sirve para el precio de los productos con oferta:
sin la cookie de sucursal no ve NINGUN descuento. Medido sobre 20 fichas de
productos con promo: el catalogo acerto 0 de 20, el carrito 18.

    catalogo (sin cookie)   carrito (sellingPrice)   ficha de la web
    $ 9.775,00              $ 7.331,25               $ 7.331,25   (-25%)
    $ 4.639,00              $ 3.092,82               $ 3.092,67   (3x2)
    $ 2.945,00              $ 2.208,75               $ 2.208,75   (-25%)

`sellingPrice` sale con la promo ya aplicada, INCLUDO las condicionales
(2do al 70%, 3x2). Verificado en la ficha: la web muestra el 3x2 como precio,
no como letra chica.

=== LAS TRES COSAS QUE SE MIDIERON ===

1. PRECIO. Una linea de carrito trae:
       price         la lista      (Nestle: 7.700,00)
       sellingPrice  lo que cobra  (Nestle: 3.465,00)  <- este es el de la web
   y para los productos POR KILO hay que dividir por el multiplicador:

       unitMultiplier  sellingPrice   precio por kilo
           0,3            614,70          2.049,00     papa
           0,2            397,80          1.989,00     cebolla
           2,4         52.560,00         21.900,00     peceto

   O sea `precio = sellingPrice / unitMultiplier` sirve para los dos casos, sin
   un `if`. Comprobado en los 127 productos por kilo del catalogo: coincide
   con la ficha en 127 de 127. Y ninguno tiene descuento, asi que no hay caso
   raro de "por kilo Y con promo".

2. STOCK. `quantity` es el stock aunque se pida 1: medido con una matriz de
   1/2/3/5/10/20/50/100, cada producto se queda en SU numero (3, 5, 14, 16,
   20, 40, 50) y es estable 5 de 5 veces. No es un tope del carrito.
   Se pide CANTIDAD = 50 y se lee lo que entro. Si no entra, stock 0.
   OJO: 50 es tambien el maximo por linea de Carrefour, asi que 50 quiere
   decir "50 o mas", no 50 exactos.

3. TOLERANCIA. Lo que aguanta la API, medido el 3/12:
       - 300 productos distintos por carrito (tope duro, con mensaje
         `cartMaxProductCountReached`)
       - 16 carritos en paralelo -> 840 productos/s, cero bloqueos
       - 20.608 productos = 69 carritos = ~25 s
   Se usa HILOS = 12 y LOTES de 300: da ~500 productos/s con menos presion.

   El carrito NO se reutiliza: cada lote crea el suyo. Reusarlo obliga a
   borrar items uno por uno y no se gano nada en la medicion.

=== LO QUE NO SE PUDO ARREGLAR ===
   - Redondeo del 3x2: la ficha TRUNCA (12.633,96 -> 12.633,33) y el carrito da
     el numero exacto. Medido el 4/12 sobre 15 bebidas: 9 difieren entre 23 y
     84 centavos y el carrito siempre da el MAS ALTO. Se guarda el del carrito:
     ese es el "valor mas alto de centavos" que se pidio.
   - `quantity` topado en 50 no dice el stock exacto cuando hay mas de 50.
   - PRECIO DE LIQUIDACION SIN AVISO. En 3 de 20.962 productos el carrito
     devolvio un precio que la ficha no muestra, y sin `priceTags` que lo
     explique: Mantecol 3,4 kg $108.990 -> $2.490 (44x), Queso bocconcino
     $7.385 -> $174 (42x), Abrelatas $12.990 -> $1.490 (9x). Los tres con la
     ficha mostrando el precio del catalogo. Por eso se devuelve `descuento`:
     quien llama descarta el desplome si no hay priceTag. Ver UMBRAL_DESPLOME
     en Carrefour.py.
   - DOBLE DESCUENTO. La Sidra Dada 750 ml: API $10.500, ficha $6.825 (-35%),
     carrito $4.405,55 (como si el -35% se aplicara dos veces). El carrito SI
     traia priceTag, asi que el filtro de desplome no lo atrapa. Queda anotado.
"""
import http.client
import json
import threading

CANTIDAD = 50       # maximo por linea; ver punto 2 del encabezado
# TOPE REAL DEL CARRITO: 300 items por orden. Medido el 9/12:
#   lote 240 -> acepto 240 (0 perdidos)
#   lote 300 -> acepto 295 (5 perdidos: se tiran por el tope)
#   lote 400 -> acepto 300 (100 perdidos)
# Lo que se tira por el tope queda SIN STOCK en la base sin serlo: un falso
# "no hay". Con LOTE=300 se perdian ~5 por carrito x 70 carritos = ~350
# productos por corrida. 250 deja 50 de margen y no pierde ninguno.
LOTE = 250          # tope de productos distintos por carrito (bajo el corte de 300)
HILOS = 12
REINTENTOS = 3

# Redondeo del 3x2: la ficha TRUNCA el precio (12.633,96 -> 12.633,33) y el
# carrito lo da exacto. Medido el 4/12 sobre 15 bebidas: 9 discrepan entre 23
# y 84 centavos y el carrito SIEMPRE da el MAS ALTO, nunca menos. Por eso se
# guarda el del carrito tal cual: es el valor mas alto de los dos.
# (Una diferencia de mas de un peso es otra cosa: ver UMBRAL_DESPLOME.)


def _precio(linea):
    """Precio unitario real: lo que paga el cliente por una unidad (o un kilo)."""
    q = linea.get("quantity") or 0
    if not q:
        return None
    sell = linea.get("sellingPrice")
    if not sell:                      # sin oferta: `price` es lo mismo
        sell = linea.get("price")
    if not sell:
        return None
    um = linea.get("unitMultiplier") or 1
    return round(float(sell) / float(um) / 100, 2)


def _datos(linea):
    """Lo que se guarda de cada producto: precio, lista, stock y descuento."""
    precio = _precio(linea)
    if not precio or precio <= 0:
        return None
    lista = (linea.get("price") or 0) / 100
    return {
        "price": precio,
        # si el carrito declara un priceTag, el descuento esta explicado
        "descuento": bool(linea.get("priceTags")),
        "list_price": round(lista, 2) if lista > precio else None,
        "stock": int(linea.get("quantity") or 0),
        "um": linea.get("unitMultiplier") or 1,
    }


def precios(skus, user_agent, host="www.carrefour.com.ar", hilos=HILOS, log=print):
    """Pide precio y stock de una lista de SKUs. Devuelve {sku: datos}.

    Los SKUs que no aparecen en la respuesta no tienen stock y no se incluyen:
    eso ES la senal de "sin stock", no un error de red.
    """
    skus = [str(s) for s in dict.fromkeys(skus)]
    out = {}
    lotes = [skus[i:i + LOTE] for i in range(0, len(skus), LOTE)]
    if not lotes:
        return out
    i = [0]
    ilock = threading.Lock()
    fallos = [0]
    cab = {"User-Agent": user_agent, "Accept": "application/json",
           "Content-Type": "application/json"}

    def worker():
        ses = _SesionSuelta(host, cab)
        try:
            while True:
                with ilock:
                    k = i[0]
                    if k >= len(lotes):
                        return
                    i[0] += 1
                d = _un_lote(ses, lotes[k])
                if d is None:
                    with ilock:
                        fallos[0] += 1
                    continue
                with ilock:
                    out.update(d)
        finally:
            ses.cerrar()

    ts = [threading.Thread(target=worker, daemon=True)
          for _ in range(max(1, min(hilos, len(lotes))))]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    log(f"carrito: {len(out)}/{len(skus)} productos "
        f"en {len(lotes)} carritos ({fallos[0]} fallidos)")
    return out


class _SesionSuelta:
    """Conexion reutilizable por hilo (misma idea que utils/http_rapido)."""

    def __init__(self, host, headers):
        self.host = host
        self.headers = headers
        self.conn = None

    def _abrir(self):
        if self.conn is None:
            self.conn = http.client.HTTPSConnection(self.host, timeout=120)
        return self.conn

    def cerrar(self):
        try:
            if self.conn:
                self.conn.close()
        except Exception:
            pass
        self.conn = None

    def json(self, ruta, post=None):
        for _ in range(REINTENTOS):
            try:
                c = self._abrir()
                c.request("POST" if post else "GET", ruta, body=post,
                          headers=self.headers)
                r = c.getresponse()
                cuerpo = r.read()
                if r.status in (429,) or r.status >= 500:
                    self.cerrar()
                    continue
                if r.status not in (200, 206):
                    self.cerrar()
                    return None
                return json.loads(cuerpo.decode("utf-8", "replace"))
            except Exception:  # noqa: BLE001 (red, JSON roto, timeout)
                self.cerrar()
        return None


def _un_lote(ses, lote):
    """Un carrito nuevo con `lote`. Devuelve {sku: datos} o None si fallo."""
    of = ses.json("/api/checkout/pub/orderForm?sc=1")
    if not of or not of.get("orderFormId"):
        return None
    oid = of["orderFormId"]
    cuerpo = json.dumps({"orderItems": [
        {"id": s, "quantity": CANTIDAD, "seller": "1"} for s in lote]})
    d = ses.json(f"/api/checkout/pub/orderForm/{oid}/items?sc=1", post=cuerpo)
    if not d:
        return None
    out = {}
    for linea in d.get("items") or []:
        datos = _datos(linea)
        if datos:
            out[str(linea.get("id"))] = datos
    return out
