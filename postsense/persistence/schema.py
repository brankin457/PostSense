"""Database table definitions and initialization for PostSense."""

from postsense.persistence.connection import db_session


def initialize_database() -> None:
    """Create all required tables if they do not already exist."""
    with db_session() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS posts (
                post_id TEXT PRIMARY KEY,
                account_id TEXT,
                timestamp TEXT,
                media_type TEXT,
                caption TEXT,
                permalink TEXT,
                raw_json TEXT,
                saved_at TEXT
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS media_assets (
                post_id TEXT,
                slide_index INTEGER,
                media_id TEXT,
                media_type TEXT,
                local_path TEXT,
                download_status TEXT,
                PRIMARY KEY (post_id, slide_index),
                FOREIGN KEY (post_id)
                    REFERENCES posts(post_id)
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS image_features (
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
                PRIMARY KEY (post_id, slide_index)
            )
        """)
