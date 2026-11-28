import asyncio
import logging
from collections.abc import Callable
from datetime import UTC, datetime, timedelta, timezone
from functools import partial

import pytest
from azure.core import MatchConditions
from azure.core.exceptions import HttpResponseError
from tests.chat_turn import QUESTION, Fakes, only_event, run_turn
from tests.fakes.append_blob_container import FakeAppendBlobContainer

from polbot.audit.blob_sink import (
    ATTEMPT_TIMEOUT_SECONDS,
    BACKOFF_SECONDS,
    BlobAuditSink,
    append_line,
    audit_blob_path,
)
from polbot.settings import Settings
from polbot_contracts.audit_event import AuditEvent

MakeSettings = Callable[..., Settings]

REPLICA = "ca-made-up--rev1-86c8c4b497-zx9bq"
# The turns of tests.chat_turn start on 28 November 2026 at 9:30 UTC.
PATH = f"core/2026/11/28/{REPLICA}.jsonl"


@pytest.fixture
def event(make_settings: MakeSettings) -> AuditEvent:
    fakes = Fakes()
    run_turn(make_settings(), fakes)
    return only_event(fakes)


class FlakyAppend:
    """Fails the first `failures` calls, like a refused request, then appends."""

    def __init__(self, failures: int, message: str = "fake append refused") -> None:
        self.failures = failures
        self.message = message
        self.calls: list[tuple[str, bytes]] = []

    async def __call__(self, path: str, line: bytes) -> None:
        self.calls.append((path, line))
        if len(self.calls) <= self.failures:
            raise HttpResponseError(self.message)


class HangingAppend:
    """Never returns, like a request that gets no answer."""

    def __init__(self) -> None:
        self.calls = 0

    async def __call__(self, path: str, line: bytes) -> None:
        self.calls += 1
        await asyncio.Event().wait()


class RecordedSleep:
    """Records each backoff delay instead of waiting."""

    def __init__(self) -> None:
        self.delays: list[float] = []

    async def __call__(self, delay: float) -> None:
        self.delays.append(delay)


def test_blob_path_holds_prefix_date_and_replica() -> None:
    timestamp = datetime(2026, 11, 28, 9, 30, tzinfo=UTC)

    path = audit_blob_path(timestamp, REPLICA)

    assert path == PATH


def test_blob_path_takes_the_date_in_utc() -> None:
    just_after_midnight_in_amsterdam = datetime(
        2026, 11, 29, 0, 30, tzinfo=timezone(timedelta(hours=1))
    )

    path = audit_blob_path(just_after_midnight_in_amsterdam, REPLICA)

    assert path == f"core/2026/11/28/{REPLICA}.jsonl"


def test_event_is_appended_as_one_json_line_to_the_blob_of_its_day(event: AuditEvent) -> None:
    container = FakeAppendBlobContainer()
    sink = BlobAuditSink(partial(append_line, container), REPLICA)

    asyncio.run(sink.write(event))
    asyncio.run(sink.write(event))

    lines = container.blobs[PATH].decode("utf-8").splitlines()
    assert [AuditEvent.model_validate_json(line) for line in lines] == [event, event]


def test_missing_blob_is_created_only_if_still_missing_then_appended() -> None:
    container = FakeAppendBlobContainer()

    asyncio.run(append_line(container, PATH, b"line\n"))

    operations = [operation for operation, _, _ in container.calls]
    assert operations == ["append_block", "create_append_blob", "append_block"]
    [create_keywords] = [
        kw for operation, _, kw in container.calls if operation.startswith("create")
    ]
    assert create_keywords["match_condition"] == MatchConditions.IfMissing
    assert container.blobs[PATH] == b"line\n"


def test_blob_created_by_another_turn_meanwhile_keeps_both_lines() -> None:
    container = FakeAppendBlobContainer(created_meanwhile=True)

    asyncio.run(append_line(container, PATH, b"line of this turn\n"))

    assert container.blobs[PATH] == b"line of another turn\nline of this turn\n"


def test_every_blob_call_has_the_sdk_retries_off() -> None:
    container = FakeAppendBlobContainer()

    asyncio.run(append_line(container, PATH, b"line\n"))

    assert [kw["retry_total"] for _, _, kw in container.calls] == [0, 0, 0]


def test_failed_write_gets_three_attempts_with_backoff_then_an_error_log_and_no_error(
    event: AuditEvent, caplog: pytest.LogCaptureFixture
) -> None:
    append = FlakyAppend(failures=3)
    sleep = RecordedSleep()
    sink = BlobAuditSink(append, REPLICA, sleep=sleep)

    with caplog.at_level(logging.ERROR):
        asyncio.run(sink.write(event))

    assert len(append.calls) == 3
    assert sleep.delays == list(BACKOFF_SECONDS)
    assert f"audit_write_failed: turn {event.turn_id} (HttpResponseError" in caplog.text


def test_write_that_succeeds_on_a_later_attempt_logs_no_error(
    event: AuditEvent, caplog: pytest.LogCaptureFixture
) -> None:
    append = FlakyAppend(failures=1)
    sink = BlobAuditSink(append, REPLICA, sleep=RecordedSleep())

    with caplog.at_level(logging.ERROR):
        asyncio.run(sink.write(event))

    assert len(append.calls) == 2
    assert caplog.text == ""


def test_write_that_succeeds_logs_its_duration_in_milliseconds(
    event: AuditEvent, caplog: pytest.LogCaptureFixture
) -> None:
    readings = iter([100.0, 100.0423])
    sink = BlobAuditSink(FlakyAppend(failures=0), REPLICA, monotonic=lambda: next(readings))

    with caplog.at_level(logging.INFO):
        asyncio.run(sink.write(event))

    assert caplog.messages == [f"audit written: turn {event.turn_id} in 42 ms"]


def test_hanging_append_is_cut_off_at_each_attempt(
    event: AuditEvent, caplog: pytest.LogCaptureFixture
) -> None:
    append = HangingAppend()
    sleep = RecordedSleep()
    sink = BlobAuditSink(append, REPLICA, sleep=sleep, attempt_timeout=0.01)

    # The outer limit makes a sink that does not cut off fail the test instead of hanging it.
    with caplog.at_level(logging.ERROR):
        asyncio.run(asyncio.wait_for(sink.write(event), timeout=1))

    assert append.calls == 3
    assert sleep.delays == list(BACKOFF_SECONDS)
    assert f"audit_write_failed: turn {event.turn_id} (TimeoutError" in caplog.text


def test_three_attempts_stay_within_thirty_seconds() -> None:
    attempts = len(BACKOFF_SECONDS) + 1

    worst_case = attempts * ATTEMPT_TIMEOUT_SECONDS + sum(BACKOFF_SECONDS)

    assert attempts == 3
    assert worst_case <= 30


def test_failure_log_names_no_error_message(
    event: AuditEvent, caplog: pytest.LogCaptureFixture
) -> None:
    append = FlakyAppend(failures=3, message=f"refused while writing {QUESTION}")
    sink = BlobAuditSink(append, REPLICA, sleep=RecordedSleep())

    with caplog.at_level(logging.ERROR):
        asyncio.run(sink.write(event))

    assert "audit_write_failed" in caplog.text
    assert QUESTION not in caplog.text
