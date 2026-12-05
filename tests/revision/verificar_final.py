import sqlite3

c = sqlite3.connect(r"D:\Escritorio\MARKETMAX\db\marketmax.db")
print("=== productos ===")
print("  todos           :", c.execute("select count(*) from products").fetchone()[0])
print("  con nombre      :", c.execute(
    "select count(*) from products where name != 'Sin nombre'").fetchone()[0])
print("  sin nombre      :", c.execute(
    "select count(*) from products where name = 'Sin nombre'").fetchone()[0])

print("\n=== sin nombre guardados con EAN y precio ===")
for r in c.execute(
        "select p.ean, sp.store_id, sp.price from products p "
        "join store_prices sp on sp.ean = p.ean "
        "where p.name = 'Sin nombre' and sp.price is not null limit 4"):
    print("  ", r)

print("\n=== los que se muestran (lo que consulta la pagina) ===")
n = c.execute(
    "select count(*) from products p where p.quarantine = 0 "
    "and p.name != 'Sin nombre' "
    "and exists (select 1 from store_prices sp where sp.ean = p.ean "
    "            and sp.available = 1 and sp.price is not null)").fetchone()[0]
print("  filas visibles:", n)

print("\n=== centavos: los vinos que estaban 2 centavos abajo ===")
for r in c.execute(
        "select p.name, sp.store_id, sp.price from products p "
        "join store_prices sp on sp.ean = p.ean "
        "where p.name like 'Vino tinto Cabernet Reserva%'"):
    print("  ", r)

print("\n=== Nestle sigue bien ===")
for r in c.execute(
        "select sp.store_id, sp.price, sp.discount from store_prices sp "
        "where sp.ean = '7613287529497'"):
    print("  ", r)
