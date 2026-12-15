from sqlalchemy import select

from src.db import db
from src.models import Board, BoardColumn, Card


def test_column_can_be_renamed_and_reordered(client, app) -> None:
    client.post("/boards", data={"name": "Projeto"})
    with app.app_context():
        board = db.session.scalar(select(Board))
        assert board is not None
        first_id = board.columns[0].id
        second_id = board.columns[1].id

    response = client.post(
        f"/columns/{first_id}/update",
        data={"name": "A iniciar"},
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
            .where(BoardColumn.board_id == board.id)
            .order_by(BoardColumn.position)
        ).all()
        assert [column.id for column in columns[:2]] == [second_id, first_id]
        assert columns[1].name == "A iniciar"


def test_column_with_cards_requires_a_destination_and_preserves_cards(
    client,
    app,
) -> None:
    client.post("/boards", data={"name": "Projeto"})
    with app.app_context():
        board = db.session.scalar(select(Board))
        assert board is not None
        source_id = board.columns[0].id
        target_id = board.columns[1].id

    client.post(
        f"/columns/{source_id}/cards",
        data={"title": "Preservar", "description": ""},
    )
    response = client.post(f"/columns/{source_id}/delete")
    assert response.status_code == 422

    response = client.post(
        f"/columns/{source_id}/delete",
        data={"target_column_id": str(target_id)},
    )
    assert response.status_code == 303

    with app.app_context():
        assert db.session.get(BoardColumn, source_id) is None
        card = db.session.scalar(select(Card).where(Card.title == "Preservar"))
        assert card is not None
        assert card.column_id == target_id


def test_column_cannot_move_cards_to_a_different_board(client, app) -> None:
    client.post("/boards", data={"name": "Projeto A"})
    client.post("/boards", data={"name": "Projeto B"})
    with app.app_context():
        boards = db.session.scalars(select(Board).order_by(Board.name)).all()
        source_id = boards[0].columns[0].id
        foreign_target_id = boards[1].columns[0].id

    client.post(
        f"/columns/{source_id}/cards",
        data={"title": "Card protegido", "description": ""},
    )
    response = client.post(
        f"/columns/{source_id}/delete",
        data={"target_column_id": str(foreign_target_id)},
    )

    assert response.status_code == 422
    with app.app_context():
        source = db.session.get(BoardColumn, source_id)
        card = db.session.scalar(select(Card).where(Card.title == "Card protegido"))
        assert source is not None
        assert card is not None
        assert card.column_id == source_id


def test_create_column_appends_to_board(client, app) -> None:
    client.post("/boards", data={"name": "Projeto"})
    with app.app_context():
        board = db.session.scalar(select(Board))
        assert board is not None
        board_id = board.id
        previous_last_position = board.columns[-1].position

    response = client.post(
        f"/boards/{board_id}/columns",
        data={"name": "Em revisão"},
    )
    assert response.status_code == 303

    with app.app_context():
        board = db.session.get(Board, board_id)
        assert board is not None
        assert board.columns[-1].name == "Em revisão"
        assert board.columns[-1].position > previous_last_position
