import pytest
from flask import Flask
from flask.testing import FlaskClient
from sqlalchemy import select

from src.app import create_app
from src.config import TestingConfig
from src.db import db


@pytest.fixture
def app() -> Flask:
    application = create_app(TestingConfig)
    with application.app_context():
        db.create_all()
        _ensure_board()
        yield application
        db.session.remove()
        db.drop_all()


def _ensure_board() -> None:
    from src.models import Board, BoardColumn
    from src.routes import DEFAULT_COLUMNS, POSITION_GAP

    board = db.session.scalar(select(Board))
    if board is None:
        board = Board(name="Main board")
        board.columns = [
            BoardColumn(name=name, position=(index + 1) * POSITION_GAP)
            for index, name in enumerate(DEFAULT_COLUMNS)
        ]
        db.session.add(board)
        db.session.commit()


@pytest.fixture
def client(app: Flask) -> FlaskClient:
    return app.test_client()
