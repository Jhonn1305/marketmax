## 10. Revisión manual de productos inválidos

### Qué es

`tests/revision/generar_revision.py` genera
**`Revisar productos invalidos MarketMax.html`** en el Escritorio: una página
para encontrar **falsos negativos** — productos que el sistema esconde pero que
en realidad se pueden comprar.

### Cómo se usa

1. Correr `tests\revision\151_guardar_senales.py` (deja `db/senales_stock.json`
   con las dos señales de cada EAN).
2. Correr `tests\revision\generar_revision.py --abrir`.
3. Abrir cada ficha. Si el producto **se puede comprar**, apretar **✗**.
4. "Generar reporte .txt" descarga los marcados.

### Los dos grupos que muestra

| Grupo | Cantidad | Por qué importa |
|---|---|---|
| **API dice NO, el carrito lo aceptó** | **4.170** | El grupo grande. Si alguno se puede comprar, lo estamos escondiendo sin motivo |
| API dice SÍ, el carrito no lo aceptó | 484 | La API lo da por vivo pero el carrito lo rechazó |

### Por qué es necesario

La regla nueva es estadística: acierta 25 de 27, **no 27 de 27**. Los 2 fallos
quedan escondidos sin aviso. La única forma de encontrarlos es que alguien abra
las fichas, y esta página existe para que eso sea rápido.

---
