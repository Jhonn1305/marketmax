import sys, json
sys.path.insert(0, r"D:\Escritorio\MARKETMAX\monitor")
import monitor

# probar los 3 parsers con un EAN real de cada super
print("=== JUMBO (sc=32) ===")
from utils.http_rapido import Sesion
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0 Safari/537.36"
s = Sesion("www.jumbo.com.ar", headers={"User-Agent": UA, "Accept": "application/json"}, timeout=45, verboso=False)
t = s.texto("/api/catalog_system/pub/products/search?fq=alternateIds_Ean:7790639002416&sc=32&_from=0&_to=4")
s.cerrar()
d = json.loads(t)
if d:
    for it in d[0]["items"]:
        for sl in it["sellers"]:
            if str(sl.get("sellerId")) == "1":
                co = sl["commertialOffer"]
                print(f"  Price={co.get('Price')} List={co.get('ListPrice')} avail={co.get('IsAvailable')}")
                print(f"  DESCUENTO IMPOSIBLE: {co.get('ListPrice')}/{co.get('Price')} = {co.get('ListPrice')/co.get('Price'):.0f}x")

print("\n=== COTO por nombre ===")
s = Sesion("www.coto.com.ar", headers={"User-Agent": UA, "Accept": "application/json"}, timeout=60, verboso=False)
t = s.texto("/sitios/cdigi/browse?Ntt=arroz%20con%20leche%20tregar&format=json&Nrpp=100&No=0")
s.cerrar()
r = monitor._parsear_coto(t, "7793913013450")
print("  _parsear_coto ->", r)
