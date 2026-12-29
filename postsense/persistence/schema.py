"""Database table definitions, migrations, and initialization for PostSense."""

from postsense.persistence.connection import db_session

DEFAULT_USER_ID = "local"


def _table_exists(conn, table_name):
    return conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?",
        (table_name,)
    ).fetchone() is not None


def _columns(conn, table_name):
    return {
        row["name"]
        for row in conn.execute(f"PRAGMA table_info({table_name})")
    }


def _create_base_tables(conn):
    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id TEXT PRIMARY KEY,
            created_at TEXT NOT NULL
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS instagram_accounts (
            user_id TEXT NOT NULL,
            account_id TEXT NOT NULL,
            username TEXT,
            name TEXT,
            biography TEXT,
            website TEXT,
            profile_picture_url TEXT,
            followers_count INTEGER,
            follows_count INTEGER,
            media_count INTEGER,
            connected_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            is_active INTEGER NOT NULL DEFAULT 1,
            PRIMARY KEY (user_id, account_id),
            FOREIGN KEY (user_id) REFERENCES users(user_id)
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS account_settings (
            user_id TEXT NOT NULL,
            account_id TEXT NOT NULL,
            settings_json TEXT NOT NULL DEFAULT '{}',
            updated_at TEXT NOT NULL,
            PRIMARY KEY (user_id, account_id),
            FOREIGN KEY (user_id, account_id)
                REFERENCES instagram_accounts(user_id, account_id)
        )
    """)
    conn.execute("""
        INSERT OR IGNORE INTO users (user_id, created_at)
        VALUES (?, datetime('now'))
    """, (DEFAULT_USER_ID,))


def _create_scoped_tables(conn):
    conn.execute("""
        CREATE TABLE IF NOT EXISTS posts (
            user_id TEXT NOT NULL,
            account_id TEXT NOT NULL,
            post_id TEXT NOT NULL,
            timestamp TEXT,
            media_type TEXT,
            caption TEXT,
            permalink TEXT,
            raw_json TEXT,
            saved_at TEXT,
            PRIMARY KEY (user_id, account_id, post_id),
            FOREIGN KEY (user_id, account_id)
                REFERENCES instagram_accounts(user_id, account_id)
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS media_assets (
            user_id TEXT NOT NULL,
            account_id TEXT NOT NULL,
            post_id TEXT NOT NULL,
            slide_index INTEGER NOT NULL,
            media_id TEXT,
            media_type TEXT,
            local_path TEXT,
            download_status TEXT,
            PRIMARY KEY (user_id, account_id, post_id, slide_index),
            FOREIGN KEY (user_id, account_id, post_id)
                REFERENCES posts(user_id, account_id, post_id)
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS image_features (
            user_id TEXT NOT NULL,
            account_id TEXT NOT NULL,
            post_id TEXT NOT NULL,
            slide_index INTEGER NOT NULL,
            media_id TEXT,
            local_path TEXT NOT NULL,
            file_hash TEXT NOT NULL,
            analyzer_version TEXT NOT NULL,
            extraction_status TEXT NOT NULL,
            features_json TEXT,
            error_message TEXT,
            extracted_at TEXT,
            PRIMARY KEY (user_id, account_id, post_id, slide_index),
            FOREIGN KEY (user_id, account_id, post_id)
                REFERENCES posts(user_id, account_id, post_id)
        )
    """)


def _migrate_legacy_tables(conn):
    """Rebuild the original post tables under the local owner without losing rows."""
    if not _table_exists(conn, "posts"):
        _create_scoped_tables(conn)
        return

    if "user_id" in _columns(conn, "posts"):
        _create_scoped_tables(conn)
        return

    post_columns = _columns(conn, "posts")
    if not {"post_id", "account_id"}.issubset(post_columns):
        raise RuntimeError("The existing posts table has an unsupported schema.")

    account_ids = conn.execute("""
        SELECT DISTINCT COALESCE(NULLIF(account_id, ''), 'legacy-unassigned')
        FROM posts
    """).fetchall()
    for row in account_ids:
        account_id = row[0]
        conn.execute("""
            INSERT OR IGNORE INTO instagram_accounts (
                user_id, account_id, connected_at, updated_at, is_active
            )
            VALUES (?, ?, datetime('now'), datetime('now'), 1)
        """, (DEFAULT_USER_ID, account_id))

    conn.execute("""
        CREATE TABLE posts_new (
            user_id TEXT NOT NULL,
            account_id TEXT NOT NULL,
            post_id TEXT NOT NULL,
            timestamp TEXT,
            media_type TEXT,
            caption TEXT,
            permalink TEXT,
            raw_json TEXT,
            saved_at TEXT,
            PRIMARY KEY (user_id, account_id, post_id),
            FOREIGN KEY (user_id, account_id)
                REFERENCES instagram_accounts(user_id, account_id)
        )
    """)
    conn.execute("""
        INSERT INTO posts_new (
            user_id, account_id, post_id, timestamp, media_type, caption,
            permalink, raw_json, saved_at
        )
        SELECT ?, COALESCE(NULLIF(account_id, ''), 'legacy-unassigned'),
               post_id, timestamp, media_type, caption, permalink, raw_json,
               saved_at
        FROM posts
    """, (DEFAULT_USER_ID,))

    conn.execute("""
        CREATE TABLE media_assets_new (
            user_id TEXT NOT NULL,
            account_id TEXT NOT NULL,
            post_id TEXT NOT NULL,
            slide_index INTEGER NOT NULL,
            media_id TEXT,
            media_type TEXT,
            local_path TEXT,
            download_status TEXT,
            PRIMARY KEY (user_id, account_id, post_id, slide_index),
            FOREIGN KEY (user_id, account_id, post_id)
                REFERENCES posts_new(user_id, account_id, post_id)
        )
    """)
    if _table_exists(conn, "media_assets"):
        conn.execute("""
            INSERT INTO media_assets_new (
                user_id, account_id, post_id, slide_index, media_id,
                media_type, local_path, download_status
            )
            SELECT ?, p.account_id, m.post_id, m.slide_index, m.media_id,
                   m.media_type, m.local_path, m.download_status
            FROM media_assets m
            JOIN posts_new p ON p.post_id = m.post_id
        """, (DEFAULT_USER_ID,))

    conn.execute("""
        CREATE TABLE image_features_new (
            user_id TEXT NOT NULL,
            account_id TEXT NOT NULL,
            post_id TEXT NOT NULL,
            slide_index INTEGER NOT NULL,
            media_id TEXT,
            local_path TEXT NOT NULL,
            file_hash TEXT NOT NULL,
            analyzer_version TEXT NOT NULL,
            extraction_status TEXT NOT NULL,
            features_json TEXT,
            error_message TEXT,
            extracted_at TEXT,
            PRIMARY KEY (user_id, account_id, post_id, slide_index),
            FOREIGN KEY (user_id, account_id, post_id)
                REFERENCES posts_new(user_id, account_id, post_id)
        )
    """)
    if _table_exists(conn, "image_features"):
        conn.execute("""
            INSERT INTO image_features_new (
                user_id, account_id, post_id, slide_index, media_id,
                local_path, file_hash, analyzer_version, extraction_status,
                features_json, error_message, extracted_at
            )
            SELECT ?, p.account_id, f.post_id, f.slide_index, f.media_id,
                   f.local_path, f.file_hash, f.analyzer_version,
                   f.extraction_status, f.features_json, f.error_message,
                   f.extracted_at
            FROM image_features f
            JOIN posts_new p ON p.post_id = f.post_id
        """, (DEFAULT_USER_ID,))

    if _table_exists(conn, "image_features"):
        conn.execute("DROP TABLE image_features")
    if _table_exists(conn, "media_assets"):
        conn.execute("DROP TABLE media_assets")
    conn.execute("DROP TABLE posts")
    conn.execute("ALTER TABLE posts_new RENAME TO posts")
    conn.execute("ALTER TABLE media_assets_new RENAME TO media_assets")
    conn.execute("ALTER TABLE image_features_new RENAME TO image_features")


def initialize_database() -> None:
    """Create current tables and migrate existing single-account data once."""
    with db_session() as conn:
        _create_base_tables(conn)
        _migrate_legacy_tables(conn)
