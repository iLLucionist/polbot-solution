"""The session of a conversation: its turns, for the rewrite and the answer (design §5.5)."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from itertools import chain

from polbot_contracts.outcome import Outcome


@dataclass(frozen=True)
class Turn:
    """One turn of a session: the question as asked and the answer as the user saw it.

    The answer is the answer text without the block of follow-up questions, without the
    footer and without its citation numbers, which belonged to the fragments of that turn;
    None for a turn whose answer is not kept (design §5.5). `follow_up_questions`
    are the questions the channel offered under that answer; they serve only to recognise
    a suggested question and never reach a model.
    """

    question: str
    answer: str | None
    follow_up_questions: tuple[str, ...] = ()


@dataclass(frozen=True)
class Session:
    """The kept turns of a conversation, oldest first, and the time of its last turn."""

    turns: tuple[Turn, ...]
    last_turn_at: datetime


def same_question(first: str, second: str) -> bool:
    """Return whether two questions are the same text; case and whitespace do not count."""
    return " ".join(first.split()).casefold() == " ".join(second.split()).casefold()


def was_suggested(question: str, turns: tuple[Turn, ...]) -> bool:
    """Return whether `question` is a follow-up question PolBot suggested under one of `turns`.

    Every kept turn counts, not only the last: a click arrives as a plain message, so the
    text is all there is to recognise it by (design §5.5).
    """
    offered = chain.from_iterable(turn.follow_up_questions for turn in turns)
    return any(same_question(question, suggested) for suggested in offered)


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


def turn_to_keep(
    outcome: Outcome, question: str, answer: str, follow_up_questions: tuple[str, ...]
) -> Turn | None:
    """Return the turn the session keeps for this outcome, or None when it keeps none.

    `question` is the question as asked. `answer` is the answer text as the user saw it,
    without its citation numbers: the caller has removed those and the block of follow-up
    questions, and the footer is never part of it. `answered` keeps that answer
    and the follow-up questions the channel got; `insufficient_information` keeps neither;
    a refused or failed turn says nothing about what the conversation is about (design §5.5).
    """
    if outcome == "answered":
        return Turn(question=question, answer=answer, follow_up_questions=follow_up_questions)
    if outcome == "insufficient_information":
        return Turn(question=question, answer=None)
    return None
