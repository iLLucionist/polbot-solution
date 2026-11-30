import json
import re
from collections import Counter
from pathlib import Path
from typing import cast

import pytest

from polbot_contracts.chunk import Chunk
from polbot_contracts.graph import Edge, Evidence, Graph, Node
from polbot_corpus.graph_view import (
    document_of,
    main,
    pair_colours,
    render_page,
    view_links,
    view_nodes,
)
from polbot_corpus.graph_view_texts import ViewChunk
from polbot_corpus.graph_view_themes import POLBOT, PURPLE_NIGHT

DOCUMENT_COLOURS = PURPLE_NIGHT.document_colours
CROSS_COLOURS = PURPLE_NIGHT.cross_colours

TEMPLATE = (
    "<style>:root { __THEME_CSS__ }</style><script>const world = __WORLD__;</script>"
    "<b>__COUNT__</b><b>__CROSS__</b><b>__SECTIONS__</b><b>__DOCUMENT_COUNT__</b>"
    "<i>__COMMIT__</i><ul>__DOCUMENTS__</ul><ul>__LEGEND__</ul>"
    "<script>const data = __DATA__;</script>"
)


def reference(source: str, target: str, words: str = "artikel 4") -> Edge:
    evidence = (Evidence(chunk_id=f"{source}-chunk", words=words),)
    return Edge(source=source, target=target, kind="refers_to", evidence=evidence)


def make_graph(*references: Edge) -> Graph:
    """Two documents: the cao with chapter 7 and section 7.1, the sabbatical with article 4."""
    nodes = (
        Node(id="cao", kind="document", label="MKZ CAO 2027–2029", aliases=("MKZ CAO",)),
        Node(id="sabbatical", kind="document", label="MKZ Sabbaticalregeling 2027–2029"),
        Node(id="cao-h7", kind="chapter", label="7", number="7"),
        Node(id="cao-s1", kind="section", label="7.1 Verlof", number="7.1"),
        Node(id="sabbatical-s1", kind="section", label="Artikel 4 Terugkeer", number="4"),
    )
    structure = (
        Edge(source="cao-h7", target="cao", kind="part_of"),
        Edge(source="cao-s1", target="cao-h7", kind="part_of"),
        Edge(source="sabbatical-s1", target="sabbatical", kind="part_of"),
    )
    return Graph(
        corpus_commit="ee7b973c0000",
        chunk_size_tokens=600,
        chunk_count=2,
        nodes=nodes,
        edges=structure + references,
    )


def page_data(page: str) -> dict[str, object]:
    match = re.search(r"const data = (.*);</script>", page)
    assert match is not None
    return json.loads(match.group(1).replace("<\\/", "</"))


def page_links(page: str) -> list[dict[str, object]]:
    return cast(list[dict[str, object]], page_data(page)["links"])


def write_build(folder: Path, graph: Graph, commit: str = "ee7b973c0000") -> list[str]:
    """Write graph.json and a corpus.jsonl of one chunk; return the options that read them."""
    chunk = Chunk(
        id="sabbatical-1",
        source_id="sabbatical",
        title="MKZ Sabbaticalregeling 2027–2029",
        section=None,
        page=None,
        content="Tekst.",
        source_url=None,
        source_file="sabbatical/sabbatical.docx",
        access=("all-employees",),
        corpus_commit=commit,
    )
    (folder / "graph.json").write_text(graph.model_dump_json(), encoding="utf-8")
    (folder / "corpus.jsonl").write_text(chunk.model_dump_json() + "\n", encoding="utf-8")
    return ["--in", str(folder / "graph.json"), "--corpus", str(folder / "corpus.jsonl")]


def test_every_node_reaches_its_document() -> None:
    graph = make_graph()

    documents = document_of(graph)

    assert documents == {
        "cao": "cao",
        "sabbatical": "sabbatical",
        "cao-h7": "cao",
        "cao-s1": "cao",
        "sabbatical-s1": "sabbatical",
    }


def test_pair_within_a_document_takes_the_document_colour() -> None:
    colours = {"cao": DOCUMENT_COLOURS[0], "sabbatical": DOCUMENT_COLOURS[1]}

    hues = pair_colours(Counter({("cao", "cao"): 3}), colours, CROSS_COLOURS)

    assert hues[("cao", "cao")] == DOCUMENT_COLOURS[0]
    assert hues[("sabbatical", "sabbatical")] == DOCUMENT_COLOURS[1]


def test_pairs_across_documents_take_cross_colours_by_count() -> None:
    colours = {"cao": DOCUMENT_COLOURS[0], "sabbatical": DOCUMENT_COLOURS[1]}
    pairs = Counter({("cao", "sabbatical"): 1, ("sabbatical", "cao"): 5})

    hues = pair_colours(pairs, colours, CROSS_COLOURS)

    assert hues[("sabbatical", "cao")] == CROSS_COLOURS[0]
    assert hues[("cao", "sabbatical")] == CROSS_COLOURS[1]


def test_hover_text_of_a_node_is_escaped() -> None:
    graph = make_graph()
    nodes = tuple(
        node.model_copy(update={"label": "<img src=x onerror=alert(1)>"})
        if node.id == "cao-s1"
        else node
        for node in graph.nodes
    )
    graph = graph.model_copy(update={"nodes": nodes})
    colours = {"cao": DOCUMENT_COLOURS[0], "sabbatical": DOCUMENT_COLOURS[1]}

    shown = {node.id: node for node in view_nodes(graph, document_of(graph), colours)}

    assert "<img" not in shown["cao-s1"].tip
    assert "&lt;img src=x onerror=alert(1)&gt;" in shown["cao-s1"].tip


def test_reference_across_documents_is_marked_cross() -> None:
    graph = make_graph(reference("sabbatical-s1", "cao-s1"), reference("cao-s1", "cao-h7"))
    documents = document_of(graph)
    hues = {
        ("cao", "cao"): DOCUMENT_COLOURS[0],
        ("sabbatical", "sabbatical"): DOCUMENT_COLOURS[1],
        ("sabbatical", "cao"): CROSS_COLOURS[0],
    }

    links = view_links(graph, documents, hues, PURPLE_NIGHT.structure_colour)
    references = [link for link in links if link.kind == "refers_to"]

    assert [(link.source, link.cross, link.colour) for link in references] == [
        ("sabbatical-s1", True, CROSS_COLOURS[0]),
        ("cao-s1", False, "rgba(76,201,240,0.4)"),
    ]


def test_page_counts_the_references_and_those_across() -> None:
    graph = make_graph(
        reference("sabbatical-s1", "cao-s1"),
        reference("sabbatical-s1", "cao"),
        reference("cao-s1", "cao-h7"),
    )

    page = render_page(graph, TEMPLATE, PURPLE_NIGHT, {})

    assert "<b>3</b><b>2</b><b>2</b><b>2</b><i>ee7b973c</i>" in page
    assert "sabbatical → cao <b>2</b>" in page


def test_closing_script_tag_in_a_label_cannot_end_the_script() -> None:
    graph = make_graph(reference("sabbatical-s1", "cao-s1", words="</script><b>artikel 7.1"))

    page = render_page(graph, TEMPLATE, PURPLE_NIGHT, {})

    assert page.count("</script>") == 2
    words = [link["words"] for link in page_links(page) if link["kind"] == "refers_to"]
    assert words == [["</script><b>artikel 7.1"]]


def test_other_kinds_are_left_out() -> None:
    graph = make_graph(reference("sabbatical-s1", "cao-s1"))
    concept = Node(id="c-sabbatical", kind="concept", label="sabbatical")
    about = Edge(source="c-sabbatical", target="sabbatical-s1", kind="about")
    graph = graph.model_copy(
        update={"nodes": (*graph.nodes, concept), "edges": (*graph.edges, about)}
    )

    page = render_page(graph, TEMPLATE, PURPLE_NIGHT, {})

    assert "c-sabbatical" not in str(page_data(page)["nodes"])
    assert {link["kind"] for link in page_links(page)} == {"part_of", "refers_to"}


def test_tool_writes_the_page(tmp_path: Path) -> None:
    options = write_build(tmp_path, make_graph(reference("sabbatical-s1", "cao-s1")))
    out = tmp_path / "build" / "graph-view.html"

    code = main([*options, "--out", str(out)])

    page = out.read_text(encoding="utf-8")
    assert code == 0
    assert "CORPUS ee7b973c" in page
    assert re.search(r"__[A-Z_]+__", page) is None


def test_style_sets_the_colours_of_the_page() -> None:
    graph = make_graph(reference("sabbatical-s1", "cao-s1"))

    page = render_page(graph, TEMPLATE, POLBOT, {})

    assert "--accent: 75, 165, 82;" in page
    assert '"gridCentre": "#4ba552"' in page
    assert POLBOT.cross_colours[0] in page


def test_style_sets_the_glow_of_the_world() -> None:
    page = render_page(make_graph(), TEMPLATE, POLBOT, {})

    assert '"bloomStrength": 0.6, "bloomThreshold": 0.15' in page


def test_page_takes_the_polbot_style_without_the_option(tmp_path: Path) -> None:
    options = write_build(tmp_path, make_graph())
    out = tmp_path / "graph-view.html"

    main([*options, "--out", str(out)])

    assert "--accent: 75, 165, 82;" in out.read_text(encoding="utf-8")


def test_style_option_picks_purple_night(tmp_path: Path) -> None:
    options = write_build(tmp_path, make_graph())
    out = tmp_path / "graph-view.html"

    main([*options, "--out", str(out), "--style", "purple-night"])

    assert "--accent: 76, 201, 240;" in out.read_text(encoding="utf-8")


def test_missing_graph_file_exits_with_one(tmp_path: Path) -> None:
    out = tmp_path / "graph-view.html"
    corpus = str(tmp_path / "corpus.jsonl")

    code = main(["--in", str(tmp_path / "graph.json"), "--corpus", corpus, "--out", str(out)])

    assert code == 1
    assert not out.exists()


def test_broken_corpus_file_exits_with_one_without_quoting_it(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    options = write_build(tmp_path, make_graph())
    (tmp_path / "corpus.jsonl").write_text('{"id": "sabbatical-1", "content": "geheime tekst"}\n')

    code = main([*options, "--out", str(tmp_path / "graph-view.html")])

    assert code == 1
    assert "geheime tekst" not in capsys.readouterr().err


def test_corpus_of_another_build_exits_with_one(tmp_path: Path) -> None:
    options = write_build(tmp_path, make_graph(), commit="12c5cc8")
    out = tmp_path / "graph-view.html"

    code = main([*options, "--out", str(out)])

    assert code == 1
    assert not out.exists()


def test_reference_carries_the_chunks_of_its_evidence() -> None:
    graph = make_graph(reference("sabbatical-s1", "cao-s1"))
    hues = {("sabbatical", "cao"): CROSS_COLOURS[0]}

    links = view_links(graph, document_of(graph), hues, PURPLE_NIGHT.structure_colour)

    assert [link.chunks for link in links if link.kind == "refers_to"] == [("sabbatical-s1-chunk",)]


def test_page_holds_the_texts_of_the_sections() -> None:
    texts = {"sabbatical-s1": (ViewChunk(id="sabbatical-4", text="De werknemer keert terug."),)}

    page = render_page(make_graph(), TEMPLATE, PURPLE_NIGHT, texts)

    assert page_data(page)["texts"] == {
        "sabbatical-s1": [{"id": "sabbatical-4", "text": "De werknemer keert terug."}]
    }


def test_closing_script_tag_in_a_chunk_text_cannot_end_the_script() -> None:
    texts = {"sabbatical-s1": (ViewChunk(id="sabbatical-4", text="zie </script> hier"),)}

    page = render_page(make_graph(), TEMPLATE, PURPLE_NIGHT, texts)

    assert page.count("</script>") == 2
