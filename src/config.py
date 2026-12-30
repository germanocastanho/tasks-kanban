"""
Copyleft 2026, Germano Castanho
Licensed under the GNU GPL v3.0
"""

import os
import secrets
import sys
from collections.abc import Mapping
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def user_data_dir() -> Path:
    """Returns the per-user data folder of the operating system, so the database lives outside the installation directory."""

    if sys.platform == "win32":
        base = Path(os.getenv("APPDATA") or Path.home() / "AppData" / "Roaming")
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = Path(os.getenv("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    return base / "tasks-kanban"


def database_uri(default_dir: Path) -> str:
    """Builds the database URI from DATABASE_URL when set, otherwise from DATA_DIR or the given default folder."""

    data_dir = Path(os.getenv("DATA_DIR") or default_dir)
    return os.getenv("DATABASE_URL") or f"sqlite:///{data_dir / 'kanban.sqlite3'}"


class Config:
    """Holds the settings shared by every environment. Values that differ between development, testing, and production are overridden by the subclasses below."""

    DEBUG = False
    TESTING = False
    SECRET_KEY = os.getenv("SECRET_KEY")
    SQLALCHEMY_DATABASE_URI = database_uri(user_data_dir())
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    TRUSTED_HOSTS = ("127.0.0.1", "localhost")
    WTF_CSRF_TIME_LIMIT = None


class DevelopmentConfig(Config):
    """Enables debug mode on demand through FLASK_DEBUG and accepts a random secret key, which is convenient locally but invalidates sessions on each restart."""

    DEBUG = os.getenv("FLASK_DEBUG", "0").lower() in {"1", "true", "yes"}
    SECRET_KEY = os.getenv("SECRET_KEY") or secrets.token_urlsafe(32)
    SQLALCHEMY_DATABASE_URI = database_uri(BASE_DIR / "data")


class TestingConfig(Config):
    """Runs tests against an in-memory SQLite database with CSRF disabled and a fixed secret key, isolated from any development data."""

    TESTING = True
    WTF_CSRF_ENABLED = False
    SECRET_KEY = "testing-only-secret"
    SQLALCHEMY_DATABASE_URI = "sqlite://"


class ProductionConfig(Config):
    """Keeps debug mode off and requires SECRET_KEY to come from the environment."""


CONFIGS: dict[str, type[Config]] = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}


def get_config() -> type[Config]:
    """Returns the configuration class selected by APP_ENV, defaulting to production so a missing variable never enables development behavior."""

    name = os.getenv("APP_ENV", "production")
    if name not in CONFIGS:
        raise RuntimeError(
            f"Invalid APP_ENV {name!r}. Expected one of: {', '.join(CONFIGS)}."
        )
    return CONFIGS[name]


def validate_config(config: Mapping[str, object]) -> None:
    """Stops the application at startup when a required value is missing, instead of failing later on the first request."""

    if not config.get("SECRET_KEY"):
        raise RuntimeError(
            "SECRET_KEY is not set. Define it in the environment or in .env."
        )
