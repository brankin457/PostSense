
"""
instagram_data.py

PURPOSE:
1. Connect to the Instagram Graph API.
2. Retrieve the connected Instagram account.
3. Retrieve posts using pagination instead of stopping at 10.
4. Retrieve likes, comments, views, and shares when available.
5. Preserve missing metrics and detailed API errors.

IMPORTANT:
- Missing insights are stored as None, never zero.
- max_posts controls how many posts we retrieve.
- Instagram may not provide insights for older posts.
"""

import requests

from postsense.integrations.instagram.media_storage import (
    download_post_media,
    save_instagram_data
)
from postsense.persistence.accounts import save_account_connection
from postsense.persistence.schema import DEFAULT_USER_ID


GRAPH_API = "https://graph.facebook.com/v27.0"


# ---------------------------------------------------------
# STEP 1: Retrieve Instagram account and post data.
# ---------------------------------------------------------

def list_instagram_accounts(access_token):
    """Return professional Instagram accounts available to this authorization."""
    response = requests.get(
        f"{GRAPH_API}/me/assigned_instagram_accounts",
        headers={"Authorization": f"Bearer {access_token}"},
        params={"fields": "id,username"},
        timeout=30,
    )
    response.raise_for_status()
    return response.json().get("data", [])


def fetch_instagram_data(
    access_token,
    max_posts=100,
    account_id=None,
    user_id=DEFAULT_USER_ID,
):

    session = requests.Session()

    session.headers.update({
        "Authorization": f"Bearer {access_token}"
    })

    # -----------------------------------------------------
    # STEP 2: Create a helper for Graph API requests.
    # -----------------------------------------------------

    def get(endpoint, params=None):

        response = session.get(
            f"{GRAPH_API}/{endpoint}",
            params=params or {},
            timeout=30
        )

        response.raise_for_status()

        return response.json()

    # This helper follows Instagram's complete pagination URL.
    def get_next_page(url):

        response = session.get(
            url,
            timeout=30
        )

        response.raise_for_status()

        return response.json()

    # -----------------------------------------------------
    # STEP 3: Find the Instagram account shared with the app.
    # -----------------------------------------------------

    accounts = list_instagram_accounts(access_token)

    if not accounts:
        raise ValueError(
            "No Instagram accounts were shared with PostSense."
        )

    if account_id is None:
        account = accounts[0]
    else:
        account = next(
            (item for item in accounts if str(item.get("id")) == str(account_id)),
            None
        )
        if account is None:
            raise ValueError("The selected Instagram account is not available.")

    account_id = account["id"]

    # -----------------------------------------------------
    # STEP 4: Retrieve profile information.
    # -----------------------------------------------------

    profile = get(
        account_id,
        {
            "fields": (
                "id,username,name,biography,website,profile_picture_url,"
                "followers_count,follows_count,media_count"
            )
        }
    )

    # -----------------------------------------------------
    # STEP 5: Retrieve posts using pagination.
    # -----------------------------------------------------

    posts = []

    # Request up to 100 posts per page.
    # Instagram returns a paging.next URL when another page exists.
    page = get(
        f"{account_id}/media",
        {
            "fields": (
                "id,caption,media_type,media_product_type,"
                "permalink,timestamp,like_count,comments_count,"
                "media_url,thumbnail_url,"
                "children{id,media_type,media_url,thumbnail_url}"
            ),
            "limit": 100
        }
    )

    while True:

        # Add posts from the current page.
        page_posts = page.get("data", [])

        posts.extend(page_posts)

        # Stop if we have reached our requested post limit.
        if max_posts is not None and len(posts) >= max_posts:
            posts = posts[:max_posts]
            break

        # Look for the next page.
        next_url = page.get("paging", {}).get("next")

        if not next_url:
            break

        # Retrieve the next page.
        page = get_next_page(next_url)

    # -----------------------------------------------------
    # STEP 6: Retrieve views and shares for each post.
    # -----------------------------------------------------

    def retrieve_insight(post_id, metric_name):

        """
        Retrieve one insight metric for one post.

        Returns:
            value, status, error

        A missing metric is not automatically treated as zero.
        """

        try:

            insights_data = get(
                f"{post_id}/insights",
                {"metric": metric_name}
            )

            metrics = insights_data.get("data", [])

            metric = next(
                (
                    item for item in metrics
                    if item.get("name") == metric_name
                ),
                None
            )

            if metric is None:
                return None, "no_data", None

            values = metric.get("values", [])

            value = None

            if values:
                value = values[0].get("value")

            if value is None:
                total_value = metric.get("total_value")

                if isinstance(total_value, dict):
                    value = total_value.get("value")

            if value is not None:
                return value, "available", None

            return None, "no_data", None

        except requests.HTTPError as exc:

            error_data = {}

            if exc.response is not None:
                try:
                    error_data = exc.response.json().get("error", {})
                except ValueError:
                    pass

            error = {
                "message": error_data.get("message", str(exc)),
                "code": error_data.get("code"),
                "subcode": error_data.get("error_subcode"),
                "type": error_data.get("type"),
                "user_title": error_data.get("error_user_title"),
                "user_message": error_data.get("error_user_msg"),
                "fbtrace_id": error_data.get("fbtrace_id"),
                "http_status": (
                    exc.response.status_code
                    if exc.response is not None
                    else None
                )
            }

            return None, "error", error

        except requests.RequestException as exc:

            return None, "error", {
                "message": str(exc),
                "type": type(exc).__name__
            }

    # Retrieve insights for every post.
    for post in posts:

        # Views.
        views, views_status, views_error = retrieve_insight(
            post["id"],
            "views"
        )

        post["views"] = views
        post["views_status"] = views_status
        post["views_error"] = views_error

        # Shares.
        shares, shares_status, shares_error = retrieve_insight(
            post["id"],
            "shares"
        )

        post["shares"] = shares
        post["shares_status"] = shares_status
        post["shares_error"] = shares_error

        # Historical follower count is not supplied by this endpoint.
        # Leave it missing rather than substituting today's follower count.
        post["followers_at_posting"] = None

    # -----------------------------------------------------
    # STEP 7: Download media files.
    # -----------------------------------------------------

    posts = download_post_media(
        posts,
        account_id,
        user_id=user_id,
    )

    # -----------------------------------------------------
    # STEP 8: Package all Instagram information.
    # -----------------------------------------------------

    result = {
        "accounts": accounts,
        "account": account,
        "profile": profile,
        "posts": posts,
        "posts_retrieved": len(posts),
        "post_limit": max_posts
    }

    # -----------------------------------------------------
    # STEP 9: Save everything to SQLite.
    # -----------------------------------------------------

    save_account_connection(user_id, account, profile, access_token)
    database_path = save_instagram_data(result, user_id=user_id)

    result["database_path"] = database_path

    return result


def revoke_access_token(access_token):
    """Ask Meta to revoke this authorization without exposing its token."""
    response = requests.delete(
        f"{GRAPH_API}/me/permissions",
        headers={"Authorization": f"Bearer {access_token}"},
        timeout=30,
    )
    response.raise_for_status()