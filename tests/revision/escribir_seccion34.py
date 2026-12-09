# -*- coding: utf-8 -*-
r"""Agrega la seccion 34 (Jumbo + chequeo) al ESTADO_DEL_PROYECTO.md."""
from pathlib import Path

P = Path("D:/Escritorio/MARKETMAX/ESTADO_DEL_PROYECTO.md")
s = P.read_text(encoding="utf-8")

TEXTO = r"""
---

## 34. Jumbo: el filtro de disponibilidad anulaba el de precio (9/12)

### El reporte

El usuario contó **252 productos** en la categoría Frutas y Verduras de la web
de Jumbo (12 páginas de 20 + 1 de 12), incluyendo envasados: Especias, Frutas,
Huevos, Legumbres y Verduras.

Nuestro catálogo tenía **111**. La diferencia era del 56%.

### La causa: dos `fq` y una sola se aplica

`Jumbo.py` combinaba el filtro de disponibilidad con el de precio:

```
C:3 + P:[1 TO 300]   + DISPONIBLE (P:[1 TO 99999999])  -> 513
C:3 + P:[300 TO 500] + DISPONIBLE                      -> 513
C:3 + P:[1 TO 300]                                     ->   0
C:3 + P:[300 TO 500]                                   ->   1
```

**Cuando van los dos `fq=P:`, Jumbo aplica solo el de disponibilidad y descarta
el rango.** Todos los tramos devolvían el MISMO conjunto de 513. El scraper
"planificaba" 24 tramos y bajaba 24 veces los mismos productos.

El comentario original decía que "VTEX solo aplica UN `fq=P:`" — era correcto,
pero se usó para concluir que había que meter la disponibilidad en cada rango,
cuando en realidad había que **sacar la disponibilidad**.

### El arreglo

1. **Los rangos de precio van solos**, sin `DISPONIBLE`. El stock se filtra
   después, leyendo `IsAvailable` de cada producto (lo que ya hacía `slim`).
2. **Cortes de precio más finos abajo.** El tramo `[1 TO 300]` se llevaba todo
   el catálogo (2.550 = el tope). Medido: el filtro `P:` de Jumbo no usa el
   precio de la ficha, así que un producto de $3.290 cae en `[0 TO 5]`. Los
   cortes nuevos arrancan en 0/5/10/20/30 y se abren a medida que sube.

### Resultado

| | Antes | Después |
|---|---|---|
| Catálogo Jumbo | 10.891 | **13.186** (+21%) |
| Frutas y Verduras con stock | 111 | **257** |
| La web mostraba | | 252 (+5 de rotación) |

Desglose en la base: Frutas 82, Verduras 77, Especias 67, Legumbres 17,
Huevos 4.

Nota: los **órdenes** (`O=OrderBy...`) que sí funcionaron en VEA **no sirven
en Jumbo** — sus 4 órdenes devuelven exactamente los mismos 2.550.

### El chequeo estaba mal: contaba otra cosa

`verificar_catalogo.py` decía **OK** con Jumbo en 103 y **0** en Carrefour. Tres
errores:

| Error | Efecto | Arreglo |
|---|---|---|
| Buscaba solo `/Verduras/` y `/Frutas/` | No contaba Especias, Huevos ni Legumbres | `es_verduleria()`: toda la categoría |
| No aplanaba `cats` | Jumbo guarda `[["/...","/..."]]` (lista dentro de lista) y VEA `["/..."]`; comparar sin aplanar contaba 103 donde hay 3.066 | `aplanar_cats()` acepta lista, lista anidada y string JSON |
| Distinguía mayúsculas | Carrefour escribe "Frutas y **v**erduras" | Comparación en minúsculas |
| Contaba sin stock | La web solo muestra productos con stock | `contar_verduleria()` devuelve (total, con_stock) |

Ahora la línea de salida es:

```
OK  jumbo_catalogo_v1.jsonl: 13,186 filas, ..., 249 frutas/verduras con stock de 249
```

### Carrefour: no tiene frescos online en Mendoza

Con el chequeo arreglado apareció que Carrefour tiene **989** de frutas y
verduras pero solo **52 con stock**, todos frutos secos. Se verificó contra la
sucursal real (region `carrefourar0029`, "Hiper Mendoza Azul"):

```
Banana selección x kg    -> IsAvailable=False
Papa cepillada x kg      -> IsAvailable=False
Cebolla x kg             -> IsAvailable=False
Manzana roja x kg        -> IsAvailable=False
Tomate x kg              -> IsAvailable=False
--- control ---
Nueces peladas 100 g     -> IsAvailable=True
Mix de frutos secos      -> IsAvailable=True
```

El control da `True`, así que no es un fallo del scraper: **Carrefour Mendoza
no vende frutas y verduras frescas por la web.** Sus 1.672 productos a granel
están todos en `IsAvailable=False`. El piso de Carrefour queda bajo (30) para
no marcar una falla falsa.

### La app

```
banana     -> atomo, carrefour, coto, jumbo, vea
tomate     -> atomo, carrefour, coto, jumbo, vea
zanahoria  -> atomo, carrefour, coto, jumbo, vea
```

Comparación que ya funciona sola:
`Banana Ecuador X Kg` VEA $3.290 vs Jumbo $3.390;
`Banana Cavendish X Kg` COTO $1.999.

### Pruebas

`tests\revision\`: `reproducir_252.py` (reproduce el conteo de la web),
`cobertura_stock_jumbo.py`, `probar_cortes_jumbo.py`, `ordenes_jumbo.py`
(demuestra que los órdenes no sirven en Jumbo), `carrefour_stock2.py`
(disponibilidad real por sucursal con control), `verificacion_final_app.py`.

"""

MARCA = "\n---\n\n## 18. Regla de mantenimiento"
assert MARCA in s, "no encontre la seccion 18"
s = s.replace(MARCA, TEXTO + MARCA, 1)
P.write_text(s, encoding="utf-8")
print("seccion 34 agregada")
