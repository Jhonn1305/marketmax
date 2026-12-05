import sqlite3

c = sqlite3.connect(r"D:\Escritorio\MARKETMAX\db\marketmax.db")

print("=" * 70)
print("GORRO URB en la base")
print("=" * 70)
for r in c.execute(
        "select store_id, price, discount, available from store_prices "
        "where ean = '38573330'"):
    print("  ", r)

print("\n" + "=" * 70)
print("VEA: con descuento")
print("=" * 70)
r = c.execute(
    "select count(*), sum(case when discount is not null then 1 else 0 end) "
    "from store_prices where store_id = 'vea'").fetchone()
print(f"  total {r[0]} | con descuento {r[1]}")

print("\n" + "=" * 70)
print("Controles")
print("=" * 70)
for ean, nom in (("7613287529497", "Nestle Carrefour"),
                 ("7800155655017", "Pack KREA Jumbo")):
    print(f"  {nom}:")
    for r in c.execute(
            "select store_id, price, discount from store_prices where ean = ?",
            (ean,)):
        print("    ", r)
