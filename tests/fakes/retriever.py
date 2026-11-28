"""Fake of the `Retriever` port: returns fixed hits, fails, hangs or waits."""

import asyncio

from polbot.retrieval.retriever import Hit, RetrievalError


class FakeRetriever:
    """Returns the hits it was given, or raises `RetrievalError`, and records every search.

    With `hangs` set, a search never returns: for a turn that must run into its time limit.
    With `waits_for` set, a search returns only after that event: for a turn that must still
    be running while the test looks.
    """

    def __init__(
        self,
        hits: tuple[Hit, ...] = (),
        fails: bool = False,
        hangs: bool = False,
        waits_for: asyncio.Event | None = None,
    ) -> None:
        """Keep the hits to return, whether to fail or hang, or the event to wait for."""
        self.hits = hits
        self.fails = fails
        self.hangs = hangs
        self.waits_for = waits_for
        self.searches: list[tuple[str, tuple[str, ...]]] = []

    async def search(self, question: str, entitlements: tuple[str, ...]) -> tuple[Hit, ...]:
        """Record the question and entitlements, then hang, wait, fail or return the hits."""
        self.searches.append((question, entitlements))
        if self.hangs:
            await asyncio.Event().wait()
        if self.waits_for is not None:
            await self.waits_for.wait()
        if self.fails:
            raise RetrievalError("fake search failed")
        return self.hits
