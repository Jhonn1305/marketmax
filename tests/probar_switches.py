"""Los 3 switches tienen que CAMBIAR algo, y no borrar nada.

La prueba anterior medía mal: miraba si el producto seguía listado, pero un
producto del catálogo sigue apareciendo por los precios de los otros supers
aunque el manual esté oculto. Lo que hay que mirar es si el precio MANUAL
cuenta para la comparación.
"""
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

BASE = "http://127.0.0.1:3000"
fallas = 0


def check(nombre, obtenido, esperado):
    global fallas
    ok = obtenido == esperado
    if not ok:
        fallas += 1
    print(f"  {'OK  ' if ok else 'FALLA'}  {nombre}" +
          ("" if ok else f"\n         esperado {esperado!r}, obtenido {obtenido!r}"))


def api(ruta, metodo="GET", cuerpo=None, tok=None):
    datos = json.dumps(cuerpo).encode() if cuerpo is not None else None
    req = urllib.request.Request(BASE + ruta, data=datos, method=metodo)
    if datos:
        req.add_header("Content-Type", "application/json")
    if tok:
        req.add_header("Authorization", "Bearer " + tok)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


def con_switch(**kw):
    api("/api/manual_config", "PUT", kw, TOK)


U = "sw" + str(int(time.time()))[-6:]
st, d = api("/api/register", "POST", {"username": U, "password": "claveprueba123"})
TOK = d.get("token")
if not TOK:
    st, d = api("/api/login", "POST", {"username": U, "password": "claveprueba123"})
    TOK = d.get("token")
print(f"=== usuario {U} ===")

# Un producto del catalogo y le ponemos un precio manual ABSURDO en vea: si el
# manual cuenta, vea queda como el mas caro y cambia la diferencia.
st, r = api("/api/products?q=leche&limit=1")
P = r["rows"][0]
EAN = P["ean"]
print(f"producto: {P['name'][:50]}")
st, antes = api("/api/product_links/" + EAN)
print(f"precios del catalogo: " +
      ", ".join(f"{k}=${v['price']:.0f}" for k, v in antes.items() if v.get("price")))

# Se borra cualquier resto de una corrida anterior antes de empezar.
st, prev = api("/api/manual_product", tok=TOK)
for p in prev.get("productos", []):
    api("/api/manual_product/" + urllib.parse.quote(p["ean"]), "DELETE", tok=TOK)

print("\n=== 0. un producto del catalogo NO puede llevar precio en un super de los 5 ===")
st, d = api("/api/manual_product", "POST",
            {"producto_ean": EAN, "supermarket": "vea", "price": "999999"}, TOK)
check("lo rechaza (el precio del super lo trae el scraper)", st, 400)
# Y con un local propio SI se puede: es el caso que se probo en probar_gestionar.
st, d = api("/api/product_links/" + EAN)
print(f"  (ese producto ya trae precio de: {', '.join(k for k, v in d.items() if v.get('price'))})")

print("\n=== 1. switch 'en_comparaciones' (producto inventado en un super) ===")
# Nombre fijo, sin numeros: el buscador de la pagina busca por PALABRAS, y
# "Switch Prueba 1234" no coincide igual que "switch prueba".
NUEVO = "Zzz Inventado Switch Prueba"
BUSCA = urllib.parse.quote("Zzz Inventado")
# Si quedo de una corrida anterior, se borra primero.
st, prev = api("/api/manual_product", tok=TOK)
for p in prev.get("productos", []):
    if p["name"] == NUEVO:
        api("/api/manual_product/" + urllib.parse.quote(p["ean"]), "DELETE", tok=TOK)
st, d = api("/api/manual_product", "POST",
            {"name": NUEVO, "supermarket": "vea", "price": "999999"}, TOK)
EAN_N = d.get("ean")
check("producto inventado cargado en vea", st, 200)

con_switch(en_rankings=True, en_comparaciones=True, ocultos=False)
time.sleep(6)   # el indice de busqueda se cachea unos segundos
st, conm = api("/api/products?q=" + BUSCA + "&limit=50", tok=TOK)
fila_con = next((x for x in conm["rows"] if x["ean"] == EAN_N), None)
prec_con = ((fila_con or {}).get("prices", {}).get("vea") or {}).get("price")
print(f"  con el switch prendido, vea = {prec_con}")
check("el precio manual se usa al comparar", prec_con, 999999)

con_switch(en_comparaciones=False)
st, ap = api("/api/products?q=" + BUSCA + "&limit=50", tok=TOK)
fila_off = next((x for x in ap["rows"] if x["ean"] == EAN_N), None)
prec_off = ((fila_off or {}).get("prices", {}).get("vea") or {}).get("price")
print(f"  con el switch apagado, vea = {prec_off}")
check("apagado, el precio manual NO se usa", prec_off != 999999, True)

print("\n=== 2. no se borro nada al apagar ===")
st, lista = api("/api/manual_product", tok=TOK)
check("el manual sigue guardado", any(p["ean"] == EAN_N for p in lista["productos"]), True)

print("\n=== 3. switch 'ocultos' ===")
con_switch(en_comparaciones=True, ocultos=True)
st, oc = api("/api/products?q=" + BUSCA + "&limit=50", tok=TOK)
check("oculto, el producto inventado NO aparece",
      next((x for x in oc["rows"] if x["ean"] == EAN_N), None), None)
con_switch(ocultos=False)
st, vi = api("/api/products?q=" + BUSCA + "&limit=50", tok=TOK)
check("al mostrarlo, vuelve",
      next((x for x in vi["rows"] if x["ean"] == EAN_N), None) is not None, True)

print("\n=== 4. switch 'en_rankings' (conteo del semaforo) ===")
con_switch(en_rankings=True)
st, h_on = api("/api/health", tok=TOK)
con_switch(en_rankings=False)
st, h_off = api("/api/health", tok=TOK)
check("el conteo de vea baja al apagarlo", h_off["vea"]["total"] < h_on["vea"]["total"], True)
print(f"    vea: {h_on['vea']['total']} -> {h_off['vea']['total']}")
con_switch(en_rankings=True)

print("\n=== 5. limpieza ===")
st, lista = api("/api/manual_product", tok=TOK)
for p in lista["productos"]:
    api("/api/manual_product/" + urllib.parse.quote(p["ean"]), "DELETE", tok=TOK)
print(f"  limpiados {len(lista['productos'])}")

print(f"\nRESULTADO: {'TODO BIEN' if not fallas else str(fallas) + ' FALLAS'}")
sys.exit(1 if fallas else 0)
