"""The principal: the verified sender of one turn, as each channel adapter delivers it (§3)."""

from typing import Literal

from pydantic import BaseModel, ConfigDict

from polbot_contracts.channel import Channel


class Principal(BaseModel):
    """Who asks and through which channel; entitlements are never part of it (design §3, §7.3).

    An adapter that cannot establish the tenant passes an empty `tenant_id`, which
    authorization refuses as another tenant (design §4.1).
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    tenant_id: str
    object_id: str
    auth_source: Literal["teams_activity", "entra_token"]
    channel: Channel
