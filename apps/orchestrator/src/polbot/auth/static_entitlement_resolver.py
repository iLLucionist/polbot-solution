"""The entitlement resolver of M0: one fixed entitlement for everyone (design §7.3)."""

from polbot.auth.principal import Principal
from polbot_contracts.chunk import ALL_EMPLOYEES


class StaticEntitlementResolver:
    """Gives every principal `all-employees`; M5a replaces it with a resolver on Graph."""

    async def resolve(self, principal: Principal) -> tuple[str, ...]:
        """Return `all-employees`, whoever the principal is."""
        return (ALL_EMPLOYEES,)
