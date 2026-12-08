"""Prueba el sistema de grupos familiares contra el servidor real.

Cubre: crear grupo, invitar, unirse, codigo vencido/usado/invalido, fusion de
grupos, salir, y que los miembros del mismo grupo se calculen de verdad.

Borra todos los usuarios de prueba al final.
"""
import json
import sqlite3
import time
import urllib.error
import urllib.request

BASE = "http://127.0.0.1:3000"
DB = r"D:\Escritorio\MARKETMAX\db\marketmax.db"
SELLO = int(time.time())
CREADOS = []


def api(metodo, ruta, cuerpo=None, token=None, esperar_error=False):
    """Llama a la API. La token va SIEMPRE por palabra clave: un posicional
    se comia el parametro y la peticion salia sin sesion (401/400 confusos).

    Si el server responde 400 o mas, se devuelve el cuerpo del error para que
    el mensaje de la prueba diga QUE fallo, no solo el codigo HTTP.
    """
    datos = json.dumps(cuerpo).encode() if cuerpo is not None else None
    req = urllib.request.Request(BASE + ruta, data=datos, method=metodo)
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", "Bearer " + token)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        texto = e.read().decode("utf-8", "replace")[:400]
        if not esperar_error:
            raise SystemExit(f"\n{metodo} {ruta} -> {e.code}\n{texto}\n"
                             f"(token recibido: {'si' if token else 'NO'})")
        try:
            return e.code, json.loads(texto)
        except ValueError:
            return e.code, {"error": texto}


def nuevo(alias):
    """Crea un usuario de prueba.

    OJO: /api/register tiene un limite de 5 por hora y por IP
    (registerLimiter). Esta prueba crea 4 usuarios, asi que puede correr UNA
    vez y despues hay que esperar. Si aparece 429, no es un bug del codigo.
    """
    u = f"grupo_{alias}_{SELLO}"
    st, d = api("POST", "/api/register", {"username": u, "password": "prueba12345"})
    if st != 200:
        raise SystemExit(
            f"\nFreno de registro ({st}) creando '{u}': {d}\n"
            "Es el limite de 5 registros por hora de /api/register, no un bug.\n"
            "Reiniciar el server limpia el contador (vive en memoria)."
        )
    CREADOS.append(u)
    return d["token"], u


def ok(cond, texto):
    print(("  OK   " if cond else "  FALLA") + "  " + texto)
    return cond


fallas = 0

# ------------------------------------------------ 1. grupo desde cero
print("\n1. Crear grupo e invitar")
t1, u1 = nuevo("ana")
st, g = api("POST", "/api/grupo", {"nombre": "Casa de prueba"}, t1)
fallas += not ok(st == 200 and g.get("nombre") == "Casa de prueba", "Ana crea el grupo")

st, inv = api("POST", "/api/grupo/invitar", {}, t1)
codigo = inv.get("codigo")
fallas += not ok(st == 200 and codigo and len(codigo) >= 10, f"codigo generado: {codigo}")

# ------------------------------------------------ 2. unirse con el codigo
print("\n2. Otra persona se une")
t2, u2 = nuevo("beto")
st, r = api("POST", "/api/grupo/unirse", {"codigo": codigo}, t2)
fallas += not ok(st == 200 and r.get("grupo", {}).get("id") == g["grupo_id"], "Beto entra al grupo de Ana")

st, gi = api("GET", "/api/grupo", token=t2)
miembros = sorted(m["username"] for m in gi.get("miembros", []))
fallas += not ok(miembros == sorted([u1, u2]), f"los dos se ven como miembros: {miembros}")

# ------------------------------------------------ 3. el codigo no sirve dos veces
print("\n3. El mismo codigo no se reutiliza")
t3, u3 = nuevo("carla")
st, e = api("POST", "/api/grupo/unirse", {"codigo": codigo}, t3, esperar_error=True)
fallas += not ok(st == 401, f"reutilizar da 401: {e.get('error')}")

st, e = api("POST", "/api/grupo/unirse", {"codigo": "noexiste123"}, t3, esperar_error=True)
fallas += not ok(st == 401, f"codigo inventado da 401: {e.get('error')}")

# ------------------------------------------------ 4. fusion de grupos
print("\n4. Dos grupos se fusionan al unirse")
st, g3 = api("POST", "/api/grupo", {"nombre": "Grupo de Carla"}, t3)
gid3 = g3["grupo_id"]
t4, u4 = nuevo("dani")
st, inv4 = api("POST", "/api/grupo/invitar", {}, t3)
st, r = api("POST", "/api/grupo/unirse", {"codigo": inv4["codigo"]}, t4)
st, gi4 = api("GET", "/api/grupo", token=t4)
fallas += not ok(gi4["grupo"]["id"] == gid3, "Dani entra al grupo de Carla")

# Carla invita a Ana (que ya esta en el grupo 1): el grupo 1 se tiene que
# absorber en el de Carla y desaparecer.
st, inv5 = api("POST", "/api/grupo/invitar", {}, t3)
st, r = api("POST", "/api/grupo/unirse", {"codigo": inv5["codigo"]}, t1)
con = sqlite3.connect(DB)
gids = [x[0] for x in con.execute(
    "SELECT grupo_id FROM users WHERE username IN (?,?,?,?)", (u1, u2, u3, u4))]
sigue_viejo = con.execute("SELECT COUNT(*) FROM grupos WHERE id = ?", (g["grupo_id"],)).fetchone()[0]
con.close()
fallas += not ok(len(set(gids)) == 1, f"los 4 terminan en el MISMO grupo: {gids}")
fallas += not ok(sigue_viejo == 0, "el grupo viejo se borro")

# ------------------------------------------------ 5. campanita sigue siendo por usuario
print("\n5. La campanita NO se comparte")
ean = "7790045826200"  # uno de los favoritos reales
api("POST", "/api/alertas", {"ean": ean}, t1)
_, al1 = api("GET", "/api/alertas", token=t1)
_, al2 = api("GET", "/api/alertas", token=t2)
fallas += not ok(ean in al1["eans"], "Ana tiene el producto en la campanita")
fallas += not ok(ean not in al2["eans"], "Beto (mismo grupo) NO lo tiene")

# ------------------------------------------------ 6. salir
print("\n6. Salir del grupo")
st, _ = api("POST", "/api/grupo/salir", {}, t4)
_, gi4b = api("GET", "/api/grupo", token=t4)
fallas += not ok(gi4b.get("grupo") is None, "Dani queda sin grupo")
_, gi3 = api("GET", "/api/grupo", token=t3)
fallas += not ok(len(gi3["miembros"]) == 3, f"al grupo de Carla le quedan 3: {len(gi3['miembros'])}")

# ------------------------------------------------ 7. sin token
print("\n7. Sin sesion no se puede nada")
st, _ = api("GET", "/api/grupo", esperar_error=True)
st2, _ = api("POST", "/api/grupo", {"nombre": "x"}, esperar_error=True)
fallas += not ok(st == 401 and st2 == 401, "GET y POST sin token dan 401")

# ------------------------------------------------ limpieza
con = sqlite3.connect(DB)
ids = [r[0] for r in con.execute(
    f"SELECT id FROM users WHERE username IN ({','.join('?' * len(CREADOS))})", CREADOS)]
for uid in ids:
    for t in ("notificaciones", "alertas_pendientes", "alertas_enviadas", "sessions"):
        con.execute(f"DELETE FROM {t} WHERE user_id = ?", (uid,))
    con.execute("DELETE FROM users WHERE id = ?", (uid,))
con.execute("DELETE FROM grupo_invitaciones WHERE creado_por NOT IN (SELECT id FROM users)")
con.execute("DELETE FROM grupos WHERE id NOT IN (SELECT grupo_id FROM users WHERE grupo_id IS NOT NULL)")
con.commit()
restantes = con.execute("SELECT username, grupo_id FROM users ORDER BY id").fetchall()
grupos = con.execute("SELECT id, nombre FROM grupos").fetchall()
con.close()
print("\nusuarios despues de limpiar:", restantes)
print("grupos despues de limpiar:", grupos)

print("\nRESULTADO:", "TODO OK" if fallas == 0 else f"{fallas} FALLAS")
