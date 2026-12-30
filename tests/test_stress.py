from sqlalchemy import select

from src.db import db
from src.models import Board, BoardColumn, Card


def _board_ids(app):
    with app.app_context():
        board = db.session.scalar(select(Board))
        assert board is not None
        return board.id, board.columns[0].id, board.columns[1].id


def test_root_endpoints_redirect_to_board(client, app):
    for path in ("/", "/boards"):
        response = client.get(path)
        assert response.status_code == 303
        assert "/boards/1" in response.headers["Location"]

    response = client.get("/boards/1")
    assert response.status_code == 200


def test_board_load_under_repeated_requests(client, app):
    board_id, _, _ = _board_ids(app)
    for _ in range(100):
        response = client.get(f"/boards/{board_id}")
        assert response.status_code == 200


def test_card_crud_under_repeated_requests(client, app):
    _, column_id, _ = _board_ids(app)

    for index in range(50):
        response = client.post(
            f"/columns/{column_id}/cards",
            data={"title": f"Card {index}", "description": "desc"},
        )
        assert response.status_code == 303

    with app.app_context():
        cards = db.session.scalars(select(Card)).all()
        assert len(cards) == 50

    for card in cards:
        response = client.post(
            f"/cards/{card.id}/update",
            data={"title": f"Updated {card.id}", "description": "desc"},
        )
        assert response.status_code == 303

        response = client.post(f"/cards/{card.id}/archive")
        assert response.status_code == 303

        response = client.post(f"/cards/{card.id}/restore")
        assert response.status_code == 303


def test_invalid_inputs_never_return_500(client, app):
    _, column_id, _ = _board_ids(app)

    cases = [
        (f"/columns/{column_id}/cards", {"title": "", "description": ""}),
        (f"/columns/{column_id}/cards", {"title": "x" * 201, "description": ""}),
        (
            f"/columns/{column_id}/cards",
            {"title": "ok", "description": "x" * 10001},
        ),
        (
            f"/columns/{column_id}/cards",
            {"title": "ok", "priority": "invalid"},
        ),
        (
            f"/columns/{column_id}/cards",
            {"title": "ok", "due_at": "not-a-date"},
        ),
    ]
    for path, data in cases:
        response = client.post(path, data=data)
        assert response.status_code != 500, f"500 for {data}"


def test_nonexistent_ids_return_404_not_500(client, app):
    for path in (
        "/cards/99999/update",
        "/cards/99999/archive",
        "/cards/99999/restore",
        "/cards/99999/move",
        "/columns/99999/update",
        "/columns/99999/done",
    ):
        response = client.post(path, data={"title": "x"})
        assert response.status_code == 404, f"{path} returned {response.status_code}"


def test_json_move_invalid_payloads(client, app):
    column_id, card_ids = _setup_three_cards(client, app)

    bad_payloads = [
        {
            "target_column_id": True,
            "target_index": 0,
            "expected_source_card_ids": card_ids,
            "expected_target_card_ids": [],
        },
        {
            "target_column_id": column_id,
            "target_index": True,
            "expected_source_card_ids": card_ids,
            "expected_target_card_ids": [],
        },
        {
            "target_column_id": column_id,
            "target_index": 0,
            "expected_source_card_ids": [True],
            "expected_target_card_ids": [],
        },
        {
            "target_column_id": column_id,
            "target_index": 0,
            "expected_source_card_ids": card_ids,
            "expected_target_card_ids": [True],
        },
        {
            "target_column_id": column_id,
            "target_index": 999,
            "expected_source_card_ids": card_ids,
            "expected_target_card_ids": card_ids,
        },
    ]
    for payload in bad_payloads:
        response = client.post(f"/cards/{card_ids[0]}/move", json=payload)
        assert response.status_code in (400, 422), (
            f"{payload} -> {response.status_code}"
        )


def test_xss_titles_and_descriptions_are_escaped(client, app):
    _, column_id, _ = _board_ids(app)

    client.post(
        f"/columns/{column_id}/cards",
        data={
            "title": "<script>alert(1)</script>",
            "description": "<img src=x onerror=alert(1)>",
        },
    )
    with app.app_context():
        card = db.session.scalar(select(Card).where(Card.title.like("%script%")))
        assert card is not None

    response = client.get("/boards/1")
    assert b"<script>" not in response.data
    assert b"&lt;script&gt;" in response.data
    assert b"&lt;img" in response.data


def test_combined_filters(client, app):
    board_id = _create_filter_board(app)

    response = client.get(
        f"/boards/{board_id}/cards?q=task&assignee=Ana&priority=high&overdue=1"
    )
    assert response.status_code == 200
    assert b"Overdue task" in response.data


def test_health_under_load(client, app):
    for _ in range(50):
        response = client.get("/health")
        assert response.status_code == 200
        assert response.get_json()["status"] == "ok"


def _setup_three_cards(client, app):
    _, column_id, _ = _board_ids(app)
    card_ids = []
    for title in ("Card A", "Card B", "Card C"):
        response = client.post(
            f"/columns/{column_id}/cards",
            data={"title": title, "description": ""},
        )
        assert response.status_code == 303
    with app.app_context():
        board = db.session.scalar(select(Board))
        column = board.columns[0]
        cards = db.session.scalars(
            select(Card).where(Card.column_id == column.id).order_by(Card.position)
        ).all()
        card_ids = [card.id for card in cards]
    return column_id, card_ids


def _create_filter_board(app):
    board = Board(name="Stress Filter")
    board.columns = [
        BoardColumn(name="To Do", position=1024),
        BoardColumn(name="In Progress", position=2048),
        BoardColumn(name="Done", position=3072),
    ]
    db.session.add(board)
    db.session.commit()
    board_id = board.id
    column_todo_id = board.columns[0].id

    from datetime import UTC, datetime, timedelta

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
    db.session.add(card1)
    db.session.commit()
    return board_id
