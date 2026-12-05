"""Verificacion del refresco de promos de VEA."""
import json

ANTES = r"D:\Escritorio\MARKETMAX\VEA\vea_antes_promos.jsonl"
AHORA = r"D:\Escritorio\MARKETMAX\VEA\vea_catalogo_v4.jsonl"
EAN_GORRO = "38573330"

antes = [json.loads(l) for l in open(ANTES, encoding="utf-8")]
ahora = [json.loads(l) for l in open(AHORA, encoding="utf-8")]

def con_dto(fs):
    return sum(1 for f in fs if f.get("discount"))

print("=" * 70)
print("CONTEO")
print("=" * 70)
print(f"  productos         : {len(antes)} -> {len(ahora)}")
print(f"  con discount antes: {con_dto(antes)}")
print(f"  con discount ahora: {con_dto(ahora)}")
print(f"  difference        : {con_dto(ahora) - con_dto(antes):+d}")

# price no se toca nunca
cambios = sum(1 for a, b in zip(antes, ahora) if a.get("price") != b.get("price"))
print(f"  price cambiados   : {cambios}  <- tiene que ser 0")

print("\n" + "=" * 70)
print("EL GORRO URB (el del reclamo)")
print("=" * 70)
for nombre, fs in (("ANTES", antes), ("AHORA", ahora)):
    f = next((x for x in fs if x.get("ean") == EAN_GORRO), None)
    if f:
        print(f"  {nombre}: price={f.get('price')} "
              f"final={f.get('price_final')} "
              f"desc={f.get('discount')} "
              f"promo={str(f.get('promo_name'))[:30]}")

print("\n" + "=" * 70)
print("CUANTOS PERDIERON EL DESCUENTO (vencidas)")
print("=" * 70)
por_ean_a = {f.get("ean"): f for f in antes}
vencidas = []
for f in ahora:
    a = por_ean_a.get(f.get("ean"))
    if a and a.get("discount") and not f.get("discount"):
        vencidas.append((a.get("name"), a.get("price"),
                         a.get("price_final"), a.get("discount")))
print(f"  perdieron el descuento: {len(vencidas)}")
for n, p, pf, d in vencidas[:12]:
    print(f"    {str(n)[:40]:<40} price={p:>9,.0f} final={pf or 0:>9,.2f} {d}")

print("\n" + "=" * 70)
print("CUANTOS GANARON DESCUENTO NUEVO")
print("=" * 70)
nuevas = [f for f in ahora
          if f.get("discount")
          and not (por_ean_a.get(f.get("ean")) or {}).get("discount")]
print(f"  descuentos nuevos: {len(nuevas)}")
for f in nuevas[:8]:
    print(f"    {str(f.get('name'))[:40]:<40} price={f.get('price'):>9,.0f} "
          f"final={f.get('price_final') or 0:>9,.2f} {f.get('discount')}")
