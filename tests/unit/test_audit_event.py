from datetime import UTC, datetime
from typing import Any

import pytest
from pydantic import ValidationError

from polbot_contracts.audit_event import (
    AuditEvent,
    AuditSource,
    CitationCounts,
    Timings,
    TokenCounts,
    Versions,
)


def answered_event(**overrides: Any) -> AuditEvent:
    values: dict[str, Any] = {
        "timestamp": datetime(2026, 11, 28, 9, 30, tzinfo=UTC),
        "request_id": "request-1",
        "conversation_id": "conversation-1",
        "turn_id": "turn-1",
        "channel": "teams_personal",
        "user_ref": "00000000-0000-0000-0000-00000000000c",
        "question": "En bij een vast contract?",
        "rewritten_question": "Hoe lang duurt de proeftijd bij een vast contract?",
        "answer": "De proeftijd duurt twee maanden [1].",
        "outcome": "answered",
        "outcome_reason": None,
        "content_filter_category": None,
        "channel_message_id": "message-1",
        "sources": (
            AuditSource(number=1, chunk_id="cao-19", source_id="cao", score=0.03, cited=True),
        ),
        "entitlements": ("all-employees",),
        "citations": CitationCounts(valid=1, invalid=0, coverage=1.0),
        "versions": Versions(
            image="662b1b8",
            prompt="grounded-v1",
            rewrite_prompt="rewrite-v1",
            model_deployment="chat-made-up",
            index_name="made-up-index",
            corpus_commit="abc1234",
        ),
        "timings": Timings(
            authorization_ms=1,
            rewrite_ms=1000,
            retrieval_ms=300,
            first_token_ms=2500,
            generation_ms=6000,
            delivery_ms=200,
            total_ms=6600,
        ),
        "tokens": TokenCounts(input_tokens=3000, output_tokens=400, reasoning_tokens=150),
        "rewrite_tokens": TokenCounts(input_tokens=1600, output_tokens=120, reasoning_tokens=60),
        "rewrite_calls": 1,
    }
    return AuditEvent(**(values | overrides))


def test_audit_event_round_trips_as_one_json_line() -> None:
    event = answered_event()

    line = event.model_dump_json()

    assert "\n" not in line
    assert AuditEvent.model_validate_json(line) == event


def test_audit_event_carries_schema_version_type_and_user_ref_type() -> None:
    event = answered_event()

    assert (event.schema_version, event.event_type, event.user_ref_type) == (2, "turn", "object_id")


def test_audit_event_refuses_a_line_of_schema_version_1() -> None:
    line = answered_event().model_dump_json().replace('"schema_version":2', '"schema_version":1')

    with pytest.raises(ValidationError, match="schema_version"):
        AuditEvent.model_validate_json(line)


def test_audit_event_refuses_unknown_field() -> None:
    with pytest.raises(ValidationError, match="read_link"):
        answered_event(read_link="https://links.example/document")


def test_audit_event_refuses_timestamp_without_time_zone() -> None:
    with pytest.raises(ValidationError, match="timestamp"):
        answered_event(timestamp=datetime(2026, 11, 28, 9, 30))


def test_audit_event_refuses_unknown_outcome_reason() -> None:
    with pytest.raises(ValidationError, match="outcome_reason"):
        answered_event(outcome="error", outcome_reason="something_else")


def test_audit_event_without_model_call_has_no_tokens_or_citations() -> None:
    event = answered_event(
        answer="",
        outcome="unauthorized",
        outcome_reason="not_on_allowlist",
        sources=(),
        entitlements=(),
        citations=None,
        tokens=None,
    )

    assert (event.tokens, event.citations) == (None, None)


def test_audit_event_without_rewrite_has_no_rewrite_cost() -> None:
    event = answered_event(
        question="Hoe lang duurt de proeftijd?",
        rewritten_question="",
        rewrite_tokens=None,
        rewrite_calls=None,
        timings=answered_event().timings.model_copy(update={"rewrite_ms": None}),
    )

    assert (event.rewritten_question, event.rewrite_tokens, event.rewrite_calls) == ("", None, None)
    assert event.timings.rewrite_ms is None
