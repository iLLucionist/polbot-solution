"""Parse a digital PDF into blocks: text lines and tables per page, top to bottom (pdfplumber)."""

import io
from collections.abc import Sequence
from typing import Any

import pdfplumber
from pdfplumber.page import Page

from polbot_corpus.models import Block
from polbot_corpus.normalize import strip_page_edges
from polbot_corpus.parsing.table import Row, column_headers, table_lines

# What a page holds, top to bottom: a line of text, or a table as its rows.
PageItem = str | list[list[str | None]]
Box = tuple[float, float, float, float]


def _inside(obj: dict[str, Any], box: Box) -> bool:
    """Return whether the middle of a PDF object lies within the box."""
    x0, top, x1, bottom = box
    middle_x = (obj["x0"] + obj["x1"]) / 2
    middle_y = (obj["top"] + obj["bottom"]) / 2
    return x0 <= middle_x < x1 and top <= middle_y < bottom


def page_items(page: Page) -> list[PageItem]:
    """Return the text lines and the tables of one page, ordered by their height on the page.

    Only tables with lines are found; the strategy that finds tables by text alignment
    takes a page of running text for one table (design §13.2).
    """
    tables = page.find_tables()
    boxes = [table.bbox for table in tables]
    outside = page.filter(lambda obj: not any(_inside(obj, box) for box in boxes))

    # Both kinds carry their top, so one sort puts them in reading order.
    lines: list[tuple[float, PageItem]] = [
        (line["top"], line["text"]) for line in outside.extract_text_lines()
    ]
    found: list[tuple[float, PageItem]] = [
        (float(table.bbox[1]), table.extract()) for table in tables
    ]
    return [item for _, item in sorted([*lines, *found], key=lambda pair: pair[0])]


def continues(headers: list[str] | None, table: Sequence[Row]) -> bool:
    """Return whether a table at the top of a page continues the table that ended the page before.

    It does when that page ended with a table of as many columns: pdfplumber sees two tables.
    """
    return headers is not None and len(headers) == len(table[0])


def pdf_blocks(pages: Sequence[Sequence[PageItem]]) -> list[Block]:
    """Turn the items of every page into blocks; a continued table gets the column headers."""
    blocks: list[Block] = []
    open_table: list[str] | None = None
    for number, items in enumerate(pages, start=1):
        # Headers of the last table on this page, as long as no text follows it.
        headers: list[str] | None = None
        for index, item in enumerate(items):
            if isinstance(item, str):
                blocks.append(Block(None, (item,), page=number))
                headers = None
                continue
            inherited = open_table if index == 0 and continues(open_table, item) else None
            headers = inherited or column_headers(item[0])
            blocks.append(Block(None, table_lines(item, inherited), is_table=True, page=number))
        open_table = headers
    return blocks


def parse_pdf(data: bytes) -> list[Block]:
    """Return the text lines and tables of a PDF; without headings, each block carries its page."""
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        # Headers and footers go first: a page number under a table hides that it continues.
        return pdf_blocks(strip_page_edges([page_items(page) for page in pdf.pages]))
