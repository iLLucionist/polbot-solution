"""The authorization service of M0: the access decision, then the resolver (design §7.3)."""

from polbot.auth.access import Access, AccessDenied, AccessGranted, EntitlementResolver
from polbot.auth.access_decision import decide_access
from polbot.auth.principal import Principal


class StaticAuthorizationService:
    """Checks tenant and allowlist from the settings, and asks the resolver only on access."""

    def __init__(
        self,
        tenant_id: str,
        allowed_object_ids: tuple[str, ...],
        resolver: EntitlementResolver,
    ) -> None:
        """Keep the configured tenant, the allowlist and the resolver."""
        self.tenant_id = tenant_id
        self.allowed_object_ids = allowed_object_ids
        self.resolver = resolver

    async def authorize(self, principal: Principal) -> Access:
        """Return the entitlements of the principal, or why it may not use PolBot.

        A refused principal is never passed to the resolver (design §5.2 step 3).
        """
        reason = decide_access(principal, self.tenant_id, self.allowed_object_ids)
        if reason is not None:
            return AccessDenied(reason)
        return AccessGranted(await self.resolver.resolve(principal))
