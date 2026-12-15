from sqlalchemy import select

from src.db import db
from src.models import Board, BoardColumn, Card


def test_create_board_includes_default_columns(client, app) -> None:
    response = client.post(
        "/boards",
        data={"name": "Projeto Alpha"},
        follow_redirects=True,
    )

    assert response.status_code == 200
    assert b"Projeto Alpha" in response.data
    with app.app_context():
        board = db.session.scalar(select(Board).where(Board.name == "Projeto Alpha"))
        assert board is not None
        assert [column.name for column in board.columns] == [
            "A Fazer",
            "Em andamento",
            "Concluído",
        ]


def test_board_name_is_required(client) -> None:
    response = client.post("/boards", data={"name": "  "})

    assert response.status_code == 422
    assert b"Informe um nome" in response.data


def test_board_can_be_renamed_and_deleted_with_its_contents(
    client,
    app,
) -> None:
    client.post("/boards", data={"name": "Original"})

    with app.app_context():
        board = db.session.scalar(select(Board))
        assert board is not None
        board_id = board.id
        column_id = board.columns[0].id
    client.post(
        f"/columns/{column_id}/cards",
        data={"title": "Card relacionado", "description": ""},
    )

    response = client.post(
        f"/boards/{board_id}/update",
        data={"name": "Atualizado"},
    )
    assert response.status_code == 303

    response = client.post(f"/boards/{board_id}/delete")
    assert response.status_code == 303

    with app.app_context():
        assert db.session.get(Board, board_id) is None
        assert db.session.get(BoardColumn, column_id) is None
        assert (
            db.session.scalar(select(Card).where(Card.title == "Card relacionado"))
            is None
        )
