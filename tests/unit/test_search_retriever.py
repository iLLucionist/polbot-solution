import asyncio
import base64
import json
import struct
from typing import Any

import httpx2
import pytest
from openai import AsyncOpenAI
from tests.fakes.embed_question import FakeEmbedder
from tests.fakes.search_query_client import FakeSearchQueryClient

from polbot.retrieval.retriever import RetrievalError
from polbot.retrieval.search_retriever import (
    CHUNK_FIELDS,
    SearchRetriever,
    hit_from_result,
    question_embedder,
)

QUESTION = "Hoe lang duurt de proeftijd?"
ENTITLEMENTS = ("all-employees",)


def result(chunk_id: str, score: float) -> dict[str, Any]:
    return {
        "id": chunk_id,
        "source_id": "cao",
        "title": "Cao",
        "section": "Proeftijd",
        "page": 3,
        "content": "De proeftijd duurt twee maanden.",
        "source_url": None,
        "source_file": "cao/cao.pdf",
        "access": ["all-employees"],
        "corpus_commit": "abc1234",
        "@search.score": score,
        "@search.reranker_score": None,
        "@search.highlights": None,
    }


def test_hit_holds_the_chunk_and_the_search_score() -> None:
    hit = hit_from_result(result("cao-1", 0.03))

    assert hit.score == 0.03
    assert hit.chunk.id == "cao-1"
    assert hit.chunk.access == ("all-employees",)


def test_search_returns_hits_in_the_order_of_search() -> None:
    client = FakeSearchQueryClient([result("cao-2", 0.03), result("cao-1", 0.02)])
    retriever = SearchRetriever(client, FakeEmbedder(), candidates=30)

    hits = asyncio.run(retriever.search(QUESTION, ENTITLEMENTS))

    assert [hit.chunk.id for hit in hits] == ["cao-2", "cao-1"]


def test_zero_results_give_zero_hits() -> None:
    retriever = SearchRetriever(FakeSearchQueryClient(), FakeEmbedder(), candidates=30)

    hits = asyncio.run(retriever.search(QUESTION, ENTITLEMENTS))

    assert hits == ()


def test_one_hybrid_query_asks_search_candidates_by_keyword_and_vector() -> None:
    client = FakeSearchQueryClient()
    retriever = SearchRetriever(client, FakeEmbedder([0.5, 0.25]), candidates=30)

    asyncio.run(retriever.search(QUESTION, ENTITLEMENTS))

    [query] = client.queries
    [vector_query] = query["vector_queries"]
    assert query["search_text"] == QUESTION
    assert query["top"] == 30
    assert query["select"] == CHUNK_FIELDS
    assert vector_query.vector == [0.5, 0.25]
    assert vector_query.k_nearest_neighbors == 30
    assert vector_query.fields == "content_vector"


def test_search_failure_becomes_retrieval_error() -> None:
    retriever = SearchRetriever(FakeSearchQueryClient(fails=True), FakeEmbedder(), candidates=30)

    with pytest.raises(RetrievalError):
        asyncio.run(retriever.search(QUESTION, ENTITLEMENTS))


def test_embedding_failure_becomes_retrieval_error_without_a_query() -> None:
    client = FakeSearchQueryClient()
    retriever = SearchRetriever(client, FakeEmbedder(fails=True), candidates=30)

    with pytest.raises(RetrievalError):
        asyncio.run(retriever.search(QUESTION, ENTITLEMENTS))

    assert client.queries == []


def test_retrieval_error_does_not_show_the_question() -> None:
    retriever = SearchRetriever(FakeSearchQueryClient(fails=True), FakeEmbedder(), candidates=30)

    with pytest.raises(RetrievalError) as raised:
        asyncio.run(retriever.search(QUESTION, ENTITLEMENTS))

    assert QUESTION not in str(raised.value)


def test_question_embedder_asks_the_deployment_with_the_configured_dimensions() -> None:
    requests: list[dict[str, Any]] = []

    def answer(request: httpx2.Request) -> httpx2.Response:
        requests.append(json.loads(request.content))
        vector = base64.b64encode(struct.pack("<2f", 0.5, 0.25)).decode()
        return httpx2.Response(
            200,
            json={
                "object": "list",
                "data": [{"object": "embedding", "index": 0, "embedding": vector}],
                "model": "embed-made-up",
                "usage": {"prompt_tokens": 7, "total_tokens": 7},
            },
        )

    client = AsyncOpenAI(
        base_url="https://aif-made-up.openai.azure.com/openai/v1/",
        api_key="made-up",
        http_client=httpx2.AsyncClient(transport=httpx2.MockTransport(answer)),
    )
    embed = question_embedder(client, "embed-made-up", dimensions=2)

    async def embed_question() -> list[float]:
        return await embed(QUESTION)

    vector = asyncio.run(embed_question())

    assert vector == [0.5, 0.25]
    assert requests[0]["model"] == "embed-made-up"
    assert requests[0]["input"] == QUESTION
    assert requests[0]["dimensions"] == 2
