import asyncio

import pytest
from openai import APIConnectionError
from tests.fakes.embed_question import FakeEmbedder

from polbot.retrieval.question_vector import last_question_embedder
from polbot.retrieval.search_retriever import EmbedQuestion

QUESTION = "Mag ik mijn leaseauto houden tijdens mijn sabbatical?"


def ask(embed: EmbedQuestion) -> list[float]:
    async def once() -> list[float]:
        return await embed(QUESTION)

    return asyncio.run(once())


def test_question_is_embedded_once_for_two_callers() -> None:
    embedder = FakeEmbedder()
    embed = last_question_embedder(embedder)

    async def two_callers() -> list[list[float]]:
        return list(await asyncio.gather(embed(QUESTION), embed(QUESTION)))

    vectors = asyncio.run(two_callers())

    assert embedder.questions == [QUESTION]
    assert vectors == [embedder.vector, embedder.vector]


def test_failed_embedding_is_not_remembered() -> None:
    embedder = FakeEmbedder(fails=True)
    embed = last_question_embedder(embedder)
    with pytest.raises(APIConnectionError):
        ask(embed)
    embedder.fails = False

    vector = ask(embed)

    assert embedder.questions == [QUESTION, QUESTION]
    assert vector == embedder.vector
