"""Structure and references of the knowledge graph, read from the chunks (design §13.8 step 1).

Pure: no Azure, no model, no file. The same chunks give the same structure on every run.
"""

import re
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, ConfigDict

from polbot_contracts.chunk import Chunk
from polbot_contracts.graph import Edge, EdgeKind, Evidence, Node

# The names that mark a reference to something outside the corpus: a law or another cao.
# One list, here (design §13.8 step 1); matched as whole words, case and all.
OUTSIDE_CORPUS = ("Burgerlijk Wetboek", "BW", "Pensioenwet", "Wet", "cao MKZ", "MKZ")

# The number at the start of a heading: "Artikel 17 …", "7.12 …" or "VII.1 …".
_HEADING_NUMBER = re.compile(r"^(?:Artikel\s+(\d+[a-z]?)|((?:[IVXLC]+|\d+)\.\d+))(?=\s|$)")

# A year or a range of years at the end of a title: "MKZ CAO 2027–2029".
_TITLE_YEARS = re.compile(r"\s+\d{4}(?:\s*[–-]\s*\d{4})?$")

# One number of a reference ("III.2", "7:661", "7.12", "10b", "17", "VII"), but not "100%";
# an item is one number or a range of two.
_NUMBER = r"(?:[IVXLC]+\.\d+|\d+:\d+|\d+\.\d+|\d+[a-z]?|[IVXLC]+)(?![\w%])"
_ITEM = rf"({_NUMBER})(?:\s*(?:–|-|tot en met)\s*({_NUMBER}))?"
_ITEMS = re.compile(_ITEM)

# A reference: a keyword, a list of items, and the paragraph parts that are dropped
# ("lid 6", ", tweede lid,", ", eerste zin,"): a paragraph is no node.
_REFERENCE = re.compile(
    rf"\b(?i:(artikel(?:en)?|hoofdstuk(?:ken)?|bijlagen?))\s+"
    rf"({_ITEM}(?:(?:\s*,\s*|\s+(?:en|of)\s+){_ITEM})*)"
    r"(?:,?\s+(?:lid\s+\d+|[a-z]+\s+(?:lid|zin))\b,?)*"
)

# A heading inside the text: a keyword and a number, then no sentence. The chunker leaves
# chapter headings ("HOOFDSTUK 10") and a table of contents ("Bijlage II Sectoraal
# functiehuis 56") in the text; they name a place, they do not refer to it.
_HEADING_LINE = re.compile(rf"\s*(?i:artikel|hoofdstuk|bijlage)\s+{_NUMBER}[^.!?]*")

# What may stand between the numbers and a name after them: "artikel 3 van de …".
_NAME_LEAD = re.compile(r",?\s+(?:van\s+(?:de|het)\s+)?")

# The end of a clause; a dot or colon inside a number ("7.12", "7:661") ends nothing.
_CLAUSE_STOP = re.compile(r"[.;:()](?!\d)|\n")

Target = Literal["section", "chapter"]

# Per document and kind of place: its numbers in document order, each with its node ID.
Places = Mapping[tuple[str, Target], tuple[tuple[str, str], ...]]


class UnresolvedReference(BaseModel):
    """A reference that became no edge, with its section and its words, for the report."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    section_id: str
    words: str


@dataclass(frozen=True)
class SectionChunks:
    """The chunks of one section: one document, one heading."""

    source_id: str
    heading: str | None
    chunks: tuple[Chunk, ...]


@dataclass(frozen=True)
class Mention:
    """One reference in a text: the kind of place, its items, the name with it, its words.

    An item is a pair of numbers, the first and the last of a range; one number is a pair
    of two equal ones. `start` and `end` hold the reference and its name.
    """

    target: Target
    items: tuple[tuple[str, str], ...]
    name: str | None
    words: str
    start: int
    end: int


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


def searched_text(chunk: Chunk) -> str:
    """Return the text of a chunk that is searched for references: without any heading line.

    The first line of a chunk with a section is its heading (design §13.8 step 1).
    """
    lines = chunk.content.split("\n")[1 if chunk.section is not None else 0 :]
    return "\n".join(line for line in lines if not _HEADING_LINE.fullmatch(line))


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


def names_pattern(names: Iterable[str]) -> re.Pattern[str]:
    """Return a pattern that finds any of the names as whole words, the longest first."""
    alternatives = "|".join(re.escape(name) for name in sorted(names, key=len, reverse=True))
    return re.compile(rf"(?<!\w)(?:{alternatives})(?!\w)")


def find_mentions(text: str, names: re.Pattern[str]) -> list[Mention]:
    """Return every reference in the text, in order, each with the name that goes with it.

    The name is one of `names` directly after the numbers, or else the last one in the
    clause before the keyword: since the last clause stop or the previous reference.
    """
    mentions: list[Mention] = []
    floor = 0
    for match in _REFERENCE.finditer(text):
        # A name after the numbers wins; else the last name in the clause before them.
        lead = _NAME_LEAD.match(text, match.end())
        after = names.match(text, lead.end()) if lead else None
        stops = [stop.end() for stop in _CLAUSE_STOP.finditer(text, floor, match.start())]
        before = list(names.finditer(text, max([floor, *stops]), match.start()))
        name = after or (before[-1] if before else None)

        # The mention runs from the earliest to the last of keyword, numbers and name.
        start = min(match.start(), name.start()) if name else match.start()
        end = max(match.end(), name.end()) if name else match.end()
        items = tuple((first, last or first) for first, last in _ITEMS.findall(match.group(2)))
        target: Target = "section" if match.group(1).lower().startswith("artikel") else "chapter"
        mentions.append(
            Mention(target, items, name.group() if name else None, text[start:end], start, end)
        )
        floor = end
    return mentions


def expand(item: tuple[str, str], numbered: Sequence[tuple[str, str]]) -> tuple[str, ...] | None:
    """Return the node IDs from the first to the last number of an item, in document order.

    Returns:
        None when either end is not in `numbered` or the last comes before the first.
    """
    numbers = [number for number, _ in numbered]
    first, last = item
    if first not in numbers or last not in numbers:
        return None
    begin, finish = numbers.index(first), numbers.index(last)
    return tuple(node for _, node in numbered[begin : finish + 1]) if begin <= finish else None


def mention_document(
    mention: Mention, own: str, documents: Mapping[str, str], places: Places
) -> str | None:
    """Return the document a mention points into, by the rules of design §13.8 step 1.

    A name of the corpus decides; a name outside the corpus resolves to nothing. Without
    a name: the own document when it has every item, else the one other document that has.
    """
    if mention.name is not None:
        return documents.get(mention.name)
    sources = sorted({source for source, _ in places})
    holders = [
        source
        for source in sources
        if all(expand(item, places.get((source, mention.target), ())) for item in mention.items)
    ]
    others = [source for source in holders if source != own]
    return own if own in holders else (others[0] if len(others) == 1 else None)


def resolve_mention(
    mention: Mention, own: str, documents: Mapping[str, str], places: Places
) -> tuple[tuple[str, ...], bool]:
    """Return the node IDs a mention points at, and whether all of it was resolved."""
    document = mention_document(mention, own, documents, places)
    if document is None:
        return (), False
    numbered = places.get((document, mention.target), ())
    expanded = [expand(item, numbered) for item in mention.items]
    targets = tuple(node for nodes in expanded if nodes for node in nodes)
    return targets, all(expanded)


def named_documents(
    text: str, mentions: Sequence[Mention], names: re.Pattern[str], documents: Mapping[str, str]
) -> list[tuple[str, str]]:
    """Return the corpus documents the text names outside any reference, each with the name."""
    inside = [range(mention.start, mention.end) for mention in mentions]
    found = (match for match in names.finditer(text) if not any(match.start() in r for r in inside))
    return [(documents[m.group()], m.group()) for m in found if m.group() in documents]


def section_references(
    source: str,
    section: SectionChunks,
    names: re.Pattern[str],
    documents: Mapping[str, str],
    places: Places,
) -> tuple[list[Edge], list[UnresolvedReference]]:
    """Return the `refers_to` edges of one section and its unresolved references.

    A reference to the section itself is no edge, nor is a name of its own document.
    """
    edges: list[Edge] = []
    unresolved: list[UnresolvedReference] = []
    for chunk in section.chunks:
        # References to sections and chapters.
        text = searched_text(chunk)
        mentions = find_mentions(text, names)
        for mention in mentions:
            targets, complete = resolve_mention(mention, section.source_id, documents, places)
            evidence = (Evidence(chunk_id=chunk.id, words=mention.words),)
            edges += [
                Edge(source=source, target=t, kind="refers_to", evidence=evidence)
                for t in targets
                if t != source
            ]
            if not complete:
                unresolved.append(UnresolvedReference(section_id=source, words=mention.words))

        # Regulations named without an article: an edge to the document.
        for document, name in named_documents(text, mentions, names, documents):
            if document != section.source_id:
                evidence = (Evidence(chunk_id=chunk.id, words=name),)
                edges.append(
                    Edge(source=source, target=document, kind="refers_to", evidence=evidence)
                )
    return edges, unresolved


def merge_edges(edges: Iterable[Edge]) -> tuple[Edge, ...]:
    """Merge edges with the same source, target and kind into one, keeping all evidence once."""
    merged: dict[tuple[str, str, EdgeKind], list[Evidence]] = {}
    for edge in edges:
        evidence = merged.setdefault((edge.source, edge.target, edge.kind), [])
        evidence += [item for item in edge.evidence if item not in evidence]
    return tuple(
        Edge(source=source, target=target, kind=kind, evidence=tuple(evidence))
        for (source, target, kind), evidence in merged.items()
    )


def document_nodes(chunks: Iterable[Chunk]) -> list[Node]:
    """Return one node per document, in corpus order, with its other names as aliases."""
    titles = {chunk.source_id: chunk.title for chunk in chunks}
    return [
        Node(id=source, kind="document", label=title, aliases=document_names(title)[1:])
        for source, title in titles.items()
    ]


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


def places_of(nodes: Iterable[Node], document_of: Mapping[str, str]) -> Places:
    """Return per document its numbered sections and its chapters, each in document order."""
    places: dict[tuple[str, Target], list[tuple[str, str]]] = {}
    for node in nodes:
        if node.number is not None and node.kind in ("section", "chapter"):
            target: Target = "section" if node.kind == "section" else "chapter"
            places.setdefault((document_of[node.id], target), []).append((node.number, node.id))
    return {key: tuple(numbered) for key, numbered in places.items()}


def build_structure(chunks: Sequence[Chunk]) -> Structure:
    """Build the structure of the corpus: documents, chapters, sections and their references."""
    # The documents, and the names a text calls them by; a name outside the corpus is no document.
    documents = document_nodes(chunks)
    names = {name: node.id for node in documents for name in (node.label, *node.aliases)}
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
    found = [section_references(n.id, s, pattern, names, places) for n, s in sections]
    edges = merge_edges(edge for section_edges, _ in found for edge in section_edges)
    unresolved = dict.fromkeys(
        item for _, section_unresolved in found for item in section_unresolved
    )

    return Structure(
        nodes=(*documents, *chapters, *(node for node, _ in sections)),
        edges=(*part_of, *edges),
        unresolved=tuple(unresolved),
        document_of=document_of,
    )
