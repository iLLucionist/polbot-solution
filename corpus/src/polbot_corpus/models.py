"""The intermediate format of the corpus tool: the block every parser gives (design §13.2)."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Block:
    """One paragraph or one table of a document, under the heading that applies to it.

    A paragraph has one line; a table has one line per row. `page` is set for PDF only.
    """

    section: str | None
    lines: tuple[str, ...]
    is_table: bool = False
    page: int | None = None
