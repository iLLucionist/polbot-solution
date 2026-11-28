from collections.abc import Callable
from dataclasses import dataclass, field, replace
from typing import get_args

import pytest
from tests.chat_turn import (
    ANSWER,
    PRINCIPAL,
    QUESTION,
    Fakes,
    model_call,
    only_event,
    only_final,
    run_turn,
)
from tests.fakes.authorization_service import FakeAuthorizationService
from tests.fakes.generator import FakeGenerator
from tests.fakes.response_channel import FakeResponseChannel
from tests.fakes.retriever import FakeRetriever
from tests.fakes.source_link_provider import FakeSourceLinkProvider

from polbot.auth.access import AccessDenied
from polbot.auth.principal import Principal
from polbot.generation.follow_up import FOLLOW_UP_MARKER
from polbot.generation.generator import EndStatus, TextDelta
from polbot.services.outcome import OUTCOME_OF_REASON
from polbot.settings import Settings
from polbot_contracts.outcome import OutcomeReason

MakeSettings = Callable[..., Settings]

FOLLOW_UPS = ("Wanneer eindigt de proeftijd?", "Kan de proeftijd worden verlengd?")
FOLLOW_UP_BLOCK = f"\n\n{FOLLOW_UP_MARKER}\n{FOLLOW_UPS[0]}\n{FOLLOW_UPS[1]}"


@dataclass
class Turn:
    """One way through a turn: the fakes that steer it, the question and the sender."""

    fakes: Fakes = field(default_factory=Fakes)
    question: str = QUESTION
    principal: Principal = PRINCIPAL


def with_follow_up_block(turn: Turn) -> Turn:
    """Return the turn with the follow-up block after the text of the model, where it has text."""
    generator = turn.fakes.generator
    *texts, end = generator.events
    events = (*texts, TextDelta(FOLLOW_UP_BLOCK), end) if texts else generator.events
    with_block = FakeGenerator(events, generator.fails_after, generator.hangs_after)
    return replace(turn, fakes=replace(turn.fakes, generator=with_block))


def denied(reason: AccessDenied) -> Turn:
    return Turn(Fakes(authorization=FakeAuthorizationService(reason)))


def answering(*texts: str, status: EndStatus = "completed") -> Turn:
    return Turn(Fakes(generator=FakeGenerator(model_call(*texts, status=status))))


# A turn for every reason of design §5.3, and one for `answered`, which has none.
TURNS: dict[OutcomeReason | None, Callable[[], Turn]] = {
    None: Turn,
    "no_hits": lambda: Turn(Fakes(retriever=FakeRetriever(hits=()))),
    "sentinel": lambda: answering("[[ONVOLDOENDE]]"),
    "no_valid_citation": lambda: answering("De proeftijd duurt twee maanden."),
    "no_text": lambda: Turn(question=""),
    "question_too_long": lambda: Turn(question="a" * 2001),
    "unsupported_scope": lambda: Turn(
        principal=PRINCIPAL.model_copy(update={"channel": "teams_group"})
    ),
    "content_filter_input": lambda: answering(status="content_filter_input"),
    "content_filter_output": lambda: answering("De ", status="content_filter_output"),
    "output_limit": lambda: answering("De proeftijd ", status="output_limit"),
    "timeout": lambda: Turn(Fakes(retriever=FakeRetriever(hangs=True))),
    "dependency_error": lambda: Turn(Fakes(retriever=FakeRetriever(fails=True))),
    "delivery_error": lambda: Turn(
        Fakes(channel=FakeResponseChannel(fails_on=frozenset({"send_final"})))
    ),
    "other_tenant": lambda: denied(AccessDenied("other_tenant")),
    "not_on_allowlist": lambda: denied(AccessDenied("not_on_allowlist")),
}


def test_zero_hits_makes_no_model_call(make_settings: MakeSettings) -> None:
    fakes = Fakes(retriever=FakeRetriever(hits=()))

    run_turn(make_settings(), fakes)

    event = only_event(fakes)
    assert fakes.generator.prompts == []
    assert (event.outcome, event.outcome_reason) == ("insufficient_information", "no_hits")


def test_timeout_gives_error(make_settings: MakeSettings) -> None:
    settings = make_settings(turn_timeout_seconds=1)
    fakes = Fakes(retriever=FakeRetriever(hangs=True))

    run_turn(settings, fakes)

    final, event = only_final(fakes), only_event(fakes)
    assert (final.outcome, final.outcome_reason, final.text) == (
        "error",
        "timeout",
        settings.user_texts.error,
    )
    assert (event.outcome, event.outcome_reason) == ("error", "timeout")


def test_every_reason_of_the_design_has_a_turn() -> None:
    assert set(TURNS) == {None, *get_args(OutcomeReason)}


@pytest.mark.parametrize("reason", TURNS)
def test_every_outcome_has_one_audit_event_with_reason(
    reason: OutcomeReason | None, make_settings: MakeSettings
) -> None:
    turn = TURNS[reason]()

    run_turn(make_settings(turn_timeout_seconds=1), turn.fakes, turn.question, turn.principal)

    event = only_event(turn.fakes)
    expected = OUTCOME_OF_REASON[reason] if reason else "answered"
    assert (event.outcome, event.outcome_reason) == (expected, reason)
    assert len(turn.fakes.channel.final_attempts) == 1


def test_output_limit_gives_error_with_message(make_settings: MakeSettings) -> None:
    settings = make_settings()
    fakes = Fakes(generator=FakeGenerator(model_call("De proeftijd ", status="output_limit")))

    run_turn(settings, fakes)

    final = only_final(fakes)
    assert (final.outcome, final.outcome_reason) == ("error", "output_limit")
    assert final.text == settings.user_texts.error_output_limit


def test_content_filter_gives_blocked_with_message(make_settings: MakeSettings) -> None:
    settings = make_settings()
    on_question = Fakes(
        generator=FakeGenerator(model_call(status="content_filter_input", category="violence"))
    )
    on_answer = Fakes(
        generator=FakeGenerator(
            model_call("De ", status="content_filter_output", category="self_harm")
        )
    )

    run_turn(settings, on_question)
    run_turn(settings, on_answer)

    finals = [only_final(on_question), only_final(on_answer)]
    assert [(final.outcome, final.outcome_reason, final.text) for final in finals] == [
        ("blocked", "content_filter_input", settings.user_texts.blocked_content_filter_input),
        ("blocked", "content_filter_output", settings.user_texts.blocked_content_filter_output),
    ]
    assert [
        only_event(on_question).content_filter_category,
        only_event(on_answer).content_filter_category,
    ] == ["violence", "self_harm"]


def test_read_link_not_in_audit_event(make_settings: MakeSettings) -> None:
    fakes = Fakes()

    run_turn(make_settings(), fakes)

    [citation] = only_final(fakes).citations
    assert FakeSourceLinkProvider.READ_LINK_MARKER in citation.url
    assert FakeSourceLinkProvider.READ_LINK_MARKER not in only_event(fakes).model_dump_json()


def test_follow_up_block_never_reaches_the_channel(make_settings: MakeSettings) -> None:
    model_text = ANSWER + FOLLOW_UP_BLOCK
    settings = make_settings()

    for cut in range(1, len(model_text)):
        fakes = Fakes(generator=FakeGenerator(model_call(model_text[:cut], model_text[cut:])))
        run_turn(settings, fakes)

        shown = "".join(fakes.channel.deltas) + only_final(fakes).text
        assert FOLLOW_UP_MARKER not in shown, cut
        assert not any(question in shown for question in FOLLOW_UPS), cut
        assert "".join(fakes.channel.deltas) == ANSWER, cut


@pytest.mark.parametrize("reason", TURNS)
def test_only_an_answered_turn_has_follow_up_questions(
    reason: OutcomeReason | None, make_settings: MakeSettings
) -> None:
    turn = with_follow_up_block(TURNS[reason]())

    run_turn(make_settings(turn_timeout_seconds=1), turn.fakes, turn.question, turn.principal)

    final = only_final(turn.fakes)
    expected = FOLLOW_UPS if final.outcome == "answered" else ()
    assert final.follow_up_questions == expected


def test_final_message_limit_gives_delivery_error(make_settings: MakeSettings) -> None:
    settings = make_settings(final_message_timeout_seconds=1)
    fakes = Fakes(channel=FakeResponseChannel(hangs_on=frozenset({"send_final"})))

    run_turn(settings, fakes)

    event = only_event(fakes)
    assert len(fakes.channel.final_attempts) == 1
    assert (event.outcome, event.outcome_reason, event.channel_message_id) == (
        "error",
        "delivery_error",
        None,
    )
