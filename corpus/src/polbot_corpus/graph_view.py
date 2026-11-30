"""Write a static HTML page that draws the reference graph of a corpus build (M0-C18 unit S).

Run as `python -m polbot_corpus.graph_view --in build/graph.json --corpus build/corpus.jsonl
--out build/graph-view.html`, with `--style` for a colour style of `graph_view_themes.py`.
The corpus file gives the texts of the sections for the detail card. The page draws documents,
chapters and sections as a 3D network with their `refers_to` edges; its look and behaviour
live in `graph_view.template.html`, this module fills in the data and the colours. The page
holds corpus text, so it belongs under `build/` and never in Git.
"""

import argparse
import json
import re
import sys
from collections import Counter
from collections.abc import Mapping, Sequence
from html import escape
from importlib.resources import files
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, ValidationError

from polbot_contracts.graph import Edge, Graph, Node
from polbot_corpus.graph_view_texts import ViewChunk, section_texts
from polbot_corpus.graph_view_themes import DEFAULT_STYLE, THEMES, PageColours, Theme
from polbot_corpus.indexing import read_chunks

TEMPLATE = "graph_view.template.html"

# What the page draws: the structure and the references; concepts and topics are left out.
DRAWN_NODES = frozenset({"document", "chapter", "section"})
DRAWN_EDGES = frozenset({"part_of", "refers_to"})

# Sizes are the library's node values; a section with a reference is drawn twice as large.
NODE_SIZES = {"document": 40.0, "chapter": 6.0, "section": 1.5}


class ViewNode(BaseModel):
    """One node as the page draws it; `short` is the name floating over a document."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    id: str
    kind: str
    name: str
    short: str
    colour: str
    size: float
    tip: str


class ViewLink(BaseModel):
    """One link as the page draws it; only a reference has a hue, a hover text and evidence.

    `words` and `chunks` are the evidence of a reference: its words and the chunk of each.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    source: str
    target: str
    kind: Literal["part_of", "refers_to"]
    colour: str
    cross: bool = False
    hue: str = ""
    tip: str = ""
    words: tuple[str, ...] = ()
    chunks: tuple[str, ...] = ()


def drawn_part(graph: Graph) -> Graph:
    """Return the graph with only the kinds of node and edge the page draws."""
    nodes = tuple(node for node in graph.nodes if node.kind in DRAWN_NODES)
    ids = {node.id for node in nodes}
    edges = tuple(
        edge
        for edge in graph.edges
        if edge.kind in DRAWN_EDGES and edge.source in ids and edge.target in ids
    )
    return graph.model_copy(update={"nodes": nodes, "edges": edges})


def document_of(graph: Graph) -> dict[str, str]:
    """Map every node ID to the ID of its document, by following `part_of` up."""
    parent = {edge.source: edge.target for edge in graph.edges if edge.kind == "part_of"}
    kinds = {node.id: node.kind for node in graph.nodes}
    documents: dict[str, str] = {}
    for node in graph.nodes:
        current = node.id
        while kinds[current] != "document":
            current = parent[current]
        documents[node.id] = current
    return documents


def chapter_labels(graph: Graph) -> dict[str, str]:
    """Map every section that belongs to a chapter to the label of that chapter."""
    nodes = {node.id: node for node in graph.nodes}
    return {
        edge.source: nodes[edge.target].label
        for edge in graph.edges
        if edge.kind == "part_of" and nodes[edge.target].kind == "chapter"
    }


def reference_pairs(graph: Graph, documents: Mapping[str, str]) -> Counter[tuple[str, str]]:
    """Count the `refers_to` edges per pair of documents, from and to."""
    return Counter(
        (documents[edge.source], documents[edge.target])
        for edge in graph.edges
        if edge.kind == "refers_to"
    )


def document_colours(documents: Sequence[str], palette: Sequence[str]) -> dict[str, str]:
    """Give every document its colour from the palette, in document order."""
    count = len(palette)
    return {document: palette[i % count] for i, document in enumerate(documents)}


def pair_colours(
    pairs: Counter[tuple[str, str]], colours: Mapping[str, str], palette: Sequence[str]
) -> dict[tuple[str, str], str]:
    """Colour each pair of documents: its document's colour inside one, a strong one across.

    The pairs across documents take the colours of the palette in order of their count.
    """
    own = {(document, document): colour for document, colour in colours.items()}
    cross = [pair for pair, _ in pairs.most_common() if pair[0] != pair[1]]
    count = len(palette)
    return own | {pair: palette[i % count] for i, pair in enumerate(cross)}


def as_html(text: str) -> str:
    """Escape a hover text for the library, which shows it as HTML, and keep its line breaks."""
    return escape(text).replace("\n", "<br>")


def rgb(colour: str) -> tuple[int, int, int]:
    """Return the red, green and blue of a colour `#rrggbb`, each 0 to 255."""
    red, green, blue = (int(colour[i : i + 2], 16) for i in (1, 3, 5))
    return red, green, blue


def faded(colour: str, alpha: float) -> str:
    """Return a colour `#rrggbb` as rgba with the given opacity."""
    red, green, blue = rgb(colour)
    return f"rgba({red},{green},{blue},{alpha})"


def theme_css(page: PageColours) -> str:
    """Return the CSS custom properties of a style.

    The colours the page also draws with an opacity come as `r, g, b`, for `rgba(var(--x), a)`.
    """
    triplets = {"accent": page.accent, "hot": page.hot, "shade": page.shade}
    plain = {"ink": page.ink, "muted": page.muted, "track": page.track, "backdrop": page.backdrop}
    css = [f"--{name}: {', '.join(map(str, rgb(colour)))};" for name, colour in triplets.items()]
    css += [f"--{name}: {colour};" for name, colour in plain.items()]
    return " ".join(css)


def node_tip(node: Node, chapter_label: str | None, document_label: str) -> str:
    """Return the hover text of a node: its document, its chapter and its own label."""
    if node.kind == "document":
        return node.label
    if node.kind == "chapter":
        return f"{document_label}\nhoofdstuk {node.label}"
    chapter = f"\nhoofdstuk {chapter_label}" if chapter_label else ""
    return f"{document_label}{chapter}\n{node.label}"


def edge_tip(edge: Edge, labels: Mapping[str, str]) -> str:
    """Return the hover text of an edge: from and to, then the words of each evidence."""
    words = "\n".join(f"“{evidence.words}” ({evidence.chunk_id})" for evidence in edge.evidence)
    return f"{labels[edge.source]}\n→ {labels[edge.target]}\n\n{words}"


def view_node(
    node: Node, chapter_label: str | None, document: Node, colour: str, linked: bool
) -> ViewNode:
    """Return one node as the page draws it; `linked` says a reference starts or ends there."""
    short = node.aliases[0] if node.kind == "document" and node.aliases else node.label
    name = f"hoofdstuk {node.label}" if node.kind == "chapter" else node.label
    size = NODE_SIZES[node.kind] * (2 if linked and node.kind == "section" else 1)
    tip = as_html(node_tip(node, chapter_label, document.label))
    return ViewNode(
        id=node.id, kind=node.kind, name=name, short=short, colour=colour, size=size, tip=tip
    )


def view_nodes(
    graph: Graph, documents: Mapping[str, str], colours: Mapping[str, str]
) -> tuple[ViewNode, ...]:
    """Return every node as the page draws it, coloured by its document."""
    nodes = {node.id: node for node in graph.nodes}
    chapters = chapter_labels(graph)
    references = [edge for edge in graph.edges if edge.kind == "refers_to"]
    linked = {edge.source for edge in references} | {edge.target for edge in references}
    return tuple(
        view_node(
            node,
            chapters.get(node.id),
            nodes[documents[node.id]],
            colours[documents[node.id]],
            node.id in linked,
        )
        for node in graph.nodes
    )


def reference_link(
    edge: Edge,
    documents: Mapping[str, str],
    colours: Mapping[tuple[str, str], str],
    labels: Mapping[str, str],
) -> ViewLink:
    """Return a reference as the page draws it: bright across documents, dimmed inside one."""
    pair = (documents[edge.source], documents[edge.target])
    cross = pair[0] != pair[1]
    hue = colours[pair]
    return ViewLink(
        source=edge.source,
        target=edge.target,
        kind="refers_to",
        colour=hue if cross else faded(hue, 0.4),
        cross=cross,
        hue=hue,
        tip=as_html(edge_tip(edge, labels)),
        words=tuple(evidence.words for evidence in edge.evidence),
        chunks=tuple(evidence.chunk_id for evidence in edge.evidence),
    )


def view_links(
    graph: Graph,
    documents: Mapping[str, str],
    colours: Mapping[tuple[str, str], str],
    structure_colour: str,
) -> tuple[ViewLink, ...]:
    """Return every link as the page draws it: first the structure, then the references."""
    labels = {node.id: node.label for node in graph.nodes}
    structure = tuple(
        ViewLink(source=edge.source, target=edge.target, kind="part_of", colour=structure_colour)
        for edge in graph.edges
        if edge.kind == "part_of"
    )
    references = tuple(
        reference_link(edge, documents, colours, labels)
        for edge in graph.edges
        if edge.kind == "refers_to"
    )
    return structure + references


def legend_html(
    documents: Sequence[Node],
    pairs: Counter[tuple[str, str]],
    colours: Mapping[str, str],
    pair_hues: Mapping[tuple[str, str], str],
) -> tuple[str, str]:
    """Return the list items of the documents and of the pairs, most references first."""
    document_items = "".join(
        f'<li class="dot" style="--c:{colours[document.id]}"><span></span>'
        f"{escape(document.label)}</li>"
        for document in documents
    )
    pair_items = "".join(
        f'<li class="{"intra" if source == target else "cross"}" '
        f'style="--c:{pair_hues[(source, target)]}">'
        f"<span></span>{escape(source)} → {escape(target)} <b>{count}</b></li>"
        for (source, target), count in pairs.most_common()
    )
    return document_items, pair_items


def page_values(
    graph: Graph, theme: Theme, texts: Mapping[str, Sequence[ViewChunk]]
) -> dict[str, str]:
    """Return the value of every placeholder of the template for a graph in a style.

    `texts` holds per section its chunks, for the detail card.
    """
    # What the page draws, with a colour per document and per pair of documents.
    shown = drawn_part(graph)
    documents = document_of(shown)
    document_nodes = [node for node in shown.nodes if node.kind == "document"]
    colours = document_colours([node.id for node in document_nodes], theme.document_colours)
    pairs = reference_pairs(shown, documents)
    pair_hues = pair_colours(pairs, colours, theme.cross_colours)

    # The data sits inside a <script>; "</" must not close it early.
    links = view_links(shown, documents, pair_hues, theme.structure_colour)
    chunk_rows: dict[str, list[dict[str, str]]] = {}
    for section, chunks in texts.items():
        chunk_rows[section] = [chunk.model_dump() for chunk in chunks]
    data = {
        "nodes": [node.model_dump() for node in view_nodes(shown, documents, colours)],
        "links": [link.model_dump() for link in links],
        "texts": chunk_rows,
    }
    document_items, pair_items = legend_html(document_nodes, pairs, colours, pair_hues)
    return {
        "__THEME_CSS__": theme_css(theme.page),
        "__WORLD__": json.dumps(theme.world.model_dump(by_alias=True)),
        "__DATA__": json.dumps(data, ensure_ascii=False).replace("</", "<\\/"),
        "__COMMIT__": escape(graph.corpus_commit[:8]),
        "__COUNT__": str(pairs.total()),
        "__CROSS__": str(sum(n for (a, b), n in pairs.items() if a != b)),
        "__SECTIONS__": str(sum(1 for node in shown.nodes if node.kind == "section")),
        "__DOCUMENT_COUNT__": str(len(document_nodes)),
        "__DOCUMENTS__": document_items,
        "__LEGEND__": pair_items,
    }


def render_page(
    graph: Graph, template: str, theme: Theme, texts: Mapping[str, Sequence[ViewChunk]]
) -> str:
    """Return the template with every placeholder filled in for the graph, in the style.

    One pass over the template, so a value that holds a placeholder's name stays as it is.
    """
    values = page_values(graph, theme, texts)
    return re.sub(r"__[A-Z_]+?__", lambda match: values[match.group(0)], template)


def parse_arguments(argv: Sequence[str] | None) -> argparse.Namespace:
    """Return the options of the page from the command line."""
    parser = argparse.ArgumentParser(prog="python -m polbot_corpus.graph_view")
    parser.add_argument("--in", dest="graph_file", type=Path, required=True, help="graph.json")
    parser.add_argument(
        "--corpus", dest="corpus_file", type=Path, required=True, help="corpus.jsonl"
    )
    parser.add_argument("--out", type=Path, required=True, help="the page, under build/")
    parser.add_argument("--style", choices=sorted(THEMES), default=DEFAULT_STYLE)
    return parser.parse_args(argv)


def read_inputs(
    graph_file: Path, corpus_file: Path
) -> tuple[Graph, dict[str, tuple[ViewChunk, ...]]]:
    """Read the graph and the texts of its sections from the files of one build.

    Raises:
        FileNotFoundError: when a file is missing.
        ValueError: when a file is not valid, or the two are not of one build.
    """
    graph = Graph.model_validate_json(graph_file.read_text(encoding="utf-8"))
    return graph, section_texts(graph, read_chunks(corpus_file))


def main(argv: Sequence[str] | None = None) -> int:
    """Write the page of a graph and return the exit code."""
    # Read graph and texts; a problem is one line and exit code 1. A validation error is
    # not printed: it would quote the corpus text it failed on.
    arguments = parse_arguments(argv)
    try:
        graph, texts = read_inputs(arguments.graph_file, arguments.corpus_file)
    except FileNotFoundError as error:
        print(f"graph_view: {error.filename}: file not found", file=sys.stderr)
        return 1
    except ValidationError:
        print("graph_view: the graph or the corpus file is not valid", file=sys.stderr)
        return 1
    except ValueError as error:
        print(f"graph_view: {error}", file=sys.stderr)
        return 1

    # Fill in the template that ships with the package, and write the page.
    template = files("polbot_corpus").joinpath(TEMPLATE).read_text(encoding="utf-8")
    arguments.out.parent.mkdir(parents=True, exist_ok=True)
    page = render_page(graph, template, THEMES[arguments.style], texts)
    arguments.out.write_text(page, encoding="utf-8")
    print(f"graph_view: wrote {arguments.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
