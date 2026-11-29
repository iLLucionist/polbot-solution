import pytest

from polbot.services.citations import (
    check_citations,
    cited_numbers,
    sentences,
    without_citations,
)
from polbot_contracts.audit_event import CitationCounts


def test_numbers_of_offered_fragments_are_valid() -> None:
    check = check_citations("De proeftijd duurt twee maanden [1]. Daarna volgt een gesprek [3].", 3)

    assert check.valid == (1, 3)
    assert check.invalid == ()


def test_numbers_outside_the_offered_fragments_are_invalid() -> None:
    check = check_citations("Eerst [0]. Dan [2]. Dan [4].", 3)

    assert check.valid == (2,)
    assert check.invalid == (0, 4)


def test_each_number_counts_once() -> None:
    check = check_citations("Eerst [1]. Dan weer [1]. En [9]. En weer [9].", 2)

    assert check.counts == CitationCounts(valid=1, invalid=1, coverage=0.5)


def test_several_numbers_in_one_pair_of_brackets_are_read() -> None:
    assert cited_numbers("Zo staat het in beide [1, 3] en [2,4].") == {1, 2, 3, 4}


def test_answer_without_citations_has_no_numbers_and_zero_coverage() -> None:
    check = check_citations("De proeftijd duurt twee maanden.", 3)

    assert (check.valid, check.invalid, check.coverage) == ((), (), 0.0)


def test_empty_answer_has_zero_coverage() -> None:
    assert check_citations("", 3).coverage == 0.0


def test_coverage_is_the_share_of_sentences_with_a_valid_citation() -> None:
    answer = "Eerst dit [1]. Dan dat. En ook dit [2]! Klopt dat? Ja [1][2]."

    check = check_citations(answer, 2)

    assert check.coverage == pytest.approx(3 / 5)


def test_invalid_citation_does_not_count_for_coverage() -> None:
    check = check_citations("Eerst dit [1]. Dan dat [7].", 2)

    assert check.coverage == pytest.approx(1 / 2)


def test_citation_after_the_full_stop_belongs_to_its_sentence() -> None:
    found = sentences("Dat is zo. [1] Daarna komt het gesprek. [2][3] Klaar.")

    assert found == ("Dat is zo. [1]", "Daarna komt het gesprek. [2][3]", "Klaar.")


def test_thousands_separator_does_not_end_a_sentence() -> None:
    found = sentences("De vergoeding is € 1.250,00 per maand [2]. Dat is bruto.")

    assert found == ("De vergoeding is € 1.250,00 per maand [2].", "Dat is bruto.")


def test_every_line_is_a_sentence() -> None:
    found = sentences("Vergoedingen:\n- fiets [1]\n\n- trein [2]")

    assert found == ("Vergoedingen:", "- fiets [1]", "- trein [2]")


def test_citation_numbers_are_removed_from_a_text() -> None:
    text = without_citations("De proeftijd duurt twee maanden [1]. Daarna een gesprek [2][3].")

    assert text == "De proeftijd duurt twee maanden. Daarna een gesprek."


def test_several_numbers_in_one_pair_of_brackets_are_removed() -> None:
    text = without_citations("Zo staat het in beide [1, 3] en verder [2,4].")

    assert text == "Zo staat het in beide en verder."


def test_text_without_citations_stays_as_it_is() -> None:
    text = "Twee maanden.\n\nWat verder geldt:\n- een gesprek na een maand"

    assert without_citations(text) == text
