import sqlite3

c = sqlite3.connect(r"D:\Escritorio\MARKETMAX\db\marketmax.db")
print("productos_todos :", c.execute("select count(*) from products").fetchone()[0])
print("con_nombre      :", c.execute(
    "select count(*) from products where name != 'Sin nombre'").fetchone()[0])
print("sin_nombre      :", c.execute(
    "select count(*) from products where name = 'Sin nombre'").fetchone()[0])
print("cuarentena      :", c.execute(
    "select count(*) from products where quarantine = 1").fetchone()[0])
print("history         :", c.execute("select count(*) from price_history").fetchone()[0])
print()
for r in c.execute("select store_id, count(*), sum(available) "
                   "from store_prices group by store_id order by store_id"):
    print(f"  {r[0]:<10} total={r[1]:<6} con_stock={r[2]}")
vis = c.execute(
    "select count(*) from products p where p.quarantine = 0 "
    "and p.name != 'Sin nombre' "
    "and exists (select 1 from store_prices sp where sp.ean = p.ean "
    "            and sp.available = 1 and sp.price is not null)").fetchone()[0]
comp = c.execute(
    "select count(*) from (select sp.ean from store_prices sp "
    "join products p on p.ean = sp.ean "
    "where sp.price is not null and p.name != 'Sin nombre' "
    "group by sp.ean having count(*) >= 2)").fetchone()[0]
print()
print("visibles     :", vis)
print("comparables  :", comp)
