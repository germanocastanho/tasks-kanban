import sqlite3

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError

from src.backup import backup_database
from src.db import db
from src.models import Board, Card


def test_foreign_keys_are_enforced(app) -> None:
    assert db.session.scalar(text("PRAGMA foreign_keys")) == 1

    board = db.session.scalar(select(Board))
    db.session.add(Card(board=board, column_id=999, title="Orphan", position=1))
    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()


def _make_database(path) -> None:
    with sqlite3.connect(path) as conn:
        conn.execute("CREATE TABLE items (name TEXT)")
        conn.executemany("INSERT INTO items VALUES (?)", [("a",), ("b",)])


def test_backup_copies_data(tmp_path) -> None:
    source = tmp_path / "kanban.sqlite3"
    _make_database(source)

    copy = backup_database(source, tmp_path / "backups")

    with sqlite3.connect(copy) as conn:
        assert conn.execute("SELECT count(*) FROM items").fetchone() == (2,)


def test_backup_keeps_only_newest_copies(tmp_path) -> None:
    source = tmp_path / "kanban.sqlite3"
    _make_database(source)

    copies = [backup_database(source, tmp_path / "backups", keep=2) for _ in range(4)]

    assert sorted((tmp_path / "backups").iterdir()) == copies[-2:]


def test_backup_refuses_missing_database(tmp_path) -> None:
    with pytest.raises(FileNotFoundError):
        backup_database(tmp_path / "missing.sqlite3", tmp_path / "backups")
