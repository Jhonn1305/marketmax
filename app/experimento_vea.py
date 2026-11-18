import json
from urllib.request import Request, urlopen
from urllib.parse import quote

# Buscamos el Alfajor Santafesino en VEA
URL = "https://www.vea.com.ar/api/catalog_system/pub/products/search?ft=Alfajor%20Santafesino&sc=34"
H = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}

with urlopen(Request(URL, headers=H), timeout=20) as r:
    data = json.loads(r.read())

for p in data:
    name = p.get("productName", "")
    if "Alfajor" in name and "Santafesino" in name:
        print(f"=== PRODUCTO ENCONTRADO: {name} ===")
        print(f"ID: {p.get('productId')}")
        for item in p.get("items", []):
            print(f"\n--- ITEM: {item.get('name')} ---")
            print(f"unitMultiplier (en item): {item.get('unitMultiplier')}")
            for s in item.get("sellers", []):
                if s.get("sellerId") == "1":
                    off = s.get("commertialOffer", {})
                    print(f"  Price (unitario): {off.get('Price')}")
                    print(f"  ListPrice: {off.get('ListPrice')}")
                    print(f"  PriceWithoutDiscount: {off.get('PriceWithoutDiscount')}")
                    print(f"  IsAvailable: {off.get('IsAvailable')}")
                    if off.get("Installments"):
                        inst = off["Installments"][0]
                        print(f"  Installment Value: {inst.get('Value')} x {inst.get('NumberOfInstallments')} cuotas")
        break