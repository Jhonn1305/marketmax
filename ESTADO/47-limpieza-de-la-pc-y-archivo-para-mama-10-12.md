## 47. Limpieza de la PC y archivo para mamá (10/12)

### Lo que se borró

| Qué | Tamaño | Por qué es seguro |
|---|---|---|
| `db\marketmax-antes-granel-2026*.db` | 202 MB | Foto previa a una migración ya hecha y verificada. |
| `respaldos\2026-12-10_0546\` | 258 MB | Se verificó 66/66 archivos y el estado real vive en GitHub. |
| `build\` | 11 MB | Carpeta temporal de PyInstaller, se rehace en cada build. |
| `tests\revision\` | 41 MB | 427 archivos: **sondas de investigación de una sola vez**. Ninguna prueba mantenida ni el workflow las usan (0 referencias). |
| Logs viejos | 6 MB | `cloudflared-descartado.log`, `cloudflared.log`, `actualizacion.log`, etc. El histórico de precios está en `db\history\`. |
| `__pycache__` | 0,3 MB | Se regenera solo. |

**De 1.075 MB a 563 MB.** El repo queda con 15 pruebas mantenidas
(`probar_*.py`) y nada de andamiaje viejo.

**playit ya no existía**: el servicio `playitd`, `D:\Playit` y las carpetas de
`Program Files` no están. No hizo falta administrador.

### El archivo para mamá

**`MarketMax-para-mama.zip`** (8,1 MB, en la raíz del proyecto). Adentro:

```
MarketMax.exe   8,3 MB   el programa (sin instalar Python)
LEEME.txt       instrucciones en castellano, para ella
```

Se **regeneró**: el `.exe` anterior era del 8/12 y la página cambió 4 veces
desde entonces (el modal de 3 pestañas del producto manual, entre otras).

**Probado de punta a punta desde el ZIP descomprimido en una carpeta limpia:**

```
[1/2] Buscando datos nuevos...
  bajando datos-2026-12-11 ...
  3.0 MB recibidos
[2/2] Datos del 2026-12-11 (51,949 productos). Abriendo...

api/version: {"fecha_datos":"2026-12-11","productos":51949,
              "desde_historial":"2026-08-13"}
index.html:  200, 187.5 KB
```

Bajó el paquete del día del Release, con historial desde el **13/08**.

El `LEEME.txt` va en **UTF-8 con BOM y saltos CRLF**: sin BOM, el Bloc de notas
viejo mostraba `MARKETMAX â€” CÃ“MO USARLO` en vez de los acentos.

### ⚠ El puerto 3000 lo comparten el servidor de desarrollo y el `.exe`

`app\server.js` escucha en `process.env.PORT || 3000`, y `cliente\marketmax.py`
también usa el **3000**. Si en la PC hay algo en ese puerto, el `.exe` de mamá
no puede abrir el suyo y **sirve datos ajenos sin avisar**:

```
  MarketMax ya estaba abierto.
  Abriendo de nuevo: http://127.0.0.1:3000/
```

Se ve que ese no es su programa porque responde `"modo":"servidor"`, pero ella
no lo va a mirar. **Hoy no es un problema en la PC de ella** (ahí no corre el
servidor de desarrollo), pero sí al probarlo acá: hay que cerrar `server.js`
antes de probar el `.exe`, o los datos que se ven no son los del paquete.

Es un riesgo conocido y **no se corrigió**: cambiarlo obliga a tocar el
`localStorage` de mamá, que está atado al puerto, y perdería favoritos y listas.

---
