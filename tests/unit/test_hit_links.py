from polbot.retrieval.hit_links import hit_links
from polbot_contracts.graph import Edge, Graph, Node
from polbot_contracts.search_trace import Link

# Two documents. Chapter 7 of the cao holds two sections, chapter 8 one. Article 3 of the
# mobility regulation refers to cao 8.1; article 4 refers to chapter 7 and to the cao as a whole.
GRAPH = Graph(
    corpus_commit="abc1234",
    chunk_size_tokens=512,
    chunk_count=7,
    nodes=(
        Node(id="cao", kind="document", label="MKZ CAO"),
        Node(id="mob", kind="document", label="MKZ Mobiliteitsregeling"),
        Node(id="cao-h7", kind="chapter", label="7", number="7"),
        Node(id="cao-h8", kind="chapter", label="8", number="8"),
        Node(id="cao-s1", kind="section", label="7.1", number="7.1", chunk_ids=("cao-1", "cao-2")),
        Node(id="cao-s2", kind="section", label="7.2", number="7.2", chunk_ids=("cao-3",)),
        Node(id="cao-s3", kind="section", label="8.1", number="8.1", chunk_ids=("cao-4",)),
        Node(
            id="mob-s1", kind="section", label="Artikel 3", number="3", chunk_ids=("mob-1", "mob-2")
        ),
        Node(id="mob-s2", kind="section", label="Artikel 4", number="4", chunk_ids=("mob-3",)),
    ),
    edges=(
        Edge(source="cao-h7", target="cao", kind="part_of"),
        Edge(source="cao-h8", target="cao", kind="part_of"),
        Edge(source="cao-s1", target="cao-h7", kind="part_of"),
        Edge(source="cao-s2", target="cao-h7", kind="part_of"),
        Edge(source="cao-s3", target="cao-h8", kind="part_of"),
        Edge(source="mob-s1", target="mob", kind="part_of"),
        Edge(source="mob-s2", target="mob", kind="part_of"),
        Edge(source="mob-s1", target="cao-s3", kind="refers_to"),
        Edge(source="mob-s2", target="cao-h7", kind="refers_to"),
        Edge(source="mob-s2", target="cao", kind="refers_to"),
    ),
)


def test_siblings_of_a_hit_are_candidates() -> None:
    hits = ("cao-1",)

    candidates, trace = hit_links(hits, top_k=8, kinds=("siblings",), graph=GRAPH)

    assert candidates == ("cao-2",)
    assert trace.links == (Link(hit="cao-1", candidate="cao-2", kind="siblings", through="cao-s1"),)


def test_sections_a_hit_refers_to_are_candidates() -> None:
    hits = ("mob-1",)

    candidates, trace = hit_links(hits, top_k=8, kinds=("siblings", "refers_to"), graph=GRAPH)

    assert candidates == ("mob-2", "cao-4")
    assert trace.links[1] == Link(
        hit="mob-1", candidate="cao-4", kind="refers_to", through="cao-s3"
    )


def test_chapter_a_hit_refers_to_gives_its_sections() -> None:
    hits = ("mob-3",)

    candidates, trace = hit_links(hits, top_k=8, kinds=("refers_to",), graph=GRAPH)

    assert candidates == ("cao-1", "cao-2", "cao-3")
    assert {link.through for link in trace.links} == {"cao-h7"}


def test_chunk_already_in_the_list_is_no_candidate() -> None:
    hits = ("mob-1", "mob-2", "cao-4")

    candidates, trace = hit_links(hits, top_k=3, kinds=("siblings", "refers_to"), graph=GRAPH)

    assert candidates == ()
    assert trace.links == ()


def test_hit_below_top_k_can_come_along() -> None:
    hits = ("mob-1", "cao-4", "mob-2")

    candidates, trace = hit_links(hits, top_k=1, kinds=("siblings", "refers_to"), graph=GRAPH)

    assert candidates == ("mob-2", "cao-4")
    assert trace.hits == ("mob-1",)


def test_only_the_first_top_k_hits_point_at_candidates() -> None:
    hits = ("mob-3", "mob-1")

    candidates, trace = hit_links(hits, top_k=1, kinds=("siblings", "refers_to"), graph=GRAPH)

    assert candidates == ("cao-1", "cao-2", "cao-3")
    assert trace.hits == ("mob-3",)


def test_link_kind_outside_hit_links_is_not_followed() -> None:
    hits = ("mob-1",)

    candidates, _ = hit_links(hits, top_k=8, kinds=("siblings",), graph=GRAPH)

    assert candidates == ("mob-2",)
