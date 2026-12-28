# 50 — Fravega: spike de detalle y piloto EAN

## Spike detalle

Query mínima usada:

```graphql
query getProductDetails_Shopping($sku: NonEmptyString!) {
  sku(code: $sku) { code item { id title gtin { ... on EAN { number } } } }
}
```

- Funciona con un SKU que ya tenía EAN (control: `22015062` devuelve
  `7791822621537`).
- Muestra aleatoria de **300** SKUs con clave `SIN-EAN-*`: **0 recuperaron GTIN**.
- 0 errores, 18,4 s con 8 workers.
- Conclusión: el detalle no completa EAN para los productos que el listado
  marcó sin GTIN. Descartado como fuente de cobertura.

## Piloto con EAN válidos

`FRAVEGA/piloto_ean.py` lee el candidato sombra y una copia read-only de la DB
pública (`catalogo.db` del Release). No modifica la DB.

Resultado (Release `datos-2026-12-27`, 51.268 EAN públicos):

- Fravega: 174.405 productos candidatos; 95.249 con EAN válido.
- EAN que coinciden con público: **1.595**.
- 1.595 sobre EAN válidos: **1,67%**; sobre públicos: **3,11%**.
- En los 1.595: Fravega gana **567**, empate 35, público gana 993.
- Ahorro mediano de las victorias: **12,11%**; máximo 79,8%.
- **15 victorias >50%** de ahorro: revisar antes de usar; pueden ser variantes o
  datos raros, no asumir que son ofertas reales.

Conclusión del piloto: Fravega aporta muy poco solapamiento EAN con los
supermercados actuales (es electrónica/hogar, no supermercado). Activar Fravega
completo agregaría ~95k productos con EAN, casi sin comparaciones reales; el
modo exclusivo explotaría. Si se hace piloto, limitarlo a EAN-validos y
empezar por los 1.595 que sí comparan, con revisión de outliers.

## Estado

- Fravega sigue `modo:sombra`; gate full falla por EAN (54,6% > requiere 95%).
- La promoción real sigue bloqueada.
- Falta decidir: (a) piloto chico solo EAN-validos/matched, (b) loader genérico
  para 5+ tiendas, o (c) dejar Fravega fuera de la comparación pública.
