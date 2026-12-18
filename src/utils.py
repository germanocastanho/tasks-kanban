"""Safe content rendering utilities."""

from __future__ import annotations

import bleach
import markdown

# HTML tags allowed when rendering card description markdown.
_ALLOWED_TAGS = [
    "a",
    "abbr",
    "b",
    "blockquote",
    "br",
    "code",
    "del",
    "em",
    "h1",
    "h2",
    "h3",
    "h4",
    "h5",
    "h6",
    "hr",
    "i",
    "img",
    "li",
    "ol",
    "p",
    "pre",
    "s",
    "strike",
    "strong",
    "sub",
    "sup",
    "ul",
]

# Allowed attributes by tag (key: tag, value: attribute names).
_ALLOWED_ATTRS = {
    "*": ["class", "id"],
    "a": ["href", "title"],
    "img": ["src", "alt", "title"],
}

# Allowed protocols for links and images.
_ALLOWED_PROTOCOLS = ["http", "https", "mailto"]


def render_markdown(text: str) -> str:
    """Convert Markdown to safe HTML, removing dangerous scripts and styles.

    Use ``bleach`` to sanitize ``markdown`` output and prevent XSS from
    tags such as ``<script>``, ``on*`` attributes, and unsafe ``href``/``src`` schemes.
    """
    html = markdown.markdown(text or "", extensions=[])
    clean = bleach.clean(
        html,
        tags=_ALLOWED_TAGS,
        attributes=_ALLOWED_ATTRS,
        protocols=_ALLOWED_PROTOCOLS,
        strip=True,
    )
    return bleach.linkify(clean)
