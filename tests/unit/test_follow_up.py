import pytest

from polbot.generation.follow_up import (
    FOLLOW_UP_MARKER,
    answer_text,
    follow_up_questions,
    visible_text,
)

ANSWER = "De proeftijd duurt twee maanden [1]."
QUESTIONS = ("Wanneer eindigt de proeftijd?", "Kan de proeftijd worden verlengd?")
MODEL_TEXT = f"{ANSWER}\n\n{FOLLOW_UP_MARKER}\n{QUESTIONS[0]}\n{QUESTIONS[1]}\n"


def test_answer_text_is_the_text_before_the_marker() -> None:
    assert answer_text(MODEL_TEXT) == ANSWER


def test_answer_text_without_a_marker_is_the_whole_text_without_trailing_whitespace() -> None:
    assert answer_text(f"{ANSWER}\n\n") == ANSWER


def test_answer_text_ends_at_the_first_marker() -> None:
    text = f"{ANSWER}{FOLLOW_UP_MARKER}a{FOLLOW_UP_MARKER}b"

    assert answer_text(text) == ANSWER


@pytest.mark.parametrize("tail", ["[", "[[", "[[VERV", "[[VERVOLGVRAGEN]"])
def test_end_that_can_still_become_the_marker_is_held_back(tail: str) -> None:
    assert visible_text(f"{ANSWER}\n\n{tail}") == ANSWER


def test_trailing_whitespace_is_held_back() -> None:
    assert visible_text(f"{ANSWER} \n") == ANSWER


def test_bracket_that_became_a_citation_is_released() -> None:
    assert visible_text("De proeftijd duurt twee maanden [1") == (
        "De proeftijd duurt twee maanden [1"
    )


def test_bracket_that_is_no_start_of_the_marker_is_not_held_back() -> None:
    assert visible_text("Zie [[1]]") == "Zie [[1]]"


def test_visible_text_with_the_marker_is_the_answer_text() -> None:
    assert visible_text(MODEL_TEXT) == ANSWER


def test_visible_text_of_every_cut_holds_no_block_and_grows_with_the_text() -> None:
    shown_before = ""

    for cut in range(len(MODEL_TEXT) + 1):
        shown = visible_text(MODEL_TEXT[:cut])

        assert FOLLOW_UP_MARKER not in shown
        assert not any(question in shown for question in QUESTIONS)
        assert shown.startswith(shown_before)
        shown_before = shown


def test_questions_are_read_one_per_line() -> None:
    assert follow_up_questions(MODEL_TEXT, limit=3, max_chars=100) == QUESTIONS


@pytest.mark.parametrize("mark", ["- ", "* ", "• ", "1. ", "2) "])
def test_list_mark_in_front_of_a_question_is_removed(mark: str) -> None:
    text = f"{ANSWER}\n{FOLLOW_UP_MARKER}\n{mark}{QUESTIONS[0]}"

    assert follow_up_questions(text, limit=3, max_chars=100) == (QUESTIONS[0],)


def test_number_that_is_part_of_a_question_stays() -> None:
    text = f"{FOLLOW_UP_MARKER}\n1.5 dagen verlof, mag dat?"

    assert follow_up_questions(text, limit=3, max_chars=100) == ("1.5 dagen verlof, mag dat?",)


def test_empty_too_long_and_repeated_lines_are_dropped() -> None:
    text = "\n".join(
        [FOLLOW_UP_MARKER, "", QUESTIONS[0], "  ", "x" * 101, f"- {QUESTIONS[0]}", QUESTIONS[1]]
    )

    assert follow_up_questions(text, limit=3, max_chars=100) == QUESTIONS


def test_question_of_exactly_the_maximum_length_stays() -> None:
    text = f"{FOLLOW_UP_MARKER}\n{'x' * 100}"

    assert follow_up_questions(text, limit=3, max_chars=100) == ("x" * 100,)


def test_at_most_the_limit_in_the_order_given() -> None:
    assert follow_up_questions(MODEL_TEXT, limit=1, max_chars=100) == (QUESTIONS[0],)


def test_limit_of_zero_gives_none() -> None:
    assert follow_up_questions(MODEL_TEXT, limit=0, max_chars=100) == ()


def test_text_without_a_marker_gives_none() -> None:
    assert follow_up_questions(f"{ANSWER}\n{QUESTIONS[0]}", limit=3, max_chars=100) == ()
