import sqlite3
from pathlib import Path

# Path to the database file inside /database/ folder
DB_PATH = Path(__file__).resolve().parent / "database" / "gardening.db"

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn
