"""Fake of the `SourceLinkProvider` port: makes a predictable link or fails."""

from polbot.retrieval.source_link import SourceLinkError
from polbot_contracts.chunk import Chunk


class FakeSourceLinkProvider:
    """Returns `source_url`, else a made-up read link with a marker; records every chunk."""

    # A marker a test can look for in logs and audit events.
    READ_LINK_MARKER = "sig=fake-read-link"

    def __init__(self, fails: bool = False) -> None:
        """Keep whether to fail."""
        self.fails = fails
        self.chunks: list[Chunk] = []

    async def link(self, chunk: Chunk) -> str:
        """Record the chunk and return its link, or fail."""
        self.chunks.append(chunk)
        if self.fails:
            raise SourceLinkError("fake link failed")
        if chunk.source_url is not None:
            return chunk.source_url
        return f"https://links.example/{chunk.corpus_commit}/{chunk.source_file}?{self.READ_LINK_MARKER}"
