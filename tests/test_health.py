import pytest
from sqlalchemy.exc import SQLAlchemyError

from src.app import create_app
from src.config import Config, TestingConfig
from src.db import db


def test_health_check_reports_database_ok() -> None:
    app = create_app(TestingConfig)

    with app.test_client() as client:
        response = client.get("/health")

    assert response.status_code == 200
    assert response.get_json() == {"status": "ok", "database": "ok"}


def test_health_check_reports_database_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    app = create_app(TestingConfig)

    def fail_query(*args: object, **kwargs: object) -> None:
        raise SQLAlchemyError("database unavailable")

    monkeypatch.setattr(db.session, "execute", fail_query)

    with app.test_client() as client:
        response = client.get("/health")

    assert response.status_code == 503
    assert response.get_json() == {
        "status": "error",
        "database": "unavailable",
    }


def test_debug_mode_is_disabled_by_default() -> None:
    assert TestingConfig.DEBUG is False


def test_secret_key_is_not_a_known_fallback() -> None:
    assert Config.SECRET_KEY
    assert Config.SECRET_KEY != "dev-only-secret"
