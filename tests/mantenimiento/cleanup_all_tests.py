import sqlite3

DB = r"D:\Escritorio\Workstation\MARKETMAX\db\marketmax.db"
con = sqlite3.connect(DB)
for name in ("pruebatunel", "testkoyeb", "mama"):
    ids = [r[0] for r in con.execute("SELECT id FROM users WHERE username = ?", (name,))]
    for u in ids:
        con.execute("DELETE FROM watchlist WHERE user_id = ?", (u,))
        con.execute("DELETE FROM sessions WHERE user_id = ?", (u,))
        con.execute("DELETE FROM users WHERE id = ?", (u,))
    if ids:
        print(f"borrado: {name}")
con.commit()
print("usuarios:", con.execute("SELECT COUNT(*) FROM users").fetchone()[0])
print("watchlist:", con.execute("SELECT COUNT(*) FROM watchlist").fetchone()[0])
