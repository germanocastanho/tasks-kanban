import time
from datetime import UTC, datetime, timedelta

import pytest

from src.db import db
from src.models import Board, BoardColumn, Card
from src.routes import DUE_FORMAT


@pytest.fixture
def timezone(request, monkeypatch):
    monkeypatch.setenv("TZ", request.param)
    time.tzset()
    yield
    monkeypatch.undo()
    time.tzset()


def _create_filter_board(app):
    board = Board(name="Filter Project")
    board.columns = [
        BoardColumn(name="To Do", position=1024),
        BoardColumn(name="In Progress", position=2048),
        BoardColumn(name="Done", position=3072),
    ]
    db.session.add(board)
    db.session.commit()
    board_id = board.id
    column_todo_id = board.columns[0].id
    column_done_id = board.columns[2].id

    now = datetime.now(UTC)

    card1 = Card(
        title="Overdue task",
        column_id=column_todo_id,
        board_id=board_id,
        position=1024,
        priority="high",
        assignee_text="Ana",
        due_at=now - timedelta(days=1),
    )
    card2 = Card(
        title="Normal task",
        column_id=column_todo_id,
        board_id=board_id,
        position=2048,
        priority="medium",
        assignee_text="Bruno",
        due_at=now + timedelta(days=5),
    )
    db.session.add_all([card1, card2])

    card3 = Card(
        title="Urgent task",
        column_id=column_done_id,
        board_id=board_id,
        position=1024,
        priority="low",
        assignee_text="Ana",
    )
    db.session.add(card3)
    db.session.commit()

    return board_id


def test_filter_by_text(client, app):
    board_id = _create_filter_board(app)
    response = client.get(f"/boards/{board_id}/cards?q=overdue")
    assert response.status_code == 200
    assert b"Overdue task" in response.data
    assert b"Normal task" not in response.data


def test_filter_by_assignee(client, app):
    board_id = _create_filter_board(app)
    response = client.get(f"/boards/{board_id}/cards?assignee=Bruno")
    assert response.status_code == 200
    assert b"Normal task" in response.data
    assert b"Overdue task" not in response.data


def test_filter_by_priority(client, app):
    board_id = _create_filter_board(app)
    response = client.get(f"/boards/{board_id}/cards?priority=high")
    assert response.status_code == 200
    assert b"Overdue task" in response.data
    assert b"Normal task" not in response.data


def test_filter_overdue(client, app):
    board_id = _create_filter_board(app)
    response = client.get(f"/boards/{board_id}/cards?overdue=1")
    assert response.status_code == 200
    assert b"Overdue task" in response.data
    assert b"Normal task" not in response.data


@pytest.mark.parametrize(
    ("timezone", "hours", "overdue"),
    [("BRT3", 1, False), ("JST-9", -1, True)],
    indirect=["timezone"],
)
def test_overdue_follows_local_time(client, timezone, hours, overdue):
    due_at = datetime.now() + timedelta(hours=hours)
    client.post(
        "/columns/1/cards",
        data={"title": "Local task", "due_at": due_at.strftime(DUE_FORMAT)},
    )

    response = client.get("/boards/1?overdue=1")

    assert (b"Local task" in response.data) is overdue


def test_cards_in_done_columns_are_not_overdue(client):
    client.post(
        "/columns/1/cards", data={"title": "Late task", "due_at": "2026-01-01T09:00"}
    )
    assert b"badge-overdue" in client.get("/boards/1").data

    client.post("/columns/1/done", data={"done": "1"})

    assert b"badge-overdue" not in client.get("/boards/1").data
    assert b"Late task" not in client.get("/boards/1?overdue=1").data
