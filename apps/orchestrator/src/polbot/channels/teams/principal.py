"""The `Principal` of a Teams activity: sender, tenant and kind of conversation (design §4.1).

The SDK has validated the JWT of the Bot Connector before an activity gets here. These
functions only read; `ChatService` decides what a principal may do.
"""

from microsoft_teams.api import ActivityBase

from polbot.auth.principal import Principal
from polbot_contracts.channel import Channel


def tenant_id_of(activity: ActivityBase) -> str:
    """Return the tenant ID of the activity, or an empty text when it cannot be established.

    The ID stands in two places: `conversation.tenantId` and `channelData.tenant.id`. At
    least one must be there, and they must not differ.
    """
    in_conversation = activity.conversation.tenant_id
    in_channel_data = activity.tenant.id if activity.tenant else None
    if in_conversation and in_channel_data and in_conversation != in_channel_data:
        return ""
    return in_conversation or in_channel_data or ""


def channel_of(conversation_type: str | None) -> Channel:
    """Return the channel of a conversation type: only `personal` is the 1:1 chat.

    Every other type, a missing one included, is `teams_group`, which `ChatService` refuses
    in M0.
    """
    return "teams_personal" if conversation_type == "personal" else "teams_group"


def principal_of(activity: ActivityBase) -> Principal:
    """Build the `Principal` from a validated activity.

    Without `from.aadObjectId` the sender cannot be established, so the tenant ID is left
    empty too: authorization refuses an empty tenant as another tenant, before it looks at
    the allowlist. An empty allowlist would otherwise admit an empty object ID.
    """
    object_id = activity.from_.aad_object_id or ""
    return Principal(
        tenant_id=tenant_id_of(activity) if object_id else "",
        object_id=object_id,
        auth_source="teams_activity",
        channel=channel_of(activity.conversation.conversation_type),
    )
