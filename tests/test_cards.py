from sqlalchemy import select

from src.db import db
from src.models import Board, Card


def test_card_can_be_created_updated_archived_and_restored(
    client,
    app,
) -> None:
    client.post("/boards", data={"name": "Projeto"})
    with app.app_context():
        board = db.session.scalar(select(Board))
        assert board is not None
        board_id = board.id
        column_id = board.columns[0].id

    response = client.post(
        f"/columns/{column_id}/cards",
        data={"title": "Primeira tarefa", "description": "Descrição inicial"},
    )
    assert response.status_code == 303

    with app.app_context():
        card = db.session.scalar(select(Card).where(Card.title == "Primeira tarefa"))
        assert card is not None
        card_id = card.id

    response = client.post(
        f"/cards/{card_id}/update",
        data={"title": "Tarefa atualizada", "description": "Nova descrição"},
    )
    assert response.status_code == 303

    response = client.post(f"/cards/{card_id}/archive")
    assert response.status_code == 303
    response = client.get(f"/boards/{board_id}")
    assert b"Tarefa atualizada" in response.data
    assert b"Cards arquivados" in response.data

    response = client.post(f"/cards/{card_id}/restore")
    assert response.status_code == 303
    response = client.get(f"/boards/{board_id}")
    assert b"Tarefa atualizada" in response.data
    assert b"Cards arquivados" not in response.data


def test_invalid_card_title_is_rejected(client) -> None:
    client.post("/boards", data={"name": "Projeto"})
    with client.application.app_context():
        board = db.session.scalar(select(Board))
        assert board is not None
        column_id = board.columns[0].id

    response = client.post(
        f"/columns/{column_id}/cards",
        data={"title": "", "description": ""},
    )

    assert response.status_code == 422
    assert b"Informe um t" in response.data


def test_card_content_is_escaped_and_archived_cards_are_not_counted(
    client,
    app,
) -> None:
    client.post("/boards", data={"name": "Projeto"})
    with app.app_context():
        board = db.session.scalar(select(Board))
        assert board is not None
        board_id = board.id
        column_id = board.columns[0].id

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
    boards_response = client.get("/boards")
    assert b"0 colunas" not in boards_response.data
    assert b"0 cards" in boards_response.data
