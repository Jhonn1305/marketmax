import sqlite3

DB = r"D:\Escritorio\MARKETMAX\db\marketmax.db"
con = sqlite3.connect(DB)
uid = [r[0] for r in con.execute("SELECT id FROM users WHERE username = 'mama'")]
for u in uid:
    con.execute("DELETE FROM watchlist WHERE user_id = ?", (u,))
    con.execute("DELETE FROM sessions WHERE user_id = ?", (u,))
    con.execute("DELETE FROM users WHERE id = ?", (u,))
con.commit()
print("usuarios restantes:", con.execute("SELECT COUNT(*) FROM users").fetchone()[0])
print("watchlist restante:", con.execute("SELECT COUNT(*) FROM watchlist").fetchone()[0])
