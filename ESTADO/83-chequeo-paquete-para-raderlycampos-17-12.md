## 83. Chequeo del paquete para raderlycampos (17/12)

**No hace falta armar otro para pasar la carpeta.** En
`dist/Carpeta-MarketMax-2026-12-16.zip` existe una copia completa y legible
(`zipfile.testzip()` sin errores):
`LEEME.txt`, `MarketMax.exe`, `MarketMax.html`, `version.json` y el ZIP de datos
publicado. Su HTML coincide byte a byte con `dist/paquete/MarketMax.html`.
Hasta ahora se probó el paquete local; no se verificó la entrega ni la carpeta
destino de mamá.

Al 17/12 02:43 ART, el último Release publicado es `datos-2026-12-16`:
`marketmax-paquete.zip`, 4.781.097 bytes. SHA-256:
`4914426cdbdba1d91b5fdbca68baaa0829610baf6e5f82dc3f02da0dda7ee970`.
Es idéntico a la caché local `logs/ultimo_paquete.zip`. El ZIP de entrega tiene
18.728.923 bytes, SHA-256:
`08c7f677dced86c06262ed21f17fce5189539416f38cf1c38b7c29ccae2f1a5a`.
Incluye HTML con códigos de ambos perfiles y Worker. El HTML suelto coincide
con el de la carpeta; ninguno incorpora el monitor personal de la PC.

**Relevante tras lo de hoy:** el paquete de mamá está fechado 16/12 (precios
del Release del 16/12). La última actualización de `Actualizar precios` sigue
siendo la del 16/12; el 17/12 a las 02:07 UTC pasó el reintento de
`Átomo (reintentos horarios)`, pero ese flujo sólo actualiza el catálogo de
Átomo. No se vuelve a armar esta carpeta porque el seguimiento nuevo del
monitor está en su propio visor local.
