
import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).parent
DB_PATH = BASE_DIR / "questions" / "questions.db"

conn = sqlite3.connect(DB_PATH)
cursor = conn.cursor()

# Check existing columns
cursor.execute("PRAGMA table_info(daily_posts)")
columns = [column[1] for column in cursor.fetchall()]

# Add missing columns
if "status" not in columns:
    cursor.execute("""
    ALTER TABLE daily_posts
    ADD COLUMN status TEXT DEFAULT 'sent'
    """)

if "message_id" not in columns:
    cursor.execute("""
    ALTER TABLE daily_posts
    ADD COLUMN message_id TEXT
    """)

if "error" not in columns:
    cursor.execute("""
    ALTER TABLE daily_posts
    ADD COLUMN error TEXT
    """)

if "reserved" not in [
    column[1] for column in cursor.execute(
        "PRAGMA table_info(questions)"
    ).fetchall()
]:
    cursor.execute("""
    ALTER TABLE questions
    ADD COLUMN reserved INTEGER DEFAULT 0
    """)

conn.commit()
conn.close()

print("Database updated successfully!")
