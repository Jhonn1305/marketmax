## 57. Auditoría de la base y el precio 999999 (13/12)

### La base, limpia

Corrida la auditoría completa (`tests/revision/_auditoria.py`): usuarios,
tiendas, locales, productos manuales, favoritos, carritos, sesiones y alertas.

| | |
| --- | --- |
| usuarios | 2: `raderlycampos`, `juanserra` |
| tiendas | los 5 súpers, **0 locales propios** |
| `locations` | vacía |
| productos manuales | 0 (ni EANs sintéticos `manual_*`) |
| datos huérfanos | **0 en todas las tablas** |
| `limpiar_pruebas.py` | "nada que borrar" |

Queda un `reports` (1 fila) y 69 `sessions` de usuarios reales. Nada de pruebas.

### `limpiar_pruebas.py` no veía los usuarios con letras

El patrón `^diag\d+$` no matchea `diag5d6fdff3` (tiene letras). Ese usuario
quedó 5 minutos en la base hasta que se borró a mano. **El patrón sigue
angosto**; si se vuelven a crear usuarios de prueba con letras no los va a
sacar. Está anotado como pendiente.

### El precio 999999: 1 basura, 226 reales

La sección 54 dejó anotado "hay un precio centinela de VEA de 999999". Al
auditar salió que son **262 filas** en la historia y 20 precios vivos, y que
**casi todas son legítimas**: electrodomésticos que valen de verdad más de
$100.000 (un televisor LG a $1.099.999, una cocina a $999.999).

La basura es **una sola fila**:

```
2026-12-11  vea  $999.999   ->   "Leche Uat 0 Lactosa 1 L" (hoy $2.790)
```

Confirmado contra el sitio real: VEA tiene esa leche a **$2.000**. El 999.999 es
el valor que el scraper deja cuando el producto aparece sin precio.

Esa fila sola corría la fecha de datos de **todo** el paquete al 11/12 cuando el
resto era del 10.

- `utils/limpiar_centinela.py` (nuevo): borra una fila de 999999 **sólo si** el
  producto hoy vale menos de $100.000. Dry-run por defecto. Detectó exactamente
  esa y ninguna de los 19 electrodomésticos reales.
- Corrido: borrada. `MAX(date)` de los 5 súpers pasó de `2026-12-11` a
  `2026-12-10`, que es la verdad.

Ahora **todo coincide**: encabezado "Actualizado: 2026-12-10" y los cinco chips
"3 d".

### Y la corrida se dispara desde la web

No se pasó ningún token por el chat (el `gho_...` que se filtró antes sigue
siendo un riesgo abierto). El paso a paso para dispararla a mano está en
`dist/revision/DISPARAR_CORRIDA.md`:

<https://github.com/Jhonn1305/marketmax/actions/workflows/447551753>

Verificado que ese id corresponde a **"Actualizar precios"** y que el commit
`a0fc993` —el que está en `origin/master`— ya lleva el seed de `esquema.py` y el
corte de `build_paquete.py`. La opción "solo bajar catalogos" tiene que quedar
**desmarcada** o el paquete no se arma.

### Pendientes de esta sección

- El patrón de `limpiar_pruebas.py` no cubre usuarios con letras (`diagabc123`).
- El token `gho_...` filtrado sigue sin revocar.
- Falta la corrida para tener precios al 14.

---
