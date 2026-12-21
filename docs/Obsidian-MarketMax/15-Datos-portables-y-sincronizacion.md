# 15 — Electron portable: datos incrementales y sincronización

> Requisito acordado el 21/12. **Implementado en 1.1.3.** El catálogo liviano, los deltas, el historial bajo demanda, el outbox, el Worker y el agente maestro funcionan. En vez de D1 se usa un repo privado `Jhonn1305/marketmax-sync` como buzón durable. Ver [[18-Catalogo-incremental-y-autoactualizador]] y [[17-Electron-portable-1.0.0]]. El paquete portable no lleva la base de datos completa.

## Objetivos

- App portable liviana: sin `marketmax.db` ni historial completo embebido.
- Primera apertura: descargar snapshot actual; después: solo cambios diarios.
- Historial: dibujar la trayectoria del producto bajo demanda, sin acumular toda la historia local.
- Favoritos, alertas, listas, carrito, compras, configuración, manuales y bandeja: guardar localmente y encolar cada cambio para la base maestra.
- Tolerar que la PC maestra esté apagada: la cola espera y se sincroniza cuando vuelva.
- El catálogo y las actualizaciones de la app viajan por GitHub Releases; los datos personales nunca al repo público.

## Separación de responsabilidades

| Dato | Fuente de verdad | Copia en la app | Tamaño/localización |
|---|---|---|---|
| Catálogo actual | PC maestra → GitHub Release | Snapshot reemplazable | Caché desechable, p. ej. `%APPDATA%\MarketMax\cache\catalog\` |
| Deltas de precios | PC maestra → GitHub Release | Se aplican y se descartan los viejos | Solo archivo actual; no crece como base |
| Historial de precios | `price_history` de la base maestra | Solo el de productos consultados, con vencimiento | Caché por EAN, no una base completa |
| Favoritos, listas, alertas, carrito, compras, bandeja, manuales, locales, configuración | Cuenta local + base maestra | Store local + outbox | `%APPDATA%\MarketMax\data\` |
| Cola de cambios | Base maestra/Worker (D1) | Outbox persistente por cuenta | Pequeña, acotada y con acuses |
| Cuentas y contraseñas | `cuentas.json` de la PC/instalación | Sesión local | No entra en el release público |

La base maestra conserva lo completo. El portable conserva lo necesario para abrir, operar offline y mostrar el precio actual.

## Publicación incremental del catálogo

Propuesta de artefactos por fecha (`datos-YYYY-MM-DD`):

```text
manifest.json
catalog-base-YYYY-MM-DD.json.gz       # alta inicial o recuperación
catalog-delta-YYYY-MM-DD.jsonl.gz     # solo productos/precios cambiados desde la versión anterior
history-delta-YYYY-MM-DD.jsonl.gz     # solo observaciones nuevas o corregidas
```

El manifiesto debe incluir:

- `schema_version`, `from_version`, `to_version`, `generated_at`;
- lista de archivos con tamaño, SHA-256 y firma Ed25519;
- `min_app_version`;
- tombstones (bajas) y `base_version` necesaria.

Reglas:

1. Si no hay caché o el schema cambió: bajar el **snapshot base**.
2. Si hay caché: buscar delta; si el hueco de versiones es demasiado grande, bajar un snapshot base nuevo.
3. Aplicar en una transacción temporal; si falla la verificación, conservar la versión anterior.
4. Reemplazar la caché actual; borrar deltas viejos. No se acumulan releases en disco.
5. Si no hay red: usar el último snapshot válido y mostrar la fecha de actualización.
6. El catálogo nunca viaja dentro del `.exe` portable; se pide después de instalar/abrir.

El snapshot base actual pesa ~5 MB comprimido. La app no embebe el HTML de 55,5 MB con los datos; el render parte de archivos descargados.

## Historial y gráfico bajo demanda

- La base maestra conserva toda la serie diaria por EAN/súper.
- La app pide el historial del EAN al abrir **Ver más**; no lo guarda para siempre.
- Cache local por producto con vencimiento, por ejemplo 12–24 h; si se cierra el detalle se puede descartar.
- Actualización diaria: el `history-delta` solo trae observaciones nuevas o corregidas; la app aplica las del producto consultado y conserva el resto en la base maestra.
- Se puede conservar un resumen por producto (mínimo, máximo, variación) sin guardar todos los puntos.
- Mostrar el gráfico solo si hay datos suficientes. Inspirado en [[16-Revision-ratoneando-go]]: mínimo ~5 observaciones y ~14 días de antigüedad; si no, no inventar “histórico”.
- Puntos diarios por producto/super, con la última observación arrastrada a días sin cambio. Guardar cambios y un latido diario para distinguir “sin cambio” de “sin datos”.
- Descartar lecturas anómalas (por ejemplo >3x contra el precio anterior) hasta confirmar tres veces; registrar el motivo.
- Los links, nombre y precio actual pueden venir en el snapshot; el gráfico se pide solo al abrir la ficha.

## Datos locales del usuario y outbox

Cada mutación de la UI debe hacer, en una transacción local:

1. Guardar el estado nuevo (JSON atómico temp → rename, o SQLite local).
2. Agregar un evento a `outbox` con `event_id` UUID, `device_id`, `account_id`, `kind`, `entity_id`, `op`, `payload`, `client_ts`, `base_revision`.
3. Responder a la UI sin esperar red.

El sincronizador:

- envía lotes al Worker autenticado (`/sync/push`) con idempotency key;
- reintenta con backoff exponencial mientras la PC maestra/Worker no confirme;
- borra de la cola solo lo confirmado (ack + revisión maestra);
- si llega una revisión distinta, baja los cambios del servidor (`/sync/pull`) y los aplica antes de seguir;
- al cerrarse la app conserva la cola en `%APPDATA%\MarketMax\data\outbox\` (no dentro de la carpeta portable).

Tipos de operación recomendados:

- favoritos/listas: `add_item`, `remove_item`, `rename_list`, `create_list`, `delete_list` (sets idempotentes);
- alertas: `set_alert(ean, on|off)`, `ack_notification(id)`;
- carrito: `add`, `set_qty`, `remove`, `clear`; compras y bandeja: append-only con UUID;
- inventario (`inv_super`), locales/manuales y configuración: `put_entity` con revisión;
- secretos/contraseñas: no viajan en el outbox; tienen un flujo de autenticación aparte.

## Sincronización con la base maestra

Recomendado:

- **Worker de Cloudflare + D1** como buzón durable; la PC maestra (Developer) consulta ese buzón cada pocos minutos o mantiene WebSocket. Los datos de la PC maestra solo son accesibles por HTTPS autenticado.
- Cada dispositivo/usuario tiene un token revocable; el token se obtiene con un enrolamiento hecho desde la PC maestra o un login autorizado. No se guarda la contraseña en la app ni se usa el `username` como secreto.
- La PC maestra valida, aplica en una transacción SQLite y devuelve `ack` con `master_revision`. El cliente marca esos eventos como entregados.
- Si la PC maestra está apagada, los clientes siguen encolando; D1 retiene. Cuando vuelve, aplica y confirma.
- **GitHub** sigue siendo la conexión para Releases, catálogo y actualizaciones (y Actions puede publicar los deltas). **No** se escribe el estado personal en un repo público ni se incrustan tokens de GitHub en la app. Si el usuario exige usar GitHub como transporte, solo sería aceptable en un repo privado cifrado, con token de mínimo privilegio en el Worker, nunca en el cliente.

## Conflictos y consistencia

- Un solo escritor por cuenta en la PC maestra; los clientes envían operaciones, no el archivo completo.
- LWW por entidad/campo con `updated_at` del cliente y revisión del servidor; las altas y bajas de sets son idempotentes.
- Compras y movimientos de bandeja son append-only; nunca se sobreescriben por un estado viejo.
- Si dos dispositivos cambian lo mismo, el servidor gana y el cliente que perdió recibe la versión canónica; mostrar aviso si se descartó un cambio.
- Guardar tombstones para borrados de listas/favoritos.
- Pruebas: offline total, reintento duplicado, dos dispositivos, cola atascada, corte a mitad de envío, recuperación desde snapshot.

## Implementación pendiente

1. Generador de snapshot/deltas en Actions y manifiesto firmado.
2. Capa de caché de catálogo en Electron y endpoints equivalentes a `/api/products`, `/api/history`, links.
3. Store local de usuarios con outbox y migración desde el `cuentas.json` actual.
4. Worker/D1 y agente sincronizador en la PC maestra; panel Developer para ver la cola y los acuses.
5. Pruebas de conflicto, offline y tamaño: el portable no debe superar el catálogo actual de ~5 MB comprimido **incluyendo la caché inicial**.

Nada de esto está implementado o medido todavía. Es la especificación para el futuro prototipo Electron.
