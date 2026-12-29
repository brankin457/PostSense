"""Persistence helpers for owner-scoped Instagram connections."""

from datetime import datetime, timezone

from postsense.persistence.connection import db_session
from postsense.persistence.credentials import (
    get_account_token as get_stored_account_token,
    save_account_token,
)
from postsense.persistence.schema import DEFAULT_USER_ID, initialize_database


def _now():
    return datetime.now(timezone.utc).isoformat()


def list_accounts(user_id=DEFAULT_USER_ID):
    initialize_database()
    with db_session() as conn:
        rows = conn.execute("""
            SELECT user_id, account_id, username, name, biography, website,
                   profile_picture_url, followers_count, follows_count,
                   media_count, connected_at, updated_at, is_active
            FROM instagram_accounts
            WHERE user_id = ? AND is_active = 1
            ORDER BY COALESCE(username, account_id) COLLATE NOCASE
        """, (user_id,)).fetchall()
    return [dict(row) for row in rows]


def get_account(user_id, account_id, include_inactive=False):
    initialize_database()
    with db_session() as conn:
        query = """
            SELECT user_id, account_id, username, name, biography, website,
                   profile_picture_url, followers_count, follows_count,
                   media_count, connected_at, updated_at, is_active
            FROM instagram_accounts
            WHERE user_id = ? AND account_id = ?
        """
        parameters = [user_id, str(account_id)]
        if not include_inactive:
            query += " AND is_active = 1"
        row = conn.execute(query, parameters).fetchone()
    return dict(row) if row else None


def get_account_token(user_id, account_id):
    initialize_database()
    with db_session() as conn:
        row = conn.execute("""
            SELECT 1
            FROM instagram_accounts
            WHERE user_id = ? AND account_id = ? AND is_active = 1
        """, (user_id, str(account_id))).fetchone()
    if not row:
        return None
    return get_stored_account_token(user_id, account_id)


def save_account_connection(user_id, account, profile, access_token):
    """Insert or update one user's connection without duplicating its account."""
    initialize_database()
    account_id = str(account.get("id") or profile.get("id") or "")
    if not account_id:
        raise ValueError("Instagram did not return an account ID.")
    now = _now()

    with db_session() as conn:
        conn.execute("""
            INSERT OR IGNORE INTO users (user_id, created_at)
            VALUES (?, ?)
        """, (user_id, now))
        conn.execute("""
            INSERT INTO instagram_accounts (
                user_id, account_id, username, name, biography, website,
                profile_picture_url, followers_count, follows_count,
                media_count, connected_at, updated_at, is_active
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
            ON CONFLICT(user_id, account_id) DO UPDATE SET
                username = excluded.username,
                name = excluded.name,
                biography = excluded.biography,
                website = excluded.website,
                profile_picture_url = excluded.profile_picture_url,
                followers_count = excluded.followers_count,
                follows_count = excluded.follows_count,
                media_count = excluded.media_count,
                updated_at = excluded.updated_at,
                is_active = 1
        """, (
            user_id,
            account_id,
            profile.get("username"),
            profile.get("name"),
            profile.get("biography"),
            profile.get("website"),
            profile.get("profile_picture_url"),
            profile.get("followers_count"),
            profile.get("follows_count"),
            profile.get("media_count"),
            now,
            now,
        ))
    save_account_token(user_id, account_id, access_token)
    return account_id


def seed_legacy_connection(credentials, user_id=DEFAULT_USER_ID):
    """Copy existing .env credentials into SQLite once; never replace a disconnect."""
    account_id = credentials.get("INSTAGRAM_USER_ID")
    access_token = credentials.get("INSTAGRAM_ACCESS_TOKEN")
    if not account_id or not access_token:
        return

    initialize_database()
    now = _now()
    with db_session() as conn:
        conn.execute("""
            INSERT OR IGNORE INTO users (user_id, created_at)
            VALUES (?, ?)
        """, (user_id, now))
        row = conn.execute("""
            SELECT is_active
            FROM instagram_accounts
            WHERE user_id = ? AND account_id = ?
        """, (user_id, str(account_id))).fetchone()
        if row is None:
            conn.execute("""
                INSERT INTO instagram_accounts (
                    user_id, account_id, username, connected_at, updated_at,
                    is_active
                )
                VALUES (?, ?, ?, ?, ?, 1)
            """, (
                user_id,
                str(account_id),
                credentials.get("INSTAGRAM_USERNAME"),
                now,
                now,
            ))
        elif row["is_active"]:
            conn.execute("""
                UPDATE instagram_accounts
                SET username = COALESCE(username, ?), updated_at = ?
                WHERE user_id = ? AND account_id = ?
            """, (
                credentials.get("INSTAGRAM_USERNAME"),
                now,
                user_id,
                str(account_id),
            ))

    if row is None or row["is_active"]:
        if not get_stored_account_token(user_id, account_id):
            save_account_token(user_id, account_id, access_token)
