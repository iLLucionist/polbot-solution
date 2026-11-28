import asyncio
from collections.abc import Callable

from tests.chat_turn import HITS, Fakes
from tests.fakes.response_channel import FakeResponseChannel
from tests.fakes.retriever import FakeRetriever
from tests.teams_turn import Adapter, context, make_adapter, message, settle

from polbot.channels.teams.turns import wait_for_turns
from polbot.retrieval.retriever import Hit
from polbot.settings import Settings

MakeSettings = Callable[..., Settings]


class HangsOnFirstSearch(FakeRetriever):
    """A retriever whose first search never returns; every later search gives the hits."""

    async def search(self, question: str, entitlements: tuple[str, ...]) -> tuple[Hit, ...]:
        self.hangs = not self.searches
        return await super().search(question, entitlements)


def test_redelivered_activity_is_ignored(make_settings: MakeSettings) -> None:
    async def scenario() -> tuple[Fakes, Adapter, int]:
        # Arrange: the first delivery is still running when Teams delivers the message again.
        release = asyncio.Event()
        fakes = Fakes(retriever=FakeRetriever(hits=HITS, waits_for=release))
        adapter = make_adapter(make_settings(), fakes)
        await adapter.handler(context(message("activity-1")))
        await settle()

        # Act
        await adapter.handler(context(message("activity-1")))
        await settle()
        running = len(adapter.tasks)
        release.set()
        await wait_for_turns(adapter.tasks)
        return fakes, adapter, running

    fakes, adapter, running = asyncio.run(scenario())

    assert running == 1
    assert len(fakes.retriever.searches) == 1
    assert len(adapter.channels["activity-1"].finals) == 1
    assert len(fakes.audit.events) == 1


def test_lock_released_after_timeout(make_settings: MakeSettings) -> None:
    async def scenario() -> Fakes:
        # Arrange: the first turn hangs in its search until the time limit ends it.
        fakes = Fakes(retriever=HangsOnFirstSearch(hits=HITS))
        adapter = make_adapter(make_settings(turn_timeout_seconds=1), fakes)

        # Act: a second question in the same conversation, asked while the first turn hangs.
        await adapter.handler(context(message("activity-1")))
        await adapter.handler(context(message("activity-2")))
        await wait_for_turns(adapter.tasks)
        return fakes

    fakes = asyncio.run(scenario())

    assert [(event.outcome, event.outcome_reason) for event in fakes.audit.events] == [
        ("error", "timeout"),
        ("answered", None),
    ]


def test_lock_released_after_a_final_message_that_hangs(make_settings: MakeSettings) -> None:
    async def scenario() -> Fakes:
        # Arrange: the channel of the first turn never returns from its final message.
        fakes = Fakes()
        channels = {"activity-1": FakeResponseChannel(hangs_on=frozenset({"send_final"}))}
        adapter = make_adapter(make_settings(final_message_timeout_seconds=1), fakes, channels)

        # Act: a second question in the same conversation, asked while the first turn hangs.
        await adapter.handler(context(message("activity-1")))
        await adapter.handler(context(message("activity-2")))
        await wait_for_turns(adapter.tasks)
        return fakes

    fakes = asyncio.run(scenario())

    assert [(event.outcome, event.outcome_reason) for event in fakes.audit.events] == [
        ("error", "delivery_error"),
        ("answered", None),
    ]
