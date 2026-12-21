"""Centralized PostSense project settings."""

from pathlib import Path
from urllib.parse import urljoin

from dotenv import dotenv_values


PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent

ENV_FILE = PROJECT_ROOT / ".env"

INSTAGRAM_AUTH_BASE_URL = "http://127.0.0.1:8000"
INSTAGRAM_LOGIN_PATH = "auth/instagram/login"


def load_credentials():
    """Load local credentials from the project .env file."""

    return dotenv_values(ENV_FILE)


def get_instagram_login_url(credentials):
    """Build the login URL for the separately hosted Instagram auth API."""

    base_url = (
        credentials.get("INSTAGRAM_AUTH_BASE_URL")
        or INSTAGRAM_AUTH_BASE_URL
    )

    return urljoin(
        f"{base_url.rstrip('/')}/",
        INSTAGRAM_LOGIN_PATH
    )
