"""The session of a conversation: its turns, which serve only the rewrite step (design §5.5)."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Turn:
    """One turn of a session: the standalone question and the answer as the user saw it.

    The answer is the answer text without the block of follow-up questions and without the
    footer; None for a turn whose answer is not kept (design §5.5).
    """

    question: str
    answer: str | None
