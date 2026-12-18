import pytest
from flask import Flask
from flask.testing import FlaskClient

from src.app import create_app
from src.board import ensure_board
from src.config import TestingConfig
from src.db import db


@pytest.fixture
def app() -> Flask:
    application = create_app(TestingConfig)
    with application.app_context():
        db.create_all()
        ensure_board()
        yield application
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app: Flask) -> FlaskClient:
    return app.test_client()
