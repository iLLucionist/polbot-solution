"""Fake of the async Search client: records every query, returns fixed results or fails."""

from collections.abc import AsyncIterator, Sequence
from typing import Any

from azure.core.exceptions import HttpResponseError
from azure.search.documents.models import VectorFilterMode, VectorizedQuery


class FakeSearchQueryClient:
    """Returns the results it was given, or raises `HttpResponseError` while they are read.

    Every query is kept in `queries` as its keyword arguments, with `search_text` among them.
    """

    def __init__(self, results: Sequence[dict[str, Any]] = (), fails: bool = False) -> None:
        """Keep the results to return, or whether to fail."""
        self.results = results
        self.fails = fails
        self.queries: list[dict[str, Any]] = []

    async def search(
        self,
        search_text: str | None = None,
        *,
        filter: str | None = None,
        top: int | None = None,
        select: list[str] | None = None,
        vector_queries: Sequence[VectorizedQuery] | None = None,
        vector_filter_mode: VectorFilterMode | None = None,
    ) -> AsyncIterator[dict[str, Any]]:
        """Record the query, then return the results; a failure comes when they are read."""
        self.queries.append(
            {
                "search_text": search_text,
                "filter": filter,
                "top": top,
                "select": select,
                "vector_queries": vector_queries,
                "vector_filter_mode": vector_filter_mode,
            }
        )
        return self._read()

    async def _read(self) -> AsyncIterator[dict[str, Any]]:
        """Yield the results one by one, or fail like Search does on a refused request."""
        if self.fails:
            raise HttpResponseError("fake search failed")
        for result in self.results:
            yield result
