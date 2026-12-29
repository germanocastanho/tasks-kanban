import pytest
from flask.cli import ScriptInfo
from flask.helpers import get_debug_flag

from src.app import create_app
from src.config import (
    DevelopmentConfig,
    ProductionConfig,
    TestingConfig,
    get_config,
)


def test_debug_mode_is_disabled_by_default() -> None:
    assert TestingConfig.DEBUG is False
    assert ProductionConfig.DEBUG is False


def test_app_env_defaults_to_production(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("APP_ENV", raising=False)
    assert get_config() is ProductionConfig


def test_app_env_selects_configuration(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_ENV", "development")
    assert get_config() is DevelopmentConfig


def test_invalid_app_env_fails_explicitly(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_ENV", "staging")
    with pytest.raises(RuntimeError, match="APP_ENV"):
        get_config()


def test_production_without_secret_key_fails_at_startup(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(ProductionConfig, "SECRET_KEY", None)
    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        create_app(ProductionConfig)


def test_production_with_secret_key_starts(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ProductionConfig, "SECRET_KEY", "a-real-secret")
    app = create_app(ProductionConfig)
    assert app.config["DEBUG"] is False


def test_flask_run_ignores_debug_flag_in_production(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("FLASK_DEBUG", "1")
    monkeypatch.setattr(ProductionConfig, "SECRET_KEY", "a-real-secret")
    monkeypatch.setattr(ProductionConfig, "SQLALCHEMY_DATABASE_URI", "sqlite://")

    app = ScriptInfo(create_app=lambda: create_app(ProductionConfig)).load_app()

    assert app.debug is False
    assert get_debug_flag() is False
