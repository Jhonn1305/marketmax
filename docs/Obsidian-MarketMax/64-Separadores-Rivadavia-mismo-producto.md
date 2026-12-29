# 64 — Separadores Rivadavia: mismo producto, no separar

EAN `7792216042143`:

- Coto: “Separadores Nº3 Rivadavia 8 Unidades” — $3.055, 35%Dto
- Jumbo: “Separadores de Materias N°3 Colores Surtidos 8 Hojas Rivadavia”
  — $4.499,25
- Fravega: “Separador De Materia Escolar Colores 8 Hojas Rivadavia Colores
  Surtidos Rivadavia” — $10.826

Conclusión: **mismo producto**. Rivadavia N°3, 8 hojas, modelo Clásico,
colores surtidos.

Evidencia:

- Las imágenes de Jumbo y Fravega muestran el código de barras
  `7792216042143`.
- La ficha de [Atomolibreria](https://atomolibreria.com.ar/escolar-n3/1228-separador-pmaterias-n-3-rivadavia-7792216042143.html)
  con ese EAN dice “COLORES SURTIDOS / 8 HOJAS”.
- La ficha de Jumbo describe “Modelo: Clasico” y color “Colores surtidos”.
- Coto usa una imagen de empaque anterior (azul/rojo); Jumbo y Fravega
  muestran el empaque nuevo. Cambia el diseño, no el producto.

No se separan: la diferencia es redacción/empaque y precio.

## Ajuste del matcher

Se agregó `hojas` como unidad de pack en `firma_medidas()`. Antes Coto
quedaba con pack 8 (`8 Unidades`) y Jumbo/Fravega con pack vacío (`8 Hojas`).
Ahora los tres dan pack 8. Tests de regresión agregados.
