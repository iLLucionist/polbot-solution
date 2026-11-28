"""The choice of the hits that go to the model (design §5.2 step 6)."""

from collections import Counter

from polbot.retrieval.retriever import Hit


def select_hits(hits: tuple[Hit, ...], top_k: int, max_chunks_per_source: int) -> tuple[Hit, ...]:
    """Return the first `top_k` hits, with at most `max_chunks_per_source` per document.

    The hits keep the order Search gave them, best first; a hit of a document that already
    has its maximum is skipped, so one document cannot take every place.
    """
    chosen: list[Hit] = []
    per_source: Counter[str] = Counter()
    for hit in hits:
        if len(chosen) == top_k:
            break
        if per_source[hit.chunk.source_id] < max_chunks_per_source:
            chosen.append(hit)
            per_source[hit.chunk.source_id] += 1
    return tuple(chosen)
