"""Links to cited documents: `source_url`, else a short-lived read link to the blob (§13.7).

A read link is a user delegation SAS on one blob, read only: a bearer link. It never
goes into a log or an error message.
"""

from collections.abc import Awaitable, Callable
from datetime import datetime, timedelta
from typing import Protocol
from urllib.parse import quote

from azure.core.exceptions import AzureError
from azure.storage.blob import BlobSasPermissions, UserDelegationKey, generate_blob_sas

from polbot.retrieval.source_link import SourceLinkError
from polbot_contracts.chunk import Chunk

# The container publish-sources.ps1 fills; foundation.bicep and Corpus.psm1 name it too.
SOURCES_CONTAINER = "sources"


class DelegationKeyClient(Protocol):
    """The part of the async `BlobServiceClient` of the Azure SDK that the provider uses."""

    @property
    def url(self) -> str:
        """The blob endpoint of the storage account."""
        ...

    @property
    def account_name(self) -> str | None:
        """The name of the storage account, read from the endpoint."""
        ...

    def get_user_delegation_key(
        self, key_start_time: datetime, key_expiry_time: datetime
    ) -> Awaitable[UserDelegationKey]:
        """Return a key, signed by Entra, that signs read links until it expires."""
        ...


def blob_name(chunk: Chunk) -> str:
    """Return the path of the chunk's source file in the container: `<corpus_commit>/<file>`."""
    return f"{chunk.corpus_commit}/{chunk.source_file}"


def read_link(container_url: str, blob: str, sas: str, page: int | None) -> str:
    """Return the address of the blob with its signature; a PDF opens at the cited page.

    The path is percent-encoded, so a space or other sign in a file name keeps the link whole.
    """
    link = f"{container_url.rstrip('/')}/{quote(blob)}?{sas}"
    if page is not None and blob.lower().endswith(".pdf"):
        return f"{link}#page={page}"
    return link


class BlobSourceLinkProvider:
    """Gives `source_url` when the sidecar has one, else a read link for `sourceLinkTtlHours`."""

    def __init__(
        self, client: DelegationKeyClient, ttl_hours: int, now: Callable[[], datetime]
    ) -> None:
        """Keep the Blob client, the validity of a read link in hours and the clock.

        `now` returns the current time with a time zone.
        """
        self.client = client
        self.ttl = timedelta(hours=ttl_hours)
        self.now = now

    async def link(self, chunk: Chunk) -> str:
        """Return the link to the chunk's document.

        Raises:
            SourceLinkError: When no read link could be made.
        """
        if chunk.source_url is not None:
            return chunk.source_url

        # One key per link, valid as long as the link itself (design §13.7).
        start = self.now()
        expiry = start + self.ttl
        account = self.client.account_name
        if account is None:
            raise SourceLinkError("the storage endpoint names no account")
        try:
            key = await self.client.get_user_delegation_key(start, expiry)
        except AzureError as error:
            raise SourceLinkError(f"no delegation key: {type(error).__name__}") from error

        # Sign a read-only SAS on this one blob with that key.
        blob = blob_name(chunk)
        sas = generate_blob_sas(
            account_name=account,
            container_name=SOURCES_CONTAINER,
            blob_name=blob,
            user_delegation_key=key,
            permission=BlobSasPermissions(read=True),
            expiry=expiry,
        )
        container_url = f"{self.client.url.rstrip('/')}/{SOURCES_CONTAINER}"
        return read_link(container_url, blob, sas, chunk.page)
