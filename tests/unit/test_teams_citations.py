from tests.chat_turn import CAO

from polbot.channels.teams.citations import (
    citation_abstract,
    citation_name,
    first_citations,
    shorten,
)
from polbot.models.chat import Citation


def source(number: int) -> Citation:
    return Citation(
        number=number,
        title=CAO.title,
        section=CAO.section,
        page=None,
        content=CAO.content,
        url="https://intranet.example/cao",
    )


def test_text_within_the_limit_stays_as_it_is() -> None:
    assert shorten("twee maanden", 12) == "twee maanden"


def test_text_over_the_limit_is_cut_and_ends_with_an_ellipsis() -> None:
    assert shorten("twee maanden", 8) == "twee ma…"


def test_cut_text_loses_the_space_before_the_ellipsis() -> None:
    assert shorten("twee maanden", 6) == "twee…"


def test_name_of_a_source_with_a_section() -> None:
    assert citation_name("CAO", "2.5 Proeftijd", None) == "CAO – 2.5 Proeftijd"


def test_name_of_a_source_with_a_page() -> None:
    assert citation_name("Verlofregeling", None, 4) == "Verlofregeling – p. 4"


def test_name_of_a_source_with_neither_is_its_title() -> None:
    assert citation_name("Verlofregeling", None, None) == "Verlofregeling"


def test_name_of_a_source_with_both_takes_the_section() -> None:
    assert citation_name("CAO", "2.5 Proeftijd", 12) == "CAO – 2.5 Proeftijd"


def test_too_long_title_is_shortened_and_the_section_stays() -> None:
    title = "Regeling " + "mobiliteit en bereikbaarheid " * 4

    name = citation_name(title, "3.2 Leaseauto", None)

    assert len(name) == 80
    assert name.startswith("Regeling mobiliteit")
    assert name.endswith("… – 3.2 Leaseauto")


def test_too_long_title_without_section_is_shortened_to_80_characters() -> None:
    name = citation_name("t" * 200, None, None)

    assert (len(name), name[-1]) == (80, "…")


def test_section_that_fills_the_name_is_cut_itself() -> None:
    name = citation_name("CAO", "s" * 200, None)

    assert (len(name), name[-1]) == (80, "…")


def test_abstract_is_the_start_of_the_chunk_text_on_one_line() -> None:
    assert citation_abstract("De proeftijd\n\nduurt  twee maanden.") == (
        "De proeftijd duurt twee maanden."
    )


def test_abstract_is_at_most_160_characters() -> None:
    abstract = citation_abstract("woord " * 100)

    assert (len(abstract), abstract[-1]) == (160, "…")


def test_at_most_20_sources_are_kept_the_lowest_numbers_first() -> None:
    sources = tuple(source(number) for number in range(25, 0, -1))

    kept = first_citations(sources)

    assert [citation.number for citation in kept] == list(range(1, 21))


def test_fewer_than_20_sources_are_all_kept() -> None:
    sources = (source(5), source(2))

    assert [citation.number for citation in first_citations(sources)] == [2, 5]
