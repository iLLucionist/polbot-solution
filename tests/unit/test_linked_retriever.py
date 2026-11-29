import asyncio
from typing import Any

import pytest
from tests.fakes.embed_question import FakeEmbedder
from tests.fakes.retriever import FakeRetriever
from tests.fakes.search_query_client import FakeSearchQueryClient

from polbot.retrieval.linked_retriever import LinkedRetriever
from polbot.retrieval.retriever import Hit, RetrievalError
from polbot_contracts.chunk import Chunk
from polbot_contracts.graph import Edge, Graph, Node
from polbot_contracts.search_trace import LinkTrace

QUESTION = "Krijg ik de mobiliteitstoeslag tijdens ouderschapsverlof?"
ENTITLEMENTS = ("all-employees",)
COMMIT = "abc1234"

# Article 3 of the mobility regulation is cut in two chunks and refers to article 4.
GRAPH = Graph(
    corpus_commit=COMMIT,
    chunk_size_tokens=512,
    chunk_count=4,
    nodes=(
        Node(id="mob", kind="document", label="MKZ Mobiliteitsregeling"),
        Node(id="mob-s1", kind="section", label="Artikel 3", chunk_ids=("mob-1", "mob-2")),
        Node(id="mob-s2", kind="section", label="Artikel 4", chunk_ids=("mob-3",)),
        Node(id="mob-s3", kind="section", label="Artikel 5", chunk_ids=("mob-4",)),
    ),
    edges=(
        Edge(source="mob-s1", target="mob", kind="part_of"),
        Edge(source="mob-s2", target="mob", kind="part_of"),
        Edge(source="mob-s3", target="mob", kind="part_of"),
        Edge(source="mob-s1", target="mob-s2", kind="refers_to"),
    ),
)


def chunk(chunk_id: str) -> Chunk:
    return Chunk(
        id=chunk_id,
        source_id="mob",
        title="MKZ Mobiliteitsregeling",
        section=None,
        page=None,
        content="Tekst.",
        source_url=None,
        source_file="mob/mob.docx",
        access=ENTITLEMENTS,
        corpus_commit=COMMIT,
    )


def hit(chunk_id: str) -> Hit:
    return Hit(chunk=chunk(chunk_id), score=0.03)


def result(chunk_id: str) -> dict[str, Any]:
    return {**chunk(chunk_id).model_dump(), "@search.score": 0.02}


def linked(
    inner: FakeRetriever, client: FakeSearchQueryClient, traces: list[LinkTrace]
) -> LinkedRetriever:
    return LinkedRetriever(
        inner,
        GRAPH,
        client,
        FakeEmbedder(),
        kinds=("siblings", "refers_to"),
        top_k=1,
        max_chunks=4,
        report=traces.append,
    )


def test_link_query_asks_for_the_number_it_was_given() -> None:
    client = FakeSearchQueryClient([result("mob-3")])
    retriever = linked(FakeRetriever((hit("mob-1"),)), client, [])

    asyncio.run(retriever.search(QUESTION, ENTITLEMENTS))

    assert [query["top"] for query in client.queries] == [4]
    assert client.queries[0]["vector_queries"][0].k_nearest_neighbors == 2


def test_link_hits_are_fused_with_the_hits_by_rank() -> None:
    inner = FakeRetriever((hit("mob-1"), hit("mob-4"), hit("mob-3")))
    client = FakeSearchQueryClient([result("mob-3"), result("mob-2")])
    retriever = linked(inner, client, [])

    hits = asyncio.run(retriever.search(QUESTION, ENTITLEMENTS))

    assert [found.chunk.id for found in hits] == ["mob-3", "mob-1", "mob-4", "mob-2"]


def test_no_candidates_asks_nothing() -> None:
    inner = FakeRetriever((hit("mob-4"),))
    client = FakeSearchQueryClient([result("mob-3")])
    retriever = linked(inner, client, [])

    hits = asyncio.run(retriever.search(QUESTION, ENTITLEMENTS))

    assert client.queries == []
    assert hits == inner.hits


def test_zero_hits_ask_nothing() -> None:
    client = FakeSearchQueryClient([result("mob-3")])
    retriever = linked(FakeRetriever(()), client, [])

    hits = asyncio.run(retriever.search(QUESTION, ENTITLEMENTS))

    assert client.queries == []
    assert hits == ()


def test_trace_is_reported_when_nothing_comes_along() -> None:
    traces: list[LinkTrace] = []
    retriever = linked(FakeRetriever((hit("mob-4"),)), FakeSearchQueryClient(), traces)

    asyncio.run(retriever.search(QUESTION, ENTITLEMENTS))

    assert traces == [LinkTrace(hits=("mob-4",), links=(), chosen=())]


def test_failed_link_query_fails_the_search() -> None:
    client = FakeSearchQueryClient(fails=True)
    retriever = linked(FakeRetriever((hit("mob-1"),)), client, [])

    with pytest.raises(RetrievalError):
        asyncio.run(retriever.search(QUESTION, ENTITLEMENTS))


def test_link_trace_names_what_search_chose() -> None:
    traces: list[LinkTrace] = []
    client = FakeSearchQueryClient([result("mob-3"), result("mob-2")])
    retriever = linked(FakeRetriever((hit("mob-1"),)), client, traces)

    asyncio.run(retriever.search(QUESTION, ENTITLEMENTS))

    assert [trace.chosen for trace in traces] == [("mob-3", "mob-2")]
    assert traces[0].hits == ("mob-1",)
