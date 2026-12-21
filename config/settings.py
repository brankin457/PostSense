"""Centralized PostSense project settings."""

from pathlib import Path

from dotenv import dotenv_values


PROJECT_ROOT = Path(__file__).resolve().parent.parent

ENV_FILE = PROJECT_ROOT / ".env"


def load_credentials():
    """Load local credentials from the project .env file."""

    return dotenv_values(ENV_FILE)
