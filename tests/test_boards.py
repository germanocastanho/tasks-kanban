from sqlalchemy import select

from src.db import db
from src.models import Board, BoardColumn


def test_board_has_default_columns(client, app) -> None:
    response = client.get("/boards/1")

    assert response.status_code == 200
    assert b"Main board" in response.data
    with app.app_context():
        board = db.session.scalar(select(Board))
        assert board is not None
        assert board.name == "Main board"
        assert [column.name for column in board.columns] == [
            "To Do",
            "In Progress",
            "Done",
        ]


def test_board_cannot_be_deleted(client) -> None:
    response = client.post("/boards/1/delete")
    assert response.status_code == 404


def test_column_can_be_renamed(client, app) -> None:
    with app.app_context():
        board = db.session.scalar(select(Board))
        assert board is not None
        column_id = board.columns[0].id

    response = client.post(
        f"/columns/{column_id}/update",
        data={"name": "Backlog"},
    )
    assert response.status_code == 303

    with app.app_context():
        column = db.session.get(BoardColumn, column_id)
        assert column is not None
        assert column.name == "Backlog"
