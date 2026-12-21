"""Centralized SQLite connection management for PostSense."""

from contextlib import contextmanager
import sqlite3

from postsense.config.settings import PROJECT_ROOT

DB_PATH = PROJECT_ROOT / "data" / "postsense.db"


def get_connection() -> sqlite3.Connection:
    """Open a SQLite connection with dictionary-style row access and foreign keys enabled."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


@contextmanager
def db_session():
    """Provide a transactional scope around a series of database operations."""
    conn = get_connection()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
