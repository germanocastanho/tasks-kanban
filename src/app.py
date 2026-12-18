"""
Copyleft 2026, Germano Castanho
Licensed under the GNU GPL v3.0
"""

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

BOARD_NAME = "Backlog"


def _ensure_board() -> Board:
    """Returns the single board of the application, creating it with the default columns and seed cards when no board exists yet. Ensures there is always exactly one board available for the Kanban interface."""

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
    """Builds and configures the Flask application instance, initializing the database, migration engine, CSRF protection, route registration, Jinja filters, and the health check endpoint. Accepts an optional configuration class to override defaults."""

    app = Flask(__name__, template_folder="../templates", static_folder="../static")
    app.config.from_object(config_object or Config)

    db.init_app(app)
    migrate.init_app(app, db)
    csrf.init_app(app)
    register_routes(app)

    @app.get("/health")
    def health() -> tuple[dict[str, str], int]:
        """Performs a lightweight database connectivity check by executing a simple query and returns a JSON status indicating whether the database is reachable or unavailable."""

        try:
            db.session.execute(text("SELECT 1"))
        except SQLAlchemyError:
            app.logger.exception("Database health check failed")
            return {"status": "error", "database": "unavailable"}, 503

        return {"status": "ok", "database": "ok"}, 200

    @app.cli.command("seed")
    def seed() -> None:
        """Registers a CLI command that guarantees the main board exists by calling the board creation logic, printing a confirmation message once the board is ready."""

        with app.app_context():
            _ensure_board()
        print("Backlog ready.")

    app.jinja_env.filters["render_markdown"] = render_markdown
    app.jinja_env.globals["getattr"] = getattr

    return app
