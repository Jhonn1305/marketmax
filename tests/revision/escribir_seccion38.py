# -*- coding: utf-8 -*-
r"""Agrega la seccion 38 (localidades en la app)."""
from pathlib import Path

P = Path("D:/Escritorio/MARKETMAX/ESTADO_DEL_PROYECTO.md")
s = P.read_text(encoding="utf-8")

TEXTO = r"""
---

## 38. Selector de localidad en la app (10/12)

### Qué hace

Al abrir MarketMax por primera vez se pregunta **dónde está el usuario**. La
elección se guarda en `localStorage` y desde ahí:

- Se resuelve la **zona de VEA** (el único súper con precios distintos por zona)
- Se listan **las sucursales de los 5 súpers** en esa localidad
- El botón de la cabecera dice `📍 Godoy Cruz` y permite cambiarla

```
LOCALIDAD            VEA      CARR  JUMBO  COTO  ATOMO
Mendoza Capital      21 pts     14     0      1     5
Godoy Cruz           21 pts      4     1      0     8
Guaymallén           21 pts      4     0      0    10
Luján de Cuyo        21 pts      9     1      0     6
Las Heras            21 pts      1     0      0    10
Maipú                21 pts      3     0      0     6
San Rafael            3 pts      0     0      0     5
Tupungato             1 pts      1     0      0     0
General Alvear        1 pts      0     0      0     4
Malargüe              1 pts      0     0      0     1
San Carlos            1 pts      0     0      0     0
Tunuyán               1 pts      0     0      0     0
```

### Solo VEA filtra precio

`vea.filtra_precio = true`. Los otros cuatro lo tienen en `false`:

| Súper | ¿Precio cambia por zona? | Evidencia |
|---|---|---|
| VEA | **Sí** | 8 de 11 productos difieren; Zapallito $790 (capital) vs $1.390 |
| Carrefour | No | 4 productos idénticos entre regiones; el CP no cambia el `regionId` |
| Jumbo | No | 1 seller para Mendoza (`j5222mendoza`), 2 puntos de retiro |
| COTO | No | `storeId 200` y `209` devuelven los mismos 523.658 bytes |
| Átomo | No | Un catálogo; el PDF solo tiene horarios |

**El campo `filtra_precio` existe en los cinco** para que, si alguno empieza a
variar, se active sin cambiar el esquema.

### Archivos

| Dónde | Qué |
|---|---|
| `sucursales.json` | 22 KB: 12 localidades, 7 zonas de VEA, 37 de Carrefour, 2 de Jumbo, 1 de COTO, 55 de Átomo |
| `server.js` | `GET /api/localidades` y `GET /api/sucursales/:localidad` |
| `modo-local.js` | Las mismas dos rutas desde el paquete |
| `index.html` | Modal de bienvenida + botón `📍` en la cabecera |
| `build_paquete.py` | Mete `sucursales` y `localidades` dentro de `datos.json` |

La localidad se compara **sin acentos ni mayúsculas**: el usuario escribe
"Guaymallen" y el archivo dice "Guaymallén".

### Cómo se armó `sucursales.json`

`tests/revision/armar_sucursales_json.py` + `corregir_localidades.py` +
`normalizar_coords.py`. Lo importante que se descubrió:

**Carrefour decía "Mendoza" en 28 de sus 37 sucursales.** Se corrigió usando
el **CP**, que sí distingue:

```
5500 → Mendoza Capital      5505/5507 → Luján de Cuyo
5501/5504 → Godoy Cruz      5515/5570 → Maipú
5521/5550 → Guaymallén      5547 → Las Heras
```

**El CMS de Carrefour pierde el punto decimal en las coordenadas:**
`-328904999` debería ser `-32.8904999`. Se normalizaron las 37. Tres quedaron
descartadas porque en el origen apuntan a Buenos Aires
(`Guardia Vieja 1235`, `Ruta 82`, `Av. José Vicente Zapata 42`): 34 de 37 con
coordenadas válidas.

### Pruebas

`tests\revision\`: `ver_modal_localidad.py`, `armar_sucursales_json.py`,
`corregir_localidades.py`, `normalizar_coords.py`, `medir_costo_zonas.py`.

Verificado en navegador con servidor y con el paquete local: modal se abre,
12 localidades, el detalle cambia al elegir, Guardar persiste en
`localStorage`, el botón muestra la localidad, 0 errores de consola.

### Lo que NO se hizo (a propósito)

**Scrapear las 7 zonas de VEA.** Hoy solo se baja la de capital. Motivo:
las 3 áreas que importan (Capital, Godoy Cruz, Guaymallén) **están todas en
`v171`**, y las otras 6 son localidades chicas. Cada zona extra cuesta ~90 s de
catálogo (medido: el catálogo es idéntico en las 7, 4.919 productos, solo
cambian precios y stock).

La estructura ya lo soporta: agregar una zona es agregar su `regionId` a la
lista que baja el scraper. **Si alguien de Malargüe lo usa, se activa.**

"""

MARCA = "\n---\n\n## 18. Regla de mantenimiento"
assert MARCA in s
s = s.replace(MARCA, TEXTO + MARCA, 1)
P.write_text(s, encoding="utf-8")
print("seccion 38 agregada")
