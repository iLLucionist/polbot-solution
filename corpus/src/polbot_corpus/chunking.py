"""Heading-aware chunking to a target size with overlap; a table is cut only between rows."""

import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from itertools import groupby, pairwise

from polbot_corpus.models import Block

CountTokens = Callable[[str], int]

_SENTENCE_END = re.compile(r"(?<=[.!?])\s+")


@dataclass(frozen=True)
class ChunkText:
    """The text of one chunk, with the heading and page it belongs to."""

    section: str | None
    page: int | None
    content: str


@dataclass(frozen=True)
class Piece:
    """The smallest part the chunker moves: a sentence, a table row or a whole table."""

    text: str
    tokens: int
    block: int
    is_table: bool
    page: int | None


def block_pieces(index: int, block: Block, size: int, count_tokens: CountTokens) -> list[Piece]:
    """Split a block into pieces: a paragraph into sentences, a table into rows if it does not fit.

    A table that fits in `size` tokens stays one piece, so it lands in one chunk.
    """
    if block.is_table:
        whole = "\n".join(block.lines)
        texts = [whole] if count_tokens(whole) <= size else list(block.lines)
    else:
        texts = [sentence for line in block.lines for sentence in _SENTENCE_END.split(line)]
    return [Piece(t, count_tokens(t), index, block.is_table, block.page) for t in texts]


def overlap_tail(pieces: Sequence[Piece], overlap: int) -> list[Piece]:
    """Return the longest run of whole pieces at the end of `pieces` of at most `overlap` tokens."""
    tail: list[Piece] = []
    tokens = 0
    for piece in reversed(pieces):
        tokens += piece.tokens
        if tokens > overlap:
            break
        tail.insert(0, piece)
    return tail


def pack(pieces: Sequence[Piece], size: int, overlap: int) -> list[list[Piece]]:
    """Group pieces in order into runs of at most `size` tokens.

    Each run after the first starts with the end of the run before, at most `overlap`
    tokens of whole pieces. A piece larger than `size` makes a run of its own.
    """
    runs: list[list[Piece]] = []
    current: list[Piece] = []
    for piece in pieces:
        if current and sum(p.tokens for p in current) + piece.tokens > size:
            runs.append(current)
            current = overlap_tail(current, overlap)
            if sum(p.tokens for p in current) + piece.tokens > size:
                current = []
        current.append(piece)
    return [*runs, current] if current else runs


def join_pieces(section: str | None, run: Sequence[Piece]) -> str:
    """Return the content of a chunk: its heading, then the pieces.

    Sentences of one paragraph are joined by a space, everything else by a line break.
    """
    text = run[0].text
    for before, piece in pairwise(run):
        same_paragraph = before.block == piece.block and not piece.is_table
        text += (" " if same_paragraph else "\n") + piece.text
    return f"{section}\n{text}" if section else text


def chunk_blocks(
    blocks: Sequence[Block], size: int, overlap: int, count_tokens: CountTokens
) -> list[ChunkText]:
    """Cut the blocks into chunks of about `size` tokens; no chunk spans two headings.

    Returns:
        The chunks in document order; a chunk's page is the page where it starts.
    """
    chunks: list[ChunkText] = []
    for section, group in groupby(enumerate(blocks), key=lambda pair: pair[1].section):
        pieces = [p for i, block in group for p in block_pieces(i, block, size, count_tokens)]
        for run in pack(pieces, size, overlap):
            chunks.append(ChunkText(section, run[0].page, join_pieces(section, run)))
    return chunks
