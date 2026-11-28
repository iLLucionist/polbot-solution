"""The closing message of a turn: its text, its sources and whether it replaces streamed text."""

from polbot.models.chat import Citation
from polbot.services.outcome import TurnOutcome, notice_for
from polbot.services.response_channel import FinalAnswer
from polbot.settings import UserTexts


def final_answer(
    outcome: TurnOutcome, citations: tuple[Citation, ...], streamed: bool, texts: UserTexts
) -> FinalAnswer:
    """Return the closing message of a turn that ended with `outcome`.

    An answered turn closes with the footer below the streamed answer, and its sources
    (design §5.4 point 5). Every other turn closes with the notice for how it ended, without
    sources; the notice takes the place of any text that was streamed, because only an
    answered turn may leave text of the model on the screen (design §5.4 point 4).

    Args:
        outcome: How the turn ended.
        citations: The valid sources of the answer; used only for `answered`.
        streamed: Whether answer text went to the channel before this message.
        texts: The texts shown to the user.
    """
    notice = notice_for(outcome, texts)
    if notice is None:
        return FinalAnswer(
            text=texts.footer,
            citations=citations,
            outcome=outcome.outcome,
            outcome_reason=outcome.reason,
            replaces_streamed_text=False,
        )
    return FinalAnswer(
        text=notice,
        citations=(),
        outcome=outcome.outcome,
        outcome_reason=outcome.reason,
        replaces_streamed_text=streamed,
    )
