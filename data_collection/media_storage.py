
import json
import mimetypes
import sqlite3

from datetime import datetime, timezone
from pathlib import Path

import requests


# ---------------------------------------------------------
# STORAGE LOCATIONS
# ---------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parent.parent

MEDIA_DIRECTORY = PROJECT_ROOT / "data" / "media"
DATABASE_PATH = PROJECT_ROOT / "data" / "postsense.db"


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


def download_post_media(posts, account_id):
    """
    Download Instagram images while checking SQLite first.

    Existing images are reused when:
    - The database contains their media record.
    - The recorded local file still exists.
    """

    # Make sure the database and tables exist.
    initialize_database()

    # Load previously saved media records from SQLite.
    with sqlite3.connect(DATABASE_PATH) as connection:
        existing_records = connection.execute("""
            SELECT
                post_id,
                slide_index,
                media_id,
                media_type,
                local_path,
                download_status
            FROM media_assets
        """).fetchall()

    # Index records for quick lookup.
    existing_assets = {
        (row[0], row[1]): {
            "media_id": row[2],
            "media_type": row[3],
            "local_path": row[4],
            "download_status": row[5]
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
                (post_id, index)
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
# CREATE SQLITE DATABASE
# ---------------------------------------------------------

def initialize_database():

    DATABASE_PATH.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    with sqlite3.connect(DATABASE_PATH) as connection:

        connection.execute("""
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

        connection.execute("""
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


# ---------------------------------------------------------
# SAVE INSTAGRAM DATA TO SQLITE
# ---------------------------------------------------------

def save_instagram_data(data):

    initialize_database()

    account = data.get("account", {})
    profile = data.get("profile", {})

    account_id = account.get(
        "id",
        profile.get("id")
    )

    with sqlite3.connect(DATABASE_PATH) as connection:

        for post in data.get("posts", []):

            post_id = post["id"]

            connection.execute("""
                INSERT OR REPLACE INTO posts (
                    post_id,
                    account_id,
                    timestamp,
                    media_type,
                    caption,
                    permalink,
                    raw_json,
                    saved_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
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
            connection.execute("""
                DELETE FROM media_assets
                WHERE post_id = ?
            """, (post_id,))

            for asset in post.get("media_assets", []):

                connection.execute("""
                    INSERT INTO media_assets (
                        post_id,
                        slide_index,
                        media_id,
                        media_type,
                        local_path,
                        download_status
                    )
                    VALUES (?, ?, ?, ?, ?, ?)
                """, (
                    post_id,
                    asset["slide_index"],
                    asset.get("media_id"),
                    asset.get("media_type"),
                    asset.get("local_path"),
                    asset.get("download_status")
                ))

    return str(DATABASE_PATH)
 