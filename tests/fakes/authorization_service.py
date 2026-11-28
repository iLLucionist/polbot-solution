"""Fake of the `AuthorizationService` port: gives every principal the same access."""

from polbot.auth.access import Access
from polbot.auth.principal import Principal


class FakeAuthorizationService:
    """Returns the access it was given and records whom it was asked about."""

    def __init__(self, access: Access) -> None:
        """Keep the access to return."""
        self.access = access
        self.principals: list[Principal] = []

    async def authorize(self, principal: Principal) -> Access:
        """Record the principal and return the fixed access."""
        self.principals.append(principal)
        return self.access
