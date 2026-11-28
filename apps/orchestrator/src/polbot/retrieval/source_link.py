"""Source link port: the address a user opens for a cited document (design §13.7)."""

from typing import Protocol

from polbot_contracts.chunk import Chunk


class SourceLinkError(Exception):
    """No link could be made for a document."""


class SourceLinkProvider(Protocol):
    """Gives the link to the document of a chunk, so a channel only receives an address."""

    async def link(self, chunk: Chunk) -> str:
        """Return the link to the chunk's document: its source_url, else a short-lived read link.

        A read link is a bearer link: it never goes into a log or the audit event.

        Raises:
            SourceLinkError: When no read link could be made.
        """
        ...
