import json
from pathlib import Path

from polbot_contracts.chunk import Chunk
from polbot_contracts.graph import Graph
from polbot_corpus.graph_build import main


def write_corpus(folder: Path) -> Path:
    chunk = Chunk(
        id="sabbatical-1",
        source_id="sabbatical",
        title="MKZ Sabbaticalregeling 2027–2029",
        section="Artikel 1 Reikwijdte",
        page=None,
        content="Artikel 1 Reikwijdte\nZie artikel 7:661 BW.",
        source_url=None,
        source_file="sabbatical/sabbatical.docx",
        access=("all-employees",),
        corpus_commit="12c5cc8",
    )
    (folder / "corpus.jsonl").write_text(chunk.model_dump_json() + "\n", encoding="utf-8")
    (folder / "manifest.json").write_text('{"chunk_size_tokens": 600}', encoding="utf-8")
    return folder / "corpus.jsonl"


def test_structure_run_writes_the_graph_and_its_report(tmp_path: Path) -> None:
    corpus_file = write_corpus(tmp_path)
    out = tmp_path / "out" / "graph.json"

    code = main(["--in", str(corpus_file), "--out", str(out), "--stop-after", "structure"])

    graph = Graph.model_validate_json(out.read_text(encoding="utf-8"))
    report = json.loads((tmp_path / "out" / "graph-report.json").read_text(encoding="utf-8"))
    assert code == 0
    assert (graph.corpus_commit, graph.chunk_size_tokens, graph.chunk_count) == ("12c5cc8", 600, 1)
    assert report["unresolved"] == [{"section_id": "sabbatical-s1", "words": "artikel 7:661 BW"}]


def test_missing_corpus_file_exits_with_one(tmp_path: Path) -> None:
    out = tmp_path / "graph.json"

    code = main(["--in", str(tmp_path / "x.jsonl"), "--out", str(out), "--stop-after", "structure"])

    assert code == 1
    assert not out.exists()


def test_steps_that_are_not_built_exit_with_one(tmp_path: Path) -> None:
    corpus_file = write_corpus(tmp_path)

    code = main(["--in", str(corpus_file), "--out", str(tmp_path / "graph.json")])

    assert code == 1
