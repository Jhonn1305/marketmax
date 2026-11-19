import json

with open("D:/Escritorio/MARKETMAX/VEA/vea_catalogo_v4.jsonl", "r", encoding="utf-8") as f:
    for line in f:
        p = json.loads(line)
        if p["id"] == "41911":
            print("Precio en JSONL actual:", p["price"])
            
            # Simulamos la lógica nueva sobre los datos crudos
            # (Necesitaríamos el JSON original de la API, pero podemos verificar el valor)
            break