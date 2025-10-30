# db.py
import sqlite3
from pathlib import Path
import logging

# ----------------------------
# Database setup
# ----------------------------
DB_PATH = Path(__file__).parent / "data" / "careers.db"
DB_PATH.parent.mkdir(exist_ok=True)

def connect():
    """Create and return a connection to the database."""
    return sqlite3.connect(DB_PATH, check_same_thread=False)


def init_db():
    """Create tables if they do not exist."""
    conn = connect()
    c = conn.cursor()

    # Career table
    c.execute("""
        CREATE TABLE IF NOT EXISTS careers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            category TEXT NOT NULL,
            title TEXT NOT NULL,
            description TEXT
        )
    """)

    # Logs table (includes level & track for analytics)
    c.execute("""
        CREATE TABLE IF NOT EXISTS logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            question TEXT,
            response TEXT,
            source TEXT,
            student_level TEXT,
            academic_track TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    conn.commit()
    conn.close()
    logging.info("✅ Database initialized successfully.")


# ----------------------------
# Career functions
# ----------------------------
def insert_career(category, title, description):
    """Insert a new career record if it doesn't already exist."""
    conn = connect()
    c = conn.cursor()
    c.execute("""
        INSERT OR IGNORE INTO careers (category, title, description)
        VALUES (?, ?, ?)
    """, (category, title, description))
    conn.commit()
    conn.close()


def fetch_all_careers():
    """Return all careers grouped by category."""
    conn = connect()
    c = conn.cursor()
    c.execute("SELECT category, title, description FROM careers ORDER BY category, title")
    rows = c.fetchall()
    conn.close()

    careers = {}
    for cat, title, desc in rows:
        careers.setdefault(cat, []).append((title, desc))
    return careers


def search_career(keyword):
    """Search for a career based on keyword (case-insensitive)."""
    conn = connect()
    c = conn.cursor()
    c.execute("""
        SELECT category, title, description
        FROM careers
        WHERE LOWER(title) LIKE ? OR LOWER(description) LIKE ?
        LIMIT 1
    """, (f"%{keyword.lower()}%", f"%{keyword.lower()}%"))
    result = c.fetchone()
    conn.close()
    return result


# ----------------------------
# Logging functions
# ----------------------------
def log_interaction(question, response, source, student_level=None, academic_track=None):
    """Record user interactions and AI/local responses with context."""
    try:
        conn = connect()
        c = conn.cursor()
        c.execute("""
            INSERT INTO logs (question, response, source, student_level, academic_track, created_at)
            VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
        """, (question, response, source, student_level, academic_track))
        conn.commit()
        conn.close()
        logging.info(f"💾 Log added: {source} | Level={student_level} | Track={academic_track}")
    except Exception as e:
        logging.error(f"❌ Failed to log interaction: {e}")


def fetch_logs(limit=100):
    """Fetch recent logs for analytics or review."""
    conn = connect()
    c = conn.cursor()
    c.execute("""
        SELECT question, response, source, created_at
        FROM logs
        ORDER BY created_at DESC
        LIMIT ?
    """, (limit,))
    rows = c.fetchall()
    conn.close()
    return rows


# ----------------------------
# Optional: populate demo data
# ----------------------------
def populate_sample_data():
    """Seed the database with sample career options (for school testing)."""
    conn = connect()
    c = conn.cursor()
    c.execute("SELECT COUNT(*) FROM careers")
    count = c.fetchone()[0]
    if count > 0:
        conn.close()
        return

    sample_careers = [
        ("Science", "Medicine", "Doctors diagnose and treat patients. Requires Biology, Chemistry, and Physics."),
        ("Science", "Engineering", "Engineers design and build systems or infrastructure. Requires Math and Physics."),
        ("Arts", "Law", "Lawyers interpret and apply laws. Requires Literature, Government, and English."),
        ("Arts", "Mass Communication", "Journalists and broadcasters share information with the public."),
        ("Commercial", "Accounting", "Accountants manage and analyze financial records. Requires Math and Economics."),
        ("Commercial", "Business Administration", "Focuses on managing businesses efficiently."),
    ]

    c.executemany("INSERT INTO careers (category, title, description) VALUES (?, ?, ?)", sample_careers)
    conn.commit()
    conn.close()
    logging.info("✅ Sample career data populated successfully.")


# ----------------------------
# Initialize on first run
# ----------------------------
if __name__ == "__main__":
    init_db()
    populate_sample_data()
    print("Database initialized and sample data added successfully! ✅")
