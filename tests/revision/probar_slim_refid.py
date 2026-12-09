# -*- coding: utf-8 -*-
r"""Prueba unitaria de slim() con un producto de verduleria real."""
import json
import sys

sys.path.insert(0, "D:/Escritorio/MARKETMAX/VEA")
import VEA  # noqa: E402

PRODUCTO = {
    "productId": "170147",
    "productName": "Tomate Cherry Por Kg",
    "brand": "VERDULERIA PROPIA",
    "link": "https://www.vea.com.ar/tomate-cherry-por-kg-4/p",
    "categories": ["/Frutas y Verduras/Verduras/Hortalizas Livianas/",
                   "/Frutas y Verduras/Verduras/", "/Frutas y Verduras/"],
    "items": [{
        "itemId": "167687",
        "ean": "2571186000002",
        "unitMultiplier": 0.1,
        "referenceId": [{"Key": "RefId", "Value": "23210317001"}],
        "sellers": [{"sellerId": "1",
                     "commertialOffer": {"Price": 679000, "ListPrice": 679000,
                                         "IsAvailable": True, "AvailableQuantity": 10}}],
    }],
}

r = VEA.slim(PRODUCTO)
print(json.dumps(r, ensure_ascii=False, indent=2))
print()
assert r["refid"] == "23210317001", r["refid"]
assert r["ean"] == "2571186000002", r["ean"]
assert r["name"] == "Tomate Cherry Por Kg"
assert r["available"] is True
print("OK: refid y ean salen bien de slim()")

# producto sin referenceId (no debe romper)
sinRef = json.loads(json.dumps(PRODUCTO))
sinRef["items"][0]["referenceId"] = []
r2 = VEA.slim(sinRef)
print(f"sin RefId -> refid={r2['refid']!r} ean={r2['ean']!r}")
assert r2["refid"] is None and r2["ean"] == "2571186000002"
print("OK: si no hay RefId devuelve None y no rompe")

# producto sin items
r3 = VEA.slim({"productId": "1", "productName": "x", "items": []})
print(f"sin items -> refid={r3['refid']!r} ean={r3['ean']!r}")
assert r3["refid"] is None
print("OK: sin items no rompe")
