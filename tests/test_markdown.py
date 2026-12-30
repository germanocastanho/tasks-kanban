import pytest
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


def test_render_markdown_shows_typed_html_as_text():
    html = render_markdown('<img src=x onerror=alert(1)> <b id="a" class="b">x</b>')
    assert "<img" not in html
    assert "<b" not in html
    assert "&lt;img src=x onerror=alert(1)&gt;" in html


def test_render_markdown_allows_safe_links():
    html = render_markdown("[link](https://example.com)")
    assert 'href="https://example.com"' in html


@pytest.mark.parametrize(
    "text",
    [
        "[link](javascript:alert(1))",
        "[link](JavaScript&#58;alert(1))",
        "[link](data:text/html,x)",
        "[link](file:///etc/passwd)",
        "[link][1]\n\n[1]: vbscript:x",
        "<javascript:alert(1)>",
        "![image](javascript:alert(1))",
        "ftp://example.com",
    ],
)
def test_render_markdown_blocks_dangerous_protocols(text):
    assert "<a" not in render_markdown(text)


def test_render_markdown_links_full_addresses_only():
    html = render_markdown("See https://example.com/a_b_c. Edit DESIGN.md, ana@x.com")
    link = '<a href="https://example.com/a_b_c">https://example.com/a_b_c</a>.'
    assert link in html
    assert html.count("<a") == 1


def test_render_markdown_shows_images_as_links():
    link = '<a href="https://example.com/a.png?x=1&amp;y=2">'
    url = "https://example.com/a.png?x=1&y=2"
    assert f"{link}Chart</a>" in render_markdown(f"![Chart]({url})")
    assert f"{link}https://example.com" in render_markdown(f"![]({url})")
    assert '<a href="/docs">Badge</a>' in render_markdown(f"[![Badge]({url})](/docs)")


def test_render_markdown_supports_fenced_code():
    html = render_markdown("```python\nif a < b:\n    pass\n```")
    assert '<pre><code class="language-python">if a &lt; b:\n    pass' in html


def test_render_markdown_supports_lists_after_a_paragraph():
    html = render_markdown("Steps:\n- one\n- two")
    assert "<p>Steps:</p>\n<ul>\n<li>one</li>" in html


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
    assert "first<br />" in render_markdown("first\nsecond")
