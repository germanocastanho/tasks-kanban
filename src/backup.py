"""
Copyleft 2026, Germano Castanho
Licensed under the GNU GPL v3.0
"""

import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path


def backup_database(db_path: Path, dest_dir: Path, keep: int = 5) -> Path:
    """Copies a SQLite database through the online backup API, which stays consistent while the app is running and with WAL enabled, then deletes all but the newest `keep` backups."""

    if not db_path.is_file():
        raise FileNotFoundError(f"Database not found: {db_path}")

    dest_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    target = dest_dir / f"{db_path.stem}-{stamp}.sqlite3"
    with (
        closing(sqlite3.connect(db_path)) as source,
        closing(sqlite3.connect(target)) as copy,
    ):
        source.backup(copy)

    for old in sorted(dest_dir.glob(f"{db_path.stem}-*.sqlite3"))[:-keep]:
        old.unlink()
    return target
