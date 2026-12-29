"""Instagram OAuth connection flow for local PostSense users."""

import os
import secrets
import time
from html import escape
from urllib.parse import urlencode

import requests
from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.responses import HTMLResponse, RedirectResponse

from postsense.config.settings import ENV_FILE
from postsense.integrations.instagram.api import (
    fetch_instagram_data,
    list_instagram_accounts,
)
from postsense.persistence.schema import DEFAULT_USER_ID

load_dotenv(ENV_FILE)

app = FastAPI(title="PostSense Instagram Authentication")
GRAPH_API = "https://graph.facebook.com/v27.0"
AUTHORIZATION_TTL_SECONDS = 600

# OAuth states and temporary tokens stay server-side and are never rendered.
pending_authorizations = {}


def _discard_expired_authorizations():
    now = time.time()
    expired_states = [
        state for state, pending in pending_authorizations.items()
        if now - pending.get("created_at", now) > AUTHORIZATION_TTL_SECONDS
    ]
    for state in expired_states:
        pending_authorizations.pop(state, None)


@app.get("/")
def health_check():
    return {"status": "PostSense Unified Login server is running"}


@app.get("/auth/instagram/login")
def instagram_login():
    _discard_expired_authorizations()
    app_id = os.getenv("META_APP_ID")
    config_id = os.getenv("INSTAGRAM_CONFIG_ID")
    redirect_uri = os.getenv("INSTAGRAM_REDIRECT_URI")

    if not all([app_id, config_id, redirect_uri]):
        return HTMLResponse(
            "Instagram login is not configured. Check the local Meta app settings.",
            status_code=500,
        )

    state = secrets.token_urlsafe(32)
    pending_authorizations[state] = {
        "user_id": DEFAULT_USER_ID,
        "created_at": time.time(),
    }
    login_url = "https://www.facebook.com/dialog/oauth?" + urlencode({
        "client_id": app_id,
        "config_id": config_id,
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "display": "popup",
        "prompt": "login",
        "state": state,
    })
    return RedirectResponse(login_url)


def _complete_connection(state, account_id):
    _discard_expired_authorizations()
    pending = pending_authorizations.get(state)
    if not pending or not pending.get("access_token"):
        return HTMLResponse(
            "This Instagram connection session expired. Please try again.",
            status_code=400,
        )

    account = next(
        (
            item for item in pending.get("accounts", [])
            if str(item.get("id")) == str(account_id)
        ),
        None,
    )
    if account is None:
        return HTMLResponse(
            "The selected Instagram account is not available for this login.",
            status_code=400,
        )

    try:
        data = fetch_instagram_data(
            pending["access_token"],
            account_id=str(account_id),
            user_id=pending["user_id"],
        )
    except (requests.RequestException, KeyError, ValueError):
        pending_authorizations.pop(state, None)
        return HTMLResponse(
            "Instagram could not be connected or its account data could not be loaded. "
            "Please try again.",
            status_code=502,
        )

    profile = data.get("profile", {})
    username = escape(profile.get("username") or "Instagram account")
    post_count = len(data.get("posts", []))
    pending_authorizations.pop(state, None)
    return HTMLResponse(f"""
        <html>
          <head><title>PostSense Instagram Connection</title></head>
          <body style="font-family:Arial; padding:40px;">
            <h1>Instagram connected</h1>
            <h2>@{username}</h2>
            <p>{post_count} recent posts are available in PostSense.</p>
            <p>Return to the PostSense dashboard to select this account.</p>
          </body>
        </html>
    """)


@app.get("/auth/instagram/callback")
def instagram_callback(code: str = None, state: str = None, error: str = None):
    _discard_expired_authorizations()
    if error:
        if state:
            pending_authorizations.pop(state, None)
        return HTMLResponse(
            "Instagram authorization was not completed. You can try connecting again.",
            status_code=400,
        )

    if not state or state not in pending_authorizations:
        return HTMLResponse(
            "Invalid or expired login session. Please try again.",
            status_code=400,
        )
    if not code:
        pending_authorizations.pop(state, None)
        return HTMLResponse(
            "Meta did not return an authorization code.",
            status_code=400,
        )

    app_id = os.getenv("META_APP_ID")
    app_secret = os.getenv("META_APP_SECRET")
    redirect_uri = os.getenv("INSTAGRAM_REDIRECT_URI")
    if not all([app_id, app_secret, redirect_uri]):
        pending_authorizations.pop(state, None)
        return HTMLResponse(
            "Instagram login is not configured. Check the local Meta app settings.",
            status_code=500,
        )

    try:
        token_response = requests.get(
            f"{GRAPH_API}/oauth/access_token",
            params={
                "client_id": app_id,
                "client_secret": app_secret,
                "redirect_uri": redirect_uri,
                "code": code,
            },
            timeout=30,
        )
        token_response.raise_for_status()
        access_token = token_response.json().get("access_token")
        if not access_token:
            pending_authorizations.pop(state, None)
            return HTMLResponse(
                "Meta did not return an access credential. Please try again.",
                status_code=502,
            )

        accounts = list_instagram_accounts(access_token)
        if not accounts:
            pending_authorizations.pop(state, None)
            return HTMLResponse(
                "No Instagram professional accounts were shared with PostSense.",
                status_code=400,
            )
    except (requests.RequestException, ValueError):
        pending_authorizations.pop(state, None)
        return HTMLResponse(
            "Instagram authorization could not be completed. Please try again.",
            status_code=502,
        )

    pending_authorizations[state].update({
        "access_token": access_token,
        "accounts": accounts,
    })

    if len(accounts) == 1:
        return _complete_connection(state, accounts[0]["id"])

    options = "".join(
        (
            "<li><a href=\"/auth/instagram/connect?"
            + urlencode({"state": state, "account_id": str(item["id"])})
            + "\">@"
            + escape(item.get("username") or str(item["id"]))
            + "</a></li>"
        )
        for item in accounts
        if item.get("id") is not None
    )
    return HTMLResponse(f"""
        <html>
          <head><title>Select Instagram account</title></head>
          <body style="font-family:Arial; padding:40px;">
            <h1>Choose an Instagram account</h1>
            <p>Select the professional account to connect to PostSense.</p>
            <ul>{options}</ul>
          </body>
        </html>
    """)


@app.get("/auth/instagram/connect")
def connect_instagram_account(state: str, account_id: str):
    return _complete_connection(state, account_id)
