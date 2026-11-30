"""The texts of the sections for the detail card of the graph page (M0-C18 unit S3).

The graph names the chunks of each section but holds no text; the text comes from the
`corpus.jsonl` of the same build. Pure: the chunks come in as arguments.
"""

from collections.abc import Sequence

from pydantic import BaseModel, ConfigDict

from polbot_contracts.chunk import Chunk
from polbot_contracts.graph import Graph
from polbot_corpus.graph_build import corpus_commit


class ViewChunk(BaseModel):
    """One chunk as the detail card shows it: its ID and its text without the heading line."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    id: str
    text: str


def chunk_text(chunk: Chunk) -> str:
    """Return the text of a chunk without the heading line it starts with, if it has one."""
    if chunk.section is None:
        return chunk.content
    return chunk.content.removeprefix(f"{chunk.section}\n")


def section_texts(graph: Graph, chunks: Sequence[Chunk]) -> dict[str, tuple[ViewChunk, ...]]:
    """Return per section of the graph its chunks, in the order the section names them.

    Raises:
        ValueError: when the chunks are of another corpus commit than the graph, or a
            section names a chunk that is not among them.
    """
    # Graph and chunks must be one build (design §5.8, "Graph en index horen bij elkaar").
    commit = corpus_commit(chunks)
    if commit != graph.corpus_commit:
        raise ValueError(f"the chunks are of corpus {commit}, the graph of {graph.corpus_commit}")

    # The chunks of each section, in its own order.
    by_id = {chunk.id: chunk for chunk in chunks}
    texts: dict[str, tuple[ViewChunk, ...]] = {}
    for node in graph.nodes:
        if node.kind != "section":
            continue
        missing = [chunk_id for chunk_id in node.chunk_ids if chunk_id not in by_id]
        if missing:
            raise ValueError(f"section {node.id} names chunks that are not in the corpus file")
        texts[node.id] = tuple(
            ViewChunk(id=chunk_id, text=chunk_text(by_id[chunk_id])) for chunk_id in node.chunk_ids
        )
    return texts
