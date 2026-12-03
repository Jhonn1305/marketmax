import sys, json, sqlite3, urllib.parse
sys.path.insert(0, r"D:\Escritorio\MARKETMAX")
sys.path.insert(0, r"D:\Escritorio\MARKETMAX\monitor")
import monitor
from utils.http_rapido import Sesion
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0 Safari/537.36"
con = sqlite3.connect(r"D:\Escritorio\MARKETMAX\db\marketmax.db")
print("=== COTO: nuestra base vs monitor corregido ===")
for ean in ("7798367896376", "8437006958004", "7806810021579", "7754111022330"):
    n = con.execute("SELECT name FROM products WHERE ean=?", (ean,)).fetchone()[0]
    bd = con.execute("SELECT price, discount FROM store_prices WHERE ean=? AND store_id='coto'", (ean,)).fetchone()
    s = Sesion("www.coto.com.ar", headers={"User-Agent": UA, "Accept": "application/json"}, timeout=60, verboso=False)
    t = s.texto("/sitios/cdigi/browse?Ntt=" + urllib.parse.quote(n[:60]) + "&format=json&Nrpp=100&No=0")
    s.cerrar()
    r = monitor._parsear_coto(t, ean) if t else None
    match = r and bd and abs(r["price"] - bd[0]) < 0.02
    print(f"  {ean} base={bd[0]:>10.2f} dto={str(bd[1]):>8} | monitor={r['price'] if r else None:>10} {'OK' if match else '<-- DIFIERE'}")
con.close()
