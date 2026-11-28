"""Ports that decide access to PolBot: the entitlement resolver and the authorization service.

Design §5.2 step 3 and §7.3. M0 has a static resolver (C04 unit B); M5a adds one on Graph.
"""

from dataclasses import dataclass
from typing import Literal, Protocol

from polbot.auth.principal import Principal

# Why a principal gets no access; each is an outcome reason of `unauthorized` (design §5.3).
DenialReason = Literal["other_tenant", "not_on_allowlist"]


@dataclass(frozen=True)
class AccessGranted:
    """The principal may ask; the entitlements go into the security filter of every query."""

    entitlements: tuple[str, ...]


@dataclass(frozen=True)
class AccessDenied:
    """The principal may not ask, and why."""

    reason: DenialReason


Access = AccessGranted | AccessDenied


class EntitlementResolver(Protocol):
    """Determines the entitlements of a principal; the only source of entitlements (design §3)."""

    async def resolve(self, principal: Principal) -> Access:
        """Return the entitlements of the principal, or why it has none."""
        ...


class AuthorizationService(Protocol):
    """Decides whether a principal may use PolBot, by asking the entitlement resolver."""

    async def authorize(self, principal: Principal) -> Access:
        """Return the access of the principal; `AccessDenied` becomes outcome `unauthorized`."""
        ...
