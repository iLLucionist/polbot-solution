"""Ports that decide access to PolBot: the entitlement resolver and the authorization service.

Design §5.2 step 3 and §7.3: the authorization service decides whether a principal may use
PolBot; the resolver only translates an identity into entitlements. M5a adds a resolver on Graph.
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
    """Determines the entitlements of a principal; the only source of entitlements (design §3).

    It knows no tenant and no allowlist and refuses nobody: that is the authorization
    service's task (design §7.3).
    """

    async def resolve(self, principal: Principal) -> tuple[str, ...]:
        """Return what the principal may read, as entitlement names."""
        ...


class AuthorizationService(Protocol):
    """Decides whether a principal may use PolBot, and with which entitlements."""

    async def authorize(self, principal: Principal) -> Access:
        """Return the access of the principal; `AccessDenied` becomes outcome `unauthorized`."""
        ...
