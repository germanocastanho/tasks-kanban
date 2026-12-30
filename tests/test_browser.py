from datetime import datetime
from threading import Thread

import pytest
from axe_playwright_python.sync_playwright import Axe
from playwright.sync_api import Page, expect, sync_playwright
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


def test_card_moves_with_the_keyboard(page) -> None:
    page.get_by_label("Destination column for Define goals").focus()
    page.keyboard.type("In Progress")
    page.keyboard.press("Tab")
    page.keyboard.press("Enter")
    expect(page.locator(f"{SECOND} + {FIRST}")).to_be_visible()

    page.get_by_role("button", name="Move Define goals up").focus()
    page.keyboard.press("Enter")
    expect(page.locator(f"{FIRST} + {SECOND}")).to_be_visible()
    expect(page.get_by_text("Card moved.")).to_be_visible()


def test_card_is_edited_in_place(page) -> None:
    card = page.locator(FIRST)
    card.get_by_label("Card title").fill("Write the report")
    card.get_by_label("Card description").fill("Use **bold** text")
    card.get_by_label("Priority").select_option("High")
    card.get_by_label("Assignee").fill("Ana")
    card.get_by_label("Due date").fill("2030-01-31T09:30")
    card.get_by_role("button", name="Save card").click()

    expect(page.get_by_text("Card updated.")).to_be_visible()
    expect(card.get_by_label("Card title")).to_have_value("Write the report")
    expect(card.get_by_label("Priority")).to_have_value("high")
    expect(card.get_by_label("Assignee")).to_have_value("Ana")
    expect(card.get_by_label("Due date")).to_have_value("2030-01-31T09:30")
    expect(card.locator("strong")).to_have_text("bold")


def test_going_back_after_a_conflict_keeps_the_typed_text(page) -> None:
    title = page.locator(FIRST).get_by_label("Card title")
    title.fill("Mine")
    db.session.get(Card, 1).title = "Other tab"
    db.session.commit()
    page.locator(FIRST).get_by_role("button", name="Save card").click()

    expect(page.get_by_role("alert")).to_contain_text("Go back to copy your text.")
    expect(title).to_have_value("Other tab")
    page.go_back()
    expect(title).to_have_value("Mine")


def test_archiving_asks_first(page) -> None:
    archive = page.locator(FIRST).get_by_role("button", name="Archive")
    page.once("dialog", lambda dialog: dialog.dismiss())
    archive.click()
    page.once("dialog", lambda dialog: dialog.accept())
    archive.click()

    expect(page.get_by_text("Card archived.")).to_be_visible()


@pytest.mark.parametrize("options", [{"color_scheme": "dark"}])
def test_theme_changes_without_losing_typed_text(page) -> None:
    root = page.locator("html")
    title = page.locator(FIRST).get_by_label("Card title")
    expect(root).to_have_attribute("data-theme", "dark")

    title.fill("Not saved yet")
    with page.expect_response("**/preferences"):
        page.get_by_role("button", name="Dark theme", pressed=True).click()
    expect(root).to_have_attribute("data-theme", "light")
    expect(title).to_have_value("Not saved yet")

    page.reload()
    expect(root).to_have_attribute("data-theme", "light")


def test_page_never_scrolls_sideways(page) -> None:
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

    db.session.get(Card, 2).archived_at = current_time()
    db.session.commit()
    page.reload()
    page.get_by_text("Archived cards (1)").click()
    expect(page.get_by_role("button", name="Restore")).to_be_visible()
    assert not critical_violations(page)
