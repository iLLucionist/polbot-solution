"""Normalize parsed text: whitespace, page headers and footers, empty lines and empty blocks."""

import re
from collections.abc import Sequence

from polbot_corpus.models import Block

_NUMBER = re.compile(r"\d+")


def normalize_text(text: str) -> str:
    """Collapse every run of whitespace, tabs and line breaks included, into one space."""
    return " ".join(text.split())


def normalize_blocks(blocks: Sequence[Block]) -> list[Block]:
    """Normalize the heading and lines of each block and drop what is left empty."""
    normalized: list[Block] = []
    for block in blocks:
        lines = tuple(line for line in map(normalize_text, block.lines) if line)
        section = normalize_text(block.section or "") or None
        if lines:
            normalized.append(Block(section, lines, block.is_table, block.page))
    return normalized


def masked_line(item: object) -> str | None:
    """Return a text line with its numbers masked, so `Pagina 3` matches `Pagina 4`.

    Returns:
        The masked line, or None for an item that is not text.
    """
    return _NUMBER.sub("#", normalize_text(item)) if isinstance(item, str) else None


def edge_lines(items: Sequence[object]) -> set[str]:
    """Return the masked text lines among the first two and the last two items of a page."""
    masked = (masked_line(item) for item in [*items[:2], *items[-2:]])
    return {line for line in masked if line}


def strip_page_edges[T](pages: Sequence[Sequence[str | T]]) -> list[list[str | T]]:
    """Drop the headers and footers of the pages: text lines that recur at their top or bottom.

    A line recurs when it is also at an edge of the page before or after. So a running
    header that names the chapter goes too, on every chapter of two pages or more.
    Items that are not text, such as tables, are never dropped.
    """
    edges = [edge_lines(items) for items in pages]
    stripped: list[list[str | T]] = []
    for index, items in enumerate(pages):
        # The edge lines of the neighbouring pages.
        before = edges[index - 1] if index > 0 else set[str]()
        after = edges[index + 1] if index + 1 < len(edges) else set[str]()
        recurring = before | after

        # Strip them from the top and the bottom of this page.
        start, end = 0, len(items)
        while start < end and masked_line(items[start]) in recurring:
            start += 1
        while end > start and masked_line(items[end - 1]) in recurring:
            end -= 1
        stripped.append(list(items[start:end]))
    return stripped
