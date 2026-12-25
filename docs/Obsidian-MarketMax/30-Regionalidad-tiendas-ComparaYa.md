# 30 — Regionalidad de tiendas ComparaYa

Resultado del plan de [[29-Tiendas-ComparaYa]]: 254 tiendas visibles + 5 actuales = **257 filas**, una por tienda, ordenadas por prioridad. Esta es una **lista de revisión**, no una integración.

## Cómo se armó

- Rastreo de 1.149 páginas de 257 dominios: home + contacto, sucursales/locales, envíos, preguntas frecuentes y términos.
- Se guardó URL y texto de cada coincidencia. 70 tiendas tuvieron alguna mención geográfica; 40 tuvieron mención fuerte de Mendoza/provincias mendocinas (incluye falsos positivos por calles: novogar, hardcore, hiper-libertad, ar-hard).
- 13 dominios bloquearon HTTP; se reintentaron con navegador. Algunos siguen sin datos.
- El rastreo y los reintentos dejaron **106** tiendas con evidencia de envío (nacional o expresamente a Mendoza) sin local encontrado. Se descartaron avisos que no eran de envío (p. ej. 'centros de servicio en todo el país').
- Las 5 actuales se usaron como calibración: localizadores oficiales y páginas de envíos. Vea 37 locales, Jumbo 2, Carrefour 37, Coto 2 sucursales mencionadas y Átomo 1 punto en Guaymallén.

## Grupos (orden de prioridad)

1. **P0 LOCAL + ENVÍO:** 26 tiendas (incluye las 5 actuales).
2. **P1 LOCAL, ENVÍO SIN CONFIRMAR:** 1.
3. **P2 ENVÍO A MENDOZA, SIN LOCAL ENCONTRADO:** 106.
4. **P3 SIN EVIDENCIA (REVISAR):** 124. No procesar hasta revisar; no se afirma que no envíen, solo que no se encontró evidencia.

**Ninguna tienda recibió P4 'no envía' sin prueba explícita.** La ausencia de página no es prueba de no cobertura.

## Cambios de criterio pedidos

- Las 5 tiendas actuales están dentro de la tabla (Coto y Carrefour ya venían en las 254; Vea, Jumbo y Átomo se agregaron).
- Prioridad exacta: local+envío → local sin envío confirmado → envío sin local → sin evidencia.
- Los `product_count=0` **no se descartan**: se marcan como posible error de scrapeo. Son 12 visibles: AliExpress, Bangho, ChangoMás, Compra Cierta, DIA, GameShop, Hiper Libertad, Open Sports, RM Insumos, Tidi, Venex, XT-PC. Además Vea/Jumbo están inactivas en ComparaYa y aun así tienen local.

## Hallazgos que conviene revisar a mano

- **Hiper Libertad** lista `https://www.hiperlibertad.com.ar`, pero redirige a La Anónima. ComparaYa le asigna 0 productos. Revisar identidad.
- **Coto** bloqueó el rastreo por la pausa de Navidad del 25/12. Se usaron páginas oficiales: Coto Digital incluye Ciudad de Mendoza en tarifas de envío; Coto menciona Centro Comercial Mendoza.
- **Coto Digital** tiene una ayuda vieja que limita envío a CABA/GBA/Rosario; la tarifa actual sí lista Mendoza. Revisar antes de integrar.
- **Beauty24, Havaianas, Lutz Ferrando, Portsaid, Dionisio Díaz** tienen local en Mendoza y ecommerce; la cobertura fina de envío a Mendoza debe confirmarse al revisar.
- **Liontech** tiene oficina en Carrodilla, Mendoza, y no se halló página de envíos. P1.

## Archivos

- `docs/comparaya/regionalidad-comparaya-2026-12-25.csv` — **lista consolidada de 257 filas** con prioridad, evidencia, URL, confianza, categoría, productos y notas.
- `docs/comparaya/regionalidad-comparaya-2026-12-25.json` — misma lista en JSON.
- `docs/comparaya/regionalidad-evidencia-2026-12-25.json` — evidencia cruda del rastreo (1.149 páginas; solo extractos, no HTML completo).

## Próximo paso

Revisar manualmente las filas P0, P1 y P3 dudosas. Recién después elegir tiendas, estudiar scraping y empezar integración de catálogo. No se agregó ninguna tienda a MarketMax.

## P0 y P1 (local en Mendoza)

| Prioridad | Tienda | Productos | Categoría | Envío | Evidencia local |
|---|---|---:|---|---|---|
| P0_LOCAL+ENVIO | Beauty24 | 2734 | Perfumería / cosmética | SI | https://www.beauty24.com.ar/ayuda/sucursales |
| P0_LOCAL+ENVIO | Bowen | 400 | Moda / calzado | SI | https://bowen.com.ar/ |
| P0_LOCAL+ENVIO | Carrefour | 8355 | Supermercado | SI | https://www.carrefour.com.ar/sucursales |
| P0_LOCAL+ENVIO | Coto Digital | 38619 | Supermercado | SI | https://www.coto.com.ar/noches-magicas/ |
| P0_LOCAL+ENVIO | Cristóbal Colón | 4456 | Moda / calzado | SI | https://www.cristobalcolon.com/locales/ |
| P0_LOCAL+ENVIO | Cúspide | 163576 | Libros | SI | https://cuspide.com/locales/ |
| P0_LOCAL+ENVIO | Dexter | 8739 | Moda / calzado | SI | https://www.dexter.com.ar/sucursales?showMap=true |
| P0_LOCAL+ENVIO | Dionisio Díaz | 234 | Neumáticos | SI | https://www.dionisiodiaz.com.ar/ |
| P0_LOCAL+ENVIO | Fravega | 234272 | Tecnología / electrodomésticos | SI | https://www.fravega.com/sucursales/ |
| P0_LOCAL+ENVIO | Gaming City | 1414 | Tecnología / gaming | SI | https://www.gamingcity.com.ar/ |
| P0_LOCAL+ENVIO | Garmin | 868 | Tecnología / wearables | SI | https://garmin.com.ar/sucursales/ |
| P0_LOCAL+ENVIO | Havaianas | 104 | Moda / calzado | SI | https://havaianas.com.ar/pages/locales |
| P0_LOCAL+ENVIO | Hipermascotas | 375 | Mascotas | SI | https://www.hipermascotas.com.ar/ |
| P0_LOCAL+ENVIO | Jumbo | 19395 | Supermercado | SI | https://www.jumbo.com.ar/sucursales |
| P0_LOCAL+ENVIO | Kosiuko | 737 | Moda / calzado | SI | https://www.kosiuko.com/stores |
| P0_LOCAL+ENVIO | Legacy | 330 | Moda / calzado | SI | https://www.legacy.com.ar/sucursales |
| P0_LOCAL+ENVIO | Lutz Ferrando | 414 | Óptica | SI | https://lutzferrando.com.ar/sucursales/ |
| P0_LOCAL+ENVIO | Moov | 3286 | Moda / calzado | SI | https://www.moov.com.ar/sucursales?showMap=true |
| P0_LOCAL+ENVIO | Old Bridge | 318 | Moda / calzado | SI | https://www.oldbridge.com.ar/stores/ |
| P0_LOCAL+ENVIO | Portsaid | 862 | Moda / calzado | SI | https://www.portsaid.com.ar/institucional/locales |
| P0_LOCAL+ENVIO | Puma | 1346 | Deportes / moda | SI | https://ar.puma.com/terminos-y-condiciones.html |
| P0_LOCAL+ENVIO | Rouge | 4474 | Perfumería / cosmética | SI | https://www.perfumeriasrouge.com/ayuda/sucursales |
| P0_LOCAL+ENVIO | Sweet | 706 | Moda / calzado | SI | https://www.sweet.com.ar/locales |
| P0_LOCAL+ENVIO | Vea | 7437 | Supermercado | SI | https://www.vea.com.ar/sucursales |
| P0_LOCAL+ENVIO | Wanama | 308 | Moda / calzado | SI | https://www.wanama.com/locales/112 |
| P0_LOCAL+ENVIO | Átomo | 3551 | Supermercado | SI | https://atomoconviene.com/atomo-ecommerce/ |
| P1_LOCAL_SIN_ENVIO_CONFIRMADO | Liontech Gaming | 949 | Tecnología / gaming | REVISAR | https://liontech.com.ar/ |
