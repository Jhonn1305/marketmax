## 31. Verificación de los precios de VEA (100% OK)

El usuario sospechaba que sin la cookie los precios y el stock daban mal.
**La sospecha era razonable pero los precios están bien.** Dos errores de la
verificación, encontrados al revisarla:

**Error 1:** comparaba `price` (precio de LISTA del catálogo) contra la base,
que guarda el precio FINAL. Daba 21,9% de "diferencias" que no existían.

**Error 2:** ignoraba `price_final`, el campo que agrega `VEA_promotions.py`.

La fila real de la Ojota URB:

```json
"price": 19999.0, "list_price": 16528.1, "discount": "-85%", "price_final": 2990.0
```

La base tiene 2.990: **es el mismo número**.

`tests\revision\verificar_vea_precios.py` compara el campo correcto:

```
catalogo: 6,743 con precio final
          6,498 con precio_final (promocion aplicada)
base:     6,509
EANs en comun: 6,509
  precios IGUALES:  6,509 (100.0%)
RESULTADO: OK - 100.0% de precios identicos a la base
```

**Conclusión:** el `config.json` regenerado reproduce exactamente la
regionalización que había. No hay ninguna cookie que se venza en VEA.

---
