import asyncio

from tests.fakes.entitlement_resolver import FakeEntitlementResolver

from polbot.auth.access import AccessGranted, AuthorizationService, EntitlementResolver
from polbot.auth.authorization import StaticAuthorizationService
from polbot.auth.principal import Principal
from polbot.auth.static_entitlement_resolver import StaticEntitlementResolver

TENANT_ID = "00000000-0000-0000-0000-00000000000b"
OBJECT_ID = "00000000-0000-0000-0000-00000000000c"
PRINCIPAL = Principal(
    tenant_id=TENANT_ID,
    object_id=OBJECT_ID,
    auth_source="teams_activity",
    channel="teams_personal",
)


def test_granted_access_carries_the_entitlements_of_the_resolver() -> None:
    resolver = FakeEntitlementResolver(("all-employees", "hr"))
    service: AuthorizationService = StaticAuthorizationService(TENANT_ID, (OBJECT_ID,), resolver)

    access = asyncio.run(service.authorize(PRINCIPAL))

    assert access == AccessGranted(("all-employees", "hr"))
    assert resolver.principals == [PRINCIPAL]


def test_static_resolver_gives_everyone_all_employees() -> None:
    resolver: EntitlementResolver = StaticEntitlementResolver()
    stranger = PRINCIPAL.model_copy(update={"tenant_id": "", "object_id": "anyone"})

    entitlements = asyncio.run(resolver.resolve(stranger))

    assert entitlements == ("all-employees",)
