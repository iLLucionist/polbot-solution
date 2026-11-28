"""Sources as Teams shows them: a name and an abstract within Teams' lengths (design §4.1).

Teams refuses a citation whose name is longer than 80 characters or whose abstract is
longer than 160, and shows at most 20 citations on a message.
"""

from polbot.models.chat import Citation

MAX_NAME_CHARS = 80
MAX_ABSTRACT_CHARS = 160
MAX_CITATIONS = 20


def shorten(text: str, limit: int) -> str:
    """Return the text in at most `limit` characters; a text that was cut ends with `…`."""
    if len(text) <= limit:
        return text
    return text[: limit - 1].rstrip() + "…"


def citation_name(title: str, section: str | None, page: int | None) -> str:
    """Return the name of a source: the title of the document, then its section or page.

    A name that is too long loses the end of its title first, so the section or page
    stays: that is what tells two sources of one document apart.
    """
    # The place in the document: the section, or else the page.
    place = section or (f"p. {page}" if page is not None else "")
    if not place:
        return shorten(title, MAX_NAME_CHARS)

    # Give the title the room the place leaves; a place that leaves none is cut itself.
    behind = f" – {place}"
    room = max(MAX_NAME_CHARS - len(behind), 1)
    return shorten(shorten(title, room) + behind, MAX_NAME_CHARS)


def citation_abstract(content: str) -> str:
    """Return the start of the chunk text on one line, as the abstract of a source."""
    return shorten(" ".join(content.split()), MAX_ABSTRACT_CHARS)


def first_citations(citations: tuple[Citation, ...]) -> tuple[Citation, ...]:
    """Return the sources Teams can show on one message: the lowest fragment numbers first."""
    in_order = sorted(citations, key=lambda citation: citation.number)
    return tuple(in_order[:MAX_CITATIONS])
