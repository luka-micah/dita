import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).parent / "data" / "careers.db"

conn = sqlite3.connect(DB_PATH)
c = conn.cursor()

# Add columns if they don't already exist
try:
    c.execute("ALTER TABLE logs ADD COLUMN student_level TEXT")
    print("✅ Added 'student_level' column.")
except sqlite3.OperationalError:
    print("ℹ️ 'student_level' column already exists.")

try:
    c.execute("ALTER TABLE logs ADD COLUMN academic_track TEXT")
    print("✅ Added 'academic_track' column.")
except sqlite3.OperationalError:
    print("ℹ️ 'academic_track' column already exists.")

conn.commit()
conn.close()
print("✅ Migration completed successfully.")
