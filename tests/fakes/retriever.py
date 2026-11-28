"""Fake of the `Retriever` port: returns fixed hits, fails or hangs."""

import asyncio

from polbot.retrieval.retriever import Hit, RetrievalError


class FakeRetriever:
    """Returns the hits it was given, or raises `RetrievalError`, and records every search.

    With `hangs` set, a search never returns: for a turn that must run into its time limit.
    """

    def __init__(
        self, hits: tuple[Hit, ...] = (), fails: bool = False, hangs: bool = False
    ) -> None:
        """Keep the hits to return, or whether to fail or hang."""
        self.hits = hits
        self.fails = fails
        self.hangs = hangs
        self.searches: list[tuple[str, tuple[str, ...]]] = []

    async def search(self, question: str, entitlements: tuple[str, ...]) -> tuple[Hit, ...]:
        """Record the question and entitlements, then return the hits, fail or hang."""
        self.searches.append((question, entitlements))
        if self.hangs:
            await asyncio.Event().wait()
        if self.fails:
            raise RetrievalError("fake search failed")
        return self.hits
