"""Ma'lumotlar bazasi bilan ishlash (SQLite)."""
import sqlite3
from contextlib import contextmanager
from pathlib import Path

# Render/Railway da /data papkasi persistent, lokal da shu kod yonida
import os
_data_dir = Path(os.environ.get("DATA_DIR", Path(__file__).parent))
_data_dir.mkdir(parents=True, exist_ok=True)
DB_PATH = _data_dir / "zavod.db"


@contextmanager
def db():
    """Bazaga ulanish: xatosiz bo'lsa saqlaydi, xato bo'lsa qaytaradi, oxirida yopadi."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db():
    """Dastur birinchi marta ishga tushganda jadvallarni yaratadi."""
    with db() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                username      TEXT NOT NULL UNIQUE,
                zavod_nomi    TEXT NOT NULL,
                salt          TEXT NOT NULL,
                password_hash TEXT NOT NULL,
                created_at    TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS workers (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id     INTEGER NOT NULL REFERENCES users(id),
                full_name   TEXT NOT NULL,
                phone       TEXT NOT NULL DEFAULT '',
                position    TEXT NOT NULL DEFAULT '',
                rate        REAL NOT NULL DEFAULT 0,
                hire_date   TEXT NOT NULL,
                active      INTEGER NOT NULL DEFAULT 1
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS production (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id     INTEGER NOT NULL REFERENCES users(id),
                worker_id   INTEGER NOT NULL REFERENCES workers(id),
                work_date   TEXT NOT NULL,
                quantity    INTEGER NOT NULL,
                rate        REAL NOT NULL,
                amount      REAL NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS settings (
                user_id     INTEGER PRIMARY KEY REFERENCES users(id),
                brick_price REAL NOT NULL DEFAULT 0
            )
            """
        )