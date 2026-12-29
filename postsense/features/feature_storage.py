"""Extract and store visual features for downloaded Instagram images."""

from datetime import datetime, timezone
import hashlib
import json
from threading import Lock

from postsense.config.settings import PROJECT_ROOT
from postsense.features.image_features import analyze_image
from postsense.persistence.connection import db_session
from postsense.persistence.schema import DEFAULT_USER_ID, initialize_database

ANALYZER_VERSION = "1.1"
ANALYSIS_SCOPES = {"all", "first", "remaining"}
_ANALYSIS_LOCKS = {}
_ANALYSIS_LOCKS_GUARD = Lock()


class FeatureExtractionInProgress(RuntimeError):
    """Raised when another image-analysis operation owns this account."""


def _get_analysis_lock(user_id, account_id):
    key = (user_id, str(account_id) if account_id is not None else None)
    with _ANALYSIS_LOCKS_GUARD:
        return _ANALYSIS_LOCKS.setdefault(key, Lock())


def is_feature_extraction_running(user_id, account_id):
    """Report whether this process is already analyzing the account's images."""
    return _get_analysis_lock(user_id, account_id).locked()


def get_file_hash(file_path):
    """Calculate a SHA-256 fingerprint for an image."""
    digest = hashlib.sha256()
    with open(file_path, "rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _get_image_assets(conn, user_id, account_id=None):
    query = """
        SELECT a.user_id, a.account_id, a.post_id, a.slide_index,
               a.media_id, a.media_type, a.local_path, a.download_status,
               p.timestamp
        FROM media_assets a
        JOIN posts p
          ON p.user_id = a.user_id
         AND p.account_id = a.account_id
         AND p.post_id = a.post_id
        WHERE a.user_id = ? AND a.media_type = 'IMAGE'
    """
    parameters = [user_id]
    if account_id is not None:
        query += " AND a.account_id = ?"
        parameters.append(str(account_id))
    query += " ORDER BY p.timestamp DESC, a.account_id, a.post_id, a.slide_index"
    return conn.execute(query, parameters).fetchall()


def _assets_for_scope(assets, scope):
    if scope not in ANALYSIS_SCOPES:
        raise ValueError(
            "scope must be 'all', 'first', or 'remaining'."
        )
    if scope == "all":
        return list(assets)

    assets_by_post = {}
    for asset in assets:
        key = (asset["user_id"], asset["account_id"], asset["post_id"])
        assets_by_post.setdefault(key, []).append(asset)

    if scope == "first":
        return [post_assets[0] for post_assets in assets_by_post.values()]
    return [
        asset
        for post_assets in assets_by_post.values()
        for asset in post_assets[1:]
    ]


def _feature_status_counts(assets, features_by_key):
    status = {
        "total_assets": len(assets),
        "completed": 0,
        "failed": 0,
        "pending": 0,
        "missing": 0,
        "total_posts": len({
            (asset["user_id"], asset["account_id"], asset["post_id"])
            for asset in assets
        }),
    }

    for asset in assets:
        local_path = asset["local_path"]
        if not local_path:
            status["missing"] += 1
            continue

        absolute_path = PROJECT_ROOT / local_path
        if not absolute_path.is_file():
            status["missing"] += 1
            continue

        key = (
            asset["user_id"],
            asset["account_id"],
            asset["post_id"],
            asset["slide_index"],
        )
        feature = features_by_key.get(key)
        try:
            current_hash = get_file_hash(absolute_path)
        except OSError:
            if (
                feature is not None
                and feature["analyzer_version"] == ANALYZER_VERSION
                and feature["extraction_status"] == "failed"
            ):
                status["failed"] += 1
            else:
                status["pending"] += 1
            continue

        is_current = (
            feature is not None
            and feature["file_hash"] == current_hash
            and feature["analyzer_version"] == ANALYZER_VERSION
        )

        if is_current and feature["extraction_status"] == "completed":
            status["completed"] += 1
        elif (
            feature is not None
            and feature["analyzer_version"] == ANALYZER_VERSION
            and feature["extraction_status"] == "failed"
            and (
                feature["file_hash"] == current_hash
                or not feature["file_hash"]
            )
        ):
            status["failed"] += 1
        else:
            status["pending"] += 1

    return status


def get_feature_extraction_status(user_id=DEFAULT_USER_ID, account_id=None):
    """Report first-photo, remaining-carousel, and total image coverage."""
    initialize_database()
    with db_session() as conn:
        assets = _get_image_assets(conn, user_id, account_id)
        post_query = "SELECT COUNT(*) FROM posts WHERE user_id = ?"
        post_parameters = [user_id]
        if account_id is not None:
            post_query += " AND account_id = ?"
            post_parameters.append(str(account_id))
        total_posts = conn.execute(
            post_query,
            post_parameters,
        ).fetchone()[0]
        features = conn.execute("""
            SELECT user_id, account_id, post_id, slide_index, file_hash,
                   analyzer_version, extraction_status
            FROM image_features
            WHERE user_id = ?
              AND (? IS NULL OR account_id = ?)
        """, (
            user_id,
            str(account_id) if account_id is not None else None,
            str(account_id) if account_id is not None else None,
        )).fetchall()

    features_by_key = {
        (
            feature["user_id"],
            feature["account_id"],
            feature["post_id"],
            feature["slide_index"],
        ): feature
        for feature in features
    }
    first_assets = _assets_for_scope(assets, "first")
    remaining_assets = _assets_for_scope(assets, "remaining")
    first_status = _feature_status_counts(first_assets, features_by_key)
    first_status["posts_with_images"] = first_status["total_posts"]
    first_status["total_posts"] = total_posts
    remaining_status = _feature_status_counts(
        remaining_assets,
        features_by_key,
    )
    total_status = _feature_status_counts(assets, features_by_key)
    return {
        **total_status,
        "first_photo": first_status,
        "remaining_carousel": remaining_status,
    }


def run_feature_extraction(
    force=False,
    user_id=DEFAULT_USER_ID,
    account_id=None,
    scope="first",
    progress_callback=None,
):
    if scope not in ANALYSIS_SCOPES:
        raise ValueError(
            "scope must be 'all', 'first', or 'remaining'."
        )

    lock = _get_analysis_lock(user_id, account_id)
    if not lock.acquire(blocking=False):
        raise FeatureExtractionInProgress(
            "Image analysis is already running for this account."
        )
    try:
        return _run_feature_extraction(
            force=force,
            user_id=user_id,
            account_id=account_id,
            scope=scope,
            progress_callback=progress_callback,
        )
    finally:
        lock.release()


def _run_feature_extraction(
    force=False,
    user_id=DEFAULT_USER_ID,
    account_id=None,
    scope="first",
    progress_callback=None,
):
    """
    Analyze selected image assets, optionally limiting each post to its first image.

    Carousel slide indexes are retained from the Instagram response, so videos
    remain excluded without changing the relative order of image slides.
    """
    if scope not in ANALYSIS_SCOPES:
        raise ValueError(
            "scope must be 'all', 'first', or 'remaining'."
        )

    initialize_database()
    with db_session() as conn:
        assets = _assets_for_scope(
            _get_image_assets(conn, user_id, account_id),
            scope,
        )

    total = len(assets)
    results = {
        "total": total,
        "processed": 0,
        "analyzed": 0,
        "skipped": 0,
        "failed": 0,
        "missing": 0,
        "pending": total,
    }

    if progress_callback:
        progress_callback(0, total, dict(results))

    for asset in assets:
        local_path = asset["local_path"]
        absolute_path = PROJECT_ROOT / local_path if local_path else None
        file_hash = ""

        if absolute_path is None or not absolute_path.is_file():
            results["missing"] += 1
        else:
            try:
                file_hash = get_file_hash(absolute_path)
                key = (
                    asset["user_id"],
                    asset["account_id"],
                    asset["post_id"],
                    asset["slide_index"],
                )
                with db_session() as conn:
                    existing = conn.execute("""
                        SELECT file_hash, analyzer_version, extraction_status
                        FROM image_features
                        WHERE user_id = ? AND account_id = ?
                          AND post_id = ? AND slide_index = ?
                    """, key).fetchone()

                if (
                    not force
                    and existing
                    and existing["file_hash"] == file_hash
                    and existing["analyzer_version"] == ANALYZER_VERSION
                    and existing["extraction_status"] == "completed"
                ):
                    results["skipped"] += 1
                else:
                    features = analyze_image(absolute_path)
                    with db_session() as conn:
                        conn.execute("""
                            INSERT INTO image_features (
                                user_id, account_id, post_id, slide_index,
                                media_id, local_path, file_hash,
                                analyzer_version, extraction_status,
                                features_json, error_message, extracted_at
                            )
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                            ON CONFLICT(
                                user_id, account_id, post_id, slide_index
                            ) DO UPDATE SET
                                media_id = excluded.media_id,
                                local_path = excluded.local_path,
                                file_hash = excluded.file_hash,
                                analyzer_version = excluded.analyzer_version,
                                extraction_status = excluded.extraction_status,
                                features_json = excluded.features_json,
                                error_message = excluded.error_message,
                                extracted_at = excluded.extracted_at
                        """, (
                            asset["user_id"],
                            asset["account_id"],
                            asset["post_id"],
                            asset["slide_index"],
                            asset["media_id"],
                            local_path,
                            file_hash,
                            ANALYZER_VERSION,
                            "completed",
                            json.dumps(features.model_dump()),
                            None,
                            datetime.now(timezone.utc).isoformat(),
                        ))
                    results["analyzed"] += 1

            except Exception as error:
                with db_session() as conn:
                    conn.execute("""
                        INSERT INTO image_features (
                            user_id, account_id, post_id, slide_index,
                            media_id, local_path, file_hash,
                            analyzer_version, extraction_status,
                            features_json, error_message, extracted_at
                        )
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        ON CONFLICT(
                            user_id, account_id, post_id, slide_index
                        ) DO UPDATE SET
                            media_id = excluded.media_id,
                            local_path = excluded.local_path,
                            file_hash = excluded.file_hash,
                            analyzer_version = excluded.analyzer_version,
                            extraction_status = excluded.extraction_status,
                            error_message = excluded.error_message,
                            extracted_at = excluded.extracted_at
                    """, (
                        asset["user_id"],
                        asset["account_id"],
                        asset["post_id"],
                        asset["slide_index"],
                        asset["media_id"],
                        local_path or "",
                        file_hash,
                        ANALYZER_VERSION,
                        "failed",
                        None,
                        str(error),
                        datetime.now(timezone.utc).isoformat(),
                    ))
                results["failed"] += 1

        results["processed"] += 1
        results["pending"] = total - results["processed"]
        if progress_callback:
            progress_callback(
                results["processed"],
                total,
                dict(results),
            )

    return results


def get_image_feature_records(
    post_id=None,
    user_id=DEFAULT_USER_ID,
    account_id=None,
):
    """Retrieve successfully analyzed images for one user/account scope."""
    initialize_database()
    query = """
        SELECT f.user_id, f.account_id, f.post_id, f.slide_index,
               f.media_id, f.local_path, f.features_json,
               f.extraction_status, f.error_message, p.timestamp,
               p.caption, p.permalink
        FROM image_features f
        LEFT JOIN posts p
          ON f.user_id = p.user_id
         AND f.account_id = p.account_id
         AND f.post_id = p.post_id
        WHERE f.extraction_status = 'completed' AND f.user_id = ?
    """
    parameters = [user_id]
    if account_id is not None:
        query += " AND f.account_id = ?"
        parameters.append(str(account_id))
    if post_id is not None:
        query += " AND f.post_id = ?"
        parameters.append(post_id)
    query += " ORDER BY p.timestamp DESC, f.slide_index ASC"

    with db_session() as conn:
        rows = conn.execute(query, parameters).fetchall()

    records = []
    for row in rows:
        record = dict(row)
        record["features"] = json.loads(record.pop("features_json"))
        records.append(record)
    return records
