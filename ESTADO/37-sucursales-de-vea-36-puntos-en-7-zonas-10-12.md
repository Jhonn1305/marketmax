## 37. Sucursales de VEA: 36 puntos en 7 zonas (10/12)

### Lo que NO se puede

| Intento | Resultado |
|---|---|
| `/api/segments?postalCode=5501` | 15 sucursales de **otras provincias** |
| `/api/checkout/pub/regions?postalCode=X` | **Siempre los mismos 87 sellers**, el CP no filtra |
| `/api/segments?storeName=<nombre>` | `regionId: null` para las 36 |
| Endpoints de pickup points | 404 / 400 / 401 |
| 41 slugs inventados | **0 válidos** (`v546bdalvian` da precio de Buenos Aires) |
| Simular desde las coordenadas de cada ciudad | **Ignora las coordenadas**: idéntico resultado |

### Lo que SÍ funciona

**La simulación de checkout con el `seller` de cada zona:**

```
POST /api/checkout/pub/orderForms/simulation?sc=34
{"country":"ARG","geoCoordinates":["-68.83","-32.93"],
 "items":[{"id":"253158","quantity":1,"seller":"<seller>"}]}
```

Devuelve los `deliveryIds` de **esa** zona con `courierId`, `warehouseId` y
`dockId`. Probando los 8 sellers de Mendoza salió el mapa completo.

### El mapa

| Zona | Seller | Puntos de retiro |
|---|---|---|
| Mendoza Capital · Godoy Cruz · Guaymallén · Las Heras · Maipú · Luján | `v171sarmientoyalen` | **21** |
| San Rafael | `v191irigoyen858` | 3 |
| Tunuyán | `v185sanmartin1211` | 1 |
| Tupungato | `v545tupungato` | 1 |
| San Carlos | `v548sancarlos` | 1 |
| General Alvear | `v803avdellibertadornorte` | 1 |
| Malargüe | `v914malargue` | 1 |
| (San Juan, **no es Mendoza**) | `v19425demayoyjujuy` | 8 |

Los **21 puntos de capital comparten `warehouseId 9171`**: precio y stock
idénticos. Solo cambia dónde retirás.

### Las zonas SÍ tienen precios distintos

Medido con 11 productos entre las 7 zonas de Mendoza: **8 de 11 difieren**.

```
PRODUCTO            Capital   Tunuyán  SanRafael  Tupungato  SanCarlos  G.Alvear  Malargüe
Tomate Cherry         6790     6790      6790       6790       6790      6790      6790
Tomate Perita         6490     6490      6490       6999*      6490      6490      6999*
Zapallito Redondo      790     1390      1390       1390       1390      1390      1390
Pimiento Verde        7590     9990*     9990*      9990*      9990*     9990*     9990*
Pimiento Rojo         8990     9990*     9990*      9990*      9990*     9990*     9990*
Cherry Amarillo       7990     9000*     7990       9000*      9000*     9000*     9000*
Pepino Mini           5990     4736*     4736*      4736*      4736*     4736*     4736*
                                                                    (* = sin stock)
```

**Capital (`v171`) es la mejor**: única con stock de Pimiento Verde y Rojo, y
el Zapallito más barato ($790 contra $1.390).

**Por eso NO se pueden combinar las sucursales**: hacerlo mezclaría el stock de
7 zonas con precios distintos y diría "hay stock" sin decir dónde. Combinar las
8 daba el mismo catálogo (4.919) pero con el stock sumado: una mentira.

### Lo que queda

El modelo acordado es **elegir zona, no punto de retiro**: el usuario ve precios
de su zona (8) y dentro de ella puede elegir dónde retira (21 en capital).

**Pendiente:** escribir `sucursales.json`. Se decidió que el usuario **elija su
zona a mano** en la pantalla de bienvenida, sin resolver por código postal
(no hay endpoint que lo haga y adivinar CP llevaría a mostrar precios de otra
zona).

### Pruebas

`tests\revision\`: `resolver_por_storename.py`, `buscar_pickup_nombres.py`,
`mapear_zonas.py`, `armar_mapa_zonas.py`, `cobertura_y_precios.py`,
`verificar_zonas_precios.py`, `ver_fechas_navegador.py`,
`probar_paquete_local.py`.


---
