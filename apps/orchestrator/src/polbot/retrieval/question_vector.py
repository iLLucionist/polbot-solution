"""One vector per question: an embedder that remembers the last question (design §5.8).

The search ways and the step from hits search with the vector of the same question;
with this, the embedding call runs once per question.
"""

import asyncio

from polbot.retrieval.search_retriever import EmbedQuestion


def failed(call: asyncio.Future[list[float]]) -> bool:
    """Return whether a call has ended without a vector: it raised or was cancelled."""
    return call.done() and (call.cancelled() or call.exception() is not None)


def last_question_embedder(embed: EmbedQuestion) -> EmbedQuestion:
    """Return an embedder that shares one call of `embed` among all who ask the last question.

    A caller of the same question gets the call that runs or ran for it, also while it is
    still running. A new question, or a call that failed, starts a new call.
    """
    last_question: str | None = None
    last_call: asyncio.Future[list[float]] | None = None

    async def embed_question(question: str) -> list[float]:
        """Return the vector of the question, from the call for it if there is one."""
        nonlocal last_question, last_call

        # A new question, or a failed call, starts a new call.
        if question != last_question or last_call is None or failed(last_call):
            last_question, last_call = question, asyncio.ensure_future(embed(question))

        # Shielded: a caller that is cancelled must not cancel the call the others wait for.
        return await asyncio.shield(last_call)

    return embed_question
