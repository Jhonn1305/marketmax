# 61 — Separar EAN cruzado Fravega en vez de borrar (HTH)

> **Actualización (nota 62):** el criterio de precio 3x fue reemplazado por
> matching de nombre. Ver [[62-Matching-por-nombre-Fravega-cable-clavos]].

## Caso HTH

EAN `7792955012056`:

- Coto: “Clarificador Hth CLOROTEC Clásico Bidón 5 L” — $44.999
- Jumbo: “Clarificador Clásico 5 Lt Hth Clorotec” — $49.999
- Fravega: “Clarificador 1 kg” — $9.303,08, `discount=26`

Fravega es 4,8x más barato y es otro producto (1 kg vs bidón 5 L). El cartel
anterior solo descartaba Fravega si era >3x **más caro**; este caso pasó.

## Cambio de enfoque

Ya no se borra la oferta Fravega conflictiva. En `db/load.py`, cuando Fravega es
>3x la más barata de las otras tiendas **o** >3x más barata que todas, la oferta
se mueve a un producto propio:

`FRV-<ean>-<sku>`

Ejemplos del release:

| Producto original | Producto Fravega separado |
|---|---|
| `7796893002049` Folios LUMA Escolar — solo Coto $778,7 | `FRV-…-22775116` Folio Luma Extra Cristal X10 — Fravega $4.600 |
| `7792955012056` Clarificador HTH 5 L — Coto/Jumbo | `FRV-…-990192722` Clarificador 1 kg — Fravega $9.303,08, 26%Dto |
| `7790040144071` Galletitas Traviata — 4 tiendas | `FRV-…-22471788` Colchón Simmons — Fravega $2.105.549, 23%Dto |

Así no se borra el producto Fravega ni se mezcla con otro. La app 1.5.4 muestra
el descuento numérico como `%Dto`.

## Verificación

- Prueba en copia: 89 ofertas Fravega separadas.
- Corrida `52281727061`: **success**.
- Release actualizado 11:26 UTC.
- HTH original: Coto $44.999 / Jumbo $49.999; sin Fravega.
- HTH Fravega: producto `FRV-…` “Clarificador 1 kg” $9.303,08, descuento 26.
- Folios: Coto $778,7 y Fravega $4.600 quedan separados.
