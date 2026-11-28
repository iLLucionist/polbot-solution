"""Fake of the `EntitlementResolver` port: gives every principal the same entitlements."""

from polbot.auth.principal import Principal


class FakeEntitlementResolver:
    """Returns the entitlements it was given and records whom it was asked about."""

    def __init__(self, entitlements: tuple[str, ...]) -> None:
        """Keep the entitlements to return."""
        self.entitlements = entitlements
        self.principals: list[Principal] = []

    async def resolve(self, principal: Principal) -> tuple[str, ...]:
        """Record the principal and return the fixed entitlements."""
        self.principals.append(principal)
        return self.entitlements
