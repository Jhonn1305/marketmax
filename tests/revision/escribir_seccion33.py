# -*- coding: utf-8 -*-
r"""Inserta la seccion 33 en ESTADO_DEL_PROYECTO.md antes de la seccion 18."""
from pathlib import Path

P = Path("D:/Escritorio/MARKETMAX/ESTADO_DEL_PROYECTO.md")
s = P.read_text(encoding="utf-8")

TEXTO = r"""
---

## 33. La verdulería de VEA: dos bugs encontrados por el usuario (9/12)

### El reporte

El usuario avisó que faltaban frutas y verduras, y pasó 11 links con nombre,
SKU y precio de la ficha de VEA. Verificación contra la API y la base:

```
Existen en la API de VEA: 11/11
Los tenemos en la base:    0/11     <-- ni uno
```

### Bug 1: el filtro de EAN descartaba todo el granel

`db/load.py` tenía:

```python
if 200 <= p <= 299 or 978 <= p <= 979: return False
```

La banda **200–299** es la que GS1 reserva para uso interno del comercio. VEA la
usa para **toda la verdulería y los productos a granel** (prefijos `251`, `259`,
`299`, `294`…). El filtro los trataba como "EAN inválido" y los tiraba.

Medido sobre el catálogo de ese momento:

```
Verdulería presente ... 780
  se guardaba ......... 226
  se perdía ........... 554  (71%)
```

Nada avisaba: el descarte era silencioso y el total (23.060 filas) seguía
pareciendo sano.

**El EAN del granel no sirve como clave**: VEA lo regenera entre corridas, así
que usarlo partiría el historial de precios en dos. La clave estable es el
**RefId** (el "SKU" que muestra la ficha web — verificado: coincide 11/11).

Corregido: `VEA.py` guarda `refid`; `load.py` tiene `es_granel()` y
`clave_vea()`, que usan el RefId como clave para los granel y el EAN para el
resto.

### Bug 2: la paginación por precio no servía

El scraper partía cada categoría por tramos de precio (`fq=P:[lo TO hi]`) para
quedar bajo el límite de la API. Medido en `C:3` (Frutas y Verduras):

```
C:3 total real                   4.918
P:[0.01 TO 500]                      1
P:[500 TO 1000]                      4
P:[1000 TO 2000]                    35
P:[2000 TO 5000]                   256
```

**El índice de precio de VEA está prácticamente vacío.** Por eso las hojas por
precio dejaban afuera casi toda la verdulería. Además `_from` corta en
**2.550** sin importar el total (HTTP 400 más allá), y las subcategorías
(`C:48`, `C:49`, `C:222`…) devuelven **0** — solo funciona el nivel 1.

La solución: bajar la categoría nivel 1 con **varios órdenes distintos**
(`OrderByReleaseDateDESC`, `OrderByBestDiscountDESC`, `OrderByNameASC`,
`OrderByScoreDESC`). Cada orden devuelve hasta 2.550 desde una ventana distinta;
la unión cubre el catálogo (medido: 4.910 de 4.918 en `C:3`).

### Resultado

| | Antes | Después |
|---|---|---|
| Catálogo VEA | 23.059 | **46.787** (+103%) |
| Frutas y verduras | 377 | **1.642** (+336%) |
| Verdulería en la base | 30 | **131** |
| Los 11 SKU del usuario | 0/11 | **11/11** |

Los 11 precios coinciden **exactos** con la ficha web.

Costo: la corrida pasó de 88 s a 231 s (más páginas, más datos).

### Otros arreglos que aparecieron

- `too many SQL variables`: el `NOT IN (?,?,…)` con 23k productos reventaba
  SQLite. Ahora usa una tabla temporal.
- Una página que falla ya **no aborta** la corrida: con varios órdenes por
  categoría, los otros cubren lo que falte.
- `_hojas()` y `_RANGO` se borraron (quedaron sin uso).

### Aviso si se vuelve a romper

`utils/avisar_roturas.py` (etapa `[5c]` de `actualizar.bat`) compara contra la
corrida anterior y avisa **por Telegram** cuando:

- un catálogo cae más del **10%**
- las frutas y verduras caen más del **20%**
- un súper queda con **0 productos con stock**
- alguna etapa de la cadena **falló**

Guarda la foto en `logs/ultima_corrida.json`. Si no hay nada que avisar, no
manda nada. Nunca corta la actualización.

`verificar_catalogo.py` además falla la etapa si VEA trae menos de **500**
frutas y verduras (`MIN_VERDULERIA`).

### Pruebas

`tests\revision\`: `verificar_verduleria_vea.py` (los 11 SKU, contra la API y
la base), `probar_clave_vea.py`, `probar_slim_refid.py`,
`comparar_plana_vs_tramos.py`, `union_ordenes.py`, `medir_verduleria_catalogo.py`,
`probar_app_verduleria.py` (búsqueda real contra la API del servidor).

`tests\revision\probar_sku_vs_refid.py` confirma lo más importante: **el RefId
coincide con el SKU de la ficha web en 11/11**, así que sirve de clave y además
es lo que el usuario ve.

"""

MARCA = "\n---\n\n## 18. Regla de mantenimiento"
assert MARCA in s, "no encontre la marca de la seccion 18"
s = s.replace(MARCA, TEXTO + MARCA, 1)
P.write_text(s, encoding="utf-8")
print("seccion 33 insertada")
