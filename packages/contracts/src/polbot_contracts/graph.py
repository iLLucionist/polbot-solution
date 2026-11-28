"""The knowledge graph: what the corpus tool writes to `graph.json` (design §13.8)."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

# The kinds of design §13.8. Edges carry no weight in M0 (design §5.8, "Drie treden").
NodeKind = Literal["document", "chapter", "section", "concept", "topic"]
EdgeKind = Literal["part_of", "refers_to", "about", "is_a", "in_topic", "topic_parent"]

# Only characters a URL carries as they are; the same set as the id of a sidecar.
GraphId = Annotated[str, Field(pattern=r"^[A-Za-z0-9-][A-Za-z0-9_-]*$")]


class Evidence(BaseModel):
    """The chunk and the words a `refers_to` edge comes from."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    chunk_id: str
    words: str


class Node(BaseModel):
    """One node of the graph: a document, chapter, section, concept or topic.

    A section carries the IDs of its chunks and, when its heading has one, its number.
    The aliases of a document are its other names; those of a concept its synonyms.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    id: GraphId
    kind: NodeKind
    label: str
    number: str | None = None
    aliases: tuple[str, ...] = ()
    chunk_ids: tuple[str, ...] = ()


class Edge(BaseModel):
    """One edge of the graph, from `source` to `target`; only `refers_to` has evidence."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    source: GraphId
    target: GraphId
    kind: EdgeKind
    evidence: tuple[Evidence, ...] = ()


class Graph(BaseModel):
    """The graph of one corpus build, with what made it.

    The prompt versions and the model are None while only the structure is built.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    # The build of the chunks the graph names (design §5.8, "Graph en index horen bij elkaar").
    corpus_commit: str
    chunk_size_tokens: int = Field(ge=1)
    chunk_count: int = Field(ge=0)

    # What made the concepts: the two prompts and the chat model (design §13.8 steps 2 and 3).
    vocabulary_prompt: str | None = None
    assignment_prompt: str | None = None
    model: str | None = None

    nodes: tuple[Node, ...]
    edges: tuple[Edge, ...]
