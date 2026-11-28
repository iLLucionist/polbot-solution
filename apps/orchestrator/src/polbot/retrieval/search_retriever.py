"""The Azure AI Search adapter: embed the question, run one hybrid query with the filter (§5.2)."""

from collections.abc import AsyncIterator, Awaitable, Callable, Mapping, Sequence
from typing import Any, Protocol

from azure.core.exceptions import AzureError
from azure.search.documents.models import VectorFilterMode, VectorizedQuery
from openai import AsyncOpenAI, OpenAIError

from polbot.retrieval.retriever import Hit, RetrievalError
from polbot.retrieval.security_filter import security_filter
from polbot_contracts.chunk import Chunk

# The vector field of the index; the corpus tool fills it (design §13.4).
VECTOR_FIELD = "content_vector"

# The fields a hit needs: those of a chunk, so not the vector.
CHUNK_FIELDS = list(Chunk.model_fields)

# Embed one question; the vector has the dimensions of the index.
EmbedQuestion = Callable[[str], Awaitable[list[float]]]


class SearchQueryClient(Protocol):
    """The part of the async `SearchClient` of the Azure SDK that the adapter calls."""

    # Not `async def`: the SDK types its method as one that returns an awaitable.
    def search(
        self,
        search_text: str | None = None,
        *,
        filter: str | None = None,
        top: int | None = None,
        select: list[str] | None = None,
        vector_queries: Sequence[VectorizedQuery] | None = None,
        vector_filter_mode: VectorFilterMode | None = None,
    ) -> Awaitable[AsyncIterator[dict[str, Any]]]:
        """Return the results of one query; the SDK fetches them while they are read."""
        ...


def question_embedder(client: AsyncOpenAI, deployment: str, dimensions: int) -> EmbedQuestion:
    """Return a function that embeds a question with one call to the embedding deployment.

    The v1 API takes the deployment name as the model. `dimensions` comes from config,
    so the vector always fits the index.
    """

    async def embed(question: str) -> list[float]:
        """Return the vector of the question."""
        response = await client.embeddings.create(
            model=deployment, input=question, dimensions=dimensions
        )
        return response.data[0].embedding

    return embed


def hit_from_result(result: Mapping[str, Any]) -> Hit:
    """Return the chunk of one search result with the score Search gave it.

    The `@search.*` keys of the result are no chunk fields and are left out.
    """
    return Hit(chunk=Chunk.model_validate(result), score=result["@search.score"])


class SearchRetriever:
    """Finds candidate chunks in Azure AI Search, always with the filter on `access`."""

    def __init__(self, client: SearchQueryClient, embed: EmbedQuestion, candidates: int) -> None:
        """Keep the Search client, the embedder and the hits to ask for, `searchCandidates`."""
        self.client = client
        self.embed = embed
        self.candidates = candidates

    async def search(self, question: str, entitlements: tuple[str, ...]) -> tuple[Hit, ...]:
        """Return the hits of one hybrid query, best first; an empty result means zero hits.

        Raises:
            ValueError: When there are no entitlements, before anything is embedded or asked.
            RetrievalError: When the embedding model or Search fails.
        """
        # The filter first: a query without it is a fault (design §7.3).
        access_filter = security_filter(entitlements)

        # Embed the question, then ask by keyword and by vector in one query. The filter
        # goes before the vector search, as by default, but said here so that it holds
        # whatever the default becomes. Search sends the results while they are read,
        # so a failure can come during the loop.
        try:
            vector = await self.embed(question)
            results = await self.client.search(
                question,
                filter=access_filter,
                top=self.candidates,
                select=CHUNK_FIELDS,
                vector_queries=[
                    VectorizedQuery(
                        vector=vector, k_nearest_neighbors=self.candidates, fields=VECTOR_FIELD
                    )
                ],
                vector_filter_mode=VectorFilterMode.PRE_FILTER,
            )
            return tuple([hit_from_result(result) async for result in results])
        except (AzureError, OpenAIError) as error:
            raise RetrievalError(f"search failed: {type(error).__name__}") from error
