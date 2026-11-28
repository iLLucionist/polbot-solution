"""Structure and references of the knowledge graph, read from the chunks (design §13.8 step 1).

Pure: no Azure, no model, no file. The same chunks give the same structure on every run.
The references between sections are found in `graph_references`.
"""

import re
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass

from polbot_contracts.chunk import Chunk
from polbot_contracts.graph import Edge, Node
from polbot_corpus.graph_references import (
    OUTSIDE_CORPUS,
    UnresolvedReference,
    corpus_references,
    names_pattern,
    places_of,
)

# The number at the start of a heading: "Artikel 17 …", "7.12 …" or "VII.1 …".
_HEADING_NUMBER = re.compile(r"^(?:Artikel\s+(\d+[a-z]?)|((?:[IVXLC]+|\d+)\.\d+))(?=\s|$)")

# A year or a range of years at the end of a title: "MKZ CAO 2027–2029".
_TITLE_YEARS = re.compile(r"\s+\d{4}(?:\s*[–-]\s*\d{4})?$")


@dataclass(frozen=True)
class SectionChunks:
    """The chunks of one section: one document, one heading."""

    source_id: str
    heading: str | None
    chunks: tuple[Chunk, ...]


@dataclass(frozen=True)
class Structure:
    """The structure of the corpus: nodes, edges, unresolved references, the document per node."""

    nodes: tuple[Node, ...]
    edges: tuple[Edge, ...]
    unresolved: tuple[UnresolvedReference, ...]
    document_of: Mapping[str, str]


def heading_number(heading: str | None) -> str | None:
    """Return the number at the start of a heading: "17", "7.12" or "VII.1"; None without one."""
    match = _HEADING_NUMBER.match(heading or "")
    return (match.group(1) or match.group(2)) if match else None


def chapter_number(number: str) -> str | None:
    """Return the chapter of a section number, the part before the dot; None for "17"."""
    chapter, dot, _ = number.partition(".")
    return chapter if dot else None


def section_id(source_id: str, ordinal: int) -> str:
    """Return the ID of the `ordinal`-th section of a document, counted from 1."""
    return f"{source_id}-s{ordinal}"


def chapter_id(source_id: str, number: str) -> str:
    """Return the ID of a chapter or annex of a document; "VII" becomes "vii"."""
    return f"{source_id}-h{number.lower()}"


def document_names(title: str) -> tuple[str, ...]:
    """Return the names a text calls a document by: its title, and its title without years."""
    short = _TITLE_YEARS.sub("", title)
    return (title, short) if short != title else (title,)


def group_sections(chunks: Iterable[Chunk]) -> list[SectionChunks]:
    """Group the chunks by document and heading, in the order of the corpus.

    The chunks of a document without a heading form one section without a number.
    """
    groups: dict[tuple[str, str | None], list[Chunk]] = {}
    for chunk in chunks:
        groups.setdefault((chunk.source_id, chunk.section), []).append(chunk)
    return [
        SectionChunks(source, heading, tuple(group)) for (source, heading), group in groups.items()
    ]


def number_sections(sections: Sequence[SectionChunks]) -> list[tuple[str, SectionChunks]]:
    """Pair each section with its ID, numbered in order within its document."""
    counts: Counter[str] = Counter()
    numbered: list[tuple[str, SectionChunks]] = []
    for section in sections:
        counts[section.source_id] += 1
        numbered.append((section_id(section.source_id, counts[section.source_id]), section))
    return numbered


def document_nodes(chunks: Iterable[Chunk]) -> list[Node]:
    """Return one node per document, in corpus order, with its other names as aliases."""
    titles = {chunk.source_id: chunk.title for chunk in chunks}
    return [
        Node(id=source, kind="document", label=title, aliases=document_names(title)[1:])
        for source, title in titles.items()
    ]


def names_of_documents(documents: Iterable[Node]) -> dict[str, str]:
    """Return every name a text calls a document by, its label and its aliases, with its ID."""
    names: dict[str, str] = {}
    for node in documents:
        for name in (node.label, *node.aliases):
            names[name] = node.id
    return names


def section_node(node_id: str, section: SectionChunks, title: str) -> Node:
    """Return the node of one section; a section without a heading is labelled with its title."""
    return Node(
        id=node_id,
        kind="section",
        label=section.heading or title,
        number=heading_number(section.heading),
        chunk_ids=tuple(chunk.id for chunk in section.chunks),
    )


def chapter_structure(sections: Sequence[tuple[Node, str]]) -> tuple[list[Node], list[Edge]]:
    """Return the chapters the section numbers reveal, and the `part_of` edges.

    A section belongs to its chapter, a chapter to its document, and a section without a
    chapter to its document directly: every section reaches its document.

    Args:
        sections: each section node with the source ID of its document.
    """
    chapters: dict[str, Node] = {}
    part_of: list[Edge] = []
    for node, source in sections:
        chapter = chapter_number(node.number) if node.number else None
        if chapter is None:
            part_of.append(Edge(source=node.id, target=source, kind="part_of"))
            continue
        node_id = chapter_id(source, chapter)
        if node_id not in chapters:
            chapters[node_id] = Node(id=node_id, kind="chapter", label=chapter, number=chapter)
            part_of.append(Edge(source=node_id, target=source, kind="part_of"))
        part_of.append(Edge(source=node.id, target=node_id, kind="part_of"))
    return list(chapters.values()), part_of


def build_structure(chunks: Sequence[Chunk]) -> Structure:
    """Build the structure of the corpus: documents, chapters, sections and their references."""
    # The documents, and the names a text calls them by; a name outside the corpus is no document.
    documents = document_nodes(chunks)
    names = names_of_documents(documents)
    pattern = names_pattern([*names, *OUTSIDE_CORPUS])

    # The sections, and the chapters their numbers reveal.
    titles = {node.id: node.label for node in documents}
    sections = [
        (section_node(node_id, section, titles[section.source_id]), section)
        for node_id, section in number_sections(group_sections(chunks))
    ]
    chapters, part_of = chapter_structure([(node, section.source_id) for node, section in sections])

    # Per node its document; a chapter has a `part_of` edge to it.
    document_of = {node.id: node.id for node in documents}
    document_of |= {node.id: section.source_id for node, section in sections}
    document_of |= {edge.source: edge.target for edge in part_of if edge.target in titles}

    # The references of every section; an unresolved one is reported once.
    places = places_of([*(node for node, _ in sections), *chapters], document_of)
    edges, unresolved = corpus_references(
        [(node.id, section.source_id, section.chunks) for node, section in sections],
        pattern,
        names,
        places,
    )

    return Structure(
        nodes=(*documents, *chapters, *(node for node, _ in sections)),
        edges=(*part_of, *edges),
        unresolved=unresolved,
        document_of=document_of,
    )
