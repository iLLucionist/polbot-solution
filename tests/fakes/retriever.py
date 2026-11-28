"""Fake of the `Retriever` port: returns fixed hits or fails."""

from polbot.retrieval.retriever import Hit, RetrievalError


class FakeRetriever:
    """Returns the hits it was given, or raises `RetrievalError`, and records every search."""

    def __init__(self, hits: tuple[Hit, ...] = (), fails: bool = False) -> None:
        """Keep the hits to return, or whether to fail."""
        self.hits = hits
        self.fails = fails
        self.searches: list[tuple[str, tuple[str, ...]]] = []

    async def search(self, question: str, entitlements: tuple[str, ...]) -> tuple[Hit, ...]:
        """Record the question and entitlements, then return the hits or fail."""
        self.searches.append((question, entitlements))
        if self.fails:
            raise RetrievalError("fake search failed")
        return self.hits
