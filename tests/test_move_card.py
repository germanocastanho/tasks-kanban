from sqlalchemy import select

from src.db import db
from src.models import Board, Card


def create_board_with_cards(client, app) -> tuple[int, int, list[int]]:
    with app.app_context():
        board = db.session.scalar(select(Board))
        assert board is not None
        board_id = board.id
        column_id = board.columns[0].id

    for title in ("Card A", "Card B", "Card C"):
        response = client.post(
            f"/columns/{column_id}/cards",
            data={"title": title, "description": ""},
        )
        assert response.status_code == 303

    with app.app_context():
        cards = db.session.scalars(
            select(Card).where(Card.column_id == column_id).order_by(Card.position)
        ).all()
        return board_id, column_id, [card.id for card in cards]


def test_json_move_reorders_a_card_and_persists_position(client, app) -> None:
    _, column_id, card_ids = create_board_with_cards(client, app)
    response = client.post(
        f"/cards/{card_ids[0]}/move",
        json={
            "target_column_id": column_id,
            "target_index": 2,
            "expected_source_card_ids": card_ids,
            "expected_target_card_ids": card_ids,
        },
    )

    assert response.status_code == 200
    with app.app_context():
        cards = db.session.scalars(
            select(Card).where(Card.column_id == column_id).order_by(Card.position)
        ).all()
        assert [card.id for card in cards] == [card_ids[1], card_ids[2], card_ids[0]]


def test_json_move_reindexes_when_no_integer_gap_remains(client, app) -> None:
    _, column_id, card_ids = create_board_with_cards(client, app)
    with app.app_context():
        cards = db.session.scalars(
            select(Card).where(Card.column_id == column_id).order_by(Card.position)
        ).all()
        cards[0].position = 1024
        cards[1].position = 1025
        cards[2].position = 2048
        db.session.commit()
        ordered_ids = [card.id for card in cards]

    response = client.post(
        f"/cards/{card_ids[2]}/move",
        json={
            "target_column_id": column_id,
            "target_index": 1,
            "expected_source_card_ids": ordered_ids,
            "expected_target_card_ids": ordered_ids,
        },
    )

    assert response.status_code == 200
    with app.app_context():
        cards = db.session.scalars(
            select(Card).where(Card.column_id == column_id).order_by(Card.position)
        ).all()
        assert [card.id for card in cards] == [card_ids[0], card_ids[2], card_ids[1]]
        assert [card.position for card in cards] == [1024, 2048, 3072]


def test_json_move_rejects_an_out_of_range_index(client, app) -> None:
    _, column_id, card_ids = create_board_with_cards(client, app)
    response = client.post(
        f"/cards/{card_ids[0]}/move",
        json={
            "target_column_id": column_id,
            "target_index": 3,
            "expected_source_card_ids": card_ids,
            "expected_target_card_ids": card_ids,
        },
    )

    assert response.status_code == 422
    with app.app_context():
        card = db.session.get(Card, card_ids[0])
        assert card is not None
        assert card.column_id == column_id


def test_json_move_between_columns_persists_and_checks_stale_order(
    client,
    app,
) -> None:
    _, source_id, card_ids = create_board_with_cards(client, app)
    with app.app_context():
        board = db.session.scalar(select(Board))
        assert board is not None
        target_id = board.columns[1].id

    target_response = client.post(
        f"/columns/{target_id}/cards",
        data={"title": "Destino", "description": ""},
    )
    assert target_response.status_code == 303
    with app.app_context():
        target_card = db.session.scalar(select(Card).where(Card.title == "Destino"))
        assert target_card is not None
        target_card_id = target_card.id

    response = client.post(
        f"/cards/{card_ids[0]}/move",
        json={
            "target_column_id": target_id,
            "target_index": 0,
            "expected_source_card_ids": card_ids,
            "expected_target_card_ids": [target_card_id],
        },
    )
    assert response.status_code == 200

    stale_response = client.post(
        f"/cards/{card_ids[1]}/move",
        json={
            "target_column_id": target_id,
            "target_index": 0,
            "expected_source_card_ids": card_ids,
            "expected_target_card_ids": [target_card_id],
        },
    )
    assert stale_response.status_code == 409

    with app.app_context():
        moved = db.session.get(Card, card_ids[0])
        assert moved is not None
        assert moved.column_id == target_id
        source_cards = db.session.scalars(
            select(Card).where(Card.column_id == source_id)
        ).all()
        assert len(source_cards) == 2


def test_json_move_reports_the_overdue_state(client) -> None:
    client.post(
        "/columns/1/cards", data={"title": "Late", "due_at": "2026-01-01T09:00"}
    )

    for column_id, overdue in ((3, False), (1, True)):
        response = client.post(
            "/cards/1/move",
            json={
                "target_column_id": column_id,
                "target_index": 0,
                "expected_source_card_ids": [1],
                "expected_target_card_ids": [],
            },
        )
        assert response.get_json()["overdue"] is overdue


def test_keyboard_move_reorders_and_moves_between_columns(client, app) -> None:
    _, source_id, card_ids = create_board_with_cards(client, app)
    with app.app_context():
        board = db.session.scalar(select(Board))
        assert board is not None
        target_id = board.columns[1].id

    response = client.post(
        f"/cards/{card_ids[1]}/move",
        data={"direction": "up", "target_column_id": str(source_id)},
    )
    assert response.status_code == 303

    with app.app_context():
        ordered = db.session.scalars(
            select(Card).where(Card.column_id == source_id).order_by(Card.position)
        ).all()
        assert [card.id for card in ordered] == [card_ids[1], card_ids[0], card_ids[2]]

    response = client.post(
        f"/cards/{card_ids[1]}/move",
        data={"target_column_id": str(target_id)},
    )
    assert response.status_code == 303

    with app.app_context():
        moved = db.session.get(Card, card_ids[1])
        assert moved is not None
        assert moved.column_id == target_id


def test_archived_card_cannot_be_moved_with_json(client, app) -> None:
    _, column_id, card_ids = create_board_with_cards(client, app)
    with app.app_context():
        board = db.session.scalar(select(Board))
        assert board is not None
        target_id = board.columns[1].id

    client.post(f"/cards/{card_ids[0]}/archive")
    response = client.post(
        f"/cards/{card_ids[0]}/move",
        json={
            "target_column_id": target_id,
            "target_index": 0,
            "expected_source_card_ids": card_ids[1:],
            "expected_target_card_ids": [],
        },
    )

    assert response.status_code == 422
    form_response = client.post(
        f"/cards/{card_ids[0]}/move",
        data={"target_column_id": str(target_id)},
    )
    assert form_response.status_code == 303
    with app.app_context():
        archived = db.session.get(Card, card_ids[0])
        assert archived is not None
        assert archived.column_id == column_id
