# -*- coding: utf-8 -*-
import sqlite3

c = sqlite3.connect("D:/Escritorio/MARKETMAX/db/marketmax.db")
for nombre, sql in c.execute(
        "SELECT name, sql FROM sqlite_master WHERE type='table'").fetchall():
    print("=" * 60)
    print(nombre)
    print(sql)
