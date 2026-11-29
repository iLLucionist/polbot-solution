"""One hybrid query inside a set of chunks, with the security filter (design §5.8).

The step from hits and the search way `graph` both rank a set of chunks the graph pointed
at: one hybrid query on the question, restricted to those chunks by `search.in(id, …)`.
"""

from collections.abc import Sequence

from azure.core.exceptions import AzureError
from azure.search.documents.models import VectorFilterMode, VectorizedQuery
from openai import OpenAIError

from polbot.retrieval.retriever import Hit, RetrievalError
from polbot.retrieval.search_retriever import (
    CHUNK_FIELDS,
    VECTOR_FIELD,
    EmbedQuestion,
    SearchQueryClient,
    hit_from_result,
)
from polbot.retrieval.security_filter import security_filter


def ids_filter(entitlements: tuple[str, ...], chunk_ids: Sequence[str]) -> str:
    """Return the security filter, narrowed to the chunks with one of the IDs.

    Chunk IDs hold no comma; the comma is named as the one separator of `search.in`.

    Raises:
        ValueError: When there are no entitlements: a search without filter is a fault.
    """
    return f"{security_filter(entitlements)} and search.in(id, '{','.join(chunk_ids)}', ',')"


async def hybrid_query(
    client: SearchQueryClient,
    embed: EmbedQuestion,
    question: str,
    query_filter: str,
    top: int,
    neighbours: int,
) -> tuple[Hit, ...]:
    """Return the hits of one hybrid query on the question inside the filter, best first.

    A query with `search.in` names how many hits it wants: without `top` Search gives
    fifty. `neighbours` is how many chunks the vector part gives to the fusion inside
    Search; with all chunks of the filter, every one of them is scored by vector too.

    Raises:
        RetrievalError: When the embedding model or Search fails.
    """
    # Embed the question, then ask by keyword and by vector in one query, the filter before
    # the vector search. Search sends the results while they are read, so a failure can
    # come during the loop.
    try:
        vector = await embed(question)
        results = await client.search(
            question,
            filter=query_filter,
            top=top,
            select=CHUNK_FIELDS,
            vector_queries=[
                VectorizedQuery(vector=vector, k_nearest_neighbors=neighbours, fields=VECTOR_FIELD)
            ],
            vector_filter_mode=VectorFilterMode.PRE_FILTER,
        )
        return tuple([hit_from_result(result) async for result in results])
    except (AzureError, OpenAIError) as error:
        raise RetrievalError(f"search failed: {type(error).__name__}") from error
