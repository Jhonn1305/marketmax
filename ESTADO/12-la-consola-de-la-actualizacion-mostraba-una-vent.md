## 12. La consola de la actualización mostraba una ventana vacía

### El síntoma

El usuario vio la ventana de la actualización diaria **en blanco**, esperó un
rato y la cerró. Ese `^C` mató la corrida de las 08:00:

```
[>] coto          FALLO (codigo 3221225786)   ← 0xC000013A = Ctrl+C
[>] jumbo_catalogo
^C
```

Átomo nunca llegó a correr.

### Las dos causas

**1. Todo iba al archivo, nada a la pantalla.** `actualizar.bat` tenía cada
mensaje con `>> "%SALIDA%"`. La ventana quedaba vacía por diseño.

**2. El progreso estaba escondido dentro del proceso.** `cadena.py` usaba
`subprocess.run(capture_output=True)`: la salida de cada scraper no salía
hasta que la etapa terminaba. Durante 15 minutos la pantalla no movía nada.

### La corrección

**`utils/duplicar.py` (nuevo).** Se intercala en el pipe:

```
python -u utils\cadena.py | python -u utils\duplicar.py logs\actualizacion.log
```

Cada línea sale a la consola **y** queda en el log.

**`cadena.py` transmite en vivo.** `correr()` ahora usa `Popen` y lee línea por
línea, imprimiendo al instante. La salida se acumula igual en `self.salida`
para el diagnóstico y los reintentos.

**Se muestra el plan y el progreso:**

```
CADENA 2026-12-04 08:36:58 | 9 etapas
  1. vea_catalogo
  2. vea_promos   (depende de vea_catalogo)
  ...

[3/9] COTO  (COTO/COTO.py)
        ~12 min restantes despues de esta etapa
    [08:02:08] === catalogo completo ===
    ...
    ==> OK en 95.3s
```

**`actualizar.bat` usa `:di`**, que escribe en la ventana y en el log a la vez.

**Estado: CORREGIDO.**

---
