from flask import (
    Blueprint,
    Flask,
    abort,
    current_app,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    url_for,
)
from flask.typing import ResponseReturnValue
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import selectinload

from src.db import db
from src.models import Board, BoardColumn, Card, current_time

main = Blueprint("main", __name__)

DEFAULT_COLUMNS = ("A Fazer", "Em andamento", "Concluído")
POSITION_GAP = 1024


def get_board_or_404(board_id: int) -> Board:
    board = db.session.get(Board, board_id)
    if board is None:
        abort(404)
    return board


def get_column_or_404(column_id: int) -> BoardColumn:
    column = db.session.get(BoardColumn, column_id)
    if column is None:
        abort(404)
    return column


def get_card_or_404(card_id: int) -> Card:
    card = db.session.get(Card, card_id)
    if card is None:
        abort(404)
    return card


def render_board(
    board: Board,
    status: int = 200,
    errors: dict[str, str] | None = None,
) -> tuple[str, int]:
    return (
        render_template("board.html", board=board, errors=errors or {}),
        status,
    )


def valid_text(value: str, max_length: int) -> str | None:
    value = value.strip()
    if not value or len(value) > max_length:
        return None
    return value


def active_cards(column_id: int) -> list[Card]:
    return list(
        db.session.scalars(
            select(Card)
            .where(Card.column_id == column_id, Card.archived_at.is_(None))
            .order_by(Card.position, Card.id)
        )
    )


def valid_card_ids(value: object) -> bool:
    return isinstance(value, list) and all(
        isinstance(card_id, int) and not isinstance(card_id, bool) for card_id in value
    )


def set_card_position(cards: list[Card], index: int) -> None:
    lower = cards[index - 1].position if index > 0 else 0
    upper = (
        cards[index + 1].position
        if index + 1 < len(cards)
        else lower + (POSITION_GAP * 2)
    )

    if upper - lower > 1:
        cards[index].position = (lower + upper) // 2
        return

    for position, card in enumerate(cards, start=1):
        card.position = position * POSITION_GAP


def move_card_to_index(
    card: Card,
    target: BoardColumn,
    target_index: int,
) -> tuple[list[Card], list[Card]]:
    source_id = card.column_id
    source_cards = active_cards(source_id)

    if source_id == target.id:
        destination_cards = [item for item in source_cards if item.id != card.id]
    else:
        destination_cards = active_cards(target.id)

    destination_cards.insert(target_index, card)
    set_card_position(destination_cards, target_index)
    card.column = target

    if source_id == target.id:
        return destination_cards, destination_cards

    source_after = [item for item in source_cards if item.id != card.id]
    return source_after, destination_cards


def move_card_from_form(card: Card) -> ResponseReturnValue:
    board = card.board
    source_cards = active_cards(card.column_id)
    direction = request.form.get("direction")

    if direction in {"up", "down"}:
        current_index = next(
            index for index, item in enumerate(source_cards) if item.id == card.id
        )
        target_index = current_index - 1 if direction == "up" else current_index + 1
        target = card.column
    else:
        target_id = request.form.get("target_column_id", type=int)
        target = next((item for item in board.columns if item.id == target_id), None)
        if target is None:
            abort(422)
        destination_cards = active_cards(target.id)
        target_index = len(destination_cards)
        if target.id == card.column_id:
            target_index -= 1

    max_index = len(active_cards(target.id))
    if target.id == card.column_id:
        max_index -= 1
    if target_index < 0 or target_index > max_index:
        flash("O card já está nessa posição.", "error")
        return redirect(url_for("main.show_board", board_id=board.id), code=303)

    move_card_to_index(card, target, target_index)
    db.session.commit()
    flash("Card movido.", "success")
    return redirect(url_for("main.show_board", board_id=board.id), code=303)


@main.get("/")
def home() -> ResponseReturnValue:
    return redirect(url_for("main.list_boards"))


@main.get("/boards")
def list_boards() -> str:
    boards = db.session.scalars(
        select(Board)
        .options(selectinload(Board.columns), selectinload(Board.cards))
        .order_by(Board.name)
    ).all()
    return render_template("boards.html", boards=boards, errors={})


@main.post("/boards")
def create_board() -> ResponseReturnValue:
    name = valid_text(request.form.get("name", ""), 120)
    if name is None:
        return (
            render_template(
                "boards.html",
                boards=db.session.scalars(
                    select(Board)
                    .options(selectinload(Board.columns), selectinload(Board.cards))
                    .order_by(Board.name)
                ).all(),
                errors={"name": "Informe um nome com até 120 caracteres."},
            ),
            422,
        )

    board = Board(name=name)
    board.columns = [
        BoardColumn(name=column_name, position=(index + 1) * POSITION_GAP)
        for index, column_name in enumerate(DEFAULT_COLUMNS)
    ]
    db.session.add(board)
    db.session.commit()
    flash("Quadro criado.", "success")
    return redirect(url_for("main.show_board", board_id=board.id), code=303)


@main.get("/boards/<int:board_id>")
def show_board(board_id: int) -> ResponseReturnValue:
    board = db.session.scalar(
        select(Board)
        .where(Board.id == board_id)
        .options(
            selectinload(Board.columns).selectinload(BoardColumn.cards),
        )
    )
    if board is None:
        abort(404)
    return render_board(board)


@main.post("/boards/<int:board_id>/update")
def update_board(board_id: int) -> ResponseReturnValue:
    board = get_board_or_404(board_id)
    name = valid_text(request.form.get("name", ""), 120)
    if name is None:
        return (
            render_template(
                "board.html",
                board=board,
                errors={"board_name": "Informe um nome com até 120 caracteres."},
            ),
            422,
        )

    board.name = name
    db.session.commit()
    flash("Quadro atualizado.", "success")
    return redirect(url_for("main.show_board", board_id=board.id), code=303)


@main.post("/boards/<int:board_id>/delete")
def delete_board(board_id: int) -> ResponseReturnValue:
    board = get_board_or_404(board_id)
    db.session.delete(board)
    db.session.commit()
    flash("Quadro excluído.", "success")
    return redirect(url_for("main.list_boards"), code=303)


@main.post("/boards/<int:board_id>/columns")
def create_column(board_id: int) -> ResponseReturnValue:
    board = get_board_or_404(board_id)
    name = valid_text(request.form.get("name", ""), 80)
    if name is None:
        return (
            render_template(
                "board.html",
                board=board,
                errors={"column_name": "Informe um nome com até 80 caracteres."},
            ),
            422,
        )

    position = max((column.position for column in board.columns), default=0)
    board.columns.append(BoardColumn(name=name, position=position + POSITION_GAP))
    db.session.commit()
    flash("Coluna criada.", "success")
    return redirect(url_for("main.show_board", board_id=board.id), code=303)


@main.post("/columns/<int:column_id>/update")
def update_column(column_id: int) -> ResponseReturnValue:
    column = get_column_or_404(column_id)
    name = valid_text(request.form.get("name", ""), 80)
    if name is None:
        return render_board(
            column.board,
            status=422,
            errors={"column_name": "Informe um nome com até 80 caracteres."},
        )

    column.name = name
    db.session.commit()
    flash("Coluna atualizada.", "success")
    return redirect(url_for("main.show_board", board_id=column.board_id), code=303)


@main.post("/columns/<int:column_id>/move")
def move_column(column_id: int) -> ResponseReturnValue:
    column = get_column_or_404(column_id)
    direction = request.form.get("direction")
    columns = column.board.columns
    index = next(i for i, item in enumerate(columns) if item.id == column.id)
    neighbor_index = index - 1 if direction == "up" else index + 1

    if direction not in {"up", "down"} or not 0 <= neighbor_index < len(columns):
        if direction not in {"up", "down"}:
            abort(422)
        return render_board(
            column.board,
            status=422,
            errors={"column_order": "A coluna já está nessa posição."},
        )

    neighbor = columns[neighbor_index]
    column.position, neighbor.position = neighbor.position, column.position
    db.session.commit()
    return redirect(url_for("main.show_board", board_id=column.board_id), code=303)


@main.post("/columns/<int:column_id>/delete")
def delete_column(column_id: int) -> ResponseReturnValue:
    column = get_column_or_404(column_id)
    board = column.board
    target_id = request.form.get("target_column_id", type=int)
    cards = list(column.cards)

    if cards:
        target = next((item for item in board.columns if item.id == target_id), None)
        if target is None or target.id == column.id:
            return render_board(
                board,
                status=422,
                errors={
                    "column_delete": (
                        "Escolha outra coluna para preservar os cards existentes."
                    )
                },
            )
        position = max((card.position for card in target.cards), default=0)
        for card in cards:
            position += POSITION_GAP
            card.column = target
            card.position = position

    db.session.delete(column)
    db.session.commit()
    flash("Coluna excluída; os cards foram preservados.", "success")
    return redirect(url_for("main.show_board", board_id=board.id), code=303)


@main.post("/columns/<int:column_id>/cards")
def create_card(column_id: int) -> ResponseReturnValue:
    column = get_column_or_404(column_id)
    title = valid_text(request.form.get("title", ""), 200)
    description = request.form.get("description", "").strip()
    if title is None or len(description) > 10_000:
        return render_board(
            column.board,
            status=422,
            errors={
                "card": (
                    "Informe um título válido e descrição de até 10.000 caracteres."
                )
            },
        )

    position = max((card.position for card in column.cards), default=0)
    card = Card(
        board=column.board,
        column=column,
        title=title,
        description_markdown=description,
        position=position + POSITION_GAP,
    )
    db.session.add(card)
    db.session.commit()
    flash("Card criado.", "success")
    return redirect(url_for("main.show_board", board_id=column.board_id), code=303)


@main.post("/cards/<int:card_id>/update")
def update_card(card_id: int) -> ResponseReturnValue:
    card = get_card_or_404(card_id)
    title = valid_text(request.form.get("title", ""), 200)
    description = request.form.get("description", "").strip()
    if title is None or len(description) > 10_000:
        return render_board(
            card.board,
            status=422,
            errors={
                "card": (
                    "Informe um título válido e descrição de até 10.000 caracteres."
                )
            },
        )

    card.title = title
    card.description_markdown = description
    db.session.commit()
    flash("Card atualizado.", "success")
    return redirect(url_for("main.show_board", board_id=card.board_id), code=303)


@main.post("/cards/<int:card_id>/archive")
def archive_card(card_id: int) -> ResponseReturnValue:
    card = get_card_or_404(card_id)
    card.archived_at = current_time()
    db.session.commit()
    flash("Card arquivado.", "success")
    return redirect(url_for("main.show_board", board_id=card.board_id), code=303)


@main.post("/cards/<int:card_id>/restore")
def restore_card(card_id: int) -> ResponseReturnValue:
    card = get_card_or_404(card_id)
    card.archived_at = None
    db.session.commit()
    flash("Card restaurado.", "success")
    return redirect(url_for("main.show_board", board_id=card.board_id), code=303)


@main.post("/cards/<int:card_id>/move")
def move_card(card_id: int) -> ResponseReturnValue:
    card = get_card_or_404(card_id)
    if card.archived_at is not None:
        message = "Cards arquivados não podem ser movidos."
        if request.is_json:
            return jsonify(error=message), 422
        flash(message, "error")
        return redirect(url_for("main.show_board", board_id=card.board_id), code=303)
    if not request.is_json:
        return move_card_from_form(card)

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify(error="Corpo JSON inválido."), 400

    target_id = payload.get("target_column_id")
    target_index = payload.get("target_index")
    expected_source = payload.get("expected_source_card_ids")
    expected_target = payload.get("expected_target_card_ids")
    if (
        not isinstance(target_id, int)
        or isinstance(target_id, bool)
        or not isinstance(target_index, int)
        or isinstance(target_index, bool)
        or not valid_card_ids(expected_source)
        or not valid_card_ids(expected_target)
    ):
        return jsonify(error="Dados de movimentação inválidos."), 422

    target = next(
        (column for column in card.board.columns if column.id == target_id),
        None,
    )
    if target is None:
        return jsonify(error="A coluna de destino não pertence a este quadro."), 422

    source_cards = active_cards(card.column_id)
    target_cards = (
        source_cards if target.id == card.column_id else active_cards(target.id)
    )
    source_ids = [item.id for item in source_cards]
    target_ids = [item.id for item in target_cards]
    if (
        card.id not in source_ids
        or source_ids != expected_source
        or target_ids != expected_target
    ):
        return jsonify(error="O quadro mudou. Atualize e tente novamente."), 409

    available_positions = len(target_cards) - (1 if target.id == card.column_id else 0)
    if not 0 <= target_index <= available_positions:
        return jsonify(error="A posição solicitada é inválida."), 422

    try:
        source_after, target_after = move_card_to_index(
            card,
            target,
            target_index,
        )
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        current_app.logger.exception("Failed to persist card movement")
        return jsonify(error="Não foi possível salvar a nova posição do card."), 500

    return (
        jsonify(
            message="Card movido.",
            source_count=len(source_after),
            target_count=len(target_after),
        ),
        200,
    )


def register_routes(app: Flask) -> None:
    app.register_blueprint(main)
