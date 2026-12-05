"""Sonda 56: por que el Pack KREA muestra $1.633 si en Jumbo vale $4.082.

De la pagina (usuario):
    Jumbo  $4.082   "Precio regular x un: $4.082"
                    "PRECIO SIN IMPUESTOS NACIONALES: $3.373,55"

De nuestra base:
    Jumbo  $1.633   60%Dto    -> descuento de -77% contra lo que se ve

1.633 contra 4.082 es 0,3999... = 40%. Y 3.373,55 / 4.082 = 0,8264 = 100/1,21.
Ese 82,6446 ya nos mordio antes: es el ListPrice de VEA y Jumbo, el precio SIN
IVA multiplicado por 100.

Esta sonda mira el JSONL de Jumbo y la API cruda del SKU 51220789040 para ver
de donde sale el 1.633 y que significa el "60%Dto".
"""
import json

SKU = "51220789040"
EAN_BUSCADO = "7800155655017"   # el del producto que mostro la pagina

print("=" * 78)
print("1) LA FILA DEL JSONL DE JUMBO")
print("=" * 78)
ruta = r"D:\Escritorio\MARKETMAX\JUMBO\jumbo_catalogo_v1.jsonl"
encontrado = None
for linea in open(ruta, encoding="utf-8"):
    d = json.loads(linea)
    if d.get("ean") == EAN_BUSCADO or str(d.get("sku")) == SKU:
        encontrado = d
        break
if encontrado:
    for k in sorted(encontrado):
        print(f"  {k:<18} = {encontrado[k]!r}")
else:
    print("  NO esta en el JSONL de Jumbo con ese EAN/SKU")

print("\n" + "=" * 78)
print("2) LA API CRUDA DE JUMBO PARA ESE SKU")
print("=" * 78)
import urllib.error
import urllib.request

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
for ruta_api in (
        f"https://www.jumbo.com.ar/api/catalog_system/pub/products/search"
        f"?fq=skuId:{SKU}&sc=32",
        f"https://www.jumbo.com.ar/api/catalog_system/pub/products/search"
        f"?fq=alternateIds_Ean:{EAN_BUSCADO}&sc=32"):
    req = urllib.request.Request(ruta_api)
    req.add_header("User-Agent", UA)
    req.add_header("Accept", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            d = json.loads(r.read().decode("utf-8", "replace"))
    except Exception as e:  # noqa: BLE001
        print(f"  {ruta_api[-45:]}: FAIL {type(e).__name__}")
        continue
    print(f"\n  {ruta_api.split('?')[1]}")
    if not d:
        print("    (vacio)")
        continue
    for p in d:
        print(f"    {p.get('productName')}  |  {p.get('brand')}")
        for it in p.get("items") or []:
            print(f"      item {it.get('itemId')} ean={it.get('ean')} "
                  f"um={it.get('unitMultiplier')} mu={it.get('measurementUnit')}")
            for s in it.get("sellers") or []:
                co = s.get("commertialOffer") or {}
                print(f"        seller {s.get('sellerId')} "
                      f"({s.get('sellerName')})")
                for k in ("Price", "ListPrice", "PriceWithoutDiscount",
                          "IsAvailable", "AvailableQuantity"):
                    print(f"          {k:<20} = {co.get(k)!r}")
                teasers = co.get("Teasers") or []
                if teasers:
                    print(f"          Teaser               = "
                          f"{[t.get('Name') for t in teasers]}")

print("\n" + "=" * 78)
print("3) LAS CUENTAS")
print("=" * 78)
web = 4082.00
sin_iva = 3373.55
nuestro = 1633.0
print(f"  Jumbo ficha           : ${web:>10,.2f}")
print(f"  Jumbo sin IVA nacional: ${sin_iva:>10,.2f}   "
      f"(ratio {web/sin_iva:.6f} = 1,21)")
print(f"  Nuestro               : ${nuestro:>10,.2f}")
print(f"  1633 / 4082           : {nuestro/web:.6f}")
print(f"  4082 * 0,40           : ${web*0.40:>10,.2f}")
print(f"  3373,55 / 1,21        : ${sin_iva/1.21:>10,.2f}")
print(f"  1633 / 0,826446       : ${nuestro/0.826446:>10,.2f}  <- si fuera /82,6446")
