"""SQLite storage: users + saved projects."""
import sqlite3, pathlib
DB = pathlib.Path(__file__).parent / "plan2reality.db"

def conn():
    c = sqlite3.connect(DB); c.row_factory = sqlite3.Row
    return c

def init():
    with conn() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, name TEXT, email TEXT UNIQUE, pw TEXT,
            created TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS projects(id INTEGER PRIMARY KEY, user_id INTEGER, name TEXT, plan TEXT, image TEXT,
            created TEXT DEFAULT CURRENT_TIMESTAMP);""")
