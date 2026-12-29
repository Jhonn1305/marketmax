# 62 — Matching por nombre: Cable Iael vs Rollo de clavos

> **Actualización (nota 63):** el matcher ahora también compara volumen, peso,
> largo y pack. Ver [[63-Matcher-medidas-pack-Copa-Versalles]].

## Caso

EAN `7798160620512`:

- Carrefour: “Cable puente Iael 400 AMP P/Diesel 3 mts” — $23.000
- Fravega: “Rollo Bobina De 250 Clavos 2.8 X 50 Mm Clavadora Neumatica 5.08 cm
  5 cm” — $8.049, `discount=39`

El precio de Fravega es 2,86x más bajo, así que el corte 3x no lo detectaba.
El problema general es agrupar únicamente por EAN.

## Solución

Se eliminó el corte por precio. `db/load.py` decide por nombre:

- `palabras_nombre()`, `medidas_nombre()`, `nombres_compatibles()`.
- Si el título Fravega no es compatible con ningún otro título del EAN, la
  oferta se separa como `FRV-<ean>-<sku>`.
- Si comparte nombre/medida, se queda con el producto aunque el precio sea
  raro: no se ocultan ofertas legítimas.
- Lista de conflictos confirmados por inspección (`CONFLICTOS_FRAVEGA_CONFIRMADOS`):
  `7796893002049` (Folios Extra Cristal vs Extra Transparente, imágenes
  distintas).

No se borra ninguna oferta: se mueve al producto separado.

## Verificación

- Prueba en base limpia: 189 ofertas Fravega separadas por nombre.
- Corrida `52419672634`: **success**; release `datos-2026-12-29` actualizado
  01:09 UTC.
- Cable Iael original: **solo Carrefour $23.000**.
- `FRV-7798160620512-22628555`: “Rollo Bobina De 250 Clavos…” — **Fravega
  $8.049, 39%Dto**.
- HTH original: Coto $44.999 / Jumbo $49.999; `FRV-…-990192722` Clarificador
  1 kg Fravega $9.303,08.
- Folios original: Coto $778,7; `FRV-…-22775116` Folio Extra Cristal Fravega
  $4.600.
