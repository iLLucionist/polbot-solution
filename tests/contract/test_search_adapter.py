import asyncio

import pytest
from azure.search.documents.models import VectorFilterMode
from tests.fakes.embed_question import FakeEmbedder
from tests.fakes.search_query_client import FakeSearchQueryClient

from polbot.retrieval.search_retriever import SearchRetriever
from polbot.retrieval.security_filter import security_filter


def test_search_query_without_security_filter_fails() -> None:
    client = FakeSearchQueryClient()
    embed = FakeEmbedder()
    retriever = SearchRetriever(client, embed, candidates=30)

    with pytest.raises(ValueError):
        asyncio.run(retriever.search("Hoe lang duurt de proeftijd?", ()))

    assert client.queries == []
    assert embed.questions == []


def test_search_query_carries_security_filter() -> None:
    client = FakeSearchQueryClient()
    retriever = SearchRetriever(client, FakeEmbedder(), candidates=30)

    asyncio.run(retriever.search("Hoe lang duurt de proeftijd?", ("all-employees", "hr")))

    assert [query["filter"] for query in client.queries] == [
        security_filter(("all-employees", "hr"))
    ]


def test_security_filter_applies_before_the_vector_search() -> None:
    client = FakeSearchQueryClient()
    retriever = SearchRetriever(client, FakeEmbedder(), candidates=30)

    asyncio.run(retriever.search("Hoe lang duurt de proeftijd?", ("all-employees",)))

    assert [query["vector_filter_mode"] for query in client.queries] == [
        VectorFilterMode.PRE_FILTER
    ]
