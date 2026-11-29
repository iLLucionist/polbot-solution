from collections.abc import Callable
from datetime import timedelta

from tests.chat_turn import HITS, PRINCIPAL, QUESTION, START

from polbot.generation.generator import GenerationEnd
from polbot.generation.rewrite import Rewrite
from polbot.services.outcome import outcome_for
from polbot.services.turn_record import (
    TurnRecord,
    audit_event,
    audit_sources,
    elapsed_ms,
    rewrite_tokens,
)
from polbot.settings import Settings
from polbot_contracts.audit_event import AuditSource, Timings, TokenCounts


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
        rewrite_ms=None,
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


def test_tokens_of_two_rewrite_calls_add_up() -> None:
    first = GenerationEnd(
        "completed", None, TokenCounts(input_tokens=900, output_tokens=60, reasoning_tokens=30)
    )
    second = GenerationEnd(
        "completed", None, TokenCounts(input_tokens=950, output_tokens=80, reasoning_tokens=None)
    )
    rewrite = Rewrite(question="Hoe lang duurt de proeftijd?", output=None, ends=(first, second))

    tokens = rewrite_tokens(rewrite)

    assert tokens == TokenCounts(input_tokens=1850, output_tokens=140, reasoning_tokens=30)


def test_rewrite_whose_calls_reported_no_tokens_has_none() -> None:
    rewrite = Rewrite(question="", output=None, ends=(GenerationEnd("completed", None, None),))

    assert rewrite_tokens(rewrite) is None


def test_standalone_question_is_the_question_as_asked_without_a_rewrite() -> None:
    assert new_turn().standalone_question == QUESTION


def test_filter_category_of_a_stopped_rewrite_call_reaches_the_audit_event(
    make_settings: Callable[..., Settings],
) -> None:
    turn = new_turn()
    filtered = GenerationEnd("content_filter_input", "hate", None)
    turn.rewrite = Rewrite(question="", output=None, ends=(filtered,))

    event = audit_event(turn, outcome_for("content_filter_input"), START, make_settings())

    assert (event.content_filter_category, event.rewrite_calls) == ("hate", 1)


def test_question_changed_when_the_rewrite_gave_another_question() -> None:
    turn = new_turn()
    turn.rewrite = Rewrite(
        question="Hoe lang duurt de proeftijd bij een vast contract?", output=None, ends=()
    )

    assert turn.question_changed


def test_question_not_changed_without_a_rewrite() -> None:
    assert not new_turn().question_changed


def test_question_not_changed_when_only_case_or_whitespace_differ() -> None:
    turn = new_turn()
    turn.rewrite = Rewrite(question="  hoe lang  duurt de Proeftijd? ", output=None, ends=())

    assert not turn.question_changed
