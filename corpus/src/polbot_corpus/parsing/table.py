"""Turn the cells of a table into text per row, each value with its column header (§13.2)."""

from collections.abc import Sequence

from polbot_corpus.normalize import normalize_text

# A row as grid columns: a cell's text, or None where a merged cell repeats or nothing was found.
Row = Sequence[str | None]


def column_headers(row: Row) -> list[str]:
    """Return the headers of the columns; a merged header cell names every column it spans."""
    headers: list[str] = []
    for cell in row:
        headers.append(normalize_text(cell) if cell is not None else (headers or [""])[-1])
    return headers


def row_line(headers: Sequence[str], row: Row) -> str:
    """Return one row as `header: value` pairs joined by a dot; empty cells are left out."""
    values = ((header, normalize_text(cell or "")) for header, cell in zip(headers, row))
    return " · ".join(
        f"{header}: {value}" if header else value for header, value in values if value
    )


def table_lines(rows: Sequence[Row], headers: Sequence[str] | None = None) -> tuple[str, ...]:
    """Return one line per row of a table.

    Args:
        rows: The rows of the table, the header row first unless `headers` is given.
        headers: Column headers carried over from an earlier part of the same table.

    Returns:
        The lines of the body rows, empty ones left out. A table of one row, such as a
        framed note, has no headers: its line holds the values only.
    """
    if headers is None and len(rows) == 1:
        headers = [""] * len(rows[0])
    elif headers is None:
        headers, rows = column_headers(rows[0]), rows[1:]
    lines = (row_line(headers, row) for row in rows)
    return tuple(line for line in lines if line)
