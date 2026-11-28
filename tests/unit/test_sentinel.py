from polbot.generation.sentinel import check_sentinel


def test_answer_starting_with_the_sentinel_is_the_sentinel() -> None:
    assert check_sentinel("[[ONVOLDOENDE]]") == "sentinel"


def test_leading_whitespace_before_the_sentinel_is_ignored() -> None:
    assert check_sentinel("\n  [[ONVOLDOENDE]] en meer") == "sentinel"


def test_start_of_the_sentinel_is_undecided() -> None:
    checks = [check_sentinel(""), check_sentinel(" "), check_sentinel("[[ONVOL")]

    assert checks == ["undecided", "undecided", "undecided"]


def test_text_that_cannot_become_the_sentinel_is_an_answer() -> None:
    checks = [check_sentinel("De proeftijd"), check_sentinel("[1] De"), check_sentinel("[[ONVOLX")]

    assert checks == ["answer", "answer", "answer"]


def test_sentinel_later_in_the_text_is_an_answer() -> None:
    assert check_sentinel("Het antwoord: [[ONVOLDOENDE]]") == "answer"
