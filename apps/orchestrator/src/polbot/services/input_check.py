"""The own input check of a turn: channel, text and length (design §5.2 step 4)."""

from typing import Literal

from polbot_contracts.channel import Channel

# Why a message is refused; each is an outcome reason of `blocked` (design §5.3).
InputRefusal = Literal["unsupported_scope", "no_text", "question_too_long"]


def check_input(
    channel: Channel,
    question: str,
    allowed_channels: tuple[Channel, ...],
    max_question_chars: int,
) -> InputRefusal | None:
    """Return why the message is refused, or None when it passes.

    The length is counted in characters, without the whitespace around the question.
    """
    if channel not in allowed_channels:
        return "unsupported_scope"
    text = question.strip()
    if not text:
        return "no_text"
    if len(text) > max_question_chars:
        return "question_too_long"
    return None
