"""
Copyleft 2026, Germano Castanho
Licensed under the GNU GPL v3.0
"""

import os

from alembic.script import ScriptDirectory
from flask import Flask, Response, jsonify, request
from flask.typing import ResponseReturnValue
from flask_migrate import Migrate
from flask_wtf.csrf import CSRFProtect
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from werkzeug.exceptions import HTTPException, InternalServerError, ServiceUnavailable

from src.backup import backup_database
from src.board import ensure_board, seed_sample_cards
from src.config import BASE_DIR, Config, get_config, validate_config
from src.db import database_file, db
from src.i18n import _, language
from src.routes import register_routes
from src.utils import render_markdown

MIGRATIONS_DIR = BASE_DIR / "migrations"
SECURITY_POLICY = (
    "default-src 'self'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
)

migrate = Migrate(directory=str(MIGRATIONS_DIR))
csrf = CSRFProtect()


def register_error_handlers(app: Flask) -> None:
    """Gives every route the same error contract: JSON bodies for JSON requests, the default error page otherwise, and a rolled-back session after any database failure."""

    @app.errorhandler(HTTPException)
    def handle_http_error(error: HTTPException) -> ResponseReturnValue:
        if request.is_json:
            return jsonify(error=error.description), error.code
        return error

    @app.errorhandler(SQLAlchemyError)
    def handle_database_error(error: SQLAlchemyError) -> ResponseReturnValue:
        db.session.rollback()
        cause = str(getattr(error, "orig", ""))
        if cause.startswith("no such"):
            app.logger.error("Outdated database, run `make upgrade` (%s)", cause)
            return handle_http_error(
                ServiceUnavailable(
                    _("The database is missing or outdated. Run `make upgrade`.")
                )
            )
        app.logger.exception("Database operation failed")
        return handle_http_error(
            InternalServerError(_("The change could not be saved. Try again."))
        )


def register_security_policy(app: Flask) -> None:
    """Tells browsers to load and run only the files that this application serves."""

    @app.after_request
    def add_policy(response: Response) -> Response:
        response.headers["Content-Security-Policy"] = SECURITY_POLICY
        return response


def register_probes(app: Flask) -> None:
    """Adds /health, which only says the process answers, and /ready, which also checks that the database is reachable and migrated to the latest revision."""

    head = ScriptDirectory(str(MIGRATIONS_DIR)).get_current_head()

    @app.get("/health")
    def health() -> tuple[dict[str, str], int]:
        return {"status": "ok"}, 200

    @app.get("/ready")
    def ready() -> tuple[dict[str, str], int]:
        try:
            revision = db.session.scalar(
                text("SELECT version_num FROM alembic_version")
            )
        except SQLAlchemyError:
            db.session.rollback()
            app.logger.exception("Database readiness check failed")
            return {"status": "error", "database": "unavailable"}, 503
        if revision != head:
            return {"status": "error", "database": "outdated"}, 503
        return {"status": "ok", "database": "ok"}, 200


def register_commands(app: Flask) -> None:
    """Adds the `flask seed` and `flask backup` commands."""

    @app.cli.command("seed")
    def seed() -> None:
        """Creates the board when missing and adds sample cards only to a board that never had any. Running it again changes nothing."""

        created = seed_sample_cards(ensure_board())
        print(f"Backlog ready ({created} sample cards added).")

    @app.cli.command("backup")
    def backup() -> None:
        """Writes a consistent copy of the SQLite database to the backups folder next to it, keeping the five newest copies."""

        path = database_file(db.engine.url)
        if path is None or not path.is_file():
            print("No database file yet; nothing to back up.")
            return
        print(f"Backup written to {backup_database(path, path.parent / 'backups')}")


def create_app(config_object: type[Config] | None = None) -> Flask:
    """Builds the Flask application.

    Loads the configuration selected by APP_ENV (or the given class), validates it,
    wires every part below, and creates the database folder when needed.
    """

    app = Flask(__name__, template_folder="../templates", static_folder="../static")
    app.config.from_object(config_object or get_config())
    validate_config(app.config)
    # `flask run` takes debug mode from this variable, not from app.config.
    os.environ["FLASK_DEBUG"] = str(int(app.config["DEBUG"]))

    db.init_app(app)
    migrate.init_app(app, db)
    csrf.init_app(app)
    register_routes(app)
    register_error_handlers(app)
    register_security_policy(app)
    register_probes(app)
    register_commands(app)

    with app.app_context():
        path = database_file(db.engine.url)
    if path is not None:
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)

    app.jinja_env.filters["render_markdown"] = render_markdown
    app.jinja_env.globals.update(_=_, getattr=getattr, language=language)

    return app
