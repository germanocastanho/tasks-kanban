import re
import time

from itsdangerous import TimestampSigner

from src.db import db
from src.models import Card


def test_post_without_csrf_token_is_rejected(app, client) -> None:
    app.config["WTF_CSRF_ENABLED"] = True

    response = client.post("/columns/1/cards", data={"title": "Sem token"})

    assert response.status_code == 400


def test_json_mutation_without_csrf_header_is_rejected(app, client) -> None:
    app.config["WTF_CSRF_ENABLED"] = True

    response = client.post(
        "/cards/1/move",
        json={
            "target_column_id": 1,
            "target_index": 0,
            "expected_source_card_ids": [1],
            "expected_target_card_ids": [],
        },
    )

    assert response.status_code == 400


def test_page_older_than_one_hour_can_save_and_move(app, client, monkeypatch) -> None:
    app.config["WTF_CSRF_ENABLED"] = True
    db.session.add(Card(board_id=1, column_id=1, title="Task", position=1024))
    db.session.commit()
    page = client.get("/boards/1").get_data(as_text=True)
    token = re.search(r'name="csrf-token" content="([^"]+)"', page).group(1)
    later = int(time.time()) + 7200
    monkeypatch.setattr(TimestampSigner, "get_timestamp", lambda _: later)

    save = client.post("/cards/1/update", data={"title": "New", "csrf_token": token})
    move = client.post(
        "/cards/1/move",
        headers={"X-CSRFToken": token},
        json={
            "target_column_id": 1,
            "target_index": 0,
            "expected_source_card_ids": [1],
            "expected_target_card_ids": [1],
        },
    )

    assert save.status_code == 303
    assert move.status_code == 200
