import asyncio
import logging
from dataclasses import dataclass, field
from typing import Any, cast

import pytest
from microsoft_teams.api import MessageActivity
from microsoft_teams.apps import ActivityContext

from polbot.channels.teams.echo import create_message_handler
from polbot.channels.teams.trial import (
    Sleep,
    TrialMode,
    run_trial,
    start_in_background,
    trial_mode,
)


@dataclass
class FakeSent:
    id: str


@dataclass
class FakeStream:
    timeline: list[tuple[str, Any]]
    fail_on_close: bool = False

    def update(self, text: str) -> None:
        self.timeline.append(("update", text))

    def emit(self, text: str) -> None:
        self.timeline.append(("emit", text))

    async def close(self) -> FakeSent | None:
        if self.fail_on_close:
            raise RuntimeError("close failed")
        self.timeline.append(("close", None))
        return FakeSent(id="final-1")


@dataclass
class FakeActivity:
    text: str
    id: str = "activity-1"


@dataclass
class FakeContext:
    activity: FakeActivity
    stream: FakeStream
    sent: list[str] = field(default_factory=list[str])

    async def send(self, text: str) -> None:
        self.sent.append(text)


def fake_context(text: str, stream: FakeStream) -> ActivityContext[MessageActivity]:
    return cast(ActivityContext[MessageActivity], FakeContext(FakeActivity(text), stream))


def recording_sleep(timeline: list[tuple[str, Any]]) -> Sleep:
    async def sleep(seconds: float) -> None:
        timeline.append(("sleep", seconds))

    return sleep


@pytest.mark.parametrize(
    ("text", "mode"),
    [
        ("trial", TrialMode.STREAMED),
        ("trial silent", TrialMode.SILENT),
        ("  Trial   SILENT ", TrialMode.SILENT),
        ("trial please", None),
        ("hello", None),
        ("", None),
    ],
)
def test_message_text_chooses_trial_mode(text: str, mode: TrialMode | None) -> None:
    assert trial_mode(text) == mode


def test_trial_handler_returns_before_the_task_finishes_without_touching_the_stream() -> None:
    async def scenario() -> None:
        # Arrange: a clock that holds the task until released.
        release = asyncio.Event()

        async def held_sleep(_: float) -> None:
            await release.wait()

        timeline: list[tuple[str, Any]] = []
        tasks: set[asyncio.Task[None]] = set()
        handler = create_message_handler(held_sleep, tasks)

        # Act
        await asyncio.wait_for(handler(fake_context("trial", FakeStream(timeline))), timeout=1)
        timeline_at_return = list(timeline)
        running = [task for task in tasks if not task.done()]

        # Assert
        assert timeline_at_return == []
        assert len(running) == 1
        release.set()
        await asyncio.gather(*running)

    asyncio.run(scenario())


def test_other_message_is_echoed_without_a_task() -> None:
    async def scenario() -> None:
        tasks: set[asyncio.Task[None]] = set()
        context = FakeContext(FakeActivity("hello"), FakeStream([]))
        handler = create_message_handler(recording_sleep([]), tasks)

        await handler(cast(ActivityContext[MessageActivity], context))

        assert context.sent == ["You said: hello"]
        assert tasks == set()

    asyncio.run(scenario())


def test_streamed_trial_sends_status_then_text_and_closes_after_20_seconds() -> None:
    timeline: list[tuple[str, Any]] = []

    asyncio.run(
        run_trial(
            fake_context("trial", FakeStream(timeline)),
            TrialMode.STREAMED,
            recording_sleep(timeline),
        )
    )

    kinds = [kind for kind, _ in timeline]
    first_emit = kinds.index("emit")
    assert kinds[0] == "update"
    assert sum(value for kind, value in timeline[:first_emit] if kind == "sleep") == 3
    assert sum(value for kind, value in timeline if kind == "sleep") == 20
    assert kinds[-1] == "close"


def test_silent_trial_sends_nothing_for_20_seconds_then_text() -> None:
    timeline: list[tuple[str, Any]] = []

    asyncio.run(
        run_trial(
            fake_context("trial silent", FakeStream(timeline)),
            TrialMode.SILENT,
            recording_sleep(timeline),
        )
    )

    assert [kind for kind, _ in timeline] == ["sleep", "emit", "close"]
    assert timeline[0] == ("sleep", 20)


def test_failed_background_turn_is_logged(caplog: pytest.LogCaptureFixture) -> None:
    async def scenario() -> None:
        stream = FakeStream([], fail_on_close=True)
        tasks: set[asyncio.Task[None]] = set()

        task = start_in_background(
            run_trial(fake_context("trial silent", stream), TrialMode.SILENT, recording_sleep([])),
            tasks,
        )
        await asyncio.wait([task])
        await asyncio.sleep(0)

        assert tasks == set()

    with caplog.at_level(logging.ERROR):
        asyncio.run(scenario())

    assert "Background turn failed" in caplog.text
