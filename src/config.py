"""
Copyleft 2026, Germano Castanho
Licensed under the GNU GPL v3.0
"""

import os
import secrets
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


class Config:
    """Holds the application configuration values loaded from environment variables, including the secret key, database URI, debug flag, and modification tracking setting, with secure defaults when variables are missing."""

    DEBUG = os.getenv("FLASK_DEBUG", "0").lower() in {"1", "true", "yes"}
    SECRET_KEY = os.getenv("SECRET_KEY") or secrets.token_urlsafe(32)
    SQLALCHEMY_DATABASE_URI = os.getenv(
        "DATABASE_URL",
        f"sqlite:///{BASE_DIR / 'data' / 'kanban.sqlite3'}",
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False


class TestingConfig(Config):
    """Extends the base configuration for test execution, enabling test mode, disabling CSRF protection, and pointing the database to a temporary SQLite file isolated from development data."""

    TESTING = True
    WTF_CSRF_ENABLED = False
    SQLALCHEMY_DATABASE_URI = "sqlite:////tmp/kanban_test.sqlite3"
