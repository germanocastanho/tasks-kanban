"""
Copyleft 2026, Germano Castanho
Licensed under the GNU GPL v3.0
"""

from collections.abc import Mapping
from datetime import datetime
from functools import partial

from flask import (
    Blueprint,
    Flask,
    abort,
    flash,
    g,
    jsonify,
    redirect,
    render_template,
    request,
    url_for,
)
from flask.typing import ResponseReturnValue
from sqlalchemy import select
from werkzeug.routing import IntegerConverter

from src.board import DEFAULT_COLUMNS, POSITION_GAP, ensure_board
from src.db import db
from src.i18n import LANGUAGES, _
from src.models import Board, BoardColumn, Card, Preference, current_time

main = Blueprint("main", __name__)

TITLE_MAX = 200
DESCRIPTION_MAX = 10_000
ASSIGNEE_MAX = 120
PRIORITIES = ("low", "medium", "high")
DUE_FORMAT = "%Y-%m-%dT%H:%M"
PREFERENCES = {"language": LANGUAGES, "theme": ("light", "dark")}


def get_column_or_404(column_id: int) -> BoardColumn:
    """Retrieves a board column by its primary key, raising a 404 HTTP error when no column matches the given identifier."""

    column = db.session.get(BoardColumn, column_id)
    if column is None:
        abort(404)
    return column


def get_card_or_404(card_id: int) -> Card:
    """Retrieves a card by its primary key, raising a 404 HTTP error when no card matches the given identifier."""

    card = db.session.get(Card, card_id)
    if card is None:
        abort(404)
    return card


@main.app_template_filter()
def column_name(column: BoardColumn) -> str:
    """Translates a default column name, and leaves a renamed column as typed."""

    return _(column.name) if column.name in DEFAULT_COLUMNS else column.name


def render_board(
    board: Board,
    status: int = 200,
    errors: dict[str, str] | None = None,
) -> tuple[str, int]:
    """Renders the board HTML template with the provided board object, optional HTTP status code, and optional validation error dictionary for display to the user."""

    return (
        render_template("board.html", board=board, errors=errors or {}),
        status,
    )


def valid_text(value: str, max_length: int) -> str | None:
    """Strips leading and trailing whitespace from a string and returns it only if non-empty and within the maximum allowed length, otherwise returns None to indicate invalid input."""

    value = value.strip()
    if not value or len(value) > max_length:
        return None
    return value


def parse_card_form(form: Mapping[str, str]) -> tuple[dict, dict[str, str]]:
    """Reads the card fields shared by create and update forms, returning the cleaned values and a dictionary of error messages keyed by field name, empty when every field is valid."""

    errors = {}
    title = valid_text(form.get("title", ""), TITLE_MAX)
    if title is None:
        errors["title"] = _(
            "Enter a valid title with up to {max} characters.", max=TITLE_MAX
        )

    description = form.get("description", "").strip()
    if len(description) > DESCRIPTION_MAX:
        errors["description"] = _(
            "Enter a description with up to {max:,} characters.", max=DESCRIPTION_MAX
        )

    priority = form.get("priority", "medium").strip()
    if priority not in PRIORITIES:
        errors["priority"] = _("Choose a low, medium, or high priority.")

    assignee = form.get("assignee_text", "").strip() or None
    if assignee and len(assignee) > ASSIGNEE_MAX:
        errors["assignee_text"] = _(
            "Enter an assignee with up to {max} characters.", max=ASSIGNEE_MAX
        )

    due_text = form.get("due_at", "").strip()
    due_at = None
    if due_text:
        try:
            due_at = datetime.strptime(due_text, DUE_FORMAT)
        except ValueError:
            errors["due_at"] = _("Enter a valid due date and time.")

    fields = {
        "title": title,
        "description_markdown": description,
        "priority": priority,
        "assignee_text": assignee,
        "due_at": due_at,
    }
    return fields, errors


def active_cards(column_id: int) -> list[Card]:
    """Returns the list of non-archived cards for a given column, ordered by position and then by id, ready for display or movement operations."""

    return list(
        db.session.scalars(
            select(Card)
            .where(Card.column_id == column_id, Card.archived_at.is_(None))
            .order_by(Card.position, Card.id)
        )
    )


def valid_card_ids(value: object) -> bool:
    """Validates that a value is a list of integers where none of the elements are booleans, used to check movement payload integrity."""

    return isinstance(value, list) and all(
        isinstance(card_id, int) and not isinstance(card_id, bool) for card_id in value
    )


def set_card_position(cards: list[Card], index: int) -> None:
    """Assigns a position value to a card at a given index within an ordered list, using integer gaps when space allows or reindexing the entire list when positions become contiguous."""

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
    """Moves a card to a target index within a destination column, updating its column assignment and recalculating positions for affected cards in both source and destination lists."""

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
    """Processes form-submitted card movement requests, supporting up, down, and cross-column directions, validating the target index, and flashing a result message."""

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
        flash(_("The card is already in this position."), "error")
        return redirect(url_for("main.show_board", board_id=board.id), code=303)

    move_card_to_index(card, target, target_index)
    db.session.commit()
    flash(_("Card moved."), "success")
    return redirect(url_for("main.show_board", board_id=board.id), code=303)


@main.before_request
def load_preferences() -> None:
    """Reads the saved preferences, which templates find in `g.preferences`."""

    rows = db.session.execute(select(Preference.name, Preference.value))
    g.preferences = dict(rows.all())


@main.post("/preferences")
def save_preference() -> ResponseReturnValue:
    """Saves a preference chosen in the header, rejecting unknown values."""

    for name, choices in PREFERENCES.items():
        value = request.form.get(name)
        if value is None:
            continue
        if value not in choices:
            abort(422)
        db.session.merge(Preference(name=name, value=value))
    db.session.commit()
    return redirect(url_for("main.home"), code=303)


@main.get("/")
def home() -> ResponseReturnValue:
    """Redirects the root path to the single board view, ensuring users always land on the Kanban board."""

    board = ensure_board()
    return redirect(url_for("main.show_board", board_id=board.id), code=303)


@main.get("/boards")
def list_boards() -> ResponseReturnValue:
    """Redirects the boards list path to the single board view, maintaining the one-board-only application constraint."""

    board = ensure_board()
    return redirect(url_for("main.show_board", board_id=board.id), code=303)


@main.get("/boards/<int:board_id>")
@main.get("/boards/<int:board_id>/cards")
def show_board(board_id: int) -> ResponseReturnValue:
    """Renders the board page with optional query filters for text search, assignee, priority, and overdue status, annotating columns with filtered card lists for the template."""

    board = db.session.get(Board, board_id)
    if board is None:
        abort(404)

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
    """Handles column rename requests by validating the new name against length constraints and persisting the change, returning a validation error when the name is invalid."""

    column = get_column_or_404(column_id)
    name = valid_text(request.form.get("name", ""), 80)
    if name is None:
        return render_board(
            column.board,
            status=422,
            errors={"column_name": _("Enter a name with up to 80 characters.")},
        )

    # A translated default name sent back unchanged must stay a default.
    if name != column_name(column):
        column.name = name
    db.session.commit()
    flash(_("Column updated."), "success")
    return redirect(url_for("main.show_board", board_id=column.board_id), code=303)


@main.post("/columns/<int:column_id>/done")
def mark_done(column_id: int) -> ResponseReturnValue:
    """Marks a column as done (`1`) or not done (`0`), rejecting unknown values."""

    column = get_column_or_404(column_id)
    done = request.form.get("done")
    if done not in {"0", "1"}:
        abort(422)
    column.is_done = done == "1"
    db.session.commit()
    flash(_("Column updated."), "success")
    return redirect(url_for("main.show_board", board_id=column.board_id), code=303)


@main.post("/columns/<int:column_id>/move")
def move_column(column_id: int) -> ResponseReturnValue:
    """Swaps the position of a column with its adjacent neighbor in the requested direction, returning a validation error when the column is already at the boundary."""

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
            errors={"column_order": _("The column is already in this position.")},
        )

    neighbor = columns[neighbor_index]
    column.position, neighbor.position = neighbor.position, column.position
    db.session.commit()
    return redirect(url_for("main.show_board", board_id=column.board_id), code=303)


@main.post("/columns/<int:column_id>/cards")
def create_card(column_id: int) -> ResponseReturnValue:
    """Creates a new card in the specified column after validating the title, description length, priority value, and optional due date format, flashing a success message on completion."""

    column = get_column_or_404(column_id)
    fields, errors = parse_card_form(request.form)
    if errors:
        return render_board(column.board, status=422, errors=errors)

    position = max((card.position for card in column.cards), default=0)
    card = Card(
        board=column.board,
        column=column,
        position=position + POSITION_GAP,
        **fields,
    )
    db.session.add(card)
    db.session.commit()
    flash(_("Card created."), "success")
    return redirect(url_for("main.show_board", board_id=column.board_id), code=303)


@main.post("/cards/<int:card_id>/update")
def update_card(card_id: int) -> ResponseReturnValue:
    """Saves the card form, unless it is invalid or the card has changed since."""

    card = get_card_or_404(card_id)
    fields, errors = parse_card_form(request.form)
    # A double click sends the same edit twice, which is not a conflict.
    is_new = any(getattr(card, name) != value for name, value in fields.items())
    if is_new and request.form.get("version", card.version) != card.version:
        message = _(
            "Not saved: this card changed in the meantime. Go back to copy your text."
        )
        return render_board(card.board, status=409, errors={"version": message})
    if errors:
        return render_board(card.board, status=422, errors=errors)

    for name, value in fields.items():
        setattr(card, name, value)
    db.session.commit()
    flash(_("Card updated."), "success")
    return redirect(url_for("main.show_board", board_id=card.board_id), code=303)


@main.post("/cards/<int:card_id>/archive")
def archive_card(card_id: int) -> ResponseReturnValue:
    """Marks a card as archived by setting its archived timestamp to the current time, removing it from active board views while preserving its data."""

    card = get_card_or_404(card_id)
    card.archived_at = current_time()
    db.session.commit()
    flash(_("Card archived."), "success")
    return redirect(url_for("main.show_board", board_id=card.board_id), code=303)


@main.post("/cards/<int:card_id>/restore")
def restore_card(card_id: int) -> ResponseReturnValue:
    """Clears a card's archived timestamp, returning it to active state and making it visible again on the board."""

    card = get_card_or_404(card_id)
    card.archived_at = None
    db.session.commit()
    flash(_("Card restored."), "success")
    return redirect(url_for("main.show_board", board_id=card.board_id), code=303)


@main.post("/cards/<int:card_id>/move")
def move_card(card_id: int) -> ResponseReturnValue:
    """Handles card movement requests submitted either as JSON for drag-and-drop operations or as form posts for keyboard controls, validating movement data, detecting stale board states, and persisting the new position."""

    card = get_card_or_404(card_id)
    if card.archived_at is not None:
        message = _("Archived cards cannot be moved.")
        if request.is_json:
            return jsonify(error=message), 422
        flash(message, "error")
        return redirect(url_for("main.show_board", board_id=card.board_id), code=303)
    if not request.is_json:
        return move_card_from_form(card)

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify(error=_("Invalid JSON body.")), 400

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
        return jsonify(error=_("Invalid movement data.")), 422

    target = next(
        (column for column in card.board.columns if column.id == target_id),
        None,
    )
    if target is None:
        return jsonify(
            error=_("The destination column does not belong to this board.")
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
        return jsonify(error=_("The board changed. Refresh and try again.")), 409

    available_positions = len(target_cards) - (1 if target.id == card.column_id else 0)
    if not 0 <= target_index <= available_positions:
        return jsonify(error=_("The requested position is invalid.")), 422

    source_after, target_after = move_card_to_index(card, target, target_index)
    db.session.commit()

    return (
        jsonify(
            message=_("Card moved."),
            overdue=card.is_overdue,
            source_count=len(source_after),
            target_count=len(target_after),
        ),
        200,
    )


def register_routes(app: Flask) -> None:
    """Registers the main application blueprint containing all Kanban routes with the Flask application instance."""

    # SQLite cannot store larger integers, so such an address matches no route.
    app.url_map.converters["int"] = partial(IntegerConverter, max=2**63 - 1)
    app.register_blueprint(main)
