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

from src.db import db
from src.models import Board, BoardColumn, Card, current_time

main = Blueprint("main", __name__)

DEFAULT_COLUMNS = ("To Do", "In Progress", "Done")
POSITION_GAP = 1024


def get_board() -> Board:
    """Return the single board, creating it with default columns if missing."""
    board = db.session.scalar(select(Board))
    if board is None:
        board = Board(name="Backlog")
        board.columns = [
            BoardColumn(name=name, position=(index + 1) * POSITION_GAP)
            for index, name in enumerate(DEFAULT_COLUMNS)
        ]
        db.session.add(board)
        db.session.commit()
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
        flash("The card is already in this position.", "error")
        return redirect(url_for("main.show_board", board_id=board.id), code=303)

    move_card_to_index(card, target, target_index)
    db.session.commit()
    flash("Card moved.", "success")
    return redirect(url_for("main.show_board", board_id=board.id), code=303)


@main.get("/")
def home() -> ResponseReturnValue:
    board = get_board()
    return redirect(url_for("main.show_board", board_id=board.id), code=303)


@main.get("/boards")
def list_boards() -> ResponseReturnValue:
    board = get_board()
    return redirect(url_for("main.show_board", board_id=board.id), code=303)


@main.get("/boards/<int:board_id>")
@main.get("/boards/<int:board_id>/cards")
def show_board(board_id: int) -> ResponseReturnValue:
    board = db.session.get(Board, board_id)
    if board is None:
        board = get_board()

    query = request.args.get("q", "").strip().lower()
    assignee = request.args.get("assignee", "").strip()
    priority = request.args.get("priority", "").strip()
    overdue = request.args.get("overdue", "").strip() == "1"

    for column in board.columns:
        filtered = []
        for card in column.cards:
            if card.archived_at is not None:
                continue
            if query and query not in card.title.lower():
                continue
            if assignee and (card.assignee_text or "").lower() != assignee.lower():
                continue
            if priority and card.priority != priority:
                continue
            if overdue and not card.is_overdue:
                continue
            filtered.append(card)
        column._filtered_cards = filtered

    board._filtered = True
    board._filter_query = query
    board._filter_assignee = assignee
    board._filter_priority = priority
    board._filter_overdue = overdue

    return render_board(board)


@main.post("/columns/<int:column_id>/update")
def update_column(column_id: int) -> ResponseReturnValue:
    column = get_column_or_404(column_id)
    name = valid_text(request.form.get("name", ""), 80)
    if name is None:
        return render_board(
            column.board,
            status=422,
            errors={"column_name": "Enter a name with up to 80 characters."},
        )

    column.name = name
    db.session.commit()
    flash("Column updated.", "success")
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
            errors={"column_order": "The column is already in this position."},
        )

    neighbor = columns[neighbor_index]
    column.position, neighbor.position = neighbor.position, column.position
    db.session.commit()
    return redirect(url_for("main.show_board", board_id=column.board_id), code=303)


@main.post("/columns/<int:column_id>/cards")
def create_card(column_id: int) -> ResponseReturnValue:
    column = get_column_or_404(column_id)
    title = valid_text(request.form.get("title", ""), 200)
    description = request.form.get("description", "").strip()
    priority = request.form.get("priority", "medium").strip()
    assignee = request.form.get("assignee_text", "").strip() or None
    due_at_str = request.form.get("due_at", "").strip()
    due_at = None
    if due_at_str:
        from datetime import UTC, datetime

        try:
            due_at = datetime.strptime(due_at_str, "%Y-%m-%dT%H:%M").replace(tzinfo=UTC)
        except ValueError:
            due_at = None
    if (
        title is None
        or len(description) > 10_000
        or priority not in {"low", "medium", "high"}
    ):
        return render_board(
            column.board,
            status=422,
            errors={
                "card": (
                    "Enter a valid title, a description of up to 10,000 characters, "
                    "and a valid priority."
                )
            },
        )

    position = max((card.position for card in column.cards), default=0)
    card = Card(
        board=column.board,
        column=column,
        title=title,
        description_markdown=description,
        priority=priority,
        assignee_text=assignee,
        due_at=due_at,
        position=position + POSITION_GAP,
    )
    db.session.add(card)
    db.session.commit()
    flash("Card created.", "success")
    return redirect(url_for("main.show_board", board_id=column.board_id), code=303)


@main.post("/cards/<int:card_id>/update")
def update_card(card_id: int) -> ResponseReturnValue:
    card = get_card_or_404(card_id)
    title = valid_text(request.form.get("title", ""), 200)
    description = request.form.get("description", "").strip()
    priority = request.form.get("priority", "medium").strip()
    assignee = request.form.get("assignee_text", "").strip() or None
    due_at_str = request.form.get("due_at", "").strip()
    due_at = None
    if due_at_str:
        from datetime import UTC, datetime

        try:
            due_at = datetime.strptime(due_at_str, "%Y-%m-%dT%H:%M").replace(tzinfo=UTC)
        except ValueError:
            due_at = None
    if (
        title is None
        or len(description) > 10_000
        or priority not in {"low", "medium", "high"}
    ):
        return render_board(
            card.board,
            status=422,
            errors={
                "card": (
                    "Enter a valid title, a description of up to 10,000 characters, "
                    "and a valid priority."
                )
            },
        )

    card.title = title
    card.description_markdown = description
    card.priority = priority
    card.assignee_text = assignee
    card.due_at = due_at
    db.session.commit()
    flash("Card updated.", "success")
    return redirect(url_for("main.show_board", board_id=card.board_id), code=303)


@main.post("/cards/<int:card_id>/archive")
def archive_card(card_id: int) -> ResponseReturnValue:
    card = get_card_or_404(card_id)
    card.archived_at = current_time()
    db.session.commit()
    flash("Card archived.", "success")
    return redirect(url_for("main.show_board", board_id=card.board_id), code=303)


@main.post("/cards/<int:card_id>/restore")
def restore_card(card_id: int) -> ResponseReturnValue:
    card = get_card_or_404(card_id)
    card.archived_at = None
    db.session.commit()
    flash("Card restored.", "success")
    return redirect(url_for("main.show_board", board_id=card.board_id), code=303)


@main.post("/cards/<int:card_id>/move")
def move_card(card_id: int) -> ResponseReturnValue:
    card = get_card_or_404(card_id)
    if card.archived_at is not None:
        message = "Archived cards cannot be moved."
        if request.is_json:
            return jsonify(error=message), 422
        flash(message, "error")
        return redirect(url_for("main.show_board", board_id=card.board_id), code=303)
    if not request.is_json:
        return move_card_from_form(card)

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify(error="Invalid JSON body."), 400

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
        return jsonify(error="Invalid movement data."), 422

    target = next(
        (column for column in card.board.columns if column.id == target_id),
        None,
    )
    if target is None:
        return jsonify(
            error="The destination column does not belong to this board."
        ), 422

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
        return jsonify(error="The board changed. Refresh and try again."), 409

    available_positions = len(target_cards) - (1 if target.id == card.column_id else 0)
    if not 0 <= target_index <= available_positions:
        return jsonify(error="The requested position is invalid."), 422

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
        return jsonify(error="Could not save the card's new position."), 500

    return (
        jsonify(
            message="Card moved.",
            source_count=len(source_after),
            target_count=len(target_after),
        ),
        200,
    )


def register_routes(app: Flask) -> None:
    app.register_blueprint(main)
