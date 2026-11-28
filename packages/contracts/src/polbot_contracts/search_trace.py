"""The traces of the step from hits and of the graph search (design §5.8, "De trace").

A trace holds IDs and kinds only: no question and no text. The word that found a seed
is a word of the graph, not of the question.
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from polbot_contracts.graph import EdgeKind

# The links a hit can be followed along (design §5.8, `hitLinks`).
LinkKind = Literal["siblings", "refers_to"]


class Link(BaseModel):
    """One candidate a hit pointed at, and the link it went along.

    `through` is the node the link passed: the section of the hit for `siblings`, the
    section or chapter its section refers to for `refers_to`.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    hit: str = Field(description="Chunk ID of the hit.")
    candidate: str = Field(description="Chunk ID of the candidate.")
    kind: LinkKind
    through: str


class LinkTrace(BaseModel):
    """How the step from hits came to its chunks: the hits, the links, and what Search chose.

    `hits` holds every hit the step looked at, also one that brought no candidate, so the
    live view can show them all (design §5.8, "De trace"). Empty means it looked at none.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    hits: tuple[str, ...] = Field(
        default=(), description="Chunk IDs of the first topK hits the step looked at, in order."
    )
    links: tuple[Link, ...]
    chosen: tuple[str, ...] = Field(description="Chunk IDs Search chose, in its order.")


class Seed(BaseModel):
    """A concept found in the question, with the label or synonym that found it."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    concept: str
    word: str


class Step(BaseModel):
    """One concept reached from another over one edge, `level` steps from a seed."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    level: int = Field(ge=1)
    origin: str
    reached: str
    edge: EdgeKind


class PointedSection(BaseModel):
    """A section the graph pointed at, with the concepts and seeds it was reached from."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    section: str
    concepts: tuple[str, ...]
    seeds: tuple[str, ...]


class GraphTrace(BaseModel):
    """How the graph search came to its chunks: seeds, steps, sections, and what Search chose.

    `skipped` holds the concepts left out because they hang on too many sections.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    seeds: tuple[Seed, ...]
    steps: tuple[Step, ...]
    skipped: tuple[str, ...]
    sections: tuple[PointedSection, ...]
    chosen: tuple[str, ...] = Field(description="Chunk IDs Search chose, in its order.")
