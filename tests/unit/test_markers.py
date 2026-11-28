from polbot.generation.markers import remove_markers


def test_opening_and_closing_tags_are_removed() -> None:
    text = remove_markers("a<turns>b</turns>c", ("turns", "question"))

    assert text == "abc"


def test_tags_are_removed_whatever_their_case_and_spaces() -> None:
    text = remove_markers("a< QUESTION >b</ Turns >c", ("turns", "question"))

    assert text == "abc"


def test_removing_a_marker_cannot_form_a_new_one() -> None:
    text = remove_markers("a<frag</fragments>ments>b", ("fragments", "question"))

    assert text == "ab"


def test_tags_with_other_names_stay() -> None:
    text = remove_markers("<fragments>a</question>", ("turns",))

    assert text == "<fragments>a</question>"
