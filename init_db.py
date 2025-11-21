from db import get_db

def init_database():
    db = get_db()
    cursor = db.cursor()

    # ---------------------------
    # USERS TABLE
    # ---------------------------
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL,
        role TEXT CHECK(role IN ('Admin', 'Gardener')) NOT NULL
    );
    """)

    # ---------------------------
    # GARDENING TIPS
    # ---------------------------
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS gardening_tips (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        content TEXT NOT NULL,
        image TEXT,
        timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
    );
    """)

    # ---------------------------
    # FAVORITES
    # ---------------------------
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS favorites (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        tip_id INTEGER NOT NULL,
        timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE,
        FOREIGN KEY(tip_id) REFERENCES gardening_tips(id) ON DELETE CASCADE,
        UNIQUE(user_id, tip_id) 
    );
    """)

    # ---------------------------
    # COMMENTS
    # ---------------------------
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS comments (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        upload_id INTEGER NOT NULL,
        comment TEXT NOT NULL,
        timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE,
        FOREIGN KEY(upload_id) REFERENCES uploads(id) ON DELETE CASCADE
    );
    """)

    # ---------------------------
    # UPLOADS
    # ---------------------------
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS uploads (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,       
        image TEXT NOT NULL,
        description TEXT,
        timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
    );
    """)

    db.commit()
    db.close()


if __name__ == "__main__":
    init_database()
    print("Database initialized successfully!")
