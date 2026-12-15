from flask import Flask
from flask_migrate import Migrate
from flask_wtf.csrf import CSRFProtect
from sqlalchemy import select, text
from sqlalchemy.exc import SQLAlchemyError

from src.config import Config
from src.db import db
from src.models import Board, BoardColumn, Card
from src.routes import DEFAULT_COLUMNS, POSITION_GAP, register_routes

migrate = Migrate()
csrf = CSRFProtect()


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
        existing = db.session.scalar(
            select(Board).where(Board.name == "Projeto de exemplo")
        )
        if existing is not None:
            print("Dados de exemplo já existem.")
            return

        board = Board(name="Projeto de exemplo")
        board.columns = [
            BoardColumn(name=name, position=(index + 1) * POSITION_GAP)
            for index, name in enumerate(DEFAULT_COLUMNS)
        ]
        board.cards = [
            Card(
                title="Definir objetivos",
                description_markdown="Liste os resultados esperados para este projeto.",
                column=board.columns[0],
                position=POSITION_GAP,
            ),
            Card(
                title="Preparar primeira entrega",
                description_markdown="Organize as tarefas para começar.",
                column=board.columns[1],
                position=POSITION_GAP,
            ),
            Card(
                title="Revisar o quadro",
                description_markdown="Ajuste as colunas conforme o fluxo de trabalho.",
                column=board.columns[2],
                position=POSITION_GAP,
            ),
        ]
        db.session.add(board)
        db.session.commit()
        print("Quadro de exemplo criado.")

    return app
