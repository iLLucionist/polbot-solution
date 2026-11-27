"""Parse Markdown into blocks: headings, paragraphs and pipe tables."""

import re
from itertools import groupby

from polbot_corpus.models import Block
from polbot_corpus.parsing.table import Row, table_lines

_HEADING = re.compile(r"^#{1,6}\s+(.*)$")
_DELIMITER_CELL = re.compile(r"^:?-+:?$")


def line_kind(line: str) -> str:
    """Return what a Markdown line is: heading, table, blank or text."""
    stripped = line.strip()
    if _HEADING.match(stripped):
        return "heading"
    if stripped.startswith("|"):
        return "table"
    return "text" if stripped else "blank"


def table_cells(line: str) -> Row:
    """Return the cells of one pipe-table line."""
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def is_delimiter(row: Row) -> bool:
    """Return whether a table row is the delimiter row under the header, such as |---|:-:|."""
    return all(_DELIMITER_CELL.match(cell or "") for cell in row)


def parse_markdown(text: str) -> list[Block]:
    """Return the paragraphs and tables of a Markdown text, each under the heading above it.

    A run of text lines is one paragraph; a run of table lines is one table.
    """
    blocks: list[Block] = []
    section: str | None = None
    for kind, run in groupby(text.splitlines(), key=line_kind):
        lines = list(run)
        if kind == "heading":
            section = _HEADING.sub(r"\1", lines[-1].strip())
        elif kind == "table":
            rows = [row for row in map(table_cells, lines) if not is_delimiter(row)]
            blocks.append(Block(section, table_lines(rows), is_table=True))
        elif kind == "text":
            blocks.append(Block(section, (" ".join(lines),)))
    return blocks
