"""Parse a DOCX file into blocks: paragraphs and tables in document order (python-docx)."""

import io

from docx import Document
from docx.table import Table
from docx.text.paragraph import Paragraph

from polbot_corpus.models import Block
from polbot_corpus.parsing.table import Row, table_lines


def is_heading(paragraph: Paragraph) -> bool:
    """Return whether the paragraph is a heading with text (style Heading 1, Heading 2, ...)."""
    style = paragraph.style
    return (
        style is not None
        and (style.name or "").startswith("Heading")
        and bool(paragraph.text.strip())
    )


def table_rows(table: Table) -> list[Row]:
    """Return the cell texts per row, with None where a cell merged across columns repeats.

    python-docx gives a merged cell once for every grid column it spans.
    """
    rows: list[Row] = []
    for row in table.rows:
        cells: list[str | None] = []
        repeats = 0
        for cell in row.cells:
            cells.append(None if repeats else cell.text)
            repeats = repeats - 1 if repeats else cell.grid_span - 1
        rows.append(cells)
    return rows


def parse_docx(data: bytes) -> list[Block]:
    """Return the paragraphs and tables of a DOCX file, each under the heading above it."""
    blocks: list[Block] = []
    section: str | None = None

    # iter_inner_content, not .paragraphs: only it gives the tables, in document order.
    for item in Document(io.BytesIO(data)).iter_inner_content():
        if isinstance(item, Table):
            blocks.append(Block(section, table_lines(table_rows(item)), is_table=True))
        elif is_heading(item):
            section = item.text
        else:
            blocks.append(Block(section, (item.text,)))
    return blocks
