"""References between sections, found in the text of the chunks (design §13.8 step 1).

Pure: no Azure, no model, no file. Finds the references in a text, resolves each to the
sections, chapters or documents it names, and reports the ones it cannot resolve.
"""

import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, ConfigDict

from polbot_contracts.chunk import Chunk
from polbot_contracts.graph import Edge, EdgeKind, Evidence, Node

# The names that mark a reference to something outside the corpus: a law or another cao.
# One list, here (design §13.8 step 1); matched as whole words, case and all.
OUTSIDE_CORPUS = ("Burgerlijk Wetboek", "BW", "Pensioenwet", "Wet", "cao MKZ", "MKZ")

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


def searched_text(chunk: Chunk) -> str:
    """Return the text of a chunk that is searched for references: without any heading line.

    The first line of a chunk with a section is its heading (design §13.8 step 1).
    """
    lines = chunk.content.split("\n")[1 if chunk.section is not None else 0 :]
    return "\n".join(line for line in lines if not _HEADING_LINE.fullmatch(line))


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

    # The documents that have every item of the mention.
    holders: list[str] = []
    for source in sorted({source for source, _ in places}):
        numbered = places.get((source, mention.target), ())
        if all(expand(item, numbered) for item in mention.items):
            holders.append(source)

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
    targets: list[str] = []
    for nodes in expanded:
        targets += nodes or ()
    return tuple(targets), all(expanded)


def named_documents(
    text: str, mentions: Sequence[Mention], names: re.Pattern[str], documents: Mapping[str, str]
) -> list[tuple[str, str]]:
    """Return the corpus documents the text names outside any reference, each with the name."""
    found: list[tuple[str, str]] = []
    for match in names.finditer(text):
        inside = any(mention.start <= match.start() < mention.end for mention in mentions)
        if not inside and match.group() in documents:
            found.append((documents[match.group()], match.group()))
    return found


def section_references(
    source: str,
    document: str,
    chunks: Sequence[Chunk],
    names: re.Pattern[str],
    documents: Mapping[str, str],
    places: Places,
) -> tuple[list[Edge], list[UnresolvedReference]]:
    """Return the `refers_to` edges of one section and its unresolved references.

    `source` is the ID of the section, `document` that of its document. A reference to
    the section itself is no edge, nor is a name of its own document.
    """
    edges: list[Edge] = []
    unresolved: list[UnresolvedReference] = []
    for chunk in chunks:
        # References to sections and chapters.
        text = searched_text(chunk)
        mentions = find_mentions(text, names)
        for mention in mentions:
            targets, complete = resolve_mention(mention, document, documents, places)
            evidence = (Evidence(chunk_id=chunk.id, words=mention.words),)
            edges += [
                Edge(source=source, target=t, kind="refers_to", evidence=evidence)
                for t in targets
                if t != source
            ]
            if not complete:
                unresolved.append(UnresolvedReference(section_id=source, words=mention.words))

        # Regulations named without an article: an edge to the document.
        for named, name in named_documents(text, mentions, names, documents):
            if named != document:
                evidence = (Evidence(chunk_id=chunk.id, words=name),)
                edges.append(Edge(source=source, target=named, kind="refers_to", evidence=evidence))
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


def corpus_references(
    sections: Iterable[tuple[str, str, Sequence[Chunk]]],
    names: re.Pattern[str],
    documents: Mapping[str, str],
    places: Places,
) -> tuple[tuple[Edge, ...], tuple[UnresolvedReference, ...]]:
    """Return the merged `refers_to` edges of all sections, and each unresolved reference once.

    Each section comes as its ID, the ID of its document and its chunks.
    """
    edges: list[Edge] = []
    unresolved: dict[UnresolvedReference, None] = {}
    for source, document, chunks in sections:
        found = section_references(source, document, chunks, names, documents, places)
        edges += found[0]
        unresolved |= dict.fromkeys(found[1])
    return merge_edges(edges), tuple(unresolved)


def places_of(nodes: Iterable[Node], document_of: Mapping[str, str]) -> Places:
    """Return per document its numbered sections and its chapters, each in document order."""
    places: dict[tuple[str, Target], list[tuple[str, str]]] = {}
    for node in nodes:
        if node.number is not None and node.kind in ("section", "chapter"):
            target: Target = "section" if node.kind == "section" else "chapter"
            places.setdefault((document_of[node.id], target), []).append((node.number, node.id))
    return {key: tuple(numbered) for key, numbered in places.items()}
