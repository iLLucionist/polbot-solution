import asyncio
import logging
import re
from collections.abc import Callable
from typing import cast

import pytest
from microsoft_teams.api import InstalledActivity
from microsoft_teams.apps import ActivityContext
from tests.chat_turn import (
    HITS,
    PRINCIPAL,
    QUESTION,
    Fakes,
    make_service,
    only_event,
    ticking_clock,
)
from tests.fakes.response_channel import FakeResponseChannel
from tests.fakes.retriever import FakeRetriever
from tests.teams_turn import (
    FakeStream,
    FakeStreamContext,
    MessageContext,
    context,
    make_adapter,
    message,
    settle,
)

from polbot.channels.teams.adapter import (
    create_install_handler,
    create_message_handler,
    describe_activity,
)
from polbot.channels.teams.seen_activities import REDELIVERY_WINDOW, SeenActivities
from polbot.channels.teams.turns import wait_for_turns
from polbot.settings import Settings

MakeSettings = Callable[..., Settings]


def test_activity_log_line_has_ids_and_no_text() -> None:
    line = describe_activity(message())

    assert "activity-1" in line
    assert PRINCIPAL.tenant_id in line
    assert PRINCIPAL.object_id in line
    assert QUESTION not in line


def test_handler_returns_before_the_turn_ends(make_settings: MakeSettings) -> None:
    async def scenario() -> None:
        # Arrange: a search that holds the turn until released.
        release = asyncio.Event()
        fakes = Fakes(retriever=FakeRetriever(hits=HITS, waits_for=release))
        adapter = make_adapter(make_settings(), fakes)

        # Act
        await asyncio.wait_for(adapter.handler(context(message())), timeout=1)
        await settle()
        running, events_at_return = len(adapter.tasks), list(fakes.audit.events)
        release.set()
        await wait_for_turns(adapter.tasks)

        # Assert
        assert (running, events_at_return) == (1, [])
        assert only_event(fakes).outcome == "answered"

    asyncio.run(scenario())


def test_second_message_in_a_conversation_returns_at_once_and_waits_for_the_first_turn(
    make_settings: MakeSettings,
) -> None:
    async def scenario() -> None:
        # Arrange: the first turn is held in its search.
        release = asyncio.Event()
        fakes = Fakes(retriever=FakeRetriever(hits=HITS, waits_for=release))
        adapter = make_adapter(make_settings(), fakes)

        # Act
        await asyncio.wait_for(adapter.handler(context(message("activity-1"))), timeout=1)
        await asyncio.wait_for(adapter.handler(context(message("activity-2"))), timeout=1)
        await settle()
        running, searches_while_held = len(adapter.tasks), len(fakes.retriever.searches)
        release.set()
        await wait_for_turns(adapter.tasks)

        # Assert
        assert (running, searches_while_held) == (2, 1)
        assert [event.outcome for event in fakes.audit.events] == ["answered", "answered"]
        assert len(adapter.channels["activity-2"].finals) == 1

    asyncio.run(scenario())


def test_turns_of_two_conversations_run_at_the_same_time(make_settings: MakeSettings) -> None:
    async def scenario() -> None:
        # Arrange
        release = asyncio.Event()
        fakes = Fakes(retriever=FakeRetriever(hits=HITS, waits_for=release))
        adapter = make_adapter(make_settings(), fakes)

        # Act
        await adapter.handler(context(message("activity-1", "conversation-1")))
        await adapter.handler(context(message("activity-2", "conversation-2")))
        await settle()
        searches_while_held = len(fakes.retriever.searches)
        release.set()
        await wait_for_turns(adapter.tasks)

        # Assert
        assert searches_while_held == 2

    asyncio.run(scenario())


def test_chat_service_gets_question_sender_and_conversation_of_the_activity(
    make_settings: MakeSettings,
) -> None:
    async def scenario() -> Fakes:
        fakes = Fakes()
        adapter = make_adapter(make_settings(), fakes)
        await adapter.handler(context(message(conversation_id="conversation-7")))
        await wait_for_turns(adapter.tasks)
        return fakes

    fakes = asyncio.run(scenario())

    event = only_event(fakes)
    assert fakes.authorization.principals == [PRINCIPAL]
    assert (event.question, event.conversation_id) == (QUESTION, "conversation-7")


def test_inline_handler_returns_after_the_turn_without_a_task(make_settings: MakeSettings) -> None:
    async def scenario() -> None:
        fakes = Fakes()
        adapter = make_adapter(make_settings(turn_execution="inline"), fakes)

        await adapter.handler(context(message()))

        assert adapter.tasks == set()
        assert only_event(fakes).outcome == "answered"

    asyncio.run(scenario())


def test_error_outside_chat_service_is_logged_without_its_message_and_frees_the_conversation(
    make_settings: MakeSettings, caplog: pytest.LogCaptureFixture
) -> None:
    # Arrange: making the channel fails for the first message only.
    channels: list[FakeResponseChannel] = []

    def channel_for(ctx: MessageContext) -> FakeResponseChannel:
        if not channels:
            channels.append(FakeResponseChannel())
            raise RuntimeError(f"no channel for {ctx.activity.text}")
        channels.append(FakeResponseChannel())
        return channels[-1]

    async def scenario() -> Fakes:
        fakes = Fakes()
        tasks: set[asyncio.Task[None]] = set()
        handler = create_message_handler(
            make_service(make_settings(), fakes),
            channel_for,
            "background",
            SeenActivities(ticking_clock(), REDELIVERY_WINDOW),
            {},
            tasks,
        )
        await handler(context(message("activity-1")))
        await handler(context(message("activity-2")))
        await wait_for_turns(tasks)
        return fakes

    # Act
    with caplog.at_level(logging.ERROR):
        fakes = asyncio.run(scenario())

    # Assert
    [line] = caplog.messages
    assert re.fullmatch(
        r"turn of activity activity-1 failed outside ChatService"
        r" \(RuntimeError at adapter\.py:\d+ in run_turn\)",
        line,
    )
    assert QUESTION not in caplog.text
    assert only_event(fakes).outcome == "answered"


def test_install_handler_sends_the_welcome_text_from_config(make_settings: MakeSettings) -> None:
    settings = make_settings()
    installed = FakeStreamContext(message(), FakeStream())
    handler = create_install_handler(settings.user_texts.welcome)

    async def install() -> None:
        await handler(cast(ActivityContext[InstalledActivity], installed))

    asyncio.run(install())

    assert installed.sent == [settings.user_texts.welcome]
    assert settings.user_texts.welcome.startswith("Hallo, ik ben PolBot.")
