import sqlite3

c = sqlite3.connect(r"D:\Escritorio\MARKETMAX\db\marketmax.db")
print("productos", c.execute("select count(*) from products").fetchone()[0])
for r in c.execute("select store_id, count(*), sum(available) "
                   "from store_prices group by store_id"):
    print("  ", r)
print("history", c.execute("select count(*) from price_history").fetchone()[0])
print()
print("Nestle 90g (era 1887.30):")
for r in c.execute(
        "select p.name, sp.store_id, sp.price, sp.discount, sp.available "
        "from products p join store_prices sp on sp.ean=p.ean "
        "where p.ean='7613287529497'"):
    print("  ", r)
print()
print("Comparables:", c.execute(
    "select count(*) from products where quarantine=0").fetchone()[0])
print("Cuarentena :", c.execute(
    "select count(*) from products where quarantine=1").fetchone()[0])
print()
print("Los 3 rescatados del desplome:")
for ean in ("7798096210207", "7791249450840", "7791213087676"):
    for r in c.execute(
            "select p.name, sp.price, sp.available, sp.discount "
            "from products p join store_prices sp on sp.ean=p.ean "
            "where p.ean=? and sp.store_id='carrefour'", (ean,)):
        print("  ", r)
print()
print("Carrefour con descuento:")
print("  ", c.execute("select count(*) from store_prices where store_id="
                      "'carrefour' and discount is not null").fetchone()[0])
print("Carrefour con precio cargado:")
print("  ", c.execute("select count(*) from store_prices where store_id="
                      "'carrefour' and price is not null").fetchone()[0])
