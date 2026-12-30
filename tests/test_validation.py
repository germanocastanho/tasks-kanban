import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import SQLAlchemyError

from src.db import db
from src.models import Board, Card

VALID_CARD = {"title": "Task", "description": "", "priority": "medium"}
INVALID_FIELDS = [
    ("title", "x" * 201),
    ("description", "x" * 10_001),
    ("priority", "urgent"),
    ("assignee_text", "x" * 121),
    ("due_at", "not-a-date"),
]


@pytest.fixture
def column_id(app) -> int:
    return db.session.scalar(select(Board)).columns[0].id


@pytest.fixture
def card_id(client, column_id) -> int:
    client.post(f"/columns/{column_id}/cards", data=VALID_CARD)
    return db.session.scalar(select(Card.id))


@pytest.mark.parametrize(("field", "value"), INVALID_FIELDS)
def test_create_rejects_invalid_field(client, column_id, field, value) -> None:
    response = client.post(
        f"/columns/{column_id}/cards", data={**VALID_CARD, field: value}
    )

    assert response.status_code == 422
    assert db.session.scalar(select(func.count(Card.id))) == 0


@pytest.mark.parametrize(("field", "value"), INVALID_FIELDS)
def test_update_rejects_invalid_field(client, card_id, field, value) -> None:
    response = client.post(
        f"/cards/{card_id}/update", data={**VALID_CARD, field: value}
    )

    assert response.status_code == 422
    assert db.session.get(Card, card_id).title == "Task"


def test_valid_due_date_is_stored(client, column_id) -> None:
    client.post(
        f"/columns/{column_id}/cards",
        data={**VALID_CARD, "due_at": "2027-01-31T09:30"},
    )

    card = db.session.scalar(select(Card))
    assert (card.due_at.year, card.due_at.month, card.due_at.day) == (2027, 1, 31)


@pytest.mark.parametrize("row_id", [999, 2**63 - 1, 2**63])
def test_unknown_identifiers_return_404(client, row_id) -> None:
    assert client.get(f"/boards/{row_id}").status_code == 404
    assert client.post(f"/cards/{row_id}/archive").status_code == 404
    assert client.post(f"/columns/{row_id}/update").status_code == 404


def test_json_errors_have_json_body(client) -> None:
    response = client.post("/cards/999/move", json={})

    assert response.status_code == 404
    assert "error" in response.get_json()


@pytest.mark.parametrize(
    "change",
    [
        "DROP TABLE boards",
        "DROP TABLE preferences",
        "ALTER TABLE boards RENAME COLUMN name TO title",
    ],
)
def test_missing_or_outdated_database_returns_503(client, caplog, change) -> None:
    db.session.execute(text(change))
    db.session.commit()

    response = client.get("/")

    assert response.status_code == 503
    assert "make upgrade" in response.text
    assert "make upgrade" in caplog.text
    assert "Traceback" not in caplog.text


def test_database_failure_rolls_back_and_returns_500(
    client, column_id, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail_commit() -> None:
        raise SQLAlchemyError("disk full")

    monkeypatch.setattr(db.session, "commit", fail_commit)
    response = client.post(f"/columns/{column_id}/cards", data=VALID_CARD)
    monkeypatch.undo()

    assert response.status_code == 500
    assert db.session.scalar(select(func.count(Card.id))) == 0
    retry = client.post(f"/columns/{column_id}/cards", data=VALID_CARD)
    assert retry.status_code == 303
