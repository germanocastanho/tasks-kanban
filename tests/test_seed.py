from sqlalchemy import func, select

from src.db import db
from src.models import Board, Card


def test_seed_command_is_idempotent(app) -> None:
    runner = app.test_cli_runner()

    first = runner.invoke(args=["seed"])
    second = runner.invoke(args=["seed"])

    assert first.exit_code == 0
    assert second.exit_code == 0
    with app.app_context():
        assert db.session.scalar(select(func.count(Board.id))) == 1
        assert db.session.scalar(select(func.count(Card.id))) == 3
