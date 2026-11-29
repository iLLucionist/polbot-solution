"""The candidates the hits point at in the graph: the step from hits (design §5.8, `hitLinks`).

Pure: the graph points, Search ranks. These functions only say which chunks may come
along; the linked retriever asks Search to rank them.
"""

from collections.abc import Collection, Mapping, Sequence

from polbot_contracts.graph import Graph
from polbot_contracts.search_trace import Link, LinkKind, LinkTrace


def section_of_chunks(graph: Graph) -> dict[str, str]:
    """Return per chunk ID the ID of the section that holds it."""
    sections: dict[str, str] = {}
    for node in graph.nodes:
        if node.kind == "section":
            for chunk_id in node.chunk_ids:
                sections[chunk_id] = node.id
    return sections


def chunks_behind(graph: Graph) -> dict[str, tuple[str, ...]]:
    """Return per section its chunks, and per chapter the chunks of all its sections.

    A chapter has its sections over `part_of` from section to chapter. A document has no
    entry: `part_of` to a document makes it no chapter, and a `refers_to` to a document
    is not followed, only the live view uses it (design §13.8).
    """
    nodes = {node.id: node for node in graph.nodes}
    behind = {node.id: node.chunk_ids for node in graph.nodes if node.kind == "section"}
    for edge in graph.edges:
        section, target = nodes[edge.source], nodes[edge.target]
        if edge.kind == "part_of" and section.kind == "section" and target.kind == "chapter":
            behind[target.id] = behind.get(target.id, ()) + section.chunk_ids
    return behind


def referred_places(graph: Graph) -> dict[str, tuple[str, ...]]:
    """Return per section the nodes it refers to, in the order of the graph."""
    referred: dict[str, tuple[str, ...]] = {}
    for edge in graph.edges:
        if edge.kind == "refers_to":
            referred[edge.source] = referred.get(edge.source, ()) + (edge.target,)
    return referred


def links_of_hit(
    hit: str,
    section: str,
    kinds: Collection[LinkKind],
    referred: Mapping[str, tuple[str, ...]],
    behind: Mapping[str, tuple[str, ...]],
) -> list[Link]:
    """Return every link of one hit: first its own section, then each place it refers to.

    The hit itself is among the links of `siblings`; the caller leaves it out.
    """
    # The places to go through, each with the kind of link that leads there.
    places: list[tuple[LinkKind, str]] = []
    if "siblings" in kinds:
        places.append(("siblings", section))
    if "refers_to" in kinds:
        for place in referred.get(section, ()):
            places.append(("refers_to", place))

    # Every chunk behind those places is a link.
    links: list[Link] = []
    for kind, through in places:
        for chunk_id in behind.get(through, ()):
            links.append(Link(hit=hit, candidate=chunk_id, kind=kind, through=through))
    return links


def hit_links(
    hit_ids: Sequence[str], top_k: int, kinds: Collection[LinkKind], graph: Graph
) -> tuple[tuple[str, ...], LinkTrace]:
    """Return the candidates the first `top_k` hits point at, with the trace of the step.

    No chunk among the first `top_k` hits is a candidate: the model gets those already. A
    hit further down the list can be one, because only the first `top_k` reach the model
    (design §5.8). A candidate two hits point at keeps the first link: the better hit,
    `siblings` before `refers_to`.
    `chosen` of the trace stays empty: Search has not ranked the candidates yet.

    Args:
        hit_ids: the chunk IDs of all hits, best first.
        top_k: how many of the first hits the step looks at, `topK`.
        kinds: the links to follow, `hitLinks`.
        graph: the graph of the corpus build the hits come from.

    Returns:
        The chunk IDs of the candidates, in the order of their links, and the trace.
    """
    # Look up in the graph once: the section of a chunk, what lies behind a section or
    # chapter, and what each section refers to.
    section_of = section_of_chunks(graph)
    behind = chunks_behind(graph)
    referred = referred_places(graph)

    # Follow the links of the first hits; a chunk among them or already seen is no new candidate.
    looked_at = tuple(hit_ids[:top_k])
    seen = set(looked_at)
    links: list[Link] = []
    for hit in looked_at:
        if hit not in section_of:
            continue
        for link in links_of_hit(hit, section_of[hit], kinds, referred, behind):
            if link.candidate not in seen:
                seen.add(link.candidate)
                links.append(link)

    trace = LinkTrace(hits=looked_at, links=tuple(links), chosen=())
    return tuple(link.candidate for link in links), trace
