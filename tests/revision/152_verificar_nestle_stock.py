import sqlite3

c = sqlite3.connect(r"D:\Escritorio\MARKETMAX\db\marketmax.db")
print("=" * 70)
print("NESTLE SEMI AMARGO 25g (el reportado)")
print("=" * 70)
for r in c.execute(
        "select store_id, price, discount, available from store_prices "
        "where ean = '8445291565364'"):
    print("  ", r)

print("\n" + "=" * 70)
print("CARREFOUR con stock")
print("=" * 70)
r = c.execute(
    "select count(*), sum(available) from store_prices "
    "where store_id = 'carrefour'").fetchone()
print(f"  total={r[0]}  con_stock={r[1]}")

print("\n" + "=" * 70)
print("Controles")
print("=" * 70)
for ean, nom in (("7613287529497", "Nestle Carrefour 90g"),
                 ("7800155655017", "Pack KREA Jumbo"),
                 ("38573330", "Gorro VEA")):
    print(f"  {nom}:")
    for r in c.execute(
            "select store_id, price, discount, available from store_prices "
            "where ean = ?", (ean,)):
        print("    ", r)

print("\n" + "=" * 70)
print("Visibles en la pagina")
print("=" * 70)
print("  ", c.execute(
    "select count(*) from products p where p.quarantine = 0 "
    "and p.name != 'Sin nombre' "
    "and exists (select 1 from store_prices sp where sp.ean = p.ean "
    "            and sp.available = 1 and sp.price is not null)").fetchone()[0])
