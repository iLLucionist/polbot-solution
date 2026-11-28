"""Fake of the async Blob client for read links: hands out a made-up delegation key or fails."""

import base64
from datetime import datetime

from azure.core.exceptions import HttpResponseError
from azure.storage.blob import UserDelegationKey


def made_up_key(start: datetime, expiry: datetime) -> UserDelegationKey:
    """Return a delegation key with made-up IDs and value; it signs, but Azure would refuse it."""
    key = UserDelegationKey()
    key.signed_oid = "00000000-0000-0000-0000-00000000000d"
    key.signed_tid = "00000000-0000-0000-0000-00000000000b"
    key.signed_start = start.strftime("%Y-%m-%dT%H:%M:%SZ")
    key.signed_expiry = expiry.strftime("%Y-%m-%dT%H:%M:%SZ")
    key.signed_service = "b"
    key.signed_version = "2026-04-06"
    key.value = base64.b64encode(b"made-up-signing-key").decode()
    return key


class FakeDelegationKeyClient:
    """Records every key request as (start, expiry) and returns a made-up key, or fails."""

    def __init__(self, fails: bool = False) -> None:
        """Keep whether to fail."""
        self.fails = fails
        self.key_requests: list[tuple[datetime, datetime]] = []

    @property
    def url(self) -> str:
        """The made-up blob endpoint."""
        return "https://stmadeup.blob.core.windows.net/"

    @property
    def account_name(self) -> str | None:
        """The made-up account name."""
        return "stmadeup"

    async def get_user_delegation_key(
        self, key_start_time: datetime, key_expiry_time: datetime
    ) -> UserDelegationKey:
        """Record the request, then return a key or fail like a refused request."""
        self.key_requests.append((key_start_time, key_expiry_time))
        if self.fails:
            raise HttpResponseError("fake key request refused")
        return made_up_key(key_start_time, key_expiry_time)
