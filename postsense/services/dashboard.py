"""Cached Instagram retrieval and account-scoped analysis services."""

import hashlib
import json

import requests
import streamlit as st

from postsense.analytics.performance_scoring import score_posts
from postsense.analytics.comparison_groups import (
    build_comparison_groups,
    summarize_comparison_groups,
)
from postsense.analytics.bootstrap_analysis import bootstrap_ranking_stability
from postsense.analytics.statistical_validation import evaluate_data_readiness
from postsense.integrations.instagram.api import (
    fetch_instagram_data,
    revoke_access_token,
)
from postsense.persistence.accounts import get_account_token
from postsense.persistence.connection import db_session
from postsense.persistence.credentials import (
    delete_account_token,
    has_shared_token,
)
from postsense.persistence.schema import DEFAULT_USER_ID, initialize_database


@st.cache_data(ttl=300, show_spinner=False)
def load_instagram_data(user_id, account_id, access_token):
    """Refresh one connected account; account identity is part of the cache key."""
    if not access_token:
        return load_saved_account_data(user_id, account_id)
    return fetch_instagram_data(
        access_token,
        max_posts=100,
        account_id=account_id,
        user_id=user_id,
    )


def load_saved_account_data(user_id=DEFAULT_USER_ID, account_id=None):
    """Load one account's last saved profile and posts without network access."""
    if account_id is None:
        return None
    initialize_database()
    with db_session() as conn:
        account_row = conn.execute("""
            SELECT account_id, username, name, biography, website,
                   profile_picture_url, followers_count, follows_count,
                   media_count
            FROM instagram_accounts
            WHERE user_id = ? AND account_id = ? AND is_active = 1
        """, (user_id, str(account_id))).fetchone()
        if account_row is None:
            return None

        post_rows = conn.execute("""
            SELECT raw_json
            FROM posts
            WHERE user_id = ? AND account_id = ?
            ORDER BY timestamp DESC
        """, (user_id, str(account_id))).fetchall()

    posts = [json.loads(row["raw_json"]) for row in post_rows if row["raw_json"]]
    profile = dict(account_row)
    return {
        "account": {"id": str(account_id), "username": profile.get("username")},
        "profile": profile,
        "posts": posts,
        "posts_retrieved": len(posts),
        "post_limit": 100,
    }


def load_account_for_dashboard(user_id, account_id, access_token):
    """Refresh one account, falling back to its saved data with an explicit error."""
    try:
        return load_instagram_data(user_id, account_id, access_token), None
    except (requests.RequestException, KeyError, ValueError) as error:
        return load_saved_account_data(user_id, account_id), error


@st.cache_data(ttl=300, show_spinner=False)
def analyze_account(user_id, account_id, posts):
    """Calculate lightweight account analytics without bootstrap processing."""
    scoring_results = score_posts(posts)
    scored_posts = scoring_results["posts"]
    comparison_results = build_comparison_groups(
        scored_posts,
        minimum_group_size=8,
    )
    comparison_summary = summarize_comparison_groups(comparison_results)
    readiness = evaluate_data_readiness(scored_posts)
    return {
        "scoring": scoring_results,
        "posts": scored_posts,
        "comparison": comparison_results,
        "comparison_summary": comparison_summary,
        "readiness": readiness,
    }


def bootstrap_session_state_key(user_id, account_id, posts):
    """Identify a bootstrap result by owner, account, and exact input data."""
    serialized_posts = json.dumps(
        posts,
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    ).encode("utf-8")
    digest = hashlib.sha256(serialized_posts).hexdigest()
    return f"bootstrap_result:{user_id}:{account_id}:{digest}"


@st.cache_data(ttl=3600, show_spinner=False)
def run_bootstrap_analysis(user_id, account_id, posts):
    """Run the existing bootstrap method only when explicitly requested."""
    return bootstrap_ranking_stability(posts, n_bootstrap=1000)


def disconnect_account(user_id, account_id):
    """Disconnect one account, revoking its token only when no active account shares it."""
    account_id = str(account_id)
    token = get_account_token(user_id, account_id)
    revoke_failed = False

    if token:
        if not has_shared_token(token, user_id, account_id):
            try:
                revoke_access_token(token)
            except requests.RequestException:
                revoke_failed = True

    delete_account_token(user_id, account_id)
    initialize_database()
    with db_session() as conn:
        conn.execute("""
            UPDATE instagram_accounts
            SET is_active = 0, updated_at = datetime('now')
            WHERE user_id = ? AND account_id = ?
        """, (user_id, account_id))

    return {"revocation_failed": revoke_failed}
