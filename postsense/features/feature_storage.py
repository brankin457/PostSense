"""Extract and store visual features for downloaded Instagram images."""

from datetime import datetime, timezone
import hashlib
import json

from postsense.features.image_features import analyze_image
from postsense.config.settings import PROJECT_ROOT
from postsense.persistence.connection import db_session
from postsense.persistence.schema import initialize_database

ANALYZER_VERSION = "1.1"


def get_file_hash(file_path):
    """Calculate a SHA-256 fingerprint for an image."""

    digest = hashlib.sha256()

    with open(file_path, "rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)

    return digest.hexdigest()


def run_feature_extraction(force=False):
    """
    Analyze all downloaded images.

    Unchanged images already analyzed with the current
    analyzer version are skipped.
    """

    initialize_database()

    results = {
        "analyzed": 0,
        "skipped": 0,
        "failed": 0,
        "missing": 0
    }

    with db_session() as conn:

        media_assets = conn.execute("""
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

                existing = conn.execute("""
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

                conn.execute("""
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

                conn.execute("""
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

    return results


def get_image_feature_records(post_id=None):
    """Retrieve successfully analyzed images from SQLite."""

    initialize_database()

    with db_session() as conn:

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

        rows = conn.execute(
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

    initialize_database()

    with db_session() as conn:

        total_assets = conn.execute("""
            SELECT COUNT(*)
            FROM media_assets
            WHERE local_path IS NOT NULL
        """).fetchone()[0]

        rows = conn.execute("""
            SELECT extraction_status, COUNT(*)
            FROM image_features
            GROUP BY extraction_status
        """).fetchall()

    status = {
        "total_assets": total_assets,
        "completed": 0,
        "failed": 0
    }

    for extraction_status, count in rows:
        status[extraction_status] = count

    return status
