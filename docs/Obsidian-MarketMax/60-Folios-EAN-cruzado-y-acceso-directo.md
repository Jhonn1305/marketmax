# 60 — Folios: EAN cruzado confirmado, umbral 3x y accesos directos

> **Actualización (nota 61):** la oferta Fravega ya no se descarta; se separa
> como producto `FRV-<ean>-<sku>` para conservar el producto que Fravega sí
> tiene. Ver [[61-Separar-EAN-cruzado-Fravega-HTH]].

## Corrección de la conclusión anterior

La nota 59 decía que Folios era el mismo producto. Estaba mal: las imágenes
muestran empaques diferentes.

- MarketMax/Coto: `00179422.jpg`, 500×500, promedio RGB **#dcc6c1**,
  SHA-256 `058a3d8f…`.
- Fravega: `b336921e…jpg`, 300×300, promedio RGB **#c9d5df**,
  SHA-256 `c70f3116…`.
- MarketMax muestra “Polipropileno Extra Transparente - Luma Escolar 10
  Unidades”; Fravega muestra “Folios Escolares Extra Cristal N°3 10”.

El EAN `7796893002049` está cruzado en Fravega: es otro producto/variante.
El usuario tenía razón.

## Fix

`db/load.py`: el corte de oferta Fravega atípica baja de **6x a 3x** la oferta
más barata de las otras tiendas. Prueba en copia: 84 ofertas Fravega
descartadas (antes 45 con 6x).

Release final:

- Corrida `52275150549`: **success**.
- `catalogo.db.gz` actualizado 10:48 UTC.
- EAN `7796893002049`: solo **Coto $778,7, 35%Dto**; Fravega `available=0`,
  precio/discount NULL, `quarantine=0`.
- EAN `7790040144071` (Traviata) sigue con 4 tiendas, sin Fravega.

## Descuentos

App 1.5.4 publicada: `23` → `23%Dto`; `0` no muestra etiqueta. El `35%Dto` de
Coto queda correctamente etiquetado.

## Accesos directos

Los dos `.lnk` de `D:\Escritorio\Workstation` apuntaban a los EXE 1.5.3 ya
borrados. Corregidos:

- `MarketMax.lnk` → `dist\electron\MarketMax-1.5.4-portable.exe`.
- `MarketMax Developer.lnk` → `dist\electron\MarketMax-Developer-1.5.4-portable.exe`.
- Working directory: `dist\electron`.
