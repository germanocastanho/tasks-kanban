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
