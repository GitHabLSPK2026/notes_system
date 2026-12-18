import os
import sqlite3

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.environ.get("DATA_DIR", BASE_DIR)
os.makedirs(DATA_DIR, exist_ok=True)

DB_NAME = os.path.join(DATA_DIR, "notes.db")
UPLOAD_DIR = os.path.join(DATA_DIR, "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)


def get_db():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    with get_db() as conn:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS USER (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            login TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT DEFAULT 'user',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS NOTE (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            body TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            status TEXT DEFAULT 'active',
            is_hidden INTEGER DEFAULT 0,
            user_id INTEGER NOT NULL,
            FOREIGN KEY(user_id) REFERENCES USER(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS TAG (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            user_id INTEGER NOT NULL,
            FOREIGN KEY(user_id) REFERENCES USER(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS NOTE_TAG (
            note_id INTEGER NOT NULL,
            tag_id INTEGER NOT NULL,
            PRIMARY KEY(note_id, tag_id),
            FOREIGN KEY(note_id) REFERENCES NOTE(id) ON DELETE CASCADE,
            FOREIGN KEY(tag_id) REFERENCES TAG(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS ATTACHMENT (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            file_name TEXT NOT NULL,
            file_path TEXT NOT NULL,
            note_id INTEGER NOT NULL,
            FOREIGN KEY(note_id) REFERENCES NOTE(id) ON DELETE CASCADE
        );
        """)
        # безопасная миграция для уже существующей notes.db
        cols = [r["name"] for r in conn.execute("PRAGMA table_info(NOTE)").fetchall()]
        if "is_hidden" not in cols:
            conn.execute("ALTER TABLE NOTE ADD COLUMN is_hidden INTEGER DEFAULT 0")
        conn.commit()