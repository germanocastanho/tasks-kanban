import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from flask_migrate import downgrade, upgrade
from sqlalchemy import text

from src.app import create_app
from src.config import TestingConfig
from src.db import db

LABELS_REVISION = "abb5c20f4ae5"


@pytest.fixture
def file_app(tmp_path):
    config = type(
        "FileConfig",
        (TestingConfig,),
        {"SQLALCHEMY_DATABASE_URI": f"sqlite:///{tmp_path / 'kanban.sqlite3'}"},
    )
    app = create_app(config)
    with app.app_context():
        yield app
        db.session.remove()
        db.engine.dispose()


def _count(table: str) -> int:
    return db.session.scalar(text(f"SELECT count(*) FROM {table}"))


def _insert_sample_rows() -> None:
    now = "2026-01-01 00:00:00"
    db.session.execute(
        text("INSERT INTO boards VALUES (1, 'Backlog', :now, :now)"), {"now": now}
    )
    db.session.execute(
        text(
            "INSERT INTO columns (id, board_id, name, position, created_at, updated_at)"
            " VALUES (1, 1, 'To Do', 1024, :now, :now),"
            " (2, 1, 'Done', 2048, :now, :now)"
        ),
        {"now": now},
    )
    db.session.execute(
        text(
            "INSERT INTO cards VALUES "
            "(1, 1, 1, 'Task', '', 'medium', NULL, NULL, 1024, NULL, :now, :now)"
        ),
        {"now": now},
    )
    db.session.commit()


def test_upgrade_from_empty_database_reaches_head(file_app) -> None:
    upgrade()

    assert file_app.test_client().get("/ready").status_code == 200


def test_full_downgrade_and_upgrade_cycle(file_app) -> None:
    upgrade()
    downgrade(revision="base")
    upgrade()

    assert _count("boards") == 0


def test_models_match_migrations(file_app) -> None:
    upgrade()

    with db.engine.connect() as connection:
        diff = compare_metadata(MigrationContext.configure(connection), db.metadata)

    assert diff == []


def test_upgrade_preserves_existing_data(file_app) -> None:
    upgrade(revision=LABELS_REVISION)
    _insert_sample_rows()

    upgrade()

    assert (_count("boards"), _count("columns"), _count("cards")) == (1, 2, 1)


def test_upgrade_marks_the_done_column(file_app) -> None:
    upgrade(revision=LABELS_REVISION)
    _insert_sample_rows()

    upgrade()

    rows = db.session.execute(text("SELECT name, is_done FROM columns ORDER BY id"))
    assert rows.all() == [("To Do", 0), ("Done", 1)]


def test_downgrade_preserves_cards(file_app) -> None:
    upgrade()
    _insert_sample_rows()

    downgrade(revision=LABELS_REVISION)

    assert (_count("boards"), _count("columns"), _count("cards")) == (1, 2, 1)
