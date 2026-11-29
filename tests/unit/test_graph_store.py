from pathlib import Path

from polbot.retrieval.graph_store import load_graph
from polbot_contracts.graph import Edge, Graph, Node


def test_graph_file_is_read_into_the_graph(tmp_path: Path) -> None:
    graph = Graph(
        corpus_commit="abc1234",
        chunk_size_tokens=512,
        chunk_count=1,
        nodes=(
            Node(id="mob", kind="document", label="MKZ Mobiliteitsregeling"),
            Node(id="mob-s1", kind="section", label="Artikel 3", chunk_ids=("mob-1",)),
        ),
        edges=(Edge(source="mob-s1", target="mob", kind="part_of"),),
    )
    path = tmp_path / "graph.json"
    path.write_text(graph.model_dump_json(indent=2), encoding="utf-8")

    loaded = load_graph(path)

    assert loaded == graph
