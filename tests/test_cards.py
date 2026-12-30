import re

import pytest
from sqlalchemy import select

from src.db import db
from src.models import Board, Card


def _get_board_and_column(app):
    with app.app_context():
        board = db.session.scalar(select(Board))
        assert board is not None
        return board.id, board.columns[0].id


def test_card_can_be_created_updated_archived_and_restored(
    client,
    app,
) -> None:
    board_id, column_id = _get_board_and_column(app)

    response = client.post(
        f"/columns/{column_id}/cards",
        data={"title": "First task", "description": "Initial description"},
    )
    assert response.status_code == 303

    with app.app_context():
        card = db.session.scalar(select(Card).where(Card.title == "First task"))
        assert card is not None
        card_id = card.id

    response = client.post(
        f"/cards/{card_id}/update",
        data={"title": "Updated task", "description": "New description"},
    )
    assert response.status_code == 303

    response = client.post(f"/cards/{card_id}/archive")
    assert response.status_code == 303
    response = client.get(f"/boards/{board_id}")
    assert b"Updated task" in response.data
    assert b"Archived cards" in response.data

    response = client.post(f"/cards/{card_id}/restore")
    assert response.status_code == 303
    response = client.get(f"/boards/{board_id}")
    assert b"Updated task" in response.data
    assert b"Archived cards" not in response.data


def test_invalid_card_title_is_rejected(client, app) -> None:
    _, column_id = _get_board_and_column(app)

    response = client.post(
        f"/columns/{column_id}/cards",
        data={"title": "", "description": ""},
    )

    assert response.status_code == 422
    assert b"Enter a valid title" in response.data


def test_card_content_is_escaped_and_archived_cards_are_not_counted(
    client,
    app,
) -> None:
    board_id, column_id = _get_board_and_column(app)

    client.post(
        f"/columns/{column_id}/cards",
        data={
            "title": "<script>alert(1)</script>",
            "description": "<img src=x onerror=alert(1)>",
        },
    )
    with app.app_context():
        card = db.session.scalar(
            select(Card).where(Card.title == "<script>alert(1)</script>")
        )
        assert card is not None
        card_id = card.id

    board_response = client.get(f"/boards/{board_id}")
    assert b"<script>alert(1)</script>" not in board_response.data
    assert b"&lt;script&gt;" in board_response.data
    assert b"&lt;img" in board_response.data

    client.post(f"/cards/{card_id}/archive")
    board_response = client.get(f"/boards/{board_id}")
    assert b"Updated task" not in board_response.data
    assert b"Archived cards" in board_response.data


@pytest.fixture
def open_form(client) -> dict[str, str]:
    client.post("/columns/1/cards", data={"title": "Original"})
    page = client.get("/boards/1").text
    version = re.search(r'name="version" value="(\w+)"', page).group(1)
    return {"title": "Original", "version": version}


@pytest.mark.parametrize(
    "other_tab",
    [
        {"title": "Other"},
        {"description": "Other"},
        {"priority": "high"},
        {"assignee_text": "Other"},
        {"due_at": "2027-01-31T09:30"},
    ],
)
def test_outdated_edit_is_rejected(client, open_form, other_tab) -> None:
    client.post("/cards/1/update", data={"title": "Original", **other_tab})

    for title in ("Mine", ""):
        response = client.post("/cards/1/update", data={**open_form, "title": title})
        assert response.status_code == 409
        assert "Not saved" in response.text

    assert db.session.get(Card, 1).title != "Mine"


def test_saving_the_same_edit_twice_is_not_a_conflict(client, open_form) -> None:
    edit = {
        **open_form,
        "title": "New",
        "description": "One\r\nTwo",
        "assignee_text": "Ana",
        "due_at": "2027-01-31T09:30",
    }

    for _ in range(2):
        assert client.post("/cards/1/update", data=edit).status_code == 303


def test_card_moved_after_opening_can_be_saved(client, open_form) -> None:
    client.post("/cards/1/move", data={"target_column_id": "2"})

    response = client.post("/cards/1/update", data={**open_form, "title": "New"})

    assert response.status_code == 303
    assert db.session.get(Card, 1).title == "New"


def test_preview_is_hidden_without_description(client) -> None:
    client.post("/columns/1/cards", data={"title": "Bare"})
    assert b"description-preview" not in client.get("/boards/1").data

    client.post("/columns/1/cards", data={"title": "Full", "description": "Text"})
    assert b"description-preview" in client.get("/boards/1").data
