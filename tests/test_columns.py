from sqlalchemy import select

from src.db import db
from src.models import Board, BoardColumn


def _get_board_ids(app) -> tuple[int, int, int]:
    with app.app_context():
        board = db.session.scalar(select(Board))
        assert board is not None
        return board.id, board.columns[0].id, board.columns[1].id


def test_column_can_be_renamed_and_reordered(client, app) -> None:
    board_id, first_id, second_id = _get_board_ids(app)

    invalid_response = client.post(
        f"/columns/{first_id}/update",
        data={"name": " "},
    )
    assert invalid_response.status_code == 422
    assert b"Enter a name with up to 80 characters." in invalid_response.data

    response = client.post(
        f"/columns/{first_id}/update",
        data={"name": "Starting"},
    )
    assert response.status_code == 303
    response = client.post(
        f"/columns/{second_id}/move",
        data={"direction": "up"},
    )
    assert response.status_code == 303

    with app.app_context():
        columns = db.session.scalars(
            select(BoardColumn)
            .where(BoardColumn.board_id == board_id)
            .order_by(BoardColumn.position)
        ).all()
        assert [column.id for column in columns[:2]] == [second_id, first_id]
        assert columns[1].name == "Starting"


def test_any_column_can_be_marked_as_done(client) -> None:
    def done_columns() -> list[str]:
        columns = db.session.scalar(select(Board)).columns
        return [column.name for column in columns if column.is_done]

    assert done_columns() == ["Done"]

    for _ in range(2):
        response = client.post("/columns/1/done", data={"done": "1"})
        assert response.status_code == 303
        assert done_columns() == ["To Do", "Done"]

    client.post("/columns/3/done", data={"done": "0"})
    assert done_columns() == ["To Do"]


def test_unknown_done_state_is_rejected(client) -> None:
    assert client.post("/columns/3/done", data={"done": "yes"}).status_code == 422
    assert client.post("/columns/3/done").status_code == 422
    assert db.session.get(BoardColumn, 3).is_done


def test_column_creation_and_deletion_are_unavailable(client, app) -> None:
    board_id, column_id, _ = _get_board_ids(app)

    create_response = client.post(
        f"/boards/{board_id}/columns",
    )
    delete_response = client.post(f"/columns/{column_id}/delete")
    assert create_response.status_code == 404
    assert delete_response.status_code == 404

    board_response = client.get(f"/boards/{board_id}")
    assert b"Add column" not in board_response.data
    assert b"Delete column" not in board_response.data
