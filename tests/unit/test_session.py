from datetime import UTC, datetime, timedelta

import pytest

from polbot.conversation.session import (
    Session,
    Turn,
    has_expired,
    session_after_turn,
    turn_to_keep,
)
from polbot.generation.follow_up import FOLLOW_UP_MARKER
from polbot_contracts.outcome import Outcome

LAST_TURN = datetime(2026, 11, 29, 9, 30, tzinfo=UTC)
TIMEOUT = timedelta(minutes=15)
SESSION = Session(
    turns=(Turn("Hoeveel vakantie-uren heb ik?", "Je hebt 144 uur [1]."),), last_turn_at=LAST_TURN
)
QUESTION = "Hoeveel vakantie-uren heb ik bij deeltijd?"


def turns(count: int) -> tuple[Turn, ...]:
    return tuple(Turn(f"Vraag {number}?", f"Antwoord {number}.") for number in range(1, count + 1))


def test_session_has_not_expired_just_before_the_timeout() -> None:
    now = LAST_TURN + TIMEOUT - timedelta(seconds=1)

    assert not has_expired(SESSION, now, TIMEOUT)


def test_session_has_expired_at_the_timeout() -> None:
    now = LAST_TURN + TIMEOUT

    assert has_expired(SESSION, now, TIMEOUT)


def test_session_has_expired_just_after_the_timeout() -> None:
    now = LAST_TURN + TIMEOUT + timedelta(seconds=1)

    assert has_expired(SESSION, now, TIMEOUT)


def test_a_turn_moves_the_time_of_the_session() -> None:
    now = LAST_TURN + timedelta(minutes=5)

    session = session_after_turn(SESSION.turns, Turn(QUESTION, "Naar rato [1]."), now, 6)

    assert session.last_turn_at == now


def test_a_turn_that_is_not_kept_still_moves_the_time() -> None:
    now = LAST_TURN + timedelta(minutes=5)

    session = session_after_turn(SESSION.turns, None, now, 6)

    assert session == Session(turns=SESSION.turns, last_turn_at=now)


def test_a_kept_turn_is_added_last() -> None:
    turn = Turn(QUESTION, "Naar rato [1].")

    session = session_after_turn(SESSION.turns, turn, LAST_TURN, 6)

    assert session.turns == (*SESSION.turns, turn)


def test_first_turn_of_a_new_session_is_its_only_turn() -> None:
    turn = Turn(QUESTION, None)

    session = session_after_turn((), turn, LAST_TURN, 6)

    assert session.turns == (turn,)


def test_the_oldest_turn_drops_at_the_limit() -> None:
    earlier = turns(6)
    turn = Turn(QUESTION, None)

    session = session_after_turn(earlier, turn, LAST_TURN, 6)

    assert session.turns == (*earlier[1:], turn)


def test_answered_turn_is_kept_with_its_answer_text() -> None:
    turn = turn_to_keep("answered", QUESTION, "Naar rato van je uren [1].")

    assert turn == Turn(QUESTION, "Naar rato van je uren [1].")


def test_answered_turn_is_kept_without_the_follow_up_block() -> None:
    model_text = f"Naar rato van je uren [1].\n\n{FOLLOW_UP_MARKER}\n- Hoe bereken ik dat?"

    turn = turn_to_keep("answered", QUESTION, model_text)

    assert turn == Turn(QUESTION, "Naar rato van je uren [1].")


def test_insufficient_information_turn_is_kept_without_its_answer() -> None:
    turn = turn_to_keep("insufficient_information", QUESTION, "GEEN_ANTWOORD")

    assert turn == Turn(QUESTION, None)


@pytest.mark.parametrize("outcome", ["unauthorized", "error", "blocked"])
def test_turns_with_other_outcomes_are_not_kept(outcome: Outcome) -> None:
    turn = turn_to_keep(outcome, QUESTION, "Een deel van een antwoord")

    assert turn is None
