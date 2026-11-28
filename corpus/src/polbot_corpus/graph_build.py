"""Build the knowledge graph from `corpus.jsonl`: `graph.json` and a report (design §13.8).

Run as `python -m polbot_corpus.graph_build`; the command `graph` of the corpus tool
comes in M0-C18 unit H. Only the structure step exists so far: the vocabulary and the
assignment come in units D and E.
"""

import argparse
import logging
import sys
from collections import Counter
from collections.abc import Sequence
from pathlib import Path

from pydantic import BaseModel, ConfigDict

from polbot_contracts.chunk import Chunk
from polbot_contracts.graph import Graph
from polbot_corpus.cli import configure_logging
from polbot_corpus.graph_structure import Structure, UnresolvedReference, build_structure
from polbot_corpus.indexing import read_chunks

logger = logging.getLogger("polbot_corpus")


class Manifest(BaseModel):
    """The part of `manifest.json` the graph records: the chunk size of the build."""

    model_config = ConfigDict(frozen=True, extra="ignore")

    chunk_size_tokens: int


class GraphReport(BaseModel):
    """What the build reports next to the graph: counts, and the unresolved references."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    nodes_per_kind: dict[str, int]
    edges_per_kind: dict[str, int]
    refers_to_per_documents: dict[str, int]
    unresolved: tuple[UnresolvedReference, ...]


def parse_arguments(argv: Sequence[str] | None) -> argparse.Namespace:
    """Return the options of a graph build from the command line."""
    parser = argparse.ArgumentParser(prog="python -m polbot_corpus.graph_build")
    parser.add_argument("--in", dest="corpus_file", type=Path, required=True, help="corpus.jsonl")
    parser.add_argument("--out", type=Path, required=True, help="graph.json")
    parser.add_argument("--environment", help="reads .local/outputs.<environment>.json")
    parser.add_argument("--stop-after", choices=["structure", "vocabulary"])
    parser.add_argument("--vocabulary", type=Path, help="vocabulary.json to use as it is")
    return parser.parse_args(argv)


def corpus_commit(chunks: Sequence[Chunk]) -> str:
    """Return the one corpus commit of the chunks.

    Raises:
        ValueError: when the chunks have no commit or more than one.
    """
    commits = {chunk.corpus_commit for chunk in chunks}
    if len(commits) != 1:
        raise ValueError(f"the chunks have {len(commits)} corpus commits, not one")
    return commits.pop()


def structure_graph(structure: Structure, chunks: Sequence[Chunk], chunk_size: int) -> Graph:
    """Return the graph of the structure step: no concepts, no prompts, no model."""
    return Graph(
        corpus_commit=corpus_commit(chunks),
        chunk_size_tokens=chunk_size,
        chunk_count=len(chunks),
        nodes=structure.nodes,
        edges=structure.edges,
    )


def structure_report(structure: Structure) -> GraphReport:
    """Count the nodes and edges per kind and the references per pair of documents."""
    documents = structure.document_of
    pairs = Counter(
        f"{documents[edge.source]} -> {documents[edge.target]}"
        for edge in structure.edges
        if edge.kind == "refers_to"
    )
    return GraphReport(
        nodes_per_kind=dict(Counter(node.kind for node in structure.nodes)),
        edges_per_kind=dict(Counter(edge.kind for edge in structure.edges)),
        refers_to_per_documents=dict(sorted(pairs.items())),
        unresolved=structure.unresolved,
    )


def write_json(path: Path, model: BaseModel) -> None:
    """Write a model as indented JSON, creating the folder when it does not exist."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(model.model_dump_json(indent=2) + "\n", encoding="utf-8")


def run_structure(corpus_file: Path, out: Path) -> GraphReport:
    """Build the structure from `corpus_file` and write the graph and its report next to `out`.

    The chunk size comes from `manifest.json`, which the corpus build writes next to
    `corpus.jsonl`.
    """
    # Read the chunks and the chunk size of their build.
    chunks = read_chunks(corpus_file)
    manifest_file = corpus_file.with_name("manifest.json")
    manifest = Manifest.model_validate_json(manifest_file.read_text(encoding="utf-8"))

    # Build, then write the graph and the report.
    structure = build_structure(chunks)
    report = structure_report(structure)
    write_json(out, structure_graph(structure, chunks, manifest.chunk_size_tokens))
    write_json(out.with_name(f"{out.stem}-report.json"), report)
    return report


def main(argv: Sequence[str] | None = None) -> int:
    """Run a graph build and return its exit code."""
    arguments = parse_arguments(argv)
    configure_logging()
    if arguments.stop_after != "structure":
        print(
            "graph_build: only --stop-after structure exists yet; the vocabulary and the "
            "assignment come in M0-C18 units D and E",
            file=sys.stderr,
        )
        return 1
    try:
        report = run_structure(arguments.corpus_file, arguments.out)
    except FileNotFoundError as error:
        print(f"graph_build: {error.filename}: file not found", file=sys.stderr)
        return 1
    except ValueError as error:
        print(f"graph_build: {error}", file=sys.stderr)
        return 1

    # Counts only: no section text in the log.
    logger.info("graph: nodes %s", report.nodes_per_kind)
    logger.info("graph: edges %s", report.edges_per_kind)
    logger.info("graph: refers_to per documents %s", report.refers_to_per_documents)
    logger.info("graph: %d unresolved references in the report", len(report.unresolved))
    return 0


if __name__ == "__main__":
    sys.exit(main())
