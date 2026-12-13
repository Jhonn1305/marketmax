import json
import zipfile
from pathlib import Path

z = zipfile.ZipFile(r"D:\Escritorio\MARKETMAX\dist\marketmax-paquete.zip")
a = z.read("modo-local.js").decode("utf-8", "replace")
print("adaptador en el zip:", len(a), "bytes")
print("  maneja /api/history/<ean> :", "indexOf('/api/history/')" in a)
print("  maneja /api/product_links :", "api/product_links" in a)
print("  maneja precios de catalogo:", "manual_product/precios" in a)

d = json.loads(z.read("datos.json"))
print("  supers en datos.json      :", [s.get("id") for s in (d.get("supers") or [])])

src = Path(r"D:\Escritorio\MARKETMAX\app\public\modo-local.js").read_text(encoding="utf-8")
print("\norigen:", len(src), "bytes")
print("  iguales:", src == a)
