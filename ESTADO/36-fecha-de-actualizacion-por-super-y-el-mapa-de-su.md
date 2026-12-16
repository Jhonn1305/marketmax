## 36. Fecha de actualización por súper y el mapa de sucursales de VEA (10/12)

### Fecha por súper

Antes `datos.json` tenía **una** fecha para todo. Si Átomo fallaba, la página
igual daba a entender que todo era de hoy.

El dato ya existía pero no se usaba bien: `store_prices.updated_at` **no sirve**
porque `load.py` lo pisa con la hora de la carga, así que los cinco quedan con
el mismo valor aunque uno no haya traído nada hace días. La fecha real está en
`price_history`, que escribe cada scraper con lo que bajó ese día.

**Se agregó:**

| Dónde | Qué |
|---|---|
| `build_paquete.py` | Clave `actualizacion` en `datos.json`: `{super: {fecha, puntos, al_dia}}` |
| `server.js` | `GET /api/actualizacion` con el mismo formato |
| `modo-local.js` | Responde `/api/actualizacion` desde el paquete |
| `index.html` | Un chip al lado de cada súper: verde `hoy`, ámbar `N d` |

```
Supermercados a tener en cuenta:
☑ V VEA [hoy]  ☑ C COTO [hoy]  ☑ J Jumbo [3 d]  ☑ C Carrefour [hoy]  ☑ Á Átomo [1 d]
```

Por encima de un día el chip va en ámbar y el `title` dice
"Datos de hace 3 días (2026-12-06)".

Verificado en el navegador, servidor y paquete local: 5 chips con su fecha, 0
errores de consola. Simulando que Átomo se atrasa 3 días:

```
atomo      [ 3 d]  Datos de hace 3 días (2026-12-06)   CHIP AMBAR
carrefour  [ hoy]  Datos de hoy (2026-12-09)           CHIP VERDE
```

---
