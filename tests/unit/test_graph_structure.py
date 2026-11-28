import re
from urllib.parse import quote

import pytest
from pydantic import ValidationError

from polbot_contracts.chunk import Chunk
from polbot_contracts.graph import Edge, Node
from polbot_corpus.graph_structure import Structure, build_structure, heading_number

TITLES = {
    "cao": "MKZ CAO 2027–2029",
    "mobiliteitsregeling": "MKZ Mobiliteitsregeling 2027–2029",
    "sabbatical": "MKZ Sabbaticalregeling 2027–2029",
}


def make_chunks(*parts: tuple[str, str | None, str]) -> list[Chunk]:
    """Chunks of (source_id, heading, body), numbered per document, the heading as first line."""
    chunks: list[Chunk] = []
    for source_id, heading, body in parts:
        number = sum(1 for chunk in chunks if chunk.source_id == source_id) + 1
        chunks.append(
            Chunk(
                id=f"{source_id}-{number}",
                source_id=source_id,
                title=TITLES[source_id],
                section=heading,
                page=None,
                content=f"{heading}\n{body}" if heading else body,
                source_url=None,
                source_file=f"{source_id}/{source_id}.docx",
                access=("all-employees",),
                corpus_commit="12c5cc8",
            )
        )
    return chunks


# A small corpus in the forms of the real one: cao articles with chapters, two regulations.
CAO = [
    ("cao", None, "COLLECTIEVE ARBEIDSOVEREENKOMST"),
    ("cao", "1.2 Begrippen en uitleg", "Dienstjaren tellen vanaf de indiensttreding."),
    ("cao", "7.11 Kortdurend zorgverlof", "Zorgverlof wordt betaald."),
    ("cao", "7.12 Ouderschapsverlof", "Ouderschapsverlof is deels betaald."),
    ("cao", "7.13 Langdurend zorgverlof", "Langdurend zorgverlof is onbetaald."),
    ("cao", "7.15 Sabbatical en ander onbetaald verlof", "Een sabbatical duurt tot zes maanden."),
    ("cao", "18.5 Aanbod van een passende functie", "De werkgever doet een aanbod."),
    ("cao", "VII.1 Werkprogramma gedurende de looptijd", "Partijen maken een programma."),
]
MOBILITY = [
    ("mobiliteitsregeling", "Artikel 3 Categorieën, cashoptie en reiskosten", "De toeslag."),
    ("mobiliteitsregeling", "Artikel 14 Schade en ongeval", "De bestuurder meldt schade."),
    ("mobiliteitsregeling", "Artikel 17 Afwezigheid en wijziging van de aanspraak", "Verlof."),
]
SABBATICAL = [
    ("sabbatical", "Artikel 2 Duur en voorwaarden", "Ten hoogste zes maanden."),
    ("sabbatical", "Artikel 3 Aanvraag en beslissing", "De werknemer vraagt aan."),
]


def structure_with(source_id: str, heading: str, body: str) -> Structure:
    return build_structure(make_chunks(*CAO, *MOBILITY, *SABBATICAL, (source_id, heading, body)))


def node_labelled(structure: Structure, label: str) -> Node:
    return next(node for node in structure.nodes if node.label == label)


def references_from(structure: Structure, heading: str) -> list[str]:
    source = node_labelled(structure, heading).id
    labels = {node.id: node.label for node in structure.nodes}
    return [
        labels[edge.target]
        for edge in structure.edges
        if edge.kind == "refers_to" and edge.source == source
    ]


def test_chunks_of_one_section_form_one_node() -> None:
    chunks = make_chunks(
        ("cao", "7.12 Ouderschapsverlof", "Eerste deel."),
        ("cao", "7.12 Ouderschapsverlof", "Tweede deel."),
    )

    structure = build_structure(chunks)

    sections = [node for node in structure.nodes if node.kind == "section"]
    assert [(node.id, node.chunk_ids) for node in sections] == [("cao-s1", ("cao-1", "cao-2"))]


def test_chunks_without_a_heading_form_one_section_per_document() -> None:
    chunks = make_chunks(
        ("cao", None, "Titelblad."),
        ("cao", None, "Preambule."),
        ("sabbatical", None, "Titelblad."),
    )

    structure = build_structure(chunks)

    sections = [node for node in structure.nodes if node.kind == "section"]
    assert [(node.id, node.number, node.chunk_ids) for node in sections] == [
        ("cao-s1", None, ("cao-1", "cao-2")),
        ("sabbatical-s1", None, ("sabbatical-1",)),
    ]


@pytest.mark.parametrize(
    ("heading", "number"),
    [
        ("Artikel 17 Afwezigheid en wijziging van de aanspraak", "17"),
        ("7.12 Ouderschapsverlof", "7.12"),
        ("VII.1 Werkprogramma gedurende de looptijd", "VII.1"),
        ("Bruto maandsalarissen per 1 januari 2027", None),
        (None, None),
    ],
)
def test_section_number_is_read_from_the_heading(heading: str | None, number: str | None) -> None:
    assert heading_number(heading) == number


def test_numbered_sections_belong_to_their_chapter() -> None:
    structure = build_structure(make_chunks(*CAO, *MOBILITY))

    part_of = {(edge.source, edge.target) for edge in structure.edges if edge.kind == "part_of"}
    chapters = [(node.id, node.label) for node in structure.nodes if node.kind == "chapter"]
    assert chapters == [("cao-h1", "1"), ("cao-h7", "7"), ("cao-h18", "18"), ("cao-hvii", "VII")]
    assert ("cao-s4", "cao-h7") in part_of
    assert ("cao-s8", "cao-hvii") in part_of


def test_every_section_reaches_its_document() -> None:
    structure = build_structure(make_chunks(*CAO, *MOBILITY))

    part_of = dict((edge.source, edge.target) for edge in structure.edges if edge.kind == "part_of")
    sections = [node.id for node in structure.nodes if node.kind == "section"]
    reached = {section: part_of.get(part_of[section], part_of[section]) for section in sections}
    assert reached["cao-s1"] == "cao"
    assert reached["cao-s4"] == "cao"
    assert reached["mobiliteitsregeling-s1"] == "mobiliteitsregeling"


def test_reference_with_a_regulation_name_crosses_documents() -> None:
    body = "Voor de toeslag geldt artikel 3 van de MKZ Mobiliteitsregeling."

    structure = structure_with("sabbatical", "Artikel 6 Leaseauto", body)

    assert references_from(structure, "Artikel 6 Leaseauto") == [
        "Artikel 3 Categorieën, cashoptie en reiskosten"
    ]


def test_regulation_name_before_the_numbers_counts_too() -> None:
    body = "MKZ-bepalingen MKZ CAO, artikelen 1.2 en 7.15."

    structure = structure_with("sabbatical", "Grondslag en bronnen", body)

    assert references_from(structure, "Grondslag en bronnen") == [
        "1.2 Begrippen en uitleg",
        "7.15 Sabbatical en ander onbetaald verlof",
    ]


def test_reference_without_a_name_prefers_its_own_document() -> None:
    body = "Over de aanvraag beslist de werkgever volgens artikel 3."

    structure = structure_with("sabbatical", "Artikel 12 Terugkeer", body)

    assert references_from(structure, "Artikel 12 Terugkeer") == [
        "Artikel 3 Aanvraag en beslissing"
    ]


def test_reference_without_a_name_finds_the_one_other_document() -> None:
    body = "Het aanbod volgt artikel 18.5."

    structure = structure_with("sabbatical", "Artikel 12 Terugkeer", body)

    assert references_from(structure, "Artikel 12 Terugkeer") == [
        "18.5 Aanbod van een passende functie"
    ]


@pytest.mark.parametrize("words", ["artikelen 7.11 tot en met 7.13", "artikelen 7.11–7.13"])
def test_range_refers_to_the_articles_in_between(words: str) -> None:
    structure = structure_with("cao", "7.14 Rouwverlof", f"Voor betaling bij de {words} geldt dit.")

    assert references_from(structure, "7.14 Rouwverlof") == [
        "7.11 Kortdurend zorgverlof",
        "7.12 Ouderschapsverlof",
        "7.13 Langdurend zorgverlof",
    ]


def test_two_articles_in_one_reference_give_two_edges() -> None:
    body = "Voor de leaseauto gelden de artikelen 3 en 17 van de MKZ Mobiliteitsregeling."

    structure = structure_with("sabbatical", "Artikel 6 Leaseauto", body)

    assert references_from(structure, "Artikel 6 Leaseauto") == [
        "Artikel 3 Categorieën, cashoptie en reiskosten",
        "Artikel 17 Afwezigheid en wijziging van de aanspraak",
    ]


@pytest.mark.parametrize(
    "words",
    ["artikel 7.12 lid 6", "artikel 7.12, tweede lid, MKZ CAO", "artikel 7.12 lid 1, eerste zin,"],
)
def test_paragraph_number_is_dropped(words: str) -> None:
    structure = structure_with("sabbatical", "Artikel 7 Salaris", f"Hiervoor geldt {words} ook.")

    assert references_from(structure, "Artikel 7 Salaris") == ["7.12 Ouderschapsverlof"]


def test_heading_line_in_the_text_is_no_reference() -> None:
    body = "Dit geldt voor iedereen.\nHOOFDSTUK 7\nBijlage VII Werkprogramma van cao-partijen 65"

    structure = structure_with("cao", "1.3 Ondernemingen", body)

    assert references_from(structure, "1.3 Ondernemingen") == []
    assert structure.unresolved == ()


def test_reference_to_a_chapter_points_at_the_chapter() -> None:
    body = "De toeslag volgt het betalingspercentage van hoofdstuk 7 en bijlage VII."

    structure = structure_with("mobiliteitsregeling", "Artikel 9 Verlof", body)

    assert references_from(structure, "Artikel 9 Verlof") == ["7", "VII"]


def test_reference_to_a_law_is_unresolved_even_if_the_number_exists() -> None:
    body = (
        "De verplichting uit artikel 14 van de Wet op de collectieve arbeidsovereenkomst "
        "en artikel 7:661 BW gelden."
    )

    structure = structure_with("mobiliteitsregeling", "Artikel 1 Werkingssfeer", body)

    assert references_from(structure, "Artikel 1 Werkingssfeer") == []
    assert [item.words for item in structure.unresolved] == [
        "artikel 14 van de Wet",
        "artikel 7:661 BW",
    ]


def test_reference_to_another_cao_is_unresolved() -> None:
    body = (
        "Artikel 17 van de cao MKZ 2026 is gebruikt als vergelijking.\n"
        "MKZ · cao 2026, artikel 17 over reiskosten."
    )

    structure = structure_with("mobiliteitsregeling", "Uitvoering en bronnen", body)

    assert references_from(structure, "Uitvoering en bronnen") == []
    assert [item.words for item in structure.unresolved] == [
        "Artikel 17 van de cao MKZ",
        "MKZ · cao 2026, artikel 17",
    ]


def test_regulation_named_without_article_gives_an_edge_to_the_document() -> None:
    body = "De leaseauto blijft geregeld in de MKZ Mobiliteitsregeling."

    structure = structure_with("sabbatical", "Artikel 6 Leaseauto", body)

    assert references_from(structure, "Artikel 6 Leaseauto") == [
        "MKZ Mobiliteitsregeling 2027–2029"
    ]


def test_heading_of_a_chunk_is_no_reference_to_itself() -> None:
    chunks = make_chunks(*MOBILITY, ("sabbatical", "Artikel 3 Aanvraag", "Zie hierboven."))

    structure = build_structure(chunks)

    assert [edge for edge in structure.edges if edge.kind == "refers_to"] == []
    assert structure.unresolved == ()


def test_ids_are_safe_in_a_url() -> None:
    structure = build_structure(make_chunks(*CAO, *MOBILITY, *SABBATICAL))

    ids = [node.id for node in structure.nodes]
    assert all(
        re.fullmatch(r"[a-z0-9-]+", node_id) and quote(node_id) == node_id for node_id in ids
    )
    with pytest.raises(ValidationError):
        Edge(source="cao 7.12", target="cao-h7", kind="part_of")


def test_structure_is_the_same_on_a_second_run() -> None:
    chunks = make_chunks(*CAO, *MOBILITY, *SABBATICAL, ("sabbatical", "Artikel 6", "artikel 18.5"))

    first, second = build_structure(chunks), build_structure(chunks)

    assert (first.nodes, first.edges, first.unresolved) == (
        second.nodes,
        second.edges,
        second.unresolved,
    )
