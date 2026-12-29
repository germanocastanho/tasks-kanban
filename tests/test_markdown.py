from sqlalchemy import select

from src.db import db
from src.models import Board
from src.utils import render_markdown


def test_render_markdown_sanitizes_xss():
    html = render_markdown("Text <script>alert(1)</script> safe")
    assert "<script>" not in html
    assert "</script>" not in html
    assert "Text" in html
    assert "safe" in html


def test_render_markdown_removes_event_handlers():
    html = render_markdown("Text <img src=x onerror=alert(1)>")
    assert "onerror" not in html


def test_render_markdown_allows_safe_links():
    html = render_markdown("[link](https://example.com)")
    assert 'href="https://example.com"' in html


def test_render_markdown_blocks_dangerous_protocols():
    html = render_markdown("[link](javascript:alert(1))")
    assert "javascript:" not in html


def test_card_description_with_markdown_is_escaped_in_html(client, app):
    client.post("/boards", data={"name": "Project"})
    with app.app_context():
        board = db.session.scalar(select(Board))
        board_id = board.id
        column_id = board.columns[0].id

    client.post(
        f"/columns/{column_id}/cards",
        data={
            "title": "Card with XSS",
            "description": "<script>alert(1)</script>",
        },
    )
    response = client.get(f"/boards/{board_id}")
    assert b"<script>" not in response.data
    assert b"&lt;script&gt;" in response.data
    assert b"Card with XSS" in response.data


def test_render_markdown_keeps_single_line_breaks():
    assert "first<br>" in render_markdown("first\nsecond")
