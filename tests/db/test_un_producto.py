import json
import sqlite3
from urllib.request import Request, urlopen
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
VEA_JSONL = BASE_DIR / "VEA" / "vea_catalogo_v4.jsonl"
COTO_JSONL = BASE_DIR / "COTO" / "coto_catalogo_v1.jsonl"
DB_FILE = BASE_DIR / "db" / "marketmax.db"

EAN = "7791696011113" # Alfajor Santafesino
VEA_ID = "41911"
COTO_RECORD_ID = "00633387-00633387-200" # Sacado del experimento anterior
H = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}

print("Buscando en VEA...")
vea_url = f"https://www.vea.com.ar/api/catalog_system/pub/products/search?fq=productId:{VEA_ID}&sc=34"
req = Request(vea_url, headers=H)
with urlopen(req) as r:
    vea_data = json.loads(r.read())

vea_price = None
avail = False
if vea_data:
    for item in vea_data[0].get("items", []):
        for s in item.get("sellers", []):
            if s.get("sellerId") == "1":
                off = s.get("commertialOffer", {})
                if off.get("Price"): vea_price = off["Price"]
                if off.get("IsAvailable"): avail = True

print(f"Precio VEA: ${vea_price}")

# 1. Actualizar archivo VEA
lines = VEA_JSONL.read_text(encoding="utf-8").splitlines()
new_lines = []
for line in lines:
    p = json.loads(line)
    if p["id"] == VEA_ID:
        p["price"] = vea_price
        p["available"] = avail
    new_lines.append(json.dumps(p, ensure_ascii=False))
VEA_JSONL.write_text("\n".join(new_lines) + "\n", encoding="utf-8")

# 2. Actualizar archivo COTO (inyectando el record_id a mano)
lines = COTO_JSONL.read_text(encoding="utf-8").splitlines()
new_lines = []
for line in lines:
    p = json.loads(line)
    if p.get("ean") == EAN:
        p["record_id"] = COTO_RECORD_ID
        p["link"] = f"https://www.coto.com.ar/productos/_/R-{COTO_RECORD_ID}"
    new_lines.append(json.dumps(p, ensure_ascii=False))
COTO_JSONL.write_text("\n".join(new_lines) + "\n", encoding="utf-8")

# 3. Actualizar Base de Datos
con = sqlite3.connect(DB_FILE)
coto_link = f"https://www.coto.com.ar/productos/_/R-{COTO_RECORD_ID}"

con.execute("""
    UPDATE products
    SET vea_price = ?, vea_unit_price = ?, vea_available = ?, coto_link = ?
    WHERE ean = ?
""", (vea_price, vea_price, 1 if avail else 0, coto_link, EAN))

con.commit()
con.close()
print("✅ Archivos y Base de datos actualizados con el link correcto de COTO.")