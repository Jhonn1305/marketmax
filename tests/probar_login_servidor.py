"""Con el SERVIDOR real, el login tiene que seguir andando igual."""
import json
import urllib.error
import urllib.request
import uuid

BASE = "http://127.0.0.1:3000"
fallas = 0


def check(n, c, d=""):
    global fallas
    if c:
        print(f"  OK    {n}")
    else:
        fallas += 1
        print(f"  FALLA {n}   {d}")


def post(ruta, cuerpo, token=None):
    h = {"Content-Type": "application/json"}
    if token:
        h["Authorization"] = "Bearer " + token
    req = urllib.request.Request(BASE + ruta, data=json.dumps(cuerpo).encode(),
                                 headers=h, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


usuario = "diag" + uuid.uuid4().hex[:8]
print("usuario de prueba:", usuario)

st, d = post("/api/register", {"username": usuario, "password": "clave12345",
                               "recordar": True})
print("register:", st, list(d.keys()))
check("register devuelve 200", st == 200, str(st))
check("register trae username", bool(d.get("username")), str(d))
check("register trae token", bool(d.get("token")), str(d)[:60])

st2, d2 = post("/api/login", {"username": usuario, "password": "clave12345",
                              "recordar": True})
print("login:", st2, list(d2.keys()))
check("login devuelve 200", st2 == 200, str(st2))
check("login trae username", d2.get("username") == usuario, str(d2))
check("login trae token", bool(d2.get("token")), str(d2)[:60])

st3, d3 = post("/api/login", {"username": usuario, "password": "malapass",
                              "recordar": True})
print("login con clave mala:", st3, d3.get("error"))
check("clave mala NO entra", st3 != 200 and not d3.get("token"), str(d3))

print(f"\nRESULTADO: {'TODO BIEN' if not fallas else str(fallas) + ' FALLAS'}")
