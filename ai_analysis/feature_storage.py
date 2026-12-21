
import hashlib
import json
import sqlite3

from datetime import datetime, timezone
from pathlib import Path

from data_collection.media_storage import DATABASE_PATH, PROJECT_ROOT
from ai_analysis.image_features import analyze_image


ANALYZER_VERSION = "1.0"


def get_file_hash(file_path):
    """Calculate a SHA-256 fingerprint for an image."""

    digest = hashlib.sha256()

    with open(file_path, "rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)

    return digest.hexdigest()


def initialize_feature_database():
    """Create the image feature table if it doesn't exist."""

    with sqlite3.connect(DATABASE_PATH) as connection:

        connection.execute("""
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


def run_feature_extraction(force=False):
    """
    Analyze all downloaded images.

    Unchanged images already analyzed with the current
    analyzer version are skipped.
    """

    initialize_feature_database()

    results = {
        "analyzed": 0,
        "skipped": 0,
        "failed": 0,
        "missing": 0
    }

    with sqlite3.connect(DATABASE_PATH) as connection:

        connection.row_factory = sqlite3.Row

        media_assets = connection.execute("""
            SELECT
                post_id,
                slide_index,
                media_id,
                local_path,
                download_status
            FROM media_assets
            WHERE local_path IS NOT NULL
        """).fetchall()

        for asset in media_assets:

            post_id = asset["post_id"]
            slide_index = asset["slide_index"]
            local_path = asset["local_path"]

            absolute_path = PROJECT_ROOT / local_path

            if not absolute_path.is_file():

                results["missing"] += 1

                continue

            try:

                file_hash = get_file_hash(absolute_path)

                existing = connection.execute("""
                    SELECT file_hash, analyzer_version, extraction_status
                    FROM image_features
                    WHERE post_id = ? AND slide_index = ?
                """, (post_id, slide_index)).fetchone()

                if (
                    not force
                    and existing
                    and existing["file_hash"] == file_hash
                    and existing["analyzer_version"] == ANALYZER_VERSION
                    and existing["extraction_status"] == "completed"
                ):

                    results["skipped"] += 1

                    continue

                features = analyze_image(absolute_path)

                extracted_at = datetime.now(
                    timezone.utc
                ).isoformat()

                connection.execute("""
                    INSERT INTO image_features (
                        post_id,
                        slide_index,
                        media_id,
                        local_path,
                        file_hash,
                        analyzer_version,
                        extraction_status,
                        features_json,
                        error_message,
                        extracted_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)

                    ON CONFLICT(post_id, slide_index)
                    DO UPDATE SET

                        media_id = excluded.media_id,
                        local_path = excluded.local_path,
                        file_hash = excluded.file_hash,
                        analyzer_version = excluded.analyzer_version,
                        extraction_status = excluded.extraction_status,
                        features_json = excluded.features_json,
                        error_message = excluded.error_message,
                        extracted_at = excluded.extracted_at
                """, (
                    post_id,
                    slide_index,
                    asset["media_id"],
                    local_path,
                    file_hash,
                    ANALYZER_VERSION,
                    "completed",
                    json.dumps(features.model_dump()),
                    None,
                    extracted_at
                ))

                results["analyzed"] += 1

            except Exception as error:

                results["failed"] += 1

                connection.execute("""
                    INSERT INTO image_features (
                        post_id,
                        slide_index,
                        media_id,
                        local_path,
                        file_hash,
                        analyzer_version,
                        extraction_status,
                        features_json,
                        error_message,
                        extracted_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)

                    ON CONFLICT(post_id, slide_index)
                    DO UPDATE SET

                        extraction_status = excluded.extraction_status,
                        error_message = excluded.error_message,
                        extracted_at = excluded.extracted_at
                """, (
                    post_id,
                    slide_index,
                    asset["media_id"],
                    local_path,
                    "",
                    ANALYZER_VERSION,
                    "failed",
                    None,
                    str(error),
                    datetime.now(timezone.utc).isoformat()
                ))

        connection.commit()

    return results


def get_image_feature_records(post_id=None):
    """Retrieve successfully analyzed images from SQLite."""

    initialize_feature_database()

    with sqlite3.connect(DATABASE_PATH) as connection:

        connection.row_factory = sqlite3.Row

        query = """
            SELECT
                f.post_id,
                f.slide_index,
                f.media_id,
                f.local_path,
                f.features_json,
                f.extraction_status,
                f.error_message,
                p.timestamp,
                p.caption,
                p.permalink
            FROM image_features f
            LEFT JOIN posts p
                ON f.post_id = p.post_id
            WHERE f.extraction_status = 'completed'
        """

        parameters = []

        if post_id is not None:
            query += " AND f.post_id = ?"
            parameters.append(post_id)

        query += " ORDER BY p.timestamp DESC, f.slide_index ASC"

        rows = connection.execute(
            query,
            parameters
        ).fetchall()

    records = []

    for row in rows:

        record = dict(row)

        record["features"] = json.loads(
            record.pop("features_json")
        )

        records.append(record)

    return records



def get_feature_extraction_status():
    """Get a summary of available images and extraction progress."""

    initialize_feature_database()

    with sqlite3.connect(DATABASE_PATH) as connection:

        total_assets = connection.execute("""
            SELECT COUNT(*)
            FROM media_assets
            WHERE local_path IS NOT NULL
        """).fetchone()[0]

        rows = connection.execute("""
            SELECT extraction_status, COUNT(*)
            FROM image_features
            GROUP BY extraction_status
        """).fetchall()

    status = {
        "total_assets": total_assets,
        "analyzed": 0,
        "failed": 0
    }

    for extraction_status, count in rows:
        status[extraction_status] = count

    return status
    """Get a summary of image extraction progress."""

    initialize_feature_database()

    with sqlite3.connect(DATABASE_PATH) as connection:

        rows = connection.execute("""
            SELECT extraction_status, COUNT(*)
            FROM image_features
            GROUP BY extraction_status
        """).fetchall()

    return {
        status: count
        for status, count in rows
    }
