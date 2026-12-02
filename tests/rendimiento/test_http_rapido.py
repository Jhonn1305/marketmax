"""Verificacion de utils/http_rapido.py contra los tres supers."""
import sys
import time
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(BASE / "utils"))

from http_rapido import Sesion, pedir_varios  # noqa: E402

import base64  # noqa: E402
import json  # noqa: E402

# --- COTO ---
print("=== COTO: 8 paginas de 1000 con una conexion ===")
ses = Sesion("www.coto.com.ar", headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"})
t0 = time.time()
ok = 0
for o in range(0, 8000, 1000):
    d = ses.json(f"/sitios/cdigi/browse?format=json&Nrpp=1000&No={o}")
    if d:
        ok += 1
dt = time.time() - t0
print(f"  {ok}/8 OK en {dt:.2f}s | pedidos={ses.ok} err={ses.err} "
      f"| {ses.bytes / 1e6:.1f} MB | {ses.bytes / 1e6 / dt:.2f} MB/s")
ses.cerrar()

print("=== COTO: 8 paginas en paralelo (pedir_varios) ===")
rutas = [f"/sitios/cdigi/browse?format=json&Nrpp=1000&No={o}" for o in range(0, 8000, 1000)]
t0 = time.time()
out = pedir_varios("www.coto.com.ar", {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}, rutas, hilos=8)
dt = time.time() - t0
mb = sum(len(x) for x in out if x) / 1e6
print(f"  {sum(1 for x in out if x)}/8 OK en {dt:.2f}s | {mb:.1f} MB | {mb / dt:.2f} MB/s")

# --- VEA ---
print("=== VEA: 8 paginas, keep-alive ===")
CFG = json.loads((BASE / "config.json").read_text(encoding="utf-8"))
hvea = {"User-Agent": "Mozilla/5.0",
        "Cookie": f"vtex_segment={CFG['vea_segment_cookie']}"}
rutas = [f"/api/catalog_system/pub/products/search?sc={CFG['vea_salesChannel']}"
         f"&_from={i * 50}&_to={i * 50 + 49}" for i in range(8)]
ses = Sesion("www.vea.com.ar", headers=hvea)
t0 = time.time()
ok = sum(1 for r in rutas if ses.json(r))
dt = time.time() - t0
print(f"  {ok}/8 OK en {dt:.2f}s | pedidos={ses.ok} err={ses.err} | {ses.bytes / 1e6 / dt:.2f} MB/s")
ses.cerrar()

# --- JUMBO ---
print("=== JUMBO: 8 paginas, keep-alive ===")
ses_j = json.loads((BASE / "JUMBO" / "jumbo_session.json").read_text(encoding="utf-8"))
vtex = next(c["value"] for c in ses_j["cookies"] if c["name"] == "vtex_session")
seg = base64.b64encode(json.dumps({
    "channel": "32", "regionId": "U1cjanVtYm9hcmdlbnRpbmFqNTIyMm1lbmRvemE=",
    "currencyCode": "ARS", "countryCode": "ARG"}).encode()).decode()
hj = {"User-Agent": "Mozilla/5.0", "Cookie": f"vtex_session={vtex}; vtex_segment={seg}"}
rutas = [f"/api/catalog_system/pub/products/search?sc=32&_from={i * 50}&_to={i * 50 + 49}" for i in range(8)]
ses = Sesion("www.jumbo.com.ar", headers=hj)
t0 = time.time()
ok = sum(1 for r in rutas if ses.json(r))
dt = time.time() - t0
print(f"  {ok}/8 OK en {dt:.2f}s | pedidos={ses.ok} err={ses.err} | {ses.bytes / 1e6 / dt:.2f} MB/s")
ses.cerrar()
