from polbot.auth.access_decision import decide_access
from polbot.auth.principal import Principal

TENANT_ID = "00000000-0000-0000-0000-00000000000b"
OBJECT_ID = "00000000-0000-0000-0000-00000000000c"
OTHER_OBJECT_ID = "00000000-0000-0000-0000-0000000000ee"


def principal(tenant_id: str = TENANT_ID, object_id: str = OBJECT_ID) -> Principal:
    return Principal(
        tenant_id=tenant_id,
        object_id=object_id,
        auth_source="teams_activity",
        channel="teams_personal",
    )


def test_principal_of_the_tenant_on_the_allowlist_has_access() -> None:
    reason = decide_access(principal(), TENANT_ID, (OBJECT_ID,))

    assert reason is None


def test_empty_tenant_id_is_another_tenant() -> None:
    reason = decide_access(principal(tenant_id=""), TENANT_ID, (OBJECT_ID,))

    assert reason == "other_tenant"


def test_other_tenant_is_refused_before_the_allowlist() -> None:
    other_tenant = "00000000-0000-0000-0000-0000000000ff"

    reason = decide_access(principal(tenant_id=other_tenant), TENANT_ID, (OTHER_OBJECT_ID,))

    assert reason == "other_tenant"


def test_object_id_not_on_the_allowlist_is_refused() -> None:
    reason = decide_access(principal(object_id=OTHER_OBJECT_ID), TENANT_ID, (OBJECT_ID,))

    assert reason == "not_on_allowlist"


def test_empty_allowlist_admits_everyone_in_the_tenant() -> None:
    reason = decide_access(principal(object_id=OTHER_OBJECT_ID), TENANT_ID, ())

    assert reason is None
