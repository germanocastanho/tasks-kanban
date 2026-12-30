from src.db import db
from src.models import Preference


def test_saved_theme_is_rendered_by_the_server(client) -> None:
    assert b"data-theme" not in client.get("/boards/1").data

    response = client.post("/preferences", data={"theme": "dark"})
    page = client.get("/boards/1").data

    assert response.status_code == 303
    assert b'<html lang="en" data-theme="dark">' in page
    assert b'aria-pressed="true"' in page


def test_unknown_theme_is_rejected(client) -> None:
    response = client.post("/preferences", data={"theme": "sepia"})

    assert response.status_code == 422
    assert db.session.get(Preference, "theme") is None
