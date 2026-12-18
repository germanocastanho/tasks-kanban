import pytest
from sqlalchemy.exc import SQLAlchemyError

from src.db import db


def test_health_reports_process_alive_without_database(
    client, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail_query(*args: object, **kwargs: object) -> None:
        raise SQLAlchemyError("database unavailable")

    monkeypatch.setattr(db.session, "execute", fail_query)
    response = client.get("/health")

    assert response.status_code == 200
    assert response.get_json() == {"status": "ok"}


def test_ready_reports_unmigrated_database(client) -> None:
    response = client.get("/ready")

    assert response.status_code == 503
    assert response.get_json()["status"] == "error"
