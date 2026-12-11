"""Prueba de punta a punta de "Gestionar" (paso 8) contra el servidor REAL.

Crea un usuario de prueba, un local propio, y verifica:
  - matchear un producto del catalogo como "un precio mas"
  - crear un producto nuevo
  - el precio: que se rechace lo que no es numero
  - los 3 switches
  - que el local aparezca como columna
  - que borrar el local se lleve sus precios
"""
import json
import sys
import urllib.error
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


import time

USUARIO = "pruebagestionar" + str(int(time.time()))[-6:]
print(f"=== usuario de prueba: {USUARIO} ===")
st, d = api("/api/register", "POST", {"username": USUARIO, "password": "claveprueba123"})
if st != 200:
    print(f"  no pude crear el usuario: {st} {d}")
    sys.exit(1)
TOK = d.get("token") or d.get("access_code")
if not TOK:
    st, d = api("/api/login", "POST", {"username": USUARIO, "password": "claveprueba123"})
    TOK = d.get("token")
print(f"  token: {'si' if TOK else 'NO'}")

print("\n=== 1. crear un local propio ===")
st, local = api("/api/location", "POST", {"nombre": "Dietetica de Prueba"}, TOK)
check("creado", st, 200)
LOCAL = local.get("id", "")
check("id prefijado con loc_", str(LOCAL).startswith("loc_"), True)
st, repetido = api("/api/location", "POST", {"nombre": "dietetica de prueba"}, TOK)
check("no deja dos con el mismo nombre", st, 409)

print("\n=== 2. un producto del CATALOGO como un precio mas ===")
st, r = api("/api/products?q=fideos&limit=1")
cat = (r.get("rows") or [])
if not cat:
    print("  no encontre un producto del catalogo")
    sys.exit(1)
EAN = cat[0]["ean"]
NOMBRE = cat[0]["name"]
print(f"  producto: {NOMBRE[:50]}")
st, d = api("/api/manual_product", "POST",
            {"producto_ean": EAN, "supermarket": LOCAL, "price": "1234,50"}, TOK)
check("cargado", st, 200)
check("guarda con el EAN del catalogo", d.get("ean"), EAN)
st, lista = api("/api/manual_product", tok=TOK)
fila = next((p for p in lista["productos"] if p["ean"] == EAN), None)
check("aparece en la lista", fila is not None, True)
check("marcado como del catalogo", fila and fila["del_catalogo"], True)
check("precio con coma entendido", fila and fila["price"], 1234.5)
check("nombre del local", fila and fila["supermarket_nombre"], "Dietetica de Prueba")

print("\n=== 3. no se carga dos veces el mismo producto en el mismo local ===")
st, d = api("/api/manual_product", "POST",
            {"producto_ean": EAN, "supermarket": LOCAL, "price": "100"}, TOK)
check("rechaza el duplicado", st, 409)

print("\n=== 4. el precio: solo numeros ===")
for malo in ["abc", "1500abc", "-50", "0", "", "1.2.3", "Infinity"]:
    st, d = api("/api/manual_product", "POST",
                {"name": "Prueba precio", "supermarket": "vea", "price": malo}, TOK)
    check(f"rechaza {malo!r}", st, 400)
st, d = api("/api/manual_product", "POST",
            {"name": "Prueba precio ok", "supermarket": "vea", "price": "1500.75"}, TOK)
check("acepta 1500.75", st, 200)
st, d = api("/api/manual_product", "POST",
            {"name": "Prueba precio coma", "supermarket": "coto", "price": "999,99"}, TOK)
check("acepta 999,99 (coma)", st, 200)

print("\n=== 5. un producto NUEVO sin catalogo ===")
st, d = api("/api/manual_product", "POST",
            {"name": "Producto Inventado Prueba", "brand": "Marca X",
             "supermarket": "vea", "price": "450"}, TOK)
check("creado", st, 200)
check("ean sintetico", str(d.get("ean", "")).startswith("manual_"), True)

print("\n=== 6. los precios del catalogo para elegir ===")
st, p = api("/api/manual_product/precios/" + EAN, tok=TOK)
check("devuelve precios", st, 200)
check("son varios supers", len(p.get("precios", [])) >= 1, True)
print("    ", [f"{x['nombre']} ${x['price']:.0f}" for x in p.get("precios", [])[:4]])

print("\n=== 7. el local aparece como columna ===")
st, ss = api("/api/stores", tok=TOK)
ids = [s["id"] for s in ss]
check("el local esta en la lista del dueno", LOCAL in ids, True)
check("marcado es_local", next((s["es_local"] for s in ss if s["id"] == LOCAL), None), True)
st, anon = api("/api/stores")
check("sin sesion NO aparece", LOCAL in [s["id"] for s in anon], False)

print("\n=== 8. los 3 switches ===")
st, c = api("/api/manual_config", tok=TOK)
check("arrancan prendidos", (c.get("en_rankings"), c.get("en_comparaciones"),
                             c.get("ocultos")), (True, True, False))
st, c = api("/api/manual_config", "PUT", {"ocultos": True}, TOK)
check("se puede ocultar", c.get("ocultos"), True)
st, prods = api("/api/products?limit=200", tok=TOK)
visible_con = any(r["ean"] == EAN for r in prods.get("rows", []))
st, anon2 = api("/api/products?limit=200")
visible_sin = any(r["ean"] == EAN for r in anon2.get("rows", []))
print(f"    con ocultos=True el producto del catalogo sigue en el listado: {visible_con}")
print(f"    (sin sesion se ve igual, es otro usuario: {visible_sin})")
st, c = api("/api/manual_config", "PUT", {"ocultos": False}, TOK)
check("se puede volver a mostrar", c.get("ocultos"), False)

print("\n=== 9. borrar el local se lleva sus precios ===")
st, d = api("/api/location/" + LOCAL, "DELETE", tok=TOK)
check("borrado", st, 200)
st, ss = api("/api/stores", tok=TOK)
check("ya no aparece", LOCAL in [s["id"] for s in ss], False)
st, lista = api("/api/manual_product", tok=TOK)
check("su precio tampoco", next((p for p in lista["productos"] if p["ean"] == EAN), None), None)

print("\n=== limpieza ===")
st, d = api("/api/manual_product", "DELETE", tok=TOK)
print(f"  productos manuales borrados: {d.get('borrados')}")

print(f"\nRESULTADO: {'TODO BIEN' if not fallas else str(fallas) + ' FALLAS'}")
sys.exit(1 if fallas else 0)
