from contextlib import contextmanager
from datetime import datetime
from threading import Thread

import pytest
from axe_playwright_python.sync_playwright import Axe
from playwright.sync_api import Locator, Page, TimeoutError, expect, sync_playwright
from sqlalchemy import update
from werkzeug.serving import make_server

from src.app import create_app
from src.board import ensure_board, seed_sample_cards
from src.config import TestingConfig
from src.db import db
from src.models import Card, current_time

FIRST = '[data-card-id="1"]'
SECOND = '[data-card-id="2"]'
THIRD = '[data-card-id="3"]'


@pytest.fixture(scope="module")
def browser():
    with (
        sync_playwright() as playwright,
        playwright.chromium.launch(channel="chrome") as chrome,
    ):
        yield chrome


@pytest.fixture
def board_url(tmp_path):
    config = type(
        "BrowserConfig",
        (TestingConfig,),
        {
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{tmp_path / 'kanban.sqlite3'}",
            "WTF_CSRF_ENABLED": True,
        },
    )
    app = create_app(config)
    server = make_server("127.0.0.1", 0, app, threaded=True)
    with app.app_context():
        db.create_all()
        seed_sample_cards(ensure_board())
        # By default, the server takes up to half a second to notice `shutdown`.
        poll = {"poll_interval": 0.01}
        Thread(target=server.serve_forever, kwargs=poll, daemon=True).start()
        yield f"http://127.0.0.1:{server.port}"
        server.shutdown()
        db.session.remove()
        db.engine.dispose()


@pytest.fixture
def options() -> dict[str, str]:
    """Browser settings, which a test replaces through `parametrize`."""

    return {}


@pytest.fixture
def page(browser, board_url, options):
    """Opens the board, and fails the test if the page has an error."""

    problems = []

    def check_log(log) -> None:
        if "Content Security Policy" in log.text:
            problems.append(log.text)

    settings = {
        "base_url": board_url,
        "locale": "en-US",
        "viewport": {"width": 1280, "height": 1200},
        **options,
    }
    with browser.new_context(**settings) as context:
        context.set_default_timeout(5000)
        page = context.new_page()
        page.on("pageerror", lambda error: problems.append(error.message))
        page.on("console", check_log)
        page.goto("/")
        yield page
    assert not problems


def open_card(page: Page, card: str) -> Locator:
    page.locator(f"{card} > details > summary").click()
    return page.locator(card)


def edit_card(page: Page, card: str) -> Locator:
    opened = open_card(page, card)
    opened.get_by_text("Edit", exact=True).click()
    return opened


def drag_first_card(page: Page, target: str, until: str) -> None:
    """Drags the card onto a target, and drops it once the page shows it in place."""

    # SortableJS ignores a card until the animation of its previous drag ends.
    page.wait_for_function(f"() => !document.querySelector('{FIRST}').animated")
    page.locator(f"{FIRST} .drag-handle").hover()
    box = page.locator(target).bounding_box()
    page.mouse.down()
    page.mouse.move(box["x"] + box["width"] / 2, box["y"] + 20, steps=5)
    expect(page.locator(until)).to_be_visible()
    page.mouse.up()


@pytest.mark.parametrize(
    ("options", "message"),
    [({}, "Card moved."), ({"locale": "pt-BR"}, "Cartão movido.")],
)
def test_drag_moves_a_card_to_another_column(page, message) -> None:
    drag_first_card(page, SECOND, until=f"{FIRST} + {SECOND}")

    expect(page.get_by_role("status")).to_have_text(message)
    expect(page.locator('[data-card-count="1"]')).to_have_text("0")
    expect(page.locator('[data-card-count="2"]')).to_have_text("2")
    expect(page.locator(f"{FIRST} select[name=target_column_id]")).to_have_value("2")
    page.reload()
    expect(page.locator(f"{FIRST} + {SECOND}")).to_be_visible()


def test_drag_reorders_a_column(page) -> None:
    card = db.session.get(Card, 1)
    card.column_id, card.position = 2, 1
    db.session.commit()
    page.reload()

    drag_first_card(page, SECOND, until=f"{SECOND} + {FIRST}")

    expect(page.get_by_role("status")).to_have_text("Card moved.")
    page.reload()
    expect(page.locator(f"{SECOND} + {FIRST}")).to_be_visible()


def test_refused_drag_puts_the_card_back(page) -> None:
    status = page.get_by_role("status")
    page.route("**/move", lambda route: route.abort())
    drag_first_card(page, SECOND, until=f"{FIRST} + {SECOND}")
    expect(status).to_have_text(
        "Could not move the card. The previous position was restored."
    )
    expect(page.locator(f'[data-column-id="1"] > {FIRST}')).to_be_visible()

    page.unroute("**/move")
    db.session.get(Card, 2).archived_at = current_time()
    db.session.commit()
    drag_first_card(page, SECOND, until=f"{FIRST} + {SECOND}")
    expect(status).to_have_text(
        "The board changed. Refresh and try again. The previous position was restored."
    )
    expect(page.locator(f'[data-column-id="1"] > {FIRST}')).to_be_visible()
    expect(page.locator('[data-card-count="2"]')).to_have_text("1")


def test_overdue_alert_follows_the_column(page) -> None:
    db.session.get(Card, 1).due_at = datetime(2020, 1, 31, 9, 30)
    db.session.commit()
    page.reload()
    due_date = page.locator(f"{FIRST} .badge-due")
    expect(due_date).to_contain_class("badge-overdue")

    drag_first_card(page, THIRD, until=f"{FIRST} + {THIRD}")
    expect(due_date).not_to_contain_class("badge-overdue")

    todo = '[data-column-id="1"]'
    drag_first_card(page, todo, until=f"{todo} > {FIRST}")
    expect(due_date).to_contain_class("badge-overdue")


@contextmanager
def slow_answer(page: Page, url: str):
    """Holds the requests to an address until the block ends."""

    page.route(url, lambda route: None)
    yield
    page.unroute(url)


@pytest.fixture
def questions(page) -> list[str]:
    """Lists the questions asked. Agrees to archive, but not to lose typed text."""

    asked = []

    def answer(dialog) -> None:
        asked.append(dialog.type)
        if dialog.type == "confirm":
            dialog.accept()
        else:
            dialog.dismiss()

    page.on("dialog", answer)
    return asked


def test_card_moves_with_the_keyboard(page) -> None:
    up = page.get_by_role("button", name="Move Define goals up")
    open_card(page, FIRST)
    page.get_by_label("Destination column for Define goals").focus()
    page.keyboard.type("In Progress")
    page.keyboard.press("Tab")
    with slow_answer(page, "**/move"):
        page.keyboard.press("Enter")
        expect(page.locator(f"{SECOND} + {FIRST}")).to_be_visible()
        for _ in range(3):
            page.keyboard.press("Shift+Tab")
    expect(page.get_by_text("Card moved.")).to_be_visible()
    expect(up).to_be_focused()

    page.keyboard.press("Enter")
    expect(page.locator(f"{FIRST} + {SECOND}")).to_be_visible()
    expect(up).to_be_focused()


def test_quick_presses_are_saved_in_order(page) -> None:
    db.session.execute(update(Card).values(column_id=1, position=Card.id))
    db.session.commit()
    page.reload()

    open_card(page, FIRST)
    down = page.get_by_role("button", name="Move Define goals down")
    down.focus()
    with slow_answer(page, "**/move"):
        page.keyboard.press("Enter")
        page.keyboard.press("Enter")
        expect(page.locator(f"{SECOND} + {FIRST} + {THIRD}")).to_be_visible()
    expect(page.locator(f"{THIRD} + {FIRST}")).to_be_visible()
    expect(page.get_by_role("status")).to_have_text("Card moved.")
    expect(down).to_be_focused()

    page.keyboard.press("Enter")
    expect(page.get_by_role("status")).to_have_text(
        "The card is already in this position."
    )
    page.reload()
    expect(page.locator(f"{SECOND} + {THIRD} + {FIRST}")).to_be_visible()


def test_card_moves_on_a_filtered_board(page) -> None:
    page.goto("/boards/1?q=define")
    open_card(page, FIRST)
    page.get_by_label("Destination column for Define goals").select_option("2")
    page.get_by_role("button", name="Move", exact=True).click()

    expect(page.locator(f"{SECOND} + {FIRST}")).to_be_visible()


def test_card_is_edited_in_place(page) -> None:
    card = edit_card(page, FIRST)
    card.get_by_label("Title").fill("Write the report")
    card.get_by_label("Description").fill("Use **bold** text")
    card.get_by_label("Priority").select_option("High")
    card.get_by_label("Assignee").fill("Ana")
    card.get_by_label("Due date").fill("2030-01-31T09:30")
    card.get_by_role("button", name="Save").click()

    expect(page.get_by_text("Card updated.")).to_be_visible()
    expect(card.locator("details > summary").first).to_be_focused()
    expect(card.get_by_role("heading")).to_have_text("Write the report")
    expect(card.locator("strong")).to_have_text("bold")
    expect(card.get_by_label("Title")).to_be_hidden()
    card.get_by_text("Edit", exact=True).click()
    expect(card.get_by_label("Title")).to_have_value("Write the report")
    expect(card.get_by_label("Priority")).to_have_value("high")
    expect(card.get_by_label("Assignee")).to_have_value("Ana")
    expect(card.get_by_label("Due date")).to_have_value("2030-01-31T09:30")


def test_card_is_read_before_it_is_edited(page) -> None:
    text = "Use **bold** text\n\n" + "- Item\n" * 9
    db.session.get(Card, 1).description_markdown = text
    db.session.commit()
    page.reload()
    card = page.locator(FIRST)
    excerpt = card.locator(".card-excerpt")
    title = card.get_by_label("Title")
    expect(page.get_by_role("group", name="Cards in To Do")).to_be_visible()
    assert card.locator(".drag-handle").evaluate("handle => handle.tabIndex") == -1
    expect(excerpt).to_contain_text("Use bold text")
    expect(card.locator("strong")).to_be_hidden()

    card.locator("summary").first.focus()
    page.keyboard.press("Enter")
    expect(card.locator("strong")).to_be_visible()
    expect(excerpt).to_be_hidden()
    expect(title).to_be_hidden()

    card.get_by_text("Edit", exact=True).focus()
    page.keyboard.press("Enter")
    expect(title).to_be_focused()
    expect(card.locator("strong")).to_be_hidden()


def test_cancel_restores_the_saved_values(page, questions) -> None:
    card = edit_card(page, FIRST)
    card.get_by_label("Title").fill("Not saved yet")
    card.get_by_label("Priority").select_option("High")
    card.get_by_role("button", name="Cancel").click()
    expect(card.get_by_text("Edit", exact=True)).to_be_focused()
    expect(card.get_by_label("Title")).to_be_hidden()

    page.get_by_role("button", name="PT").click()
    expect(page.locator("html")).to_have_attribute("lang", "pt")
    assert not questions


def test_card_without_description_opens_on_its_form(page) -> None:
    db.session.get(Card, 1).description_markdown = ""
    db.session.commit()
    page.reload()
    card = open_card(page, FIRST)
    card.get_by_label("Title").fill("Saved")
    card.get_by_role("button", name="Save").click()

    expect(page.get_by_text("Card updated.")).to_be_visible()
    expect(card.get_by_label("Title")).to_be_hidden()
    expect(card.get_by_text("Edit", exact=True)).to_be_visible()


def test_form_waits_while_it_is_being_saved(page) -> None:
    card = edit_card(page, FIRST)
    title = card.get_by_label("Title")
    title.fill("Sent")
    with slow_answer(page, "**/update"):
        title.press("Enter")
        expect(title).not_to_be_focused()
        page.keyboard.type(" and lost")
        expect(title).to_have_value("Sent")
        with pytest.raises(TimeoutError):
            card.locator("summary").first.click(timeout=300)
    expect(card.get_by_role("heading")).to_have_text("Sent")


def test_question_opens_the_card_that_holds_the_text(page, questions) -> None:
    title = edit_card(page, FIRST).get_by_label("Title")
    title.fill("Not saved yet")
    open_card(page, FIRST)
    expect(title).to_be_hidden()
    with page.expect_event("dialog"):
        page.get_by_role("button", name="PT").click()
    expect(title).to_be_visible()


def test_changing_a_card_keeps_the_text_typed_in_others(page) -> None:
    card = edit_card(page, FIRST)
    other = edit_card(page, THIRD)
    title = other.get_by_label("Title")
    card.get_by_label("Title").fill("Saved")
    with slow_answer(page, "**/update"):
        card.get_by_role("button", name="Save").click()
        title.fill("Not saved yet")
    expect(page.get_by_text("Card updated.")).to_be_visible()
    expect(title).to_be_focused()

    drag_first_card(page, SECOND, until=f"{FIRST} + {SECOND}")
    expect(page.get_by_text("Card moved.")).to_be_visible()
    other.get_by_label("Destination column").select_option("2")
    other.get_by_role("button", name="Move", exact=True).click()
    expect(page.locator(f"{SECOND} + {THIRD}")).to_be_visible()
    expect(title).to_have_value("Not saved yet")


def test_saving_a_card_archived_elsewhere_removes_it(page) -> None:
    db.session.get(Card, 1).archived_at = current_time()
    db.session.commit()
    edit_card(page, FIRST).get_by_role("button", name="Save").click()

    expect(page.get_by_text("Card updated.")).to_be_visible()
    expect(page.locator('[data-column-id="1"]')).to_be_empty()
    expect(page.locator('[data-card-count="1"]')).to_have_text("0")


def test_refused_save_keeps_the_typed_text(page, questions) -> None:
    card = edit_card(page, FIRST)
    title = card.get_by_label("Title")
    save = card.get_by_role("button", name="Save")
    title.fill("Mine")

    page.route("**/update", lambda route: route.abort())
    save.click()
    expect(card.get_by_role("alert")).to_have_text(
        "The change could not be saved. Try again."
    )
    expect(save).to_be_focused()
    page.unroute("**/update")
    db.session.get(Card, 1).title = "Other tab"
    db.session.commit()
    save.click()
    expect(card.get_by_role("alert")).to_contain_text("this card has changed")
    expect(title).to_have_value("Mine")
    with page.expect_event("dialog"):
        page.get_by_role("button", name="PT").click()
    assert questions == ["beforeunload"]


@pytest.mark.parametrize("options", [{"viewport": {"width": 1280, "height": 400}}])
def test_message_stays_in_view_for_a_while(page) -> None:
    status = page.get_by_role("status")
    page.clock.install()
    edit_card(page, FIRST).get_by_role("button", name="Save").click()

    expect(status).to_have_text("Card updated.")
    expect(status).to_be_in_viewport()
    page.clock.fast_forward(10_000)
    expect(status).to_be_empty()


def test_unsaved_text_asks_before_leaving(page, questions) -> None:
    language = page.get_by_role("button", name="PT")
    card = edit_card(page, FIRST)
    fields = [
        card.get_by_label("Title"),
        card.get_by_label("Description"),
        page.get_by_label("New card title").first,
        page.get_by_label("Rename column").first,
    ]
    for field in fields:
        saved = field.input_value()
        field.fill("Not saved yet")
        with page.expect_event("dialog"):
            language.click()
        expect(field).to_have_value("Not saved yet")
        field.fill(saved)
    card.get_by_label("Priority").select_option("High")
    with page.expect_event("dialog"):
        language.click()
    expect(card.get_by_label("Priority")).to_have_value("high")
    assert questions == ["beforeunload"] * 5

    card.get_by_label("Description").fill("Two\nlines")
    card.get_by_role("button", name="Save").click()
    expect(page.get_by_text("Card updated.")).to_be_visible()
    card.get_by_label("Destination column").select_option("2")
    language.click()
    expect(page.locator("html")).to_have_attribute("lang", "pt")
    assert len(questions) == 5


def test_sending_a_form_asks_only_about_the_others(page, questions) -> None:
    card = edit_card(page, FIRST)
    title = card.get_by_label("Title")
    new_title = page.get_by_label("New card title").first
    title.fill("Not saved yet")
    with page.expect_event("dialog", lambda dialog: dialog.type == "beforeunload"):
        card.get_by_role("button", name="Archive").click()
    expect(title).to_have_value("Not saved yet")
    new_title.fill("Buy cables")
    with page.expect_event("dialog"):
        new_title.press("Enter")
    title.fill("Define goals")
    with page.expect_event("dialog"):
        page.get_by_role("link", name="Tasks Kanban").click()
    assert questions == ["confirm"] + ["beforeunload"] * 3

    new_title.press("Enter")
    expect(page.get_by_text("Card created.")).to_be_visible()
    assert len(questions) == 4


def test_half_typed_date_asks_before_leaving(page, questions) -> None:
    due_date = edit_card(page, FIRST).get_by_label("Due date")
    due_date.press_sequentially("0131")
    with page.expect_event("dialog"):
        page.get_by_role("button", name="PT").click()
    expect(page.locator("html")).to_have_attribute("lang", "en")


def test_saved_date_keeps_a_short_year(page, questions) -> None:
    card = edit_card(page, FIRST)
    card.get_by_label("Due date").fill("0026-01-31T09:30")
    card.get_by_role("button", name="Save").click()
    expect(page.get_by_text("Card updated.")).to_be_visible()

    expect(card.get_by_label("Due date")).to_have_value("0026-01-31T09:30")
    page.get_by_role("button", name="PT").click()
    expect(page.locator("html")).to_have_attribute("lang", "pt")
    assert not questions


def test_typed_text_does_not_come_back_to_a_newer_card(page) -> None:
    title = edit_card(page, FIRST).get_by_label("Title")
    title.fill("Old text")
    page.goto("/boards/1?q=none")
    db.session.get(Card, 1).title = "Other tab"
    db.session.commit()
    page.go_back()

    expect(title).to_have_value("Other tab")


def test_archiving_asks_first(page) -> None:
    card = edit_card(page, FIRST)
    card.get_by_role("button", name="Save").click()
    expect(page.get_by_text("Card updated.")).to_be_visible()

    archive = card.get_by_role("button", name="Archive")
    page.once("dialog", lambda dialog: dialog.dismiss())
    archive.click()
    page.once("dialog", lambda dialog: dialog.accept())
    archive.click()

    expect(page.get_by_text("Card archived.")).to_be_visible()


@pytest.mark.parametrize("options", [{"color_scheme": "dark"}])
def test_theme_changes_without_losing_typed_text(page) -> None:
    root = page.locator("html")
    title = edit_card(page, FIRST).get_by_label("Title")
    expect(root).to_have_attribute("data-theme", "dark")

    title.fill("Not saved yet")
    with page.expect_response("**/preferences"):
        page.get_by_role("button", name="Dark theme", pressed=True).click()
    expect(root).to_have_attribute("data-theme", "light")
    expect(title).to_have_value("Not saved yet")

    page.reload()
    expect(root).to_have_attribute("data-theme", "light")


def test_page_never_scrolls_sideways(page) -> None:
    edit_card(page, FIRST)
    open_card(page, SECOND)
    for width in (360, 640, 1280):
        page.set_viewport_size({"width": width, "height": 1200})
        assert page.evaluate("document.documentElement.scrollWidth") <= width


def critical_violations(page: Page) -> list[tuple[str, str]]:
    """Lists the rule and the element of each critical accessibility violation."""

    return [
        (violation["help"], node["html"])
        for violation in Axe().run(page).response["violations"]
        if violation["impact"] == "critical"
        for node in violation["nodes"]
    ]


def test_board_has_no_critical_accessibility_violations(page) -> None:
    assert not critical_violations(page)
    edit_card(page, FIRST)
    open_card(page, SECOND)
    assert not critical_violations(page)

    db.session.get(Card, 2).archived_at = current_time()
    db.session.commit()
    page.reload()
    page.get_by_text("Archived cards (1)").click()
    expect(page.get_by_role("button", name="Restore")).to_be_visible()
    assert not critical_violations(page)
