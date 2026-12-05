import sqlite3

c = sqlite3.connect(r"D:\Escritorio\MARKETMAX\db\marketmax.db")

print("=" * 70)
print("PACK KREA en la base")
print("=" * 70)
for r in c.execute(
        "select sp.store_id, sp.price, sp.discount, sp.available "
        "from store_prices sp where sp.ean = '7800155655017'"):
    print("  ", r)

print("\n" + "=" * 70)
print("Jumbo: cuantos con descuento")
print("=" * 70)
for r in c.execute(
        "select count(*), sum(case when discount is not null then 1 else 0 end) "
        "from store_prices where store_id = 'jumbo'"):
    print(f"  total {r[0]} | con descuento {r[1]}")

print("\n" + "=" * 70)
print("Nestle Carrefour (control)")
print("=" * 70)
for r in c.execute(
        "select store_id, price, discount from store_prices "
        "where ean = '7613287529497'"):
    print("  ", r)

print("\n" + "=" * 70)
print("Totales")
print("=" * 70)
print("  productos :", c.execute(
    "select count(*) from products where name != 'Sin nombre'").fetchone()[0])
