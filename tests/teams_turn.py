"""Test set-up of the Teams adapter: activities, a context without a stream, and the handler."""

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import timedelta
from typing import cast

from microsoft_teams.api import (
    Account,
    ChannelData,
    ConversationAccount,
    MessageActivity,
    TenantInfo,
)
from microsoft_teams.apps import ActivityContext
from tests.chat_turn import PRINCIPAL, QUESTION, Fakes, make_service, ticking_clock
from tests.fakes.response_channel import FakeResponseChannel

from polbot.channels.teams.adapter import create_message_handler
from polbot.channels.teams.seen_activities import SeenActivities
from polbot.settings import Settings

MessageContext = ActivityContext[MessageActivity]
MessageHandler = Callable[[MessageContext], Awaitable[None]]


def message(
    activity_id: str = "activity-1",
    conversation_id: str = "conversation-1",
    conversation_type: str | None = "personal",
    object_id: str | None = PRINCIPAL.object_id,
    conversation_tenant: str | None = PRINCIPAL.tenant_id,
    channel_data_tenant: str | None = PRINCIPAL.tenant_id,
) -> MessageActivity:
    """Return a message as Teams delivers it; by default from the sender of `PRINCIPAL`."""
    tenant = TenantInfo(id=channel_data_tenant) if channel_data_tenant is not None else None
    return MessageActivity(
        id=activity_id,
        text=QUESTION,
        from_=Account(id="user-1", aad_object_id=object_id),
        recipient=Account(id="bot-1"),
        conversation=ConversationAccount(
            id=conversation_id, tenant_id=conversation_tenant, conversation_type=conversation_type
        ),
        channel_data=ChannelData(tenant=tenant),
    )


@dataclass
class FakeContext:
    """The context of one message. It has no stream: a handler that touches one fails."""

    activity: MessageActivity


def context(activity: MessageActivity) -> MessageContext:
    """Return the context the SDK would hand to the handler for this activity."""
    return cast(MessageContext, FakeContext(activity))


@dataclass
class Adapter:
    """The message handler on a `ChatService` on fakes, with what it keeps and what it made."""

    handler: MessageHandler
    tasks: set[asyncio.Task[None]] = field(default_factory=set[asyncio.Task[None]])
    channels: dict[str, FakeResponseChannel] = field(default_factory=dict[str, FakeResponseChannel])


def make_adapter(settings: Settings, fakes: Fakes) -> Adapter:
    """Return the handler as `main.py` builds it; each activity gets a fake channel of its own."""
    tasks: set[asyncio.Task[None]] = set()
    channels: dict[str, FakeResponseChannel] = {}

    def channel_for(ctx: MessageContext) -> FakeResponseChannel:
        """Make the channel of one turn and keep it under its activity ID."""
        return channels.setdefault(ctx.activity.id, FakeResponseChannel())

    handler = create_message_handler(
        make_service(settings, fakes),
        channel_for,
        settings.turn_execution,
        SeenActivities(ticking_clock(), timedelta(minutes=10)),
        {},
        tasks,
    )
    return Adapter(handler, tasks, channels)


async def settle() -> None:
    """Let the started tasks run until each one waits for something."""
    for _ in range(10):
        await asyncio.sleep(0)
