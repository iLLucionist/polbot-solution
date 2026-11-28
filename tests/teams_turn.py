"""Test set-up of the Teams adapter: activities, fake contexts and stream, and the handler."""

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any, Literal, cast

from microsoft_teams.api import (
    Account,
    ChannelData,
    ConversationAccount,
    MessageActivity,
    MessageActivityInput,
    SentActivity,
    TenantInfo,
)
from microsoft_teams.apps import ActivityContext, StreamNotAllowedError
from tests.chat_turn import CAO, PRINCIPAL, QUESTION, Fakes, make_service, ticking_clock
from tests.fakes.response_channel import FakeResponseChannel

from polbot.channels.teams.adapter import create_message_handler
from polbot.channels.teams.seen_activities import REDELIVERY_WINDOW, SeenActivities
from polbot.models.chat import Citation
from polbot.services.response_channel import FinalAnswer
from polbot.settings import Settings

MessageContext = ActivityContext[MessageActivity]

FOOTER = "De brontekst is leidend; controleer bij twijfel het document zelf."
NOTICE = "Er ging iets mis bij het beantwoorden van je vraag. Probeer het later opnieuw."
FOLLOW_UPS = (
    "Hoe lang is de opzegtermijn in de CAO?",
    "Geldt de proeftijd van de CAO bij deeltijd?",
)
SENDER = "user-1"
SOURCE = Citation(
    number=1,
    title=CAO.title,
    section=CAO.section,
    page=None,
    content=CAO.content,
    url="https://intranet.example/cao",
)

# The final answer of an answered turn: footer, one source and two follow-up questions.
ANSWERED = FinalAnswer(
    text=FOOTER,
    citations=(SOURCE,),
    follow_up_questions=FOLLOW_UPS,
    outcome="answered",
    outcome_reason=None,
    replaces_streamed_text=False,
)


def notice(replaces_streamed_text: bool) -> FinalAnswer:
    """Return the final answer of a turn that failed: the notice, without sources or questions."""
    return FinalAnswer(
        text=NOTICE,
        citations=(),
        follow_up_questions=(),
        outcome="error",
        outcome_reason="dependency_error",
        replaces_streamed_text=replaces_streamed_text,
    )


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
        from_=Account(id=SENDER, aad_object_id=object_id),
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


def make_adapter(
    settings: Settings, fakes: Fakes, channels: dict[str, FakeResponseChannel] | None = None
) -> Adapter:
    """Return the handler as `main.py` builds it; each activity gets a fake channel of its own.

    `channels` holds the channel of an activity that needs another one than the default.
    """
    tasks: set[asyncio.Task[None]] = set()
    channels = {} if channels is None else channels

    def channel_for(ctx: MessageContext) -> FakeResponseChannel:
        """Make the channel of one turn and keep it under its activity ID."""
        return channels.setdefault(ctx.activity.id, FakeResponseChannel())

    handler = create_message_handler(
        make_service(settings, fakes),
        channel_for,
        settings.turn_execution,
        SeenActivities(ticking_clock(), REDELIVERY_WINDOW),
        {},
        tasks,
    )
    return Adapter(handler, tasks, channels)


async def settle() -> None:
    """Let the started tasks run until each one waits for something."""
    for _ in range(10):
        await asyncio.sleep(0)


Closing = Literal["sent", "none", "not_allowed", "breaks"]


class FakeStream:
    """The stream of one message: records updates and emits; `closes` says how closing ends.

    `sent` gives the streamed message, `none` gives None as the SDK does when Teams took no
    first piece, `not_allowed` raises `StreamNotAllowedError`, `breaks` raises another error.
    """

    def __init__(self, closes: Closing = "sent") -> None:
        self.closes = closes
        self.updates: list[str] = []
        self.emitted: list[str | MessageActivityInput] = []

    def update(self, text: str) -> None:
        self.updates.append(text)

    def emit(self, activity: str | MessageActivityInput) -> None:
        self.emitted.append(activity)

    async def close(self) -> SentActivity | None:
        if self.closes == "not_allowed":
            raise StreamNotAllowedError("Streaming API is not allowed for this user")
        if self.closes == "breaks":
            raise RuntimeError("the stream broke")
        if self.closes == "none":
            return None
        return SentActivity(id="streamed-1", activity_params=MessageActivityInput())


@dataclass
class FakeStreamContext:
    """The context of one message with its stream; `send` records every plain message."""

    activity: MessageActivity
    stream: FakeStream
    send_fails: bool = False
    sent: list[str | MessageActivityInput] = field(default_factory=list[str | MessageActivityInput])

    async def send(self, message: str | MessageActivityInput) -> SentActivity:
        if self.send_fails:
            raise RuntimeError("the send failed")
        self.sent.append(message)
        return SentActivity(id=f"plain-{len(self.sent)}", activity_params=MessageActivityInput())


def message_entity(sent: MessageActivityInput) -> dict[str, Any]:
    """Return the root entity of a message as Teams gets it: the citations and the label."""
    for entity in sent.entities or []:
        fields: dict[str, Any] = entity.model_dump(exclude_none=True, by_alias=True)
        if fields.get("@type") == "Message":
            return fields
    return {}


def citations_of(sent: MessageActivityInput) -> list[tuple[int, str, str, str]]:
    """Return position, name, abstract and address of every citation on a message."""
    return [
        (
            claim["position"],
            claim["appearance"]["name"],
            claim["appearance"]["abstract"],
            claim["appearance"]["url"],
        )
        for claim in message_entity(sent).get("citation", [])
    ]


def has_ai_label(sent: MessageActivityInput) -> bool:
    """Return whether a message carries the label that says AI generated it."""
    return "AIGeneratedContent" in message_entity(sent).get("additionalType", [])


def buttons_of(sent: MessageActivityInput) -> list[tuple[str, str, str]]:
    """Return type, title and value of every suggested action on a message."""
    if sent.suggested_actions is None:
        return []
    return [
        (str(action.type), action.title, action.value) for action in sent.suggested_actions.actions
    ]
