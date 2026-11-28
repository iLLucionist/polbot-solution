from collections.abc import Callable
from typing import get_args

from polbot.services.outcome import (
    ANSWERED,
    OUTCOME_OF_REASON,
    TurnOutcome,
    decide_generation_outcome,
    notice_for,
    outcome_for,
)
from polbot.settings import Settings
from polbot_contracts.outcome import OutcomeReason


def test_every_reason_has_an_outcome() -> None:
    assert set(OUTCOME_OF_REASON) == set(get_args(OutcomeReason))


def test_reason_gives_the_outcome_it_belongs_to() -> None:
    assert outcome_for("timeout") == TurnOutcome("error", "timeout")


def test_answer_with_a_valid_citation_is_answered() -> None:
    outcome = decide_generation_outcome("completed", sentinel=False, valid_citations=1)

    assert outcome == ANSWERED


def test_sentinel_is_insufficient_information() -> None:
    outcome = decide_generation_outcome("completed", sentinel=True, valid_citations=0)

    assert outcome == TurnOutcome("insufficient_information", "sentinel")


def test_answer_without_a_valid_citation_is_insufficient_information() -> None:
    outcome = decide_generation_outcome("completed", sentinel=False, valid_citations=0)

    assert outcome == TurnOutcome("insufficient_information", "no_valid_citation")


def test_content_filter_on_the_question_is_blocked() -> None:
    outcome = decide_generation_outcome("content_filter_input", sentinel=False, valid_citations=0)

    assert outcome == TurnOutcome("blocked", "content_filter_input")


def test_content_filter_on_the_answer_is_blocked() -> None:
    outcome = decide_generation_outcome("content_filter_output", sentinel=False, valid_citations=2)

    assert outcome == TurnOutcome("blocked", "content_filter_output")


def test_output_limit_is_error() -> None:
    outcome = decide_generation_outcome("output_limit", sentinel=False, valid_citations=2)

    assert outcome == TurnOutcome("error", "output_limit")


def test_platform_signal_goes_before_the_sentinel() -> None:
    outcome = decide_generation_outcome("content_filter_output", sentinel=True, valid_citations=0)

    assert outcome == TurnOutcome("blocked", "content_filter_output")


def test_answered_has_no_notice(make_settings: Callable[..., Settings]) -> None:
    assert notice_for(ANSWERED, make_settings().user_texts) is None


def test_ungrounded_answer_gets_the_not_grounded_notice(
    make_settings: Callable[..., Settings],
) -> None:
    texts = make_settings().user_texts

    notice = notice_for(outcome_for("no_valid_citation"), texts)

    assert notice == texts.not_grounded


def test_output_limit_gets_its_own_notice(make_settings: Callable[..., Settings]) -> None:
    texts = make_settings().user_texts

    notice = notice_for(outcome_for("output_limit"), texts)

    assert notice == texts.error_output_limit


def test_every_reason_has_a_notice(make_settings: Callable[..., Settings]) -> None:
    texts = make_settings().user_texts

    notices = [notice_for(outcome_for(reason), texts) for reason in get_args(OutcomeReason)]

    assert all(notices)
