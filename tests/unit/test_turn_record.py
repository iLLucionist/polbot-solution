from collections.abc import Callable
from datetime import timedelta

from tests.chat_turn import HITS, PRINCIPAL, QUESTION, START

from polbot.services.outcome import outcome_for
from polbot.services.turn_record import TurnRecord, audit_event, audit_sources, elapsed_ms
from polbot.settings import Settings
from polbot_contracts.audit_event import AuditSource, Timings


def new_turn() -> TurnRecord:
    return TurnRecord(
        started=START,
        request_id="request-1",
        conversation_id="conversation-1",
        turn_id="turn-1",
        principal=PRINCIPAL,
        question=QUESTION,
    )


def test_elapsed_time_is_in_whole_milliseconds() -> None:
    end = START + timedelta(seconds=2, microseconds=345_600)

    assert elapsed_ms(START, end) == 2346


def test_audit_sources_are_numbered_as_in_the_prompt_and_marked_when_cited() -> None:
    sources = audit_sources(HITS, cited=(2,))

    assert sources == (
        AuditSource(number=1, chunk_id="cao-19", source_id="cao", score=0.03, cited=False),
        AuditSource(number=2, chunk_id="verlof-4", source_id="verlof", score=0.02, cited=True),
    )


def test_turn_that_reached_no_step_has_an_audit_event_without_step_results(
    make_settings: Callable[..., Settings],
) -> None:
    ended = START + timedelta(milliseconds=40)

    event = audit_event(new_turn(), outcome_for("other_tenant"), ended, make_settings())

    assert (event.outcome, event.outcome_reason) == ("unauthorized", "other_tenant")
    assert (event.answer, event.sources, event.entitlements) == ("", (), ())
    assert (event.citations, event.tokens, event.channel_message_id) == (None, None, None)
    assert event.versions.corpus_commit is None
    assert event.timings == Timings(
        authorization_ms=None,
        retrieval_ms=None,
        first_token_ms=None,
        generation_ms=None,
        delivery_ms=None,
        total_ms=40,
    )


def test_audit_event_takes_the_corpus_commit_of_the_hits(
    make_settings: Callable[..., Settings],
) -> None:
    turn = new_turn()
    turn.hits = HITS

    event = audit_event(turn, outcome_for("timeout"), START, make_settings())

    assert event.versions.corpus_commit == "abc1234"
