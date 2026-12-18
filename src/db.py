"""
Copyleft 2026, Germano Castanho
Licensed under the GNU GPL v3.0
"""

import sqlite3
from pathlib import Path

from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import URL, Engine, event

SQLITE_PRAGMAS = (
    "foreign_keys = ON",
    "journal_mode = WAL",
    "synchronous = NORMAL",
    "busy_timeout = 5000",
)

db = SQLAlchemy()


@event.listens_for(Engine, "connect")
def set_sqlite_pragmas(dbapi_connection: object, _connection_record: object) -> None:
    """Applies the SQLite pragmas to every new connection, because SQLite keeps them per connection and not in the database file."""

    if not isinstance(dbapi_connection, sqlite3.Connection):
        return
    cursor = dbapi_connection.cursor()
    for pragma in SQLITE_PRAGMAS:
        cursor.execute(f"PRAGMA {pragma}")
    cursor.close()


def database_file(url: URL) -> Path | None:
    """Returns the path of a file-based SQLite database, or None for in-memory and non-SQLite databases."""

    if url.get_backend_name() != "sqlite" or url.database in {None, "", ":memory:"}:
        return None
    return Path(url.database)
