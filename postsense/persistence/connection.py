"""Centralized SQLite connection management for PostSense."""

from contextlib import contextmanager
import sqlite3

from postsense.config.settings import PROJECT_ROOT

DB_PATH = PROJECT_ROOT / "data" / "postsense.db"


def get_connection(db_path=None) -> sqlite3.Connection:
    """Open a SQLite connection with dictionary-style row access and foreign keys enabled."""
    path = db_path or DB_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


@contextmanager
def db_session(db_path=None):
    """Provide a transactional scope around a series of database operations."""
    conn = get_connection(db_path)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
