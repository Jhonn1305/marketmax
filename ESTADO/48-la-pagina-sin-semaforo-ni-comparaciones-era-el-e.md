## 48. La página sin semáforo ni comparaciones: era el .exe de mamá (10/12)

### Lo que se vio

> "Los supermercados están fallando y ni siquiera aparece Jumbo ni Carrefour ni
> Átomo enlistado en la cinta de semáforo arriba, y no aparecen los productos
> con diferencias de precio. Algo fue mal en la base de datos."

La sospecha era la base. **La base estaba perfecta:**

```
productos: 103486
con precio y stock: 50324
super      filas    stock  precio>0
atomo       3590     3416      3416
carrefour  33015     7396      7396
coto       38685    37810     37809
jumbo      20398    12726     12726
vea        50877     6656      6656
```

### La causa

`/api/stats` contestaba esto:

```json
{"total": 51949, "comparables": 0, "updated_at": "2026-12-11",
 "stores": [], "modo": "local"}
```

`"modo":"local"` y `"stores":[]` son la firma del **paquete estático**, no del
servidor. En el puerto 3000 no estaba `server.js`: estaba el `MarketMax.exe`
**de mamá**, que se había quedado corriendo desde la prueba del paquete de la
sección 47 (desde `%TEMP%\prueba_mama`).

Ese `.exe` sirve un `datos.json` ya armado. Ahí no hay tabla de supers (el
paquete **no dice qué supermercados hay**), así que la cinta del semáforo solo
podía mostrar lo que venía en los datos, y `comparables` es siempre `0` porque
el cálculo de diferencias lo hace el servidor.

**Por qué el Guardián no lo arregló solo:** preguntaba *"¿hay algo escuchando
en el 3000?"*. Sí había. Conclusión: "Servidor ya estaba corriendo" — y no
levantaba `server.js`.

### La corrección

`servidor_activo()` en `scripts\encender.py` ahora **pregunta quién contesta**,
no si hay alguien:

```python
cuerpo = urlopen("http://127.0.0.1:3000/api/stats", timeout=4).read()
if '"modo":"local"' in cuerpo.replace(" ", ""):
    log("[AVISO] el 3000 lo ocupa OTRO MarketMax (el paquete .exe)")
    return False
```

**Verificado en vivo**, ocupando el 3000 con el `.exe` real:

```
el .exe responde: {"total": 51949, "comparables": 0, "stores": [], "modo": "local"}
[AVISO] el 3000 lo ocupa OTRO MarketMax (el paquete .exe), no el servidor
servidor_activo(): False   (esperado False)
```

Y con el servidor de verdad: `True`.

**Regresión:** `tests\probar_guardian_puerto.py`, **5/5**. Cubre el `.exe` con
`"modo": "local"` (con espacio), el servidor real, el puerto vacío y una
respuesta que no es JSON.

### Lo que quedó bien

```
modo        : (servidor)
total       : 103486
comparables : 10475
semaforo    : VEA | COTO | Jumbo | Carrefour | Átomo
supers al dia: atomo=True carrefour=True coto=True jumbo=True vea=True
productos con diferencias: 10399
```

### La lección

**No confundir "está andando" con "es el que tiene que andar".** Es el mismo
patrón que el `env` del paso equivocado (sección 44) y el "OK con 0 filas"
(sección 27): la etapa que informa no es la etapa que hace el trabajo. Acá el
puerto contestaba, pero contestaba otra cosa.

**Para el futuro:** después de probar el `.exe` de mamá, cerrarlo. El Guardián
ya no se deja engañar, pero mientras esté abierto **mamá y el servidor no
pueden convivir en la misma PC**. No importa en la PC de ella (ahí no hay
servidor), pero sí acá.

---
