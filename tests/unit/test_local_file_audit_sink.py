import asyncio
import logging
from collections.abc import Callable
from pathlib import Path

import pytest
from tests.chat_turn import QUESTION, Fakes, only_event, run_turn

from polbot.audit.local_file_sink import LocalFileAuditSink
from polbot.settings import Settings
from polbot_contracts.audit_event import AuditEvent

MakeSettings = Callable[..., Settings]


@pytest.fixture
def event(make_settings: MakeSettings) -> AuditEvent:
    fakes = Fakes()
    run_turn(make_settings(), fakes)
    return only_event(fakes)


def test_each_event_is_appended_as_one_json_line(tmp_path: Path, event: AuditEvent) -> None:
    sink = LocalFileAuditSink(tmp_path / "audit.jsonl")

    asyncio.run(sink.write(event))
    asyncio.run(sink.write(event))

    lines = (tmp_path / "audit.jsonl").read_text(encoding="utf-8").splitlines()
    assert [AuditEvent.model_validate_json(line) for line in lines] == [event, event]


def test_failed_write_is_logged_with_the_turn_id_and_not_raised(
    tmp_path: Path, event: AuditEvent, caplog: pytest.LogCaptureFixture
) -> None:
    sink = LocalFileAuditSink(tmp_path / "missing-folder" / "audit.jsonl")

    with caplog.at_level(logging.ERROR):
        asyncio.run(sink.write(event))

    assert f"audit_write_failed: turn {event.turn_id}" in caplog.text
    assert QUESTION not in caplog.text
