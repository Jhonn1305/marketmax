import sqlite3

c = sqlite3.connect(r"D:\Escritorio\MARKETMAX\db\marketmax.db")
print("=== vinos: se subieron los centavos? ===")
for r in c.execute(
        "select p.name, sp.store_id, sp.price from products p "
        "join store_prices sp on sp.ean = p.ean "
        "where p.name like '%Cabernet Reserva%' "
        "   or p.name like '%Malbec Nave%' "
        "   or p.name like '%Salentein Brut%' "
        "   or p.name like '%Malbec Tierra del F%' "
        "   or p.name like '%cabernet franc Sale%'"):
    print("  ", r)

print("\n=== cuantos pares quedaron a menos de 5 centavos ===")
n = c.execute(
    "select count(*) from ("
    "  select ean from store_prices "
    "  where available=1 and price is not null "
    "  group by ean having count(*)>=2 "
    "     and max(price) - min(price) < 0.05 and max(price) != min(price))"
).fetchone()[0]
print("  pares con diferencia de centavos:", n)

print("\n=== ejemplo de filas centavo-igualadas ===")
for r in c.execute(
        "select ean, store_id, price from store_prices "
        "where ean in (select ean from store_prices where store_id='carrefour' "
        "              and price in (9433.33,4419.33,12133.33,8000.0,16733.33)) "
        "order by ean"):
    print("  ", r)
