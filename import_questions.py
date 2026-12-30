
import json
import sqlite3
from pathlib import Path

# File locations
BASE_DIR = Path(__file__).parent
JSON_PATH = BASE_DIR / "questions" / "questions.json"
DB_PATH = BASE_DIR / "questions" / "questions.db"

# Read questions from JSON
with open(JSON_PATH, "r", encoding="utf-8") as file:
    questions = json.load(file)

# Connect to database
conn = sqlite3.connect(DB_PATH)
cursor = conn.cursor()

# Prevent duplicate questions
cursor.execute("""
CREATE UNIQUE INDEX IF NOT EXISTS idx_unique_question
ON questions(question)
""")

added = 0
skipped = 0

# Import questions
for item in questions:
    question = item["question"].strip()
    category = item["category"].strip()

    if not question or not category:
        skipped += 1
        continue

    cursor.execute("""
    INSERT OR IGNORE INTO questions (question, category)
    VALUES (?, ?)
    """, (question, category))

    if cursor.rowcount > 0:
        added += 1
    else:
        skipped += 1

conn.commit()
conn.close()

print("Import completed!")
print(f"Added: {added}")
print(f"Skipped: {skipped}")
