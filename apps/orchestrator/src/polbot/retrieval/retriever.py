"""Retrieval port: the search for chunks that may answer a question (design §5.2 step 6)."""

from dataclasses import dataclass
from typing import Protocol

from polbot_contracts.chunk import Chunk


@dataclass(frozen=True)
class Hit:
    """One chunk the search found, with the score Search gave it."""

    chunk: Chunk
    score: float


class RetrievalError(Exception):
    """The search failed: Search or the embedding model did not answer."""


class Retriever(Protocol):
    """Finds the candidate chunks for a question, filtered on the entitlements."""

    async def search(self, question: str, entitlements: tuple[str, ...]) -> tuple[Hit, ...]:
        """Return the hits for the question, best first; an empty result means zero hits.

        Raises:
            RetrievalError: When the search could not be run.
        """
        ...
