"""Fake of the async Blob container for audit lines: keeps append blobs in memory."""

from typing import Any

from azure.core import MatchConditions
from azure.core.exceptions import ResourceExistsError, ResourceNotFoundError


class FakeAppendBlob:
    """One blob of the fake container; records every call with its keyword arguments."""

    def __init__(self, container: "FakeAppendBlobContainer", name: str) -> None:
        """Keep the container and the name of the blob."""
        self.container = container
        self.name = name

    async def append_block(self, data: bytes, **kwargs: Any) -> object:
        """Add `data` to the blob, or fail like Azure when the blob does not exist."""
        self.container.calls.append(("append_block", self.name, kwargs))
        if self.name not in self.container.blobs:
            raise ResourceNotFoundError("fake blob not found")
        self.container.blobs[self.name] += data
        return {}

    async def create_append_blob(self, **kwargs: Any) -> object:
        """Create an empty blob; with `IfMissing`, fail like Azure when it already exists.

        With `created_meanwhile` another turn creates the blob with its own line first.
        """
        self.container.calls.append(("create_append_blob", self.name, kwargs))
        if self.container.created_meanwhile:
            self.container.blobs[self.name] = b"line of another turn\n"
        exists = self.name in self.container.blobs
        if exists and kwargs.get("match_condition") == MatchConditions.IfMissing:
            raise ResourceExistsError("fake blob already exists")
        self.container.blobs[self.name] = b""
        return {}


class FakeAppendBlobContainer:
    """Holds blobs by path, and every call made on them as (operation, path, keywords)."""

    def __init__(self, created_meanwhile: bool = False) -> None:
        """Start empty; keep whether another turn creates a blob just before this one."""
        self.created_meanwhile = created_meanwhile
        self.blobs: dict[str, bytes] = {}
        self.calls: list[tuple[str, str, dict[str, Any]]] = []

    def get_blob_client(self, blob: str) -> FakeAppendBlob:
        """Return the fake client of one blob."""
        return FakeAppendBlob(self, blob)
