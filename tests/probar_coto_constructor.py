"""Prueba aislada del mapeo Constructor de Coto, sin tocar la red."""
import importlib.util
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "utils"))
spec = importlib.util.spec_from_file_location("coto_constructor", RAIZ / "COTO" / "COTO.py")
coto = importlib.util.module_from_spec(spec)
spec.loader.exec_module(coto)


def hit(**extra):
    data = {
        "id": "prod00000001", "url": "_/R-00000001-00000001-200",
        "product_main_ean": 7790000000001, "product_brand": "MARCA",
        "product_list_price": 100,
        "price": [{"store": "200", "listPrice": 100}],
        "store_availability": ["160", "200"],
        "discounts": [{"discountText": "35%Dto", "discountPrice": "$65.00"}],
        "groups": [{"path_list": [
            {"display_name": "Categorias"}, {"display_name": "Almacén"},
            {"display_name": "Panaderia"}]}],
    }
    data.update(extra)
    return {"value": "Producto de prueba", "data": data}


def main():
    p = coto.slim(hit())
    assert p["ean"] == "7790000000001"
    assert p["price"] == 65.0 and p["list_price"] == 100.0
    assert p["discount"] == "35%Dto" and p["available"] is True
    assert p["cats"] == [["Almacén", "Panaderia"]]
    assert p["record_id"] == "00000001-00000001-200"

    condicional = hit(discounts=[{"discountText": "2x1", "discountPrice": "$50.00"}])
    assert coto.slim(condicional)["price"] == 100.0

    sin_descuento = hit(discounts=[{"discountText": None, "discountPrice": "$100.00"}])
    assert coto.slim(sin_descuento)["discount"] is None

    otro_local = hit(price=[{"store": "160", "listPrice": 100}],
                     store_availability=["160"])
    assert coto.slim(otro_local)["available"] is False
    assert coto.extract_records({"response": {"results": [hit()]}})
    assert coto.extract_records({"product.eanPrincipal": "viejo"}) == []
    print("PRUEBA_COTO_CONSTRUCTOR_OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
