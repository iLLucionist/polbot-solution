"""Reciprocal rank fusion: hit lists of different queries become one (design §5.8, "Samenvoegen").

Pure. Scores of different queries cannot be compared; places can, and each list was
ranked against the question by Search.
"""

from collections.abc import Sequence

from polbot.retrieval.retriever import Hit

# The usual constant of reciprocal rank fusion. Not a setting: design §5.8 fixes it.
RANK_CONSTANT = 60


def fuse_by_rank(lists: Sequence[Sequence[Hit]]) -> tuple[Hit, ...]:
    """Return one list in which each chunk scores the sum of `1 / (60 + place)` over the lists.

    Places count from 1. The highest sum comes first; on a tie the chunk that came first
    goes first: the earlier list, then the better place in it. A fused hit keeps the chunk
    of its first list and carries the fused score, which the audit event then holds.
    """
    # Add up the score of every chunk, in the order the chunks first come.
    scores: dict[str, float] = {}
    first_hits: dict[str, Hit] = {}
    for hits in lists:
        for place, hit in enumerate(hits, start=1):
            scores[hit.chunk.id] = scores.get(hit.chunk.id, 0.0) + 1 / (RANK_CONSTANT + place)
            first_hits.setdefault(hit.chunk.id, hit)

    # Sort on the sum; the sort is stable, so a tie keeps the order of first coming.
    ranked = sorted(scores, key=lambda chunk_id: scores[chunk_id], reverse=True)
    return tuple(
        Hit(chunk=first_hits[chunk_id].chunk, score=scores[chunk_id]) for chunk_id in ranked
    )
