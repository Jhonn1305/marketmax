## 25. `.exe` para la PC de mama (PyInstaller)

`utils\build_exe_cliente.py` arma `dist\MarketMax.exe` (**9,3 MB**), sin
dependencias: la PC destino **no necesita Python**.

```
python utils\build_exe_cliente.py
```

**Probado con `%PATH%` limpio** (solo `C:\Windows;C:\Windows\System32`, sin
Python ni git):

```
[1/2] Buscando datos nuevos...
  bajando datos-2026-12-07 ...
  3.5 MB recibidos
[2/2] Datos del 2026-12-07 (33,854 productos). Abriendo...
```

**`--onefile` y por qué los datos NO van junto al exe:** PyInstaller extrae a
`%TEMP%\_MEIxxxx` y **borra esa carpeta al salir**. Si los datos vivieran ahí,
el historial se perdería todos los días. Todo va a `%LOCALAPPDATA%\MarketMax`,
que no depende de dónde esté el exe.

### Firmar el exe: NO conviene

`Get-AuthenticodeSignature` del exe: `NotSigned`. Opciones reales:

| Opción | Costo | ¿Quita el aviso de Windows? |
|---|---|---|
| Autofirmado | Gratis | **No, empeora**: parece falsificación |
| Sigstore / cosign | Gratis | **No**: Windows no lo lee como firma |
| Azure Trusted Signing | ~US$10/mes | Sí, pero **solo EE.UU. y Canadá** para individuos |
| Certificado OV | US$150–300/año | Sí, necesita HSM o servicio en la nube |
| Certificado EV | US$300–700/año | Sí, y da reputación más rápido |

**Decisión: no firmar.** El exe se copia por USB/Drive, no se descarga: se
comprobó que **no tiene la marca de internet (MOTW)** que dispara SmartScreen.
Si Defender llega a marcarlo, se agrega una exclusión en la PC destino.

---
