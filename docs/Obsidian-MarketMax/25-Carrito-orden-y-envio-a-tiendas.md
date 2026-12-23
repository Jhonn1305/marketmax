# 25 — Carrito, orden de compra y envío a tiendas

> Documento de diseño. Lo que existe hoy se ejecuta en la app; lo marcado como propuesta **no está implementado todavía**.

## 1. Cómo se arma un carrito hoy

1. Abrir MarketMax e iniciar sesión (los invitados pueden comparar, pero no guardar compras).
2. Buscar o filtrar un producto. En tarjetas: botón **+ Agregar**. En la vista lista: botón 🛒 de la fila.
3. El producto entra al carrito de la cuenta. El carrito se guarda solo en `cuentas.json`, estado `carrito`.
4. La bolsa/tienda de cada ítem queda asociada al producto. En la cabecera, **Carrito** muestra la cantidad.
5. Abrir **Carrito**:
   - pestaña **Carrito**: ítems, cantidades, totales y bolsas;
   - pestaña **Detalle**: ahorro estimado, comparación de supers y reparto sugerido por tienda;
   - botón **Guardar compra**: registra la compra en Historial y pasa los ítems a Bandeja para asignarles lista del inventario. No vacía el carrito hasta completar ese paso.
6. Si se cierra la app, el carrito ya quedó persistido en la cuenta.

## 2. Qué significa “enviar el carrito a las páginas web”

No existe un estándar ni una API pública común para que un carrito externo se convierta en el carrito real de VEA, COTO, Jumbo, Carrefour o Átomo. Cada tienda usa su propia sesión, cookies, stock y promociones. Automatizar el checkout con un navegador plantea:

- riesgo alto de romperse por captcha, cambios de HTML o protección anti-bot;
- necesidad de credenciales y sesiones de la tienda dentro de MarketMax (riesgo de seguridad);
- posibles incumplimientos de términos de uso;
- problemas si el precio, stock o promo cambian entre armar el carrito y pagar.

Por eso la app debe **preparar el pedido**, no prometer que el carrito de la tienda quede cargado solo.

## 3. Propuesta segura por fases

### Fase 1 — exportar y abrir (no requiere API de tiendas)

Agregar en la pestaña **Carrito**:

- **Copiar pedido**: texto agrupado por tienda con producto, EAN, cantidad, precio unitario, subtotal, link y total. Sirve para WhatsApp, notas o pedido telefónico.
- **Exportar CSV/JSON**: archivo con el mismo detalle, una fila por ítem.
- **Abrir en tiendas**: para cada tienda seleccionada, abrir sus links de producto en el navegador (uno por uno o una pestaña por tienda) para que el usuario los agregue manualmente.
- **Guardar orden armada**: guardar una copia del pedido sin registrarla todavía como compra.

No se automatiza clic en “Agregar al carrito” de la tienda; solo se abren los links oficiales que ya trae el catálogo.

### Fase 2 — orden de compra con estado

Nueva entidad por cuenta: `ordenes_armadas`, separada de `carrito`, `compras` y `bandeja`.

Campos mínimos:

```json
{
  "id": "ord-20261222-0001",
  "created_at": "2026-12-22T12:00:00-03:00",
  "estado": "armada",
  "items": [
    {
      "ean": "7792410779357",
      "nombre": "Aperitivo Ramazzotti Rosato 700 Ml",
      "cantidad": 1,
      "tienda": "carrefour",
      "precio_unitario": 9983.2,
      "subtotal": 9983.2,
      "link": "https://www.carrefour.com.ar/.../p"
    }
  ],
  "total": 9983.2,
  "ahorro_estimado": 0,
  "notas": "",
  "origen": "carrito"
}
```

- Estados: `armada`, `enviada`, `comprada`, `cancelada`.
- Al guardar, congelar precios y links del momento; la orden no cambia si el catálogo cambia después.
- Mostrar la orden armada en una pestaña o sección del carrito con acciones **Copiar**, **Exportar**, **Abrir tiendas**, **Marcar como comprada**.
- **Marcar como comprada** convierte la orden en `compras` y lleva los ítems a Bandeja, igual que el flujo actual de Guardar compra.
- Sincronizar esta colección por el outbox y `sync_master.py`; agregar migración y vacío en cuentas nuevas.

### Fase 3 — integración opcional con tiendas

Solo hacerla por tienda y con consentimiento explícito:

- **VTEX (VEA/Jumbo/Carrefour):** existen APIs de carrito, pero requieren `orderFormId`, cookie de sesión y vendedor; el contrato puede cambiar y no garantiza precio final. Sirve más para “abrir checkout” que para automatizar compra.
- **COTO:** su Constructor no es un carrito; habría que usar la web, hoy devuelve 503 desde nuestras IPs.
- **Átomo (PrestaShop):** carrito por formulario/sesión; automatizable con navegador, frágil.
- **Recomendación:** no integrar checkout automático hasta tener API oficial o acuerdo; empezar por exportar/abrir y orden armada.

## 4. Criterios de aceptación para Fase 1

- Desde el carrito, **Copiar pedido** copia texto completo y confirma que se copió.
- **Exportar CSV** incluye ítems, tienda, cantidad, precio, subtotal y total.
- **Abrir tiendas** abre solo links oficiales `https://` en pestañas; nunca ejecuta compras ni pide credenciales de tienda.
- **Guardar orden** crea un registro con ID, fecha, ítems congelados y estado; se puede ver después aunque el carrito se vacíe.
- La orden sobrevive reiniciar la app (estado en `cuentas.json`) y no se confunde con el historial de compras.
- Android puede reutilizar exactamente los mismos datos y acciones de exportar/abrir; el checkout queda para la web de cada tienda.

## 5. Seguridad y privacidad

- No almacenar usuarios, contraseñas ni tokens de las tiendas.
- No enviar datos del pedido a terceros sin acción explícita del usuario.
- El texto exportado incluye productos, precios y links; no incluye código de acceso ni sesión.
- Confirmar antes de marcar una orden como comprada; conservar el historial previo.
