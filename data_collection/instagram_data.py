
import requests

GRAPH_API = "https://graph.facebook.com/v27.0"


def fetch_instagram_data(access_token):
    """Retrieve shared Instagram accounts, profile information, and recent posts."""

    headers = {"Authorization": f"Bearer {access_token}"}

    def get(endpoint, params=None):
        response = requests.get(
            f"{GRAPH_API}/{endpoint}",
            headers=headers,
            params=params or {},
            timeout=30,
        )
        response.raise_for_status()
        return response.json()

    # Find Instagram accounts shared with PostSense.
    accounts_data = get(
        "me/assigned_instagram_accounts",
        {"fields": "id,username"},
    )

    accounts = accounts_data.get("data", [])

    if not accounts:
        raise ValueError(
            "No Instagram accounts were shared with PostSense."
        )

    # For this first prototype, use the first shared account.
    account = accounts[0]
    account_id = account["id"]

    # Retrieve account profile.
    profile = get(
    account_id,
    {
        "fields": "id,username,name,biography,website,"
                  "followers_count,follows_count,media_count"
    },
    
    )
    # Retrieve the ten most recent posts.
    posts_data = get(
        f"{account_id}/media",
        {
            "fields": (
                "id,caption,media_type,permalink,timestamp,"
                "like_count,comments_count"
            ),
            "limit": 10,
        },
    )

    return {
        "accounts": accounts,
        "account": account,
        "profile": profile,
        "posts": posts_data.get("data", []),
    }
