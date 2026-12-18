from flask import Flask
from flask_migrate import Migrate
from flask_wtf.csrf import CSRFProtect
from sqlalchemy import select, text
from sqlalchemy.exc import SQLAlchemyError

from src.config import Config
from src.db import db
from src.models import Board, BoardColumn, Card
from src.routes import DEFAULT_COLUMNS, POSITION_GAP, register_routes
from src.utils import render_markdown

migrate = Migrate()
csrf = CSRFProtect()

BOARD_NAME = "Main board"


def _ensure_board() -> Board:
    """Return the single board, creating it with default columns if missing."""
    board = db.session.scalar(select(Board))
    if board is None:
        board = Board(name=BOARD_NAME)
        board.columns = [
            BoardColumn(name=name, position=(index + 1) * POSITION_GAP)
            for index, name in enumerate(DEFAULT_COLUMNS)
        ]
        db.session.add(board)
        db.session.commit()
    if not board.cards:
        board.cards = [
            Card(
                title="Define goals",
                description_markdown="List the expected outcomes for this project.",
                column=board.columns[0],
                position=POSITION_GAP,
            ),
            Card(
                title="Prepare the first delivery",
                description_markdown="Organize the tasks needed to get started.",
                column=board.columns[1],
                position=POSITION_GAP,
            ),
            Card(
                title="Review the board",
                description_markdown="Adjust the columns to match the workflow.",
                column=board.columns[2],
                position=POSITION_GAP,
            ),
        ]
        db.session.commit()
    return board


def create_app(config_object: type[Config] | None = None) -> Flask:
    app = Flask(__name__, template_folder="../templates", static_folder="../static")
    app.config.from_object(config_object or Config)

    db.init_app(app)
    migrate.init_app(app, db)
    csrf.init_app(app)
    register_routes(app)

    @app.get("/health")
    def health() -> tuple[dict[str, str], int]:
        try:
            db.session.execute(text("SELECT 1"))
        except SQLAlchemyError:
            app.logger.exception("Database health check failed")
            return {"status": "error", "database": "unavailable"}, 503

        return {"status": "ok", "database": "ok"}, 200

    @app.cli.command("seed")
    def seed() -> None:
        with app.app_context():
            _ensure_board()
        print("Main board ready.")

    app.jinja_env.filters["render_markdown"] = render_markdown
    app.jinja_env.globals["getattr"] = getattr

    return app
