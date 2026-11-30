"""The coverage of key points by the chunks the model gets, the tokens of that context, and misses.

Design §14.

Pure: the chunks of each key point, the hits and the choice come in as arguments.
"""

from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import dataclass
from statistics import fmean
from typing import Literal

from polbot.generation.grounded_prompt import fragments_block
from polbot.retrieval.retriever import Hit

MissReason = Literal["not_in_hits", "top_k", "source_limit"]


@dataclass(frozen=True)
class Miss:
    """Where the best chunk of a missed key point stood among the hits, and what cut it.

    `rank` counts from 1; None when no chunk of the key point is among the hits.
    """

    rank: int | None
    reason: MissReason


def covered(
    key_point_chunks: tuple[frozenset[str], ...], given: Collection[str]
) -> tuple[bool, ...]:
    """Return per key point whether a chunk the model gets holds one of its places."""
    return tuple(any(chunk_id in given for chunk_id in chunk_ids) for chunk_ids in key_point_chunks)


def coverage(found: tuple[bool, ...]) -> float | None:
    """Return the share of the key points that are covered; None for a question without them."""
    if not found:
        return None
    return sum(found) / len(found)


def mean_coverage(per_question: Mapping[str, float | None]) -> float:
    """Return the mean coverage over the questions that have key points (design §14).

    Raises:
        ValueError: When no question has key points.
    """
    values = [value for value in per_question.values() if value is not None]
    if not values:
        raise ValueError("no question with key points")
    return fmean(values)


def where_missed(
    chunk_ids: frozenset[str], hits: Sequence[Hit], selected: Collection[str], top_k: int
) -> Miss:
    """Return where the best chunk of a missed key point stood, and what cut it from the choice.

    `select_hits` walks the hits in order: when `top_k` hits before this one were chosen,
    the list was full; otherwise its document had reached `maxChunksPerSource`.
    """
    for rank, hit in enumerate(hits, start=1):
        if hit.chunk.id in chunk_ids:
            chosen_before = sum(1 for earlier in hits[: rank - 1] if earlier.chunk.id in selected)
            reason: MissReason = "top_k" if chosen_before >= top_k else "source_limit"
            return Miss(rank=rank, reason=reason)
    return Miss(rank=None, reason="not_in_hits")


def context_tokens(hits: tuple[Hit, ...], count: Callable[[str], int]) -> int:
    """Return the tokens of the block of fragments the model gets for these hits.

    The block is built as the grounded prompt builds it, so a variant is compared with the
    baseline that gives the model as many tokens (design §14); `count` is the tokenizer.
    """
    return count(fragments_block(hits))
