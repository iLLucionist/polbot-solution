"""The places of the key points in the chunks of a corpus build (design §14).

A place is text, not a chunk ID, so it stays valid when the chunks are cut differently;
these functions find the chunks of any build that hold it. Pure: the chunks come in as
arguments.
"""

import re
from collections.abc import Sequence

from polbot_contracts.chunk import Chunk
from polbot_corpus.graph_view_texts import chunk_text
from polbot_eval.benchmark.questions import BenchmarkQuestion, Place

# The kinds of quotation marks and dashes a model or a document may use for the same quote.
_QUOTES = str.maketrans(
    {"‘": "'", "’": "'", "‚": "'", "“": '"', "”": '"', "„": '"', "–": "-", "—": "-", "‐": "-"}
)
_WHITESPACE = re.compile(r"\s+")

# A shorter quote ("1.", "de werkgever") stands in too many chunks to say where a key point is.
MIN_QUOTE_WORDS = 3


def folded(text: str) -> str:
    """Return the text with single spaces, in lower case, with one kind of quote and of dash.

    The rule of design §13.8 for a quote: whitespace, case and the kind of quotation mark
    do not count.
    """
    return _WHITESPACE.sub(" ", text.translate(_QUOTES)).strip().casefold()


def chunks_holding(place: Place, chunks: Sequence[Chunk]) -> frozenset[str]:
    """Return the IDs of the chunks of the place's document whose text holds the whole quote.

    The heading line of a chunk does not count: a quote is source text. A quote cut in
    two by a chunk border, or shorter than `MIN_QUOTE_WORDS`, is in no chunk; `unplaced`
    reports it.
    """
    quote = folded(place.quote)
    if len(quote.split()) < MIN_QUOTE_WORDS:
        return frozenset()
    return frozenset(
        chunk.id
        for chunk in chunks
        if chunk.source_id == place.source_id and quote in folded(chunk_text(chunk))
    )


def key_point_chunks(
    question: BenchmarkQuestion, chunks: Sequence[Chunk]
) -> tuple[frozenset[str], ...]:
    """Return per key point of the question the chunks that hold one of its places."""
    found: list[frozenset[str]] = []
    for key_point in question.key_points:
        ids: set[str] = set()
        for place in key_point.places:
            ids |= chunks_holding(place, chunks)
        found.append(frozenset(ids))
    return tuple(found)


def unplaced(
    questions: Sequence[BenchmarkQuestion], chunks: Sequence[Chunk]
) -> tuple[tuple[str, int, Place], ...]:
    """Return every place no chunk holds, with its question and key point number from 1.

    An empty result means every quote stands in the corpus build.
    """
    missing: list[tuple[str, int, Place]] = []
    for question in questions:
        for number, key_point in enumerate(question.key_points, start=1):
            for place in key_point.places:
                if not chunks_holding(place, chunks):
                    missing.append((question.id, number, place))
    return tuple(missing)
