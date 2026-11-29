"""The closing message of a turn: its text, sources, follow-up questions and how it is shown."""

from dataclasses import replace

from polbot.models.chat import Citation
from polbot.services.outcome import TurnOutcome, notice_for
from polbot.services.response_channel import FinalAnswer
from polbot.settings import UserTexts


def final_answer(
    outcome: TurnOutcome,
    citations: tuple[Citation, ...],
    follow_ups: tuple[str, ...],
    streamed: bool,
    texts: UserTexts,
) -> FinalAnswer:
    """Return the closing message of a turn that ended with `outcome`.

    An answered turn closes with the footer below the streamed answer, its sources and its
    follow-up questions (design §5.4 points 5 and 7). Every other turn closes with the notice
    for how it ended, without sources and without follow-up questions; the notice takes the
    place of any text that was streamed, because only an answered turn may leave text of the
    model on the screen (design §5.4 point 4). This is the one place that keeps follow-up
    questions to `answered`.

    Args:
        outcome: How the turn ended.
        citations: The valid sources of the answer; used only for `answered`.
        follow_ups: The follow-up questions from the model's block; used only for `answered`.
        streamed: Whether answer text went to the channel before this message.
        texts: The texts shown to the user.
    """
    notice = notice_for(outcome, texts)
    if notice is None:
        return FinalAnswer(
            text=texts.footer,
            citations=citations,
            follow_up_questions=follow_ups,
            outcome=outcome.outcome,
            outcome_reason=outcome.reason,
            replaces_streamed_text=False,
        )
    return FinalAnswer(
        text=notice,
        citations=(),
        follow_up_questions=(),
        outcome=outcome.outcome,
        outcome_reason=outcome.reason,
        replaces_streamed_text=streamed,
    )


def with_new_conversation_line(final: FinalAnswer, line: str) -> FinalAnswer:
    """Return the closing message with the line about a new conversation above its text.

    The text is the footer or the notice of the outcome (design §5.5); nothing else changes.
    """
    return replace(final, text=f"{line}\n\n{final.text}")
