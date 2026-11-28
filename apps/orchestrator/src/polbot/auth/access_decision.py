"""The access decision of M0: tenant first, then the allowlist (design §5.2 step 3, §7.3)."""

from polbot.auth.access import DenialReason
from polbot.auth.principal import Principal


def decide_access(
    principal: Principal, tenant_id: str, allowed_object_ids: tuple[str, ...]
) -> DenialReason | None:
    """Return why the principal may not use PolBot, or None when it may.

    An empty tenant ID is refused as another tenant: the channel adapter passes it when it
    cannot establish the tenant (design §4.1). An empty allowlist admits everyone in the tenant.
    """
    if not principal.tenant_id or principal.tenant_id != tenant_id:
        return "other_tenant"
    if allowed_object_ids and principal.object_id not in allowed_object_ids:
        return "not_on_allowlist"
    return None
