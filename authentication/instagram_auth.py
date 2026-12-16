
import os
import secrets
from pathlib import Path
from urllib.parse import urlencode
from html import escape

import requests
from dotenv import load_dotenv, set_key
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from data_collection.instagram_data import fetch_instagram_data


# ==========================================
# PROJECT CONFIGURATION
# ==========================================

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ENV_FILE = PROJECT_ROOT / ".env"

load_dotenv(ENV_FILE)

app = FastAPI(title="PostSense Instagram Authentication")

GRAPH_API = "https://graph.facebook.com/v27.0"

# Temporary state storage for local development.
pending_states = set()


# ==========================================
# HEALTH CHECK
# ==========================================

@app.get("/")
def health_check():
    return {
        "status": "PostSense Unified Login server is running"
    }


# ==========================================
# INSTAGRAM LOGIN
# ==========================================

@app.get("/auth/instagram/login")
def instagram_login():

    app_id = os.getenv("META_APP_ID")
    config_id = os.getenv("INSTAGRAM_CONFIG_ID")
    redirect_uri = os.getenv("INSTAGRAM_REDIRECT_URI")

    if not all([app_id, config_id, redirect_uri]):
        return HTMLResponse(
            "Missing META_APP_ID, INSTAGRAM_CONFIG_ID, "
            "or INSTAGRAM_REDIRECT_URI in .env.",
            status_code=500,
        )

    # Generate security state.
    state = secrets.token_urlsafe(32)
    pending_states.add(state)

    # Build Meta Unified Login URL.
    
    params = {
        "client_id": app_id,
        "config_id": config_id,
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "display": "popup",
        "prompt": "login",
        "state": state,
    }


    login_url = (
        "https://www.facebook.com/dialog/oauth?"
        + urlencode(params)
    )

    return RedirectResponse(login_url)


# ==========================================
# INSTAGRAM CALLBACK
# ==========================================

@app.get("/auth/instagram/callback")
def instagram_callback(request: Request):

    code = request.query_params.get("code")
    state = request.query_params.get("state")
    error = request.query_params.get("error")
    error_description = request.query_params.get(
        "error_description"
    )

    # Check whether Instagram authorization failed.
    if error:
        message = escape(error_description or error)

        return HTMLResponse(
            f"<h2>Instagram authorization was not completed</h2>"
            f"<p>{message}</p>",
            status_code=400,
        )

    # Validate login state.
    if not state or state not in pending_states:
        return HTMLResponse(
            "Invalid or expired login session. Please try again.",
            status_code=400,
        )

    pending_states.remove(state)

    if not code:
        return HTMLResponse(
            "Meta did not return an authorization code.",
            status_code=400,
        )

    app_id = os.getenv("META_APP_ID")
    app_secret = os.getenv("META_APP_SECRET")

    if not app_id or not app_secret:
        return HTMLResponse(
            "Missing Meta App ID or App Secret in .env.",
            status_code=500,
        )

    try:

        # ==========================================
        # EXCHANGE AUTHORIZATION CODE FOR TOKEN
        # ==========================================

        
        token_response = requests.get(
            f"{GRAPH_API}/oauth/access_token",
            params={
                "client_id": app_id,
                "client_secret": app_secret,
                "redirect_uri": os.getenv("INSTAGRAM_REDIRECT_URI"),
                "code": code,
            },
            timeout=30,
        )

        token_data = token_response.json()

        if not token_response.ok or "access_token" not in token_data:
            error_data = token_data.get("error", {})

            error_message = escape(
                str(error_data.get("message", "No access token returned."))
            )
            error_type = escape(str(error_data.get("type", "Unknown")))
            error_code = escape(str(error_data.get("code", "Unknown")))
            error_subcode = escape(
                str(error_data.get("error_subcode", "None"))
            )
            trace_id = escape(
                str(error_data.get("fbtrace_id", "Unavailable"))
            )

            return HTMLResponse(
                f"""
                <h2>Meta Token Exchange Failed</h2>
                <p><b>HTTP Status:</b> {token_response.status_code}</p>
                <p><b>Error:</b> {error_message}</p>
                <p><b>Type:</b> {error_type}</p>
                <p><b>Error Code:</b> {error_code}</p>
                <p><b>Subcode:</b> {error_subcode}</p>
                <p><b>Trace ID:</b> {trace_id}</p>
                """,
                status_code=400,
            )

        access_token = token_data["access_token"]


        # ==========================================
        # RETRIEVE INSTAGRAM ACCOUNT DATA
        # ==========================================

        instagram_data = fetch_instagram_data(
            access_token
        )

        profile = instagram_data["profile"]
        posts = instagram_data["posts"]
        account = instagram_data["account"]

        # ==========================================
        # RETRIEVE BUSINESS INFORMATION
        # ==========================================

        business_response = requests.get(
            f"{GRAPH_API}/me",
            headers={
                "Authorization": f"Bearer {access_token}"
            },
            params={
                "fields": "client_business_id"
            },
            timeout=30,
        )

        business_response.raise_for_status()

        business_id = business_response.json().get(
            "client_business_id", ""
        )

        # ==========================================
        # SAVE LOCAL PROTOTYPE CREDENTIALS
        # ==========================================

        set_key(
            str(ENV_FILE),
            "INSTAGRAM_ACCESS_TOKEN",
            access_token,
        )

        set_key(
            str(ENV_FILE),
            "INSTAGRAM_USER_ID",
            str(account["id"]),
        )

        set_key(
            str(ENV_FILE),
            "INSTAGRAM_USERNAME",
            profile.get("username", ""),
        )

        set_key(
            str(ENV_FILE),
            "INSTAGRAM_CLIENT_BUSINESS_ID",
            str(business_id),
        )

        # ==========================================
        # PREPARE ACCOUNT INFORMATION
        # ==========================================

        username = escape(
            profile.get("username", "Unknown")
        )

        account_type = escape(
            profile.get("account_type", "Unknown")
        )

        media_count = escape(
            str(profile.get("media_count", "Unknown"))
        )

        # ==========================================
        # BUILD RECENT POSTS TABLE
        # ==========================================

        post_rows = ""

        for post in posts:

            post_type = escape(
                str(post.get("media_type", "Unknown"))
            )

            timestamp = escape(
                str(post.get("timestamp", "Unknown"))
            )

            caption = escape(
                str(post.get("caption", ""))[:150]
            )

            likes = escape(
                str(post.get("like_count", "Unavailable"))
            )

            comments = escape(
                str(post.get("comments_count", "Unavailable"))
            )

            permalink = escape(
                str(post.get("permalink", "")),
                quote=True,
            )

            post_rows += f"""
                <tr>
                    <td>{post_type}</td>
                    <td>{timestamp}</td>
                    <td>{likes}</td>
                    <td>{comments}</td>
                    <td>{caption}</td>
                    <td>
                        <a href="{permalink}" target="_blank"
                           rel="noopener noreferrer">
                            View post
                        </a>
                    </td>
                </tr>
            """

        if not posts:
            post_rows = (
                "<tr><td colspan='6'>"
                "No posts were returned."
                "</td></tr>"
            )

        # ==========================================
        # DISPLAY SUCCESS PAGE
        # ==========================================

        return HTMLResponse(f"""
            <html>
            <head>
                <title>PostSense Instagram Connection</title>
            </head>

            <body style="font-family:Arial; padding:40px;">

                <h1>Instagram connected! 🎉</h1>

                <h2>@{username}</h2>

                <p>Account type: {account_type}</p>
                <p>Total posts: {media_count}</p>
                <p>Posts retrieved: {len(posts)}</p>

                <h2>Your 10 most recent posts</h2>

                <table border="1" cellpadding="9" cellspacing="0">

                    <tr>
                        <th>Type</th>
                        <th>Published</th>
                        <th>Likes</th>
                        <th>Comments</th>
                        <th>Caption</th>
                        <th>Instagram</th>
                    </tr>

                    {post_rows}

                </table>

                <p>You can return to PostSense now!</p>

            </body>
            </html>
        """)

    # ==========================================
    # ERROR HANDLING
    # ==========================================

    except requests.RequestException as exc:

        details = (
            "Check the Uvicorn terminal for more information."
        )

        if exc.response is not None:

            try:
                error_data = exc.response.json().get(
                    "error", {}
                )

                details = escape(
                    error_data.get("message", details)
                )

            except ValueError:
                pass

        return HTMLResponse(
            f"<h2>Instagram connection or data retrieval failed</h2>"
            f"<p>{details}</p>",
            status_code=502,
        )

    except (KeyError, ValueError) as exc:

        return HTMLResponse(
            f"<h2>Instagram returned an unexpected response</h2>"
            f"<p>{escape(str(exc))}</p>",
            status_code=502,
        )
