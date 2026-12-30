"""
Copyleft 2026, Germano Castanho
Licensed under the GNU GPL v3.0
"""

from sqlalchemy import func, select

from src.db import db
from src.models import Board, BoardColumn, Card

BOARD_NAME = "Backlog"
DEFAULT_COLUMNS = ("To Do", "In Progress", "Done")
POSITION_GAP = 1024
SAMPLE_CARDS = (
    ("Define goals", "List the expected outcomes for this project."),
    ("Prepare the first delivery", "Organize the tasks needed to get started."),
    ("Review the board", "Adjust the columns to match the workflow."),
)


def ensure_board() -> Board:
    """Returns the application's single board, creating it with the default columns when the database has none. Safe to call any number of times."""

    board = db.session.scalar(select(Board).order_by(Board.id).limit(1))
    if board is None:
        board = Board(name=BOARD_NAME)
        board.columns = [
            BoardColumn(
                name=name,
                position=(index + 1) * POSITION_GAP,
                is_done=name == "Done",
            )
            for index, name in enumerate(DEFAULT_COLUMNS)
        ]
        db.session.add(board)
        db.session.commit()
    return board


def seed_sample_cards(board: Board) -> int:
    """Adds one sample card per default column when the board has never held any card, archived ones included, and returns how many cards were created."""

    has_cards = db.session.scalar(
        select(func.count(Card.id)).where(Card.board_id == board.id)
    )
    if has_cards:
        return 0

    cards = [
        Card(
            board=board,
            column=column,
            title=title,
            description_markdown=description,
            position=POSITION_GAP,
        )
        for column, (title, description) in zip(board.columns, SAMPLE_CARDS)
    ]
    db.session.add_all(cards)
    db.session.commit()
    return len(cards)
