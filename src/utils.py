"""
Copyleft 2026, Germano Castanho
Licensed under the GNU GPL v3.0
"""

from __future__ import annotations

import bleach
import markdown

# HTML tags allowed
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

# Allowed attributes by tag
_ALLOWED_ATTRS = {
    "*": ["class", "id"],
    "a": ["href", "title"],
    "img": ["src", "alt", "title"],
}

# Allowed protocols for links and images.
_ALLOWED_PROTOCOLS = ["http", "https", "mailto"]


def render_markdown(text: str) -> str:
    """Converts plain Markdown text into safe HTML by rendering the Markdown, sanitizing the output to allow only a restricted set of tags, attributes, and protocols, and linkifying bare URLs to prevent XSS."""

    html = markdown.markdown(text or "", extensions=["nl2br"])
    clean = bleach.clean(
        html,
        tags=_ALLOWED_TAGS,
        attributes=_ALLOWED_ATTRS,
        protocols=_ALLOWED_PROTOCOLS,
        strip=True,
    )
    return bleach.linkify(clean)
