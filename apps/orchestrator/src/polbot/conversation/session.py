"""The session of a conversation: its turns, which serve only the rewrite step (design §5.5)."""

from dataclasses import dataclass
from datetime import datetime, timedelta

from polbot.generation.follow_up import answer_text
from polbot_contracts.outcome import Outcome


@dataclass(frozen=True)
class Turn:
    """One turn of a session: the standalone question and the answer as the user saw it.

    The answer is the answer text without the block of follow-up questions and without the
    footer; None for a turn whose answer is not kept (design §5.5).
    """

    question: str
    answer: str | None


@dataclass(frozen=True)
class Session:
    """The kept turns of a conversation, oldest first, and the time of its last turn."""

    turns: tuple[Turn, ...]
    last_turn_at: datetime


def has_expired(session: Session, now: datetime, timeout: timedelta) -> bool:
    """Return whether `timeout` or more has passed since the last turn of the session.

    At exactly the timeout the session has expired: no question came within it (design §5.5).
    """
    return now - session.last_turn_at >= timeout


def session_after_turn(
    turns: tuple[Turn, ...], turn: Turn | None, now: datetime, max_turns: int
) -> Session:
    """Return the session after a turn: the kept turn added last, at most `max_turns`, time `now`.

    `turns` are those of the session the turn belonged to; empty for a new session. A turn
    that is not kept (None) still moves the time (design §5.5).
    """
    kept = turns if turn is None else (*turns, turn)
    return Session(turns=kept[-max_turns:], last_turn_at=now)


def turn_to_keep(outcome: Outcome, question: str, model_text: str) -> Turn | None:
    """Return the turn the session keeps for this outcome, or None when it keeps none.

    `answered` keeps the answer text without the block of follow-up questions;
    `insufficient_information` keeps no answer; a refused or failed turn says nothing about
    what the conversation is about (design §5.5). The footer is never part of the model text.
    """
    if outcome == "answered":
        return Turn(question=question, answer=answer_text(model_text))
    if outcome == "insufficient_information":
        return Turn(question=question, answer=None)
    return None
