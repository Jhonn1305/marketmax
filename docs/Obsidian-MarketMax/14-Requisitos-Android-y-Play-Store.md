# 14 — Requisitos de Android y Play Store

> **Estado: solo documentación.** No se está implementando Android. Electron es Windows y no se puede subir a Play Store. Documentado el 21/12/2026.

## Punto de partida

- La app actual es Electron/HTML + backend Python (`MarketMax.exe`). Nada de eso corre en Android.
- Para Play Store hace falta una **app Android** (nativa o, como mínimo, un contenedor confiable como Capacitor) que consuma el catálogo público desde GitHub/API.
- Play Store es gratis solo hasta que se registra la cuenta: el alta del desarrollador tiene **cobro único de USD 25** y verificación de identidad.
- Si la condición es «todo siempre gratis», Play Store no es viable. Alternativas sin costo: **APK directo** (sideload) o **PWA** instalable desde el navegador.

## Cuenta de desarrollador

- Cuenta de Google Play Console con pago único de USD 25.
- Verificación de identidad y datos de contacto. Una cuenta de organización puede requerir D-U-N-S y verificación adicional.
- Las cuentas personales nuevas deben hacer una **prueba cerrada con al menos 12 testadores durante 14 días** antes de pedir acceso a producción.
- Datos fiscales/bancarios solo si hay ingresos por publicidad o ventas.

## Requisitos técnicos de la app

- Paquete Android con `applicationId` único y versión `versionCode`/`versionName`.
- Subir **Android App Bundle (`.aab`)**; Android 64 bits.
- Desde el 31/08/2026, apps y actualizaciones nuevas deben apuntar a **Android 16 / API 36 o superior**.
- Usar Play App Signing (recomendado/obligatorio para nuevo formato de entrega).
- Permisos mínimos justificados; sin permisos sensibles innecesarios.
- Funcionar sin conexión cuando la Play Store esté revisando: como mínimo, pantalla de error clara y contenido principal; revisar requisitos de conectividad si la app depende de red.
- Icono adaptable, splash, nombre, orientación y diseño para teléfonos; opcional tablet.

## Ficha y políticas de Play Console

- Listado: nombre, icono 512×512, gráfico destacado 1024×500, capturas de teléfono, descripción corta y completa, correo de contacto.
- **Política de privacidad** pública y accesible también dentro de la app.
- Clasificación de contenido (cuestionario) y declaración de público objetivo.
- **Anuncios:** declarar que la app contiene publicidad.
- **Data Safety:** declarar qué recopila y comparte la app y el SDK de anuncios (identificadores, datos de dispositivo, interacción, ubicación aproximada, etc.).
- Si hay creación de cuentas: acceso de revisores (cuenta de prueba), eliminación de cuenta dentro de la app y, si corresponde, por web.
- Si la app no tiene cuentas en la versión Play, declararlo así; los favoritos locales deben explicarse en privacidad.
- Permisos y APIs de Android conforme a las políticas de datos sensibles y permisos.

## Publicidad

- **AdMob** no cobra por integrarse; sí requiere cuenta y datos fiscales para cobrar.
- Configurar consentimiento de GDPR/UMP en EEE y cumplir políticas de anuncios; no usar anuncios engañosos, simulados o que bloqueen la compra.
- `app-ads.txt` en el sitio del desarrollador si corresponde.
- Si se apunta a niños/familias, hay políticas adicionales y anuncios restringidos; MarketMax normalmente va a público general.
- Contenido generado por scraping y uso de nombres/marcas: revisar términos de los supermercados y políticas de propiedad intelectual antes de publicar. Evitar logos ajenos sin permiso; los nombres de tienda como referencias informativas no son una autorización para usar sus marcas como propias.

## Arquitectura recomendada para una futura app Android

1. Catálogo público desde el Release actual (`datos.json`/API) mediante HTTP.
2. Pantalla principal HTML/UI existente adaptada o nativa; primera versión **invitado** con favoritos locales.
3. No meter el `MarketMax.exe`, `cuentas.json` ni SQLite de Windows en Android.
4. Cuentas sincronizadas y alertas se agregan después con API autenticada en Worker/D1 u otro backend.
5. **Developer** no se publica como segunda app duplicada: build interno, sideload o pista de pruebas.

## Referencias oficiales

- [Cuenta de desarrollador de Google Play](https://support.google.com/googleplay/android-developer/answer/6112435)
- [Requisitos de pruebas para cuentas personales](https://support.google.com/googleplay/android-developer/answer/14151465)
- [Nivel de API objetivo de Google Play](https://developer.android.com/google/play/requirements/target-sdk)
- [Formulario de seguridad de datos](https://support.google.com/googleplay/android-developer/answer/10787469)
- [Políticas de AdMob](https://support.google.com/admob/answer/6128543)

## Lo que no se hizo

- No se creó cuenta Play Console.
- No se inició proyecto Android, Capacitor ni PWA.
- No se implementó publicidad.
- No se publicó nada en Play Store.
