"""
Copyleft 2026, Germano Castanho
Licensed under the GNU GPL v3.0
"""

import re
from collections.abc import Sequence
from html import escape

from markdown_it import MarkdownIt
from markdown_it.token import Token

# Web and e-mail links, or addresses inside this site.
_ALLOWED_LINK = re.compile(r"(?:https?|mailto):|[^:/?#]*(?:[/?#]|$)", re.IGNORECASE)


def _render_image(_self: object, tokens: Sequence[Token], idx: int, *_: object) -> str:
    """Shows an image as a link, because loading it would contact another site."""

    src = escape(tokens[idx].attrs["src"])
    label = escape(tokens[idx].content) or src
    in_link = sum(token.nesting for token in tokens[:idx] if token.tag == "a")
    return label if in_link or not src else f'<a href="{src}">{label}</a>'


_markdown = MarkdownIt(
    "commonmark", {"breaks": True, "html": False, "linkify": True}
).enable("linkify")
_markdown.linkify.set({"fuzzy_email": False, "fuzzy_link": False})
_markdown.validateLink = _ALLOWED_LINK.match
_markdown.add_render_rule("image", _render_image)


def render_markdown(text: str) -> str:
    """Converts Markdown into safe HTML, where typed HTML tags show up as text."""

    return _markdown.render(text)
