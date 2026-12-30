
import sqlite3
from pathlib import Path

# Database location
DB_PATH = Path("questions/questions.db")

# Create database folder if it does not exist
DB_PATH.parent.mkdir(parents=True, exist_ok=True)

# Connect to SQLite database
conn = sqlite3.connect(DB_PATH)

# Create questions table
conn.execute("""
CREATE TABLE IF NOT EXISTS questions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    question TEXT NOT NULL,
    category TEXT NOT NULL,
    used INTEGER DEFAULT 0,
    used_at TEXT
)
""")

# Create daily publishing record table
conn.execute("""
CREATE TABLE IF NOT EXISTS daily_posts (
    post_date TEXT PRIMARY KEY,
    question_id INTEGER NOT NULL
)
""")

conn.commit()
conn.close()

print("Database created successfully!")
