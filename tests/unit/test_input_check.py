from polbot.services.input_check import check_input

ALLOWED = ("teams_personal", "http")


def test_question_in_an_allowed_channel_passes() -> None:
    refusal = check_input("teams_personal", "Hoe lang duurt de proeftijd?", ALLOWED, 2000)

    assert refusal is None


def test_whitespace_only_has_no_text() -> None:
    refusal = check_input("teams_personal", " \n\t ", ALLOWED, 2000)

    assert refusal == "no_text"


def test_question_of_exactly_the_maximum_passes() -> None:
    refusal = check_input("teams_personal", "a" * 10, ALLOWED, 10)

    assert refusal is None


def test_whitespace_around_the_question_does_not_count_for_the_length() -> None:
    refusal = check_input("teams_personal", "  " + "a" * 10 + "\n", ALLOWED, 10)

    assert refusal is None


def test_channel_is_checked_before_the_text() -> None:
    refusal = check_input("teams_group", "", ALLOWED, 2000)

    assert refusal == "unsupported_scope"
