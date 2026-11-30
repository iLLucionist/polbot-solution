import pytest

from polbot_contracts.chunk import Chunk
from polbot_contracts.graph import Graph, Node
from polbot_corpus.graph_view_texts import ViewChunk, chunk_text, section_texts


def make_chunk(chunk_id: str, section: str | None, content: str, commit: str = "ee7b973c") -> Chunk:
    return Chunk(
        id=chunk_id,
        source_id="sabbatical",
        title="MKZ Sabbaticalregeling 2027–2029",
        section=section,
        page=None,
        content=content,
        source_url=None,
        source_file="sabbatical/sabbatical.docx",
        access=("all-employees",),
        corpus_commit=commit,
    )


def make_graph(*chunk_ids: str) -> Graph:
    nodes = (
        Node(id="sabbatical", kind="document", label="MKZ Sabbaticalregeling 2027–2029"),
        Node(id="sabbatical-s1", kind="section", label="Artikel 4 Terugkeer", chunk_ids=chunk_ids),
    )
    return Graph(
        corpus_commit="ee7b973c", chunk_size_tokens=600, chunk_count=2, nodes=nodes, edges=()
    )


def test_heading_line_is_left_out_of_a_chunk_text() -> None:
    chunk = make_chunk(
        "sabbatical-4", "Artikel 4 Terugkeer", "Artikel 4 Terugkeer\nDe werknemer keert terug."
    )

    text = chunk_text(chunk)

    assert text == "De werknemer keert terug."


def test_chunk_without_a_heading_keeps_its_text() -> None:
    chunk = make_chunk("sabbatical-1", None, "MKZ Sabbaticalregeling\nInleiding.")

    text = chunk_text(chunk)

    assert text == "MKZ Sabbaticalregeling\nInleiding."


def test_texts_of_a_section_follow_the_order_of_its_chunks() -> None:
    chunks = [
        make_chunk("sabbatical-5", "Artikel 4 Terugkeer", "Artikel 4 Terugkeer\nTweede deel."),
        make_chunk("sabbatical-4", "Artikel 4 Terugkeer", "Artikel 4 Terugkeer\nEerste deel."),
    ]

    texts = section_texts(make_graph("sabbatical-4", "sabbatical-5"), chunks)

    assert texts == {
        "sabbatical-s1": (
            ViewChunk(id="sabbatical-4", text="Eerste deel."),
            ViewChunk(id="sabbatical-5", text="Tweede deel."),
        )
    }


def test_chunks_of_another_corpus_commit_fail() -> None:
    chunks = [make_chunk("sabbatical-4", None, "Tekst.", commit="12c5cc8")]

    with pytest.raises(ValueError, match="12c5cc8"):
        section_texts(make_graph("sabbatical-4"), chunks)


def test_section_naming_a_chunk_that_is_missing_fails() -> None:
    chunks = [make_chunk("sabbatical-4", None, "Tekst.")]

    with pytest.raises(ValueError, match="sabbatical-s1"):
        section_texts(make_graph("sabbatical-4", "sabbatical-9"), chunks)
