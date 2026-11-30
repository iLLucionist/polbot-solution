from polbot_contracts.chunk import Chunk
from polbot_eval.benchmark.places import chunks_holding, folded, key_point_chunks, unplaced
from polbot_eval.benchmark.questions import BenchmarkQuestion, KeyPoint, Place


def make_chunk(
    chunk_id: str, content: str, source_id: str = "cao", section: str | None = None
) -> Chunk:
    return Chunk(
        id=chunk_id,
        source_id=source_id,
        title="Cao",
        section=section,
        page=None,
        content=content,
        source_url=None,
        source_file="cao.docx",
        access=("all-employees",),
        corpus_commit="ee7b973c",
    )


def make_question(*places: tuple[Place, ...]) -> BenchmarkQuestion:
    return BenchmarkQuestion(
        id="N1",
        part="test",
        origin="with_corpus",
        kind="exception",
        question="Vraag?",
        search_question="Vraag?",
        turns=(),
        expected_outcomes=("answered",),
        key_points=tuple(
            KeyPoint(text=f"punt {n}", places=found) for n, found in enumerate(places)
        ),
        not_in_answer=(),
        expected_sections=(),
        located=True,
    )


def test_quote_is_found_regardless_of_whitespace_case_and_quotation_marks() -> None:
    chunk = make_chunk("cao-1", "De werknemer krijgt   ‘bijzonder’\nverlof bij Overlijden.")
    place = Place(source_id="cao", quote="krijgt 'bijzonder' verlof bij overlijden")

    assert chunks_holding(place, [chunk]) == {"cao-1"}


def test_heading_line_does_not_hold_a_place() -> None:
    chunk = make_chunk(
        "cao-1",
        "7.6 Bijzonder betaald verlof\nDe werknemer krijgt verlof.",
        section="7.6 Bijzonder betaald verlof",
    )

    assert (
        chunks_holding(Place(source_id="cao", quote="bijzonder betaald verlof"), [chunk]) == set()
    )


def test_place_of_another_document_is_not_found() -> None:
    chunk = make_chunk("sabbatical-1", "De werknemer krijgt verlof.", source_id="sabbatical")

    assert chunks_holding(Place(source_id="cao", quote="werknemer krijgt verlof"), [chunk]) == set()


def test_quote_across_a_chunk_border_is_unplaced() -> None:
    chunks = [
        make_chunk("cao-1", "De werknemer krijgt"),
        make_chunk("cao-2", "verlof bij overlijden."),
    ]
    place = Place(source_id="cao", quote="krijgt verlof")

    assert unplaced([make_question((place,))], chunks) == (("N1", 1, place),)


def test_every_quote_in_a_chunk_leaves_nothing_unplaced() -> None:
    chunks = [make_chunk("cao-1", "De werknemer krijgt verlof.")]

    assert (
        unplaced(
            [make_question((Place(source_id="cao", quote="werknemer krijgt verlof"),))], chunks
        )
        == ()
    )


def test_key_point_gets_the_chunks_of_all_its_places() -> None:
    chunks = [
        make_chunk("cao-1", "Proeftijd van één maand."),
        make_chunk("cao-2", "Twee maanden bij een vast contract."),
    ]
    first = (
        Place(source_id="cao", quote="van één maand"),
        Place(source_id="cao", quote="een vast contract"),
    )
    second = (Place(source_id="cao", quote="niet in de tekst"),)

    assert key_point_chunks(make_question(first, second), chunks) == (
        frozenset({"cao-1", "cao-2"}),
        frozenset(),
    )


def test_folded_text_has_single_spaces_and_lower_case() -> None:
    assert folded("  Ten  Hoogste\n“één” maand ") == 'ten hoogste "één" maand'


def test_quote_of_fewer_than_three_words_holds_nothing() -> None:
    chunk = make_chunk("cao-1", "De werkgever betaalt.")

    assert chunks_holding(Place(source_id="cao", quote="de werkgever"), [chunk]) == set()
    assert chunks_holding(Place(source_id="cao", quote=""), [chunk]) == set()


def test_quote_in_two_overlapping_chunks_is_held_by_both() -> None:
    chunks = [
        make_chunk("cao-1", "Begin. Twee maanden bij een vast contract."),
        make_chunk("cao-2", "Twee maanden bij een vast contract. Einde."),
    ]

    assert chunks_holding(
        Place(source_id="cao", quote="twee maanden bij een vast contract"), chunks
    ) == {"cao-1", "cao-2"}


def test_kinds_of_dash_count_as_one() -> None:
    chunk = make_chunk("cao-1", "De MKZ CAO 2027–2029 geldt.")

    assert chunks_holding(Place(source_id="cao", quote="MKZ CAO 2027-2029"), [chunk]) == {"cao-1"}
