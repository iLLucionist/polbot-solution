import asyncio

from tests.fakes.entitlement_resolver import FakeEntitlementResolver

from polbot.auth.access import AccessDenied
from polbot.auth.authorization import StaticAuthorizationService
from polbot.auth.principal import Principal
from polbot.services.input_check import check_input

TENANT_ID = "00000000-0000-0000-0000-00000000000b"
OBJECT_ID = "00000000-0000-0000-0000-00000000000c"


def principal(tenant_id: str, object_id: str) -> Principal:
    return Principal(
        tenant_id=tenant_id,
        object_id=object_id,
        auth_source="teams_activity",
        channel="teams_personal",
    )


def test_other_tenant_is_unauthorized() -> None:
    resolver = FakeEntitlementResolver(("all-employees",))
    service = StaticAuthorizationService(TENANT_ID, (), resolver)
    stranger = principal("00000000-0000-0000-0000-0000000000ff", OBJECT_ID)

    access = asyncio.run(service.authorize(stranger))

    assert access == AccessDenied("other_tenant")
    assert resolver.principals == []


def test_user_not_on_allowlist_is_unauthorized() -> None:
    resolver = FakeEntitlementResolver(("all-employees",))
    service = StaticAuthorizationService(TENANT_ID, (OBJECT_ID,), resolver)
    colleague = principal(TENANT_ID, "00000000-0000-0000-0000-0000000000ee")

    access = asyncio.run(service.authorize(colleague))

    assert access == AccessDenied("not_on_allowlist")
    assert resolver.principals == []


def test_channel_outside_allowed_channels_is_blocked() -> None:
    refusal = check_input("teams_group", "Hoe lang duurt de proeftijd?", ("teams_personal",), 2000)

    assert refusal == "unsupported_scope"


def test_empty_or_too_long_question_is_blocked() -> None:
    refusals = [
        check_input("teams_personal", "", ("teams_personal",), 10),
        check_input("teams_personal", "a" * 11, ("teams_personal",), 10),
    ]

    assert refusals == ["no_text", "question_too_long"]
