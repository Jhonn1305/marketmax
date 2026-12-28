# 59 — Descuentos numéricos como %Dto y caso Folios

> **Corrección (nota 60):** la conclusión de que Folios era el mismo producto
> era errónea. Las imágenes muestran empaques distintos. El corte Fravega pasó
> a 3x y la oferta se descarta. Ver [[60-Folios-EAN-cruzado-y-acceso-directo]].

## Etiqueta de descuento

`etqNormalizada()` en `app/public/index.html` (y `index-copia.html`) ahora:

- `23` (número suelto, como lo manda Fravega) → `23%Dto`;
- `0` → no muestra etiqueta (antes mostraba “0”);
- `35%Dto`, `-30%`, `60%dto` → `35%Dto`, `30%Dto`, `60%Dto`;
- `2x1`, `1 Pago 20%` quedan igual (no son % directos).

Nunca presentar un número suelto como diferencia de precio.

## App 1.5.4

- `electron/package.json`: 1.5.3 → 1.5.4.
- Electron cliente + developer reconstruidos y firmados.
- Cliente: 120.667.414 B, SHA-256
  `42899c261cda9b329ba2fde73c9290b68577439e45b458877610746d94640e79`.
- Developer: 122.592.345 B, SHA-256
  `9bf43569ca9ad86d6e914089e8ee978a0ab2cab0c4bf90298ce72b2015ad26d4`.
- Publicado en Release de app `datos-2026-12-21`; `app-update.json` versión
  1.5.4; EXE 1.5.3 podados.

## Folios LUMA

EAN `7796893002049`.

La API del release devuelve:

- ganador: **Coto**, $778,7, `35%Dto`;
- Fravega: $4.600, `discount: 0`;
- `n_supers: 2`.

No se descartó la oferta Fravega: el precio es 5,9x (el filtro de EAN cruzado
es >6x) y el EAN corresponde al mismo producto Luma Folio Escolar
Polipropileno x10; Fravega solo usa un nombre más largo (“Extra Cristal
Polipropileno X10”). La oferta Fravega es cara, no un EAN de otro producto.

El link principal de la tarjeta usa `winner`; con el release actual debe ir a
**Coto**, no a Fravega. Si la app manda a Fravega, hay que revisar si se tocó la
oferta Fravega dentro del detalle o si la app no actualizó el Release.
