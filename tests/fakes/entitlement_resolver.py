"""Fake of the `EntitlementResolver` port: gives every principal the same access."""

from polbot.auth.access import Access
from polbot.auth.principal import Principal


class FakeEntitlementResolver:
    """Returns the access it was given and records whom it was asked about."""

    def __init__(self, access: Access) -> None:
        """Keep the access to return."""
        self.access = access
        self.principals: list[Principal] = []

    async def resolve(self, principal: Principal) -> Access:
        """Record the principal and return the fixed access."""
        self.principals.append(principal)
        return self.access
