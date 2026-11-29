from datetime import UTC, datetime, timedelta

import pytest

from polbot.conversation.session import (
    Session,
    Turn,
    has_expired,
    same_question,
    session_after_turn,
    turn_to_keep,
    was_suggested,
)
from polbot_contracts.outcome import Outcome

LAST_TURN = datetime(2026, 11, 29, 9, 30, tzinfo=UTC)
TIMEOUT = timedelta(minutes=15)
SESSION = Session(
    turns=(Turn("Hoeveel vakantie-uren heb ik?", "Je hebt 144 uur [1]."),), last_turn_at=LAST_TURN
)
QUESTION = "Hoeveel vakantie-uren heb ik bij deeltijd?"
SUGGESTED = ("Hoe bouw ik vakantie-uren op bij ziekte?", "Kan ik vakantie-uren verkopen?")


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
    turn = turn_to_keep("answered", QUESTION, "Naar rato van je uren [1].", ())

    assert turn == Turn(QUESTION, "Naar rato van je uren [1].")


def test_answered_turn_keeps_its_follow_up_questions() -> None:
    turn = turn_to_keep("answered", QUESTION, "Naar rato van je uren [1].", SUGGESTED)

    assert turn == Turn(QUESTION, "Naar rato van je uren [1].", SUGGESTED)


def test_insufficient_information_turn_is_kept_without_its_answer() -> None:
    turn = turn_to_keep("insufficient_information", QUESTION, "GEEN_ANTWOORD", ())

    assert turn == Turn(QUESTION, None)


def test_turn_without_answer_keeps_no_follow_up_questions() -> None:
    turn = turn_to_keep("insufficient_information", QUESTION, "GEEN_ANTWOORD", SUGGESTED)

    assert turn == Turn(QUESTION, None)


@pytest.mark.parametrize("outcome", ["unauthorized", "error", "blocked"])
def test_turns_with_other_outcomes_are_not_kept(outcome: Outcome) -> None:
    turn = turn_to_keep(outcome, QUESTION, "Een deel van een antwoord", SUGGESTED)

    assert turn is None


def test_same_question_ignores_case_and_whitespace() -> None:
    assert same_question("Kan ik  vakantie-uren verkopen?", " kan ik vakantie-uren\nVerkopen? ")


def test_other_words_are_another_question() -> None:
    assert not same_question("Kan ik vakantie-uren verkopen?", "Kan ik vakantie-uren kopen?")


def test_suggested_follow_up_question_is_recognised() -> None:
    kept = (Turn("Hoeveel vakantie-uren heb ik?", "144 uur [1].", SUGGESTED),)

    assert was_suggested("kan ik vakantie-uren verkopen?", kept)


def test_suggestion_of_an_older_turn_is_recognised() -> None:
    kept = (Turn("Hoeveel vakantie-uren heb ik?", "144 uur [1].", SUGGESTED), *turns(2))

    assert was_suggested("Hoe bouw ik vakantie-uren op bij ziekte?", kept)


def test_question_that_was_not_suggested_is_not_recognised() -> None:
    kept = (Turn("Hoeveel vakantie-uren heb ik?", "144 uur [1].", SUGGESTED),)

    assert not was_suggested("Kan ik vakantie-uren kopen?", kept)
