from collections.abc import Callable

from polbot.models.chat import Citation
from polbot.services.final_answer import final_answer
from polbot.services.outcome import ANSWERED, outcome_for
from polbot.services.response_channel import FinalAnswer
from polbot.settings import Settings

CITATION = Citation(
    number=1,
    title="CAO",
    section="2.5 Proeftijd",
    page=None,
    content="De proeftijd duurt twee maanden.",
    url="https://intranet.example/cao",
)


def test_answered_turn_closes_with_the_footer_below_the_answer_and_its_sources(
    make_settings: Callable[..., Settings],
) -> None:
    texts = make_settings().user_texts

    final = final_answer(ANSWERED, (CITATION,), streamed=True, texts=texts)

    assert final == FinalAnswer(
        text=texts.footer,
        citations=(CITATION,),
        outcome="answered",
        outcome_reason=None,
        replaces_streamed_text=False,
    )


def test_notice_replaces_streamed_text_and_carries_no_sources(
    make_settings: Callable[..., Settings],
) -> None:
    texts = make_settings().user_texts

    final = final_answer(outcome_for("no_valid_citation"), (CITATION,), streamed=True, texts=texts)

    assert final == FinalAnswer(
        text=texts.not_grounded,
        citations=(),
        outcome="insufficient_information",
        outcome_reason="no_valid_citation",
        replaces_streamed_text=True,
    )


def test_notice_replaces_nothing_when_nothing_was_streamed(
    make_settings: Callable[..., Settings],
) -> None:
    texts = make_settings().user_texts

    final = final_answer(outcome_for("no_hits"), (), streamed=False, texts=texts)

    assert (final.text, final.replaces_streamed_text) == (texts.insufficient_information, False)
