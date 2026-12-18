from sqlalchemy import func, select

from src.board import ensure_board
from src.db import db
from src.models import Board, Card, current_time


def test_seed_command_is_idempotent(app) -> None:
    runner = app.test_cli_runner()

    first = runner.invoke(args=["seed"])
    second = runner.invoke(args=["seed"])

    assert first.exit_code == 0
    assert second.exit_code == 0
    with app.app_context():
        assert db.session.scalar(select(func.count(Board.id))) == 1
        assert db.session.scalar(select(func.count(Card.id))) == 3


def test_ensure_board_is_idempotent(app) -> None:
    first = ensure_board()
    second = ensure_board()

    assert first.id == second.id
    assert db.session.scalar(select(func.count(Board.id))) == 1


def test_seed_does_not_recreate_samples_after_archiving(app) -> None:
    runner = app.test_cli_runner()
    runner.invoke(args=["seed"])
    for card in db.session.scalars(select(Card)):
        card.archived_at = current_time()
    db.session.commit()

    result = runner.invoke(args=["seed"])

    assert "0 sample cards" in result.output
    assert db.session.scalar(select(func.count(Card.id))) == 3
