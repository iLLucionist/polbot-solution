import asyncio
from typing import Any

import pytest
from tests.fakes.embed_question import FakeEmbedder
from tests.fakes.retriever import FakeRetriever
from tests.fakes.search_query_client import FakeSearchQueryClient

from polbot.retrieval.hybrid_query import ids_filter
from polbot.retrieval.linked_retriever import LinkedRetriever
from polbot.retrieval.retriever import Hit, RetrievalError
from polbot.retrieval.security_filter import security_filter
from polbot_contracts.chunk import Chunk
from polbot_contracts.graph import Edge, Graph, Node
from polbot_contracts.search_trace import LinkTrace

QUESTION = "Krijg ik de mobiliteitstoeslag tijdens ouderschapsverlof?"
ENTITLEMENTS = ("all-employees", "hr")

# One section of two chunks, so a hit on the first points at the second.
GRAPH = Graph(
    corpus_commit="abc1234",
    chunk_size_tokens=512,
    chunk_count=2,
    nodes=(
        Node(id="mob", kind="document", label="MKZ Mobiliteitsregeling"),
        Node(id="mob-s1", kind="section", label="Artikel 3", chunk_ids=("mob-1", "mob-2")),
    ),
    edges=(Edge(source="mob-s1", target="mob", kind="part_of"),),
)


def chunk(chunk_id: str, corpus_commit: str = "abc1234") -> Chunk:
    return Chunk(
        id=chunk_id,
        source_id="mob",
        title="MKZ Mobiliteitsregeling",
        section=None,
        page=None,
        content="Tekst.",
        source_url=None,
        source_file="mob/mob.docx",
        access=("all-employees",),
        corpus_commit=corpus_commit,
    )


def drop_trace(trace: LinkTrace) -> None:
    pass


def result(chunk_id: str, corpus_commit: str = "abc1234") -> dict[str, Any]:
    return {**chunk(chunk_id, corpus_commit).model_dump(), "@search.score": 0.02}


def linked(
    inner: FakeRetriever, client: FakeSearchQueryClient, embed: FakeEmbedder
) -> LinkedRetriever:
    return LinkedRetriever(
        inner, GRAPH, client, embed, kinds=("siblings",), top_k=8, max_chunks=4, report=drop_trace
    )


def test_link_query_without_security_filter_fails() -> None:
    with pytest.raises(ValueError):
        ids_filter((), ("mob-2",))


def test_link_query_carries_security_filter() -> None:
    inner = FakeRetriever((Hit(chunk=chunk("mob-1"), score=0.03),))
    client = FakeSearchQueryClient([result("mob-2")])
    retriever = linked(inner, client, FakeEmbedder())

    asyncio.run(retriever.search(QUESTION, ENTITLEMENTS))

    assert [query["filter"] for query in client.queries] == [
        f"{security_filter(ENTITLEMENTS)} and search.in(id, 'mob-2', ',')"
    ]


def test_linked_retriever_without_entitlements_asks_nothing() -> None:
    inner = FakeRetriever((Hit(chunk=chunk("mob-1"), score=0.03),))
    client = FakeSearchQueryClient([result("mob-2")])
    embed = FakeEmbedder()
    retriever = linked(inner, client, embed)

    with pytest.raises(ValueError):
        asyncio.run(retriever.search(QUESTION, ()))

    assert inner.searches == []
    assert client.queries == []
    assert embed.questions == []


def test_graph_of_another_corpus_commit_fails_the_search() -> None:
    inner = FakeRetriever((Hit(chunk=chunk("mob-1", corpus_commit="def5678"), score=0.03),))
    client = FakeSearchQueryClient([result("mob-2")])
    retriever = linked(inner, client, FakeEmbedder())

    with pytest.raises(RetrievalError):
        asyncio.run(retriever.search(QUESTION, ENTITLEMENTS))

    assert client.queries == []


def test_link_hit_of_another_corpus_commit_fails_the_search() -> None:
    inner = FakeRetriever((Hit(chunk=chunk("mob-1"), score=0.03),))
    client = FakeSearchQueryClient([result("mob-2", corpus_commit="def5678")])
    retriever = linked(inner, client, FakeEmbedder())

    with pytest.raises(RetrievalError):
        asyncio.run(retriever.search(QUESTION, ENTITLEMENTS))
