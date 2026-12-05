"""Sonda 59: el Gorro URB de VEA - mismo problema que el Pack KREA de Jumbo?

Sintoma (usuario):
    nuestra pagina : VEA $2.998   "-75%Dto"   y la fila muestra -80%
    ficha de VEA   : $11.990  "Precio regular x un: $11.990"
                     "PRECIO SIN IMPUESTOS NACIONALES: $9.909,09"

Dato clave del usuario: el precio estaba BIEN el 12/11 y se rompio el 18/11.

En Jumbo la causa fue `price_final` heredado de una promo vencida. Aca hay que
mirar si VEA hace lo mismo.

Se revisa:
  1) la fila del JSONL de VEA
  2) la API cruda de VEA para ese SKU/EAN
  3) el historial de precios en la base (que paso el 18/11)
  4) la cuenta: 11.990 * 0,75 = 8.992,50; 2.998 / 11.990 = 0,25
"""
import json
import sqlite3
import urllib.error
import urllib.parse
import urllib.request

SKU = "52860301007"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")

print("=" * 78)
print("1) LA FILA DEL JSONL DE VEA")
print("=" * 78)
ruta = r"D:\Escritorio\MARKETMAX\VEA\vea_catalogo_v4.jsonl"
hallado = []
for linea in open(ruta, encoding="utf-8"):
    d = json.loads(linea)
    if str(d.get("sku")) == SKU or "gorro de beba con pompon" in (d.get("name") or "").lower():
        hallado.append(d)
for d in hallado:
    for k in sorted(d):
        print(f"  {k:<18} = {d[k]!r}")
if not hallado:
    print("  no esta en el JSONL de VEA")

print("\n" + "=" * 78)
print("2) LA API CRUDA DE VEA")
print("=" * 78)
CF = r"D:\Escritorio\MARKETMAX\config.json"
try:
    cfg = json.loads(open(CF, encoding="utf-8").read())
    sc = cfg.get("vea_salesChannel", "34")
    seg = cfg.get("vea_segment_cookie", "")
except Exception:  # noqa: BLE001
    cfg, sc, seg = {}, "34", ""
h = {"User-Agent": UA, "Accept": "application/json"}
if seg:
    h["Cookie"] = f"vtex_segment={seg}"

for etiqueta, fq in (("skuId", f"skuId:{SKU}"),
                     ("EAN", None)):
    if not fq:
        continue
    url = f"https://www.vea.com.ar/api/catalog_system/pub/products/search?fq={fq}&sc={sc}"
    req = urllib.request.Request(url, headers=h)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            d = json.loads(r.read().decode("utf-8", "replace"))
    except Exception as e:  # noqa: BLE001
        print(f"  {etiqueta}: FAIL {type(e).__name__}")
        continue
    if not d:
        print(f"  {etiqueta}: vacio")
        continue
    for p in d:
        print(f"  {p.get('productName')}  |  {p.get('brand')}")
        for it in p.get("items") or []:
            print(f"    item {it.get('itemId')} ean={it.get('ean')} "
                  f"um={it.get('unitMultiplier')}")
            for s in it.get("sellers") or []:
                co = s.get("commertialOffer") or {}
                print(f"      seller {s.get('sellerId')}")
                for k in ("Price", "ListPrice", "PriceWithoutDiscount",
                          "IsAvailable"):
                    print(f"        {k:<22} = {co.get(k)!r}")
                t = co.get("Teasers") or []
                if t:
                    print(f"        Teasers                = "
                          f"{[x.get('Name') for x in t]}")

print("\n" + "=" * 78)
print("3) HISTORIAL EN LA BASE: que paso el 12 y el 18 de noviembre")
print("=" * 78)
con = sqlite3.connect(r"D:\Escritorio\MARKETMAX\db\marketmax.db")
eans = [d.get("ean") for d in hallado if d.get("ean")]
if not eans:
    eans = [r[0] for r in con.execute(
        "select ean from products where name like '%Gorro de Beba con Pompon%'")]
print(f"  EAN: {eans}")
for ean in eans:
    for r in con.execute(
            "select date, store_id, price, available, list from price_history "
            "where ean = ? and store_id = 'vea' order by date", (ean,)):
        marca = ""
        if r[0] in ("2026-11-12", "2026-11-18"):
            marca = "   <<<"
        print(f"  {r[0]}  price={r[2]}  avail={r[3]}  list={r[4]}{marca}")
    print()
    for r in con.execute(
            "select store_id, price, discount, available from store_prices "
            "where ean = ?", (ean,)):
        print(f"  AHORA {r[0]}: price={r[1]} discount={r[2]} avail={r[3]}")

print("\n" + "=" * 78)
print("4) LAS CUENTAS")
print("=" * 78)
fic = 11990.0
nues = 2998.0
print(f"  ficha VEA        : ${fic:>10,.2f}")
print(f"  nuestro          : ${nues:>10,.2f}")
print(f"  nuestra / ficha  : {nues/fic:.4f}   (0,25 = 75% off)")
print(f"  ficha * 0,75     : ${fic*0.75:>10,.2f}")
print(f"  sin IVA 9.909,09 * 1,21 = ${9909.09*1.21:>10,.2f}")
