"""Private local persistence for Instagram access tokens."""

import sqlite3

from postsense.config.settings import PROJECT_ROOT

CREDENTIALS_DB_PATH = PROJECT_ROOT / "data" / "instagram_credentials.db"


def _get_connection():
    CREDENTIALS_DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(CREDENTIALS_DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def _initialize(conn):
    conn.execute("""
        CREATE TABLE IF NOT EXISTS account_tokens (
            user_id TEXT NOT NULL,
            account_id TEXT NOT NULL,
            access_token TEXT NOT NULL,
            PRIMARY KEY (user_id, account_id)
        )
    """)
    conn.commit()


def get_account_token(user_id, account_id):
    conn = _get_connection()
    try:
        _initialize(conn)
        row = conn.execute("""
            SELECT access_token
            FROM account_tokens
            WHERE user_id = ? AND account_id = ?
        """, (user_id, str(account_id))).fetchone()
        return row["access_token"] if row else None
    finally:
        conn.close()


def save_account_token(user_id, account_id, access_token):
    if not access_token:
        return
    conn = _get_connection()
    try:
        _initialize(conn)
        conn.execute("""
            INSERT INTO account_tokens (user_id, account_id, access_token)
            VALUES (?, ?, ?)
            ON CONFLICT(user_id, account_id)
            DO UPDATE SET access_token = excluded.access_token
        """, (user_id, str(account_id), access_token))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def has_shared_token(access_token, user_id, account_id):
    conn = _get_connection()
    try:
        _initialize(conn)
        row = conn.execute("""
            SELECT 1
            FROM account_tokens
            WHERE access_token = ?
              AND NOT (user_id = ? AND account_id = ?)
            LIMIT 1
        """, (access_token, user_id, str(account_id))).fetchone()
        return row is not None
    finally:
        conn.close()


def delete_account_token(user_id, account_id):
    conn = _get_connection()
    try:
        _initialize(conn)
        conn.execute("""
            DELETE FROM account_tokens
            WHERE user_id = ? AND account_id = ?
        """, (user_id, str(account_id)))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
