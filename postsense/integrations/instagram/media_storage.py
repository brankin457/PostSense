"""Download and persist Instagram post metadata and media assets."""

from datetime import datetime, timezone
import json
import mimetypes

import requests

from postsense.config.settings import PROJECT_ROOT
from postsense.persistence.connection import DB_PATH, db_session
from postsense.persistence.schema import initialize_database
from postsense.persistence.schema import DEFAULT_USER_ID

# ---------------------------------------------------------
# STORAGE LOCATIONS
# ---------------------------------------------------------

MEDIA_DIRECTORY = PROJECT_ROOT / "data" / "media"


# ---------------------------------------------------------
# DOWNLOAD ONE MEDIA FILE
# ---------------------------------------------------------

def download_file(url, destination_folder, filename):

    if not url:
        return None, "no_url"

    destination_folder.mkdir(parents=True, exist_ok=True)

    try:
        response = requests.get(
            url,
            stream=True,
            timeout=60
        )

        response.raise_for_status()

        content_type = response.headers.get(
            "Content-Type", ""
        ).split(";")[0].lower()

        # Only download image files in this first version.
        if not content_type.startswith("image/"):
            return None, "not_an_image"

        extension = mimetypes.guess_extension(content_type)

        if extension is None:
            extension = ".jpg"

        destination = destination_folder / (
            filename + extension
        )

        # Avoid downloading the same file again.
        if destination.exists():
            relative_path = destination.relative_to(
                PROJECT_ROOT
            )

            return relative_path.as_posix(), "already_downloaded"

        temporary_file = destination.with_suffix(
            destination.suffix + ".tmp"
        )

        with open(temporary_file, "wb") as file:

            for chunk in response.iter_content(
                chunk_size=8192
            ):

                if chunk:
                    file.write(chunk)

        temporary_file.replace(destination)

        relative_path = destination.relative_to(
            PROJECT_ROOT
        )

        return relative_path.as_posix(), "downloaded"

    except requests.RequestException as exc:

        return None, f"download_error: {str(exc)}"


# ---------------------------------------------------------
# DOWNLOAD POST PHOTOS AND CAROUSEL SLIDES
# ---------------------------------------------------------

def download_post_media(posts, account_id, user_id=DEFAULT_USER_ID):
    """
    Download Instagram images while checking SQLite first.

    Existing images are reused when:
    - The database contains their media record.
    - The recorded local file still exists.
    """

    # Make sure the database and tables exist.
    initialize_database()

    # Load previously saved media records from SQLite.
    with db_session() as conn:
        existing_records = conn.execute("""
            SELECT
                user_id,
                account_id,
                post_id,
                slide_index,
                media_id,
                media_type,
                local_path,
                download_status
            FROM media_assets
            WHERE user_id = ? AND account_id = ?
        """, (user_id, str(account_id))).fetchall()

    # Index records for quick lookup.
    existing_assets = {
        (row["user_id"], row["account_id"], row["post_id"], row["slide_index"]): {
            "media_id": row["media_id"],
            "media_type": row["media_type"],
            "local_path": row["local_path"],
            "download_status": row["download_status"]
        }
        for row in existing_records
    }

    successful_statuses = {
        "downloaded",
        "already_downloaded",
        "already_in_database"
    }

    for post in posts:
        post_id = post["id"]
        media_type = post.get("media_type", "UNKNOWN")

        post_folder = (
            MEDIA_DIRECTORY
            / str(user_id)
            / str(account_id)
            / str(post_id)
        )

        assets = []

        # Identify the media items belonging to this post.
        if media_type == "IMAGE":
            media_items = [{
                "id": post_id,
                "media_type": "IMAGE",
                "media_url": post.get("media_url")
            }]

        elif media_type == "CAROUSEL_ALBUM":
            children = post.get("children", {}).get("data", [])
            media_items = children

        else:
            media_items = []

        for index, item in enumerate(media_items, start=1):

            item_type = item.get("media_type", "UNKNOWN")

            if item_type != "IMAGE":
                continue

            media_id = item.get("id")
            filename = f"slide_{index:02d}"

            # -----------------------------------------
            # CHECK SQLITE BEFORE DOWNLOADING
            # -----------------------------------------

            existing = existing_assets.get(
                (user_id, str(account_id), post_id, index)
            )

            if existing:
                saved_path = existing.get("local_path")

                if (
                    existing.get("download_status")
                    in successful_statuses
                    and saved_path
                ):
                    absolute_path = PROJECT_ROOT / saved_path

                    if absolute_path.is_file():
                        assets.append({
                            "slide_index": index,
                            "media_id": existing.get("media_id") or media_id,
                            "media_type": item_type,
                            "local_path": saved_path,
                            "download_status": "already_in_database"
                        })

                        continue

            # -----------------------------------------
            # DOWNLOAD ONLY IF NOT ALREADY STORED
            # -----------------------------------------

            url = item.get("media_url")

            local_path, status = download_file(
                url,
                post_folder,
                filename
            )

            assets.append({
                "slide_index": index,
                "media_id": media_id,
                "media_type": item_type,
                "local_path": local_path,
                "download_status": status
            })

        post["media_assets"] = assets

        if any(
            asset["download_status"] in successful_statuses
            or asset["download_status"] == "downloaded"
            for asset in assets
        ):
            post["media_download_status"] = "downloaded"
        else:
            post["media_download_status"] = "no_images_downloaded"

    return posts


# ---------------------------------------------------------
# SAVE INSTAGRAM DATA TO SQLITE
# ---------------------------------------------------------

def save_instagram_data(data, user_id=DEFAULT_USER_ID):

    initialize_database()

    account = data.get("account", {})
    profile = data.get("profile", {})

    account_id = account.get(
        "id",
        profile.get("id")
    )
    if not account_id:
        raise ValueError("Instagram data is missing an account ID.")
    account_id = str(account_id)

    with db_session() as conn:

        for post in data.get("posts", []):

            post_id = post["id"]

            conn.execute("""
                INSERT INTO posts (
                    user_id,
                    post_id,
                    account_id,
                    timestamp,
                    media_type,
                    caption,
                    permalink,
                    raw_json,
                    saved_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(user_id, account_id, post_id) DO UPDATE SET
                    timestamp = excluded.timestamp,
                    media_type = excluded.media_type,
                    caption = excluded.caption,
                    permalink = excluded.permalink,
                    raw_json = excluded.raw_json,
                    saved_at = excluded.saved_at
            """, (
                user_id,
                post_id,
                account_id,
                post.get("timestamp"),
                post.get("media_type"),
                post.get("caption"),
                post.get("permalink"),
                json.dumps(post),
                datetime.now(timezone.utc).isoformat()
            ))

            # Replace the stored asset list for this post.
            conn.execute("""
                DELETE FROM media_assets
                WHERE user_id = ? AND account_id = ? AND post_id = ?
            """, (user_id, account_id, post_id))

            for asset in post.get("media_assets", []):

                conn.execute("""
                    INSERT INTO media_assets (
                        user_id,
                        account_id,
                        post_id,
                        slide_index,
                        media_id,
                        media_type,
                        local_path,
                        download_status
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    user_id,
                    account_id,
                    post_id,
                    asset["slide_index"],
                    asset.get("media_id"),
                    asset.get("media_type"),
                    asset.get("local_path"),
                    asset.get("download_status")
                ))

    return str(DB_PATH)
